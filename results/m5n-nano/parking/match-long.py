#!/usr/bin/env python3
"""match-long.py URL TEXT_DIR ref|long OUT.json : match.py for a prompt past 131,072 positions, where the rows move to RAM (in match.py it
came out at 94,728 tokens). ref: the long conversation alone, two turns, parking off. long: A and C two turns each, the long one two turns,
then A and C again. A and C are match.py's, so its cont replies are their reference. match.py says:
 the same greedy conversations one after another (cont) or taking turns (inter), so
that the replies can be compared word for word: a conversation that came back from RAM must go on exactly as one that never left.
Five conversations of four turns (documents of about 12K, 6K and 30K tokens; two that share a 5K-token system prompt), and one
prompt of about 135K tokens (past the 131,072 positions where the engine moves its rows to RAM) before the last turns of inter.
   match.py --compare CONT.json INTER.json"""
import glob, json, os, sys, time, urllib.request
if sys.argv[1] == "--compare":
    a, b = (json.load(open(f)) for f in sys.argv[2:4])
    same = 0
    for k in sorted(a):
        x, y = a[k], b.get(k, {})
        ok = all(x[f] == y.get(f) for f in ("think", "text", "prompt", "written")); same += ok
        print("%-3s %-5s prompt %6d, written %3d | in turn: reused %6d, %6.2f s to read | taking turns: reused %6d, %6.2f s" % (
            k, "same" if ok else "DIFF", x["prompt"], x["written"], x["reused"], x["read_s"], y.get("reused", -1), y.get("read_s", -1)))
    print("MATCH %d of %d" % (same, len(a))); sys.exit(same != len(a) or set(a) != set(b))
URL, DIR, MODE, OUT = sys.argv[1:5]
files = sorted(f for e in ("md", "cpp", "h", "cu", "py") for f in glob.glob(DIR + "/**/*." + e, recursive=True) if os.path.isfile(f))
text, need = "", 1000000
for f in files:
    text += "\n\n=== " + os.path.relpath(f, DIR) + "\n" + open(f, encoding="utf-8", errors="replace").read()
    if len(text) > need: break
assert len(text) > 820000, len(text)
def cut(at, n): return text[at:at + n]
SYS = "You are a careful reviewer. Background notes:\n" + cut(200000, 15500)
C = {"A": ("Answer briefly.", cut(0, 37000)), "B": ("Answer briefly.", cut(50000, 18500)), "C": ("Answer briefly.", cut(80000, 93000)),
     "D": (SYS, cut(180000, 6000)), "E": (SYS, cut(190000, 6000)), "L": ("Answer briefly.", cut(216000, 600000))}
ASK = ["What is this text about? Two sentences.", "Name three functions, files or terms from it and say what each is for.",
       "What would you check first if this went wrong, going by the text?", "Quote one short line from the text and explain it."]
msgs = {k: [{"role": "system", "content": s}] for k, (s, _) in C.items()}
out = {}
def turn(k, i):
    msgs[k].append({"role": "user", "content": (C[k][1] + "\n\n" if i == 0 else "") + ASK[i]})
    q = urllib.request.Request(URL + "/v1/chat/completions", json.dumps({"model": "x", "messages": msgs[k], "temperature": 0, "max_tokens": 350}).encode(),
                               {"Content-Type": "application/json"})
    t0 = time.time(); d = json.load(urllib.request.urlopen(q, timeout=1200)); m, t = d["choices"][0]["message"], d["timings"]
    out[k + str(i + 1)] = dict(think=m.get("reasoning_content") or "", text=m.get("content") or "", prompt=d["usage"]["prompt_tokens"],
                               written=d["usage"]["completion_tokens"], reused=t["cache_n"], read_s=t["prompt_ms"] / 1000, wall=time.time() - t0)
    msgs[k].append({"role": "assistant", "content": m.get("content") or "(no answer)"})
    print(k + str(i + 1), d["usage"]["prompt_tokens"], "reused", t["cache_n"], "read %.2f s" % (t["prompt_ms"] / 1000), "wall %.1f s" % out[k + str(i + 1)]["wall"], flush=True)
L = [("L", 0), ("L", 1)]
order = L if MODE == "ref" else [(k, i) for i in (0, 1) for k in "AC"] + L + [(k, i) for i in (2, 3) for k in "AC"]
for k, i in order: turn(k, i)
json.dump(out, open(OUT, "w"), indent=1, ensure_ascii=False)
assert out["L1"]["prompt"] > 131072, "the long prompt is only %d tokens" % out["L1"]["prompt"]
