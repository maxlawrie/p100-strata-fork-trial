#!/usr/bin/env python3
"""conc.py URL N [PROMPT_TOKENS] [MAX_TOKENS]: N chat requests sent at once to an OpenAI-compatible server.
Each conversation gets its own filler of about PROMPT_TOKENS tokens (0: none) and a different story subject, so
nothing is shared between them. Prints each request's prompt/reply tokens, the server's own rates when it gives
them, wall time, and the group's total reply tokens over the group's wall time."""
import json, random, sys, threading, time, urllib.request

url, n = sys.argv[1], int(sys.argv[2])
ptok = int(sys.argv[3]) if len(sys.argv) > 3 else 0
mtok = int(sys.argv[4]) if len(sys.argv) > 4 else 400
SUBJ = ["a lighthouse keeper", "a night-shift baker", "a river ferry pilot", "a clock repairer"]
res = [None] * n


def one(i):
    r = random.Random(time.time_ns() + i)  # fresh records every run: a prompt sent again is served from the parked copy
    filler = ""
    if ptok:
        # about 21 tokens a record with this tokenizer (bench.sh: 180 records = 3,868 tokens)
        filler = " ".join(f"Record {k}: rack {r.randint(0, 6)} temp {r.randint(30, 90)}C fan {r.randint(900, 1900)} rpm."
                          for k in range(ptok // 21)) + "\n\nIgnore the records above. "
    body = {"model": "x", "max_tokens": mtok, "temperature": 0, "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False},
            "messages": [{"role": "user", "content": filler + f"Write a 400-word story about {SUBJ[i % 4]}."}]}
    t0 = time.time()
    try:
        q = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(),
                                   {"Content-Type": "application/json", "Authorization": "Bearer none"})
        d = json.load(urllib.request.urlopen(q, timeout=1200))
        u, t = d.get("usage", {}), d.get("timings", {})
        res[i] = (u.get("prompt_tokens", 0), u.get("completion_tokens", 0), t.get("prompt_per_second", 0),
                  t.get("predicted_per_second", 0), time.time() - t0, "")
    except Exception as e:  # an HTTP error body says why (503 "try again", a slot too small)
        msg = e.read().decode()[:200] if hasattr(e, "read") else repr(e)[:200]
        res[i] = (0, 0, 0, 0, time.time() - t0, "ERROR " + msg)


T0 = time.time()
th = [threading.Thread(target=one, args=(i,)) for i in range(n)]
[t.start() for t in th]
[t.join() for t in th]
W = time.time() - T0
for i, (p, g, pr, gr, w, err) in enumerate(res):
    print(f"  conv {i}: prompt {p:6d} tok @ {pr:7.1f} | reply {g:4d} tok @ {gr:6.1f} tok/s | {w:6.1f} s {err}")
tot = sum(x[1] for x in res)
print(f"n={n} prompt~{ptok}: {tot} reply tokens in {W:.1f} s = {tot / W:.1f} tok/s in all, "
      f"{tot / W / max(1, sum(1 for x in res if x[1])):.1f} a conversation; sum of own rates {sum(x[3] for x in res):.1f}")
