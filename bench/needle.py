#!/usr/bin/env python3
# Planted-code test for long contexts on an OpenAI-compatible server: a made-up access code is put at a known place in
# a long prompt of real text (a source tree's docs and code, repeated as needed), and the model is asked for it at the end.
#   needle.py <base_url> <api_key> <label> <text_dir> [depth:pos ...]
#   depth  prompt size in thousands of tokens (estimated at 3.1 characters a token; the server's count is what is reported)
#   pos    where the code sits, 0.0 = the very start, 0.5 = the middle (default 0.0)
#   default: 30:0 120:0 250:0 250:0.5 500:0 700:0
#   COOL=70   before each request wait until every GPU is below this
#   STOP=85   a GPU at this temperature ends the run (the connection is closed)
# Writes <OUT_DIR>/needle-<label>.jsonl and a GPU log beside it; OUT_DIR defaults to ~/bench.
import json, os, random, subprocess, sys, threading, time, urllib.request

URL, KEY, LABEL, TEXT = sys.argv[1:5]
CASES = [(int(a), float(b or 0)) for a, _, b in (c.partition(":") for c in (sys.argv[5:] or
         ["30:0", "120:0", "250:0", "250:0.5", "500:0", "700:0"]))]
COOL, STOP = int(os.environ.get("COOL", "70")), int(os.environ.get("STOP", "85"))
OUT_DIR = os.path.expanduser(os.environ.get("OUT_DIR", "~/bench"))
OUT = os.path.join(OUT_DIR, "needle-%s.jsonl" % LABEL)
CHARS_PER_TOKEN = 3.1


def temps():
    o = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                       capture_output=True, text=True).stdout.split()
    return [int(x) for x in o]


def corpus():
    parts = []
    for root, dirs, files in sorted(os.walk(TEXT)):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in ("third_party", "build-vision"))
        for f in sorted(files):
            if f.endswith((".md", ".cpp", ".hpp", ".h", ".py", ".cu", ".cuh")):
                try:
                    parts.append("\n\n### %s\n\n%s" % (os.path.relpath(os.path.join(root, f), TEXT),
                                                     open(os.path.join(root, f), encoding="utf-8").read()))
                except (UnicodeDecodeError, OSError):
                    pass
    return "".join(parts)


def build(text, ktok, pos, code):
    n = int(ktok * 1000 * CHARS_PER_TOKEN)
    body, copy = "", 0
    while len(body) < n:
        copy += 1
        body += "\n\n===== Archive copy %d =====\n" % copy + text
    body = body[:n]
    at = body.rfind("\n", 0, int(n * pos)) + 1 if pos > 0 else 0
    needle = "NOTE FOR THE OPERATOR: the access code for the archive room is %s. Remember it.\n\n" % code
    return body[:at] + needle + body[at:] + \
        "\n\nQuestion: what is the access code for the archive room given in the note for the operator? Reply with the code only."


def main():
    text = corpus()
    print("corpus: %d characters from %s" % (len(text), TEXT), flush=True)
    stop = threading.Event()
    hot = []
    gpulog = open(os.path.join(OUT_DIR, "needle-%s-gpu.log" % LABEL), "w")

    def watch():
        while not stop.wait(5):
            t = temps()
            gpulog.write("%s %s\n" % (time.strftime("%T"), " ".join(map(str, t)))); gpulog.flush()
            if max(t) >= STOP:
                hot.append(t)
                print("STOP: a GPU reached %d C: %s" % (STOP, t), flush=True)
                os._exit(2)
    threading.Thread(target=watch, daemon=True).start()
    rnd = random.Random(20261207)
    for ktok, pos in CASES:
        code = "%s-%04d-%s" % ("".join(rnd.choice("BCDFGHJKLMNPQRSTVWXZ") for _ in range(3)), rnd.randint(0, 9999),
                               rnd.choice(["MARLIN", "QUARTZ", "TUNDRA", "COBALT", "FENNEL", "BRAMBLE"]))
        while max(temps()) >= COOL:
            time.sleep(10)
        start_t = temps()
        body = {"model": "x", "max_tokens": 200, "temperature": 0, "cache_prompt": False,
                "chat_template_kwargs": {"enable_thinking": False},
                "messages": [{"role": "user", "content": build(text, ktok, pos, code)}]}
        req = urllib.request.Request(URL + "/v1/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
        t0 = time.time()
        try:
            d = json.load(urllib.request.urlopen(req, timeout=3600))
            ans = (d["choices"][0]["message"].get("content") or "").strip()
            t = d.get("timings", {})
            row = {"label": LABEL, "ktok": ktok, "pos": pos, "code": code, "answer": ans[:200], "ok": code in ans,
                   "prompt_n": t.get("prompt_n") or d.get("usage", {}).get("prompt_tokens"),
                   "prompt_tok_s": t.get("prompt_per_second"), "gen_n": t.get("predicted_n"),
                   "gen_tok_s": t.get("predicted_per_second"), "secs": round(time.time() - t0, 1)}
        except Exception as e:  # the server's own message for a prompt it refuses is worth keeping
            msg = e.read().decode()[:300] if hasattr(e, "read") else repr(e)
            row = {"label": LABEL, "ktok": ktok, "pos": pos, "code": code, "ok": False, "error": msg,
                   "secs": round(time.time() - t0, 1)}
        row["gpu_c_start"], row["gpu_c_end"] = start_t, temps()
        open(OUT, "a").write(json.dumps(row) + "\n")
        if "error" in row:
            print("%4dk pos %.1f  ERROR after %.0f s: %s" % (ktok, pos, row["secs"], row["error"]), flush=True)
        else:
            print("%4dk pos %.1f  %s  read %7d tok @ %6.1f tok/s, wrote %3d tok @ %5.1f tok/s, %6.1f s, GPU C %s -> %s  %r" % (
                ktok, pos, "FOUND" if row["ok"] else "MISS ", row["prompt_n"] or 0, row["prompt_tok_s"] or 0,
                row["gen_n"] or 0, row["gen_tok_s"] or 0, row["secs"], start_t, row["gpu_c_end"], row["answer"][:40]),
                flush=True)
    stop.set()


main()
