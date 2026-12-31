#!/usr/bin/env python3
"""match-soak.py URL cont|inter OUT.json : bench/soak.py's long conversation with fixed text, to see whether the recall questions that ran out
of tokens in the patched soak do so without parking too. Eight conversations (seeds 1-8) of five tool-call turns, then the code word question
with the soak's 200-token limit: once greedy, then four times at the soak's temperature of 0.2. cont: one conversation after another. inter: two at
a time taking turns at every request, with an unrelated short chat after each pair, so that (with a small M5N_PARK_MIB) old ones are dropped.
   match-soak.py --compare CONT.json INTER.json : greedy replies have to be the same word for word; recalls that ran out are counted."""
import json, random, sys, time, urllib.request
if sys.argv[1] == "--compare":
    a, b = (json.load(open(f)) for f in sys.argv[2:4])
    g = [k for k in sorted(a) if "~" not in k]; same = 0
    for k in g:
        ok = k in b and all(a[k][f] == b[k][f] for f in ("think", "text", "calls", "prompt", "written")); same += ok
        if not ok: print("DIFF", k, {f: a[k][f] for f in ("prompt", "written")}, {f: b[k][f] for f in ("prompt", "written")} if k in b else "missing")
    for name, d in (("cont", a), ("inter", b)):
        for kind, sel in (("greedy", lambda k: k.endswith("R")), ("at 0.2", lambda k: "~" in k)):
            r = [d[k] for k in sorted(d) if sel(k)]
            print("%-5s recalls %s: %d, right %d, ran out %d, wrong word %d" % (name, kind, len(r), sum(x["right"] for x in r),
                  sum(x["finish"] == "length" for x in r), sum(x["finish"] != "length" and not x["right"] for x in r)))
        print("%-5s ran out by conversation:" % name, {c: sum(d[k]["finish"] == "length" for k in d if k[0] == c and "R" in k) for c in "12345678"})
    print("MATCH %d of %d" % (same, len(g))); sys.exit(same != len(g) or set(a) != set(b))
URL, MODE, OUT = sys.argv[1:4]
fn = lambda name, desc, props: {"type": "function", "function": {"name": name, "description": desc, "parameters": {"type": "object",
     "properties": {p: {"type": "integer"} for p in props}, "required": props}}}
TOOLS = [fn("add", "Add two integers and return the sum", ["a", "b"]), fn("read_rack_log", "Read one page of the rack log", ["page"])]
def records(r, n):
    return " ".join(f"Record {k}: rack {r.randint(0, 6)} temp {r.randint(30, 90)}C fan {r.randint(900, 1900)} rpm." for k in range(n))
out = {}
def ask(key, msgs, limit, temp=0, seed=0):
    q = urllib.request.Request(URL + "/v1/chat/completions", json.dumps({"model": "x", "max_tokens": limit, "temperature": temp, "seed": seed, "messages": msgs,
        "tools": TOOLS, "chat_template_kwargs": {"enable_thinking": True}, "thinking_budget": 1024}).encode(), {"Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(q, timeout=600)); c = d["choices"][0]; m, t = c["message"], d["timings"]
    calls = [[x["function"]["name"], x["function"]["arguments"]] for x in m.get("tool_calls") or []]
    out[key] = dict(think=m.get("reasoning_content") or "", text=m.get("content") or "", calls=calls, finish=c["finish_reason"], prompt=d["usage"]["prompt_tokens"],
                    written=d["usage"]["completion_tokens"], reused=t["cache_n"], read_s=t["prompt_ms"] / 1000)
    print(key, out[key]["prompt"], "reused", t["cache_n"], "written", out[key]["written"], c["finish_reason"], flush=True)
    return out[key]
def conversation(s):
    """a generator: one request a step"""
    r = random.Random(s); code = f"{r.choice(['KESTREL', 'OSPREY', 'HERON', 'CURLEW'])}-{r.randint(1000, 9999)}"
    msgs = [{"role": "system", "content": "You are the rack monitor. Use read_rack_log to read pages when asked. Background notes follow.\n" + records(r, 330)},
            {"role": "user", "content": "Read page 1 of the rack log and tell me the hottest temperature on it."}]
    for page in range(1, 6):
        m = ask(f"{s}-{page}a", msgs, 600); yield
        body = records(r, 120)
        if page == 1: body = f"The code word for this log is {code}. " + body
        cid = f"call{s:02d}{page:03d}"   # fixed ids, so that both runs send the same text
        args = m["calls"][0][1] if m["calls"] else json.dumps({"page": page})
        msgs += [{"role": "assistant", "content": m["text"], "tool_calls": [{"id": cid, "type": "function", "function": {"name": "read_rack_log", "arguments": args}}]},
                 {"role": "tool", "tool_call_id": cid, "content": body}]
        m = ask(f"{s}-{page}b", msgs, 300); yield
        msgs += [{"role": "assistant", "content": m["text"]}, {"role": "user", "content": f"Now read page {page + 1} and tell me the hottest temperature on it."}]
    msgs[-1] = {"role": "user", "content": "What is the code word for this log? Answer with the code word only."}
    m = ask(f"{s}-R", msgs, 200); m["right"] = code in m["text"]; yield
    for i in range(1, 5):
        m = ask(f"{s}-R~{i}", msgs, 200, 0.2, i); m["right"] = code in m["text"]; yield
def filler(n):
    r = random.Random(1000 + n)
    ask("filler", [{"role": "system", "content": "You are a careful assistant. Notes:\n" + records(r, 150)}, {"role": "user", "content": "Say OK."}], 60); del out["filler"]
t0, n = time.time(), 0
if MODE == "cont":
    for s in range(1, 9):
        for _ in conversation(s): pass
else:
    for s in (1, 3, 5, 7):
        for _ in zip(conversation(s), conversation(s + 1)): n += 1; filler(n)
json.dump(out, open(OUT, "w"), indent=1, ensure_ascii=False)
print("%d requests, %.0f s" % (len(out), time.time() - t0))
