#!/usr/bin/env python3
# sampled.py <url> [api-key] : writing speed with a sampler on (what chat apps and agents send), beside greedy.
# A story and a coding prompt, 500 tokens each, thinking off, seeded, RUNS (default 2) of each setting.
# Speeds are the server's own timings when it reports them, otherwise wall-clock over the whole request.
import json, os, sys, time, urllib.request
URL = sys.argv[1]; KEY = sys.argv[2] if len(sys.argv) > 2 else "none"; RUNS = int(os.environ.get("RUNS", "2"))
PROMPTS = {"story": "Write a 600-word story about a lighthouse keeper who finds a message in a bottle.",
           "code": "Write a Python module with a class LRUCache (get, put, capacity, O(1) operations) and unit tests for it."}
SETTINGS = [("greedy", {"temperature": 0}),
            ("t0.7 top-p 0.95", {"temperature": 0.7, "top_p": 0.95}),
            ("t0.7 top-p 0.95 top-k 20 presence 1.0", {"temperature": 0.7, "top_p": 0.95, "top_k": 20, "presence_penalty": 1.0})]
def ask(prompt, extra, seed):
    body = dict({"model": "x", "max_tokens": 500, "seed": seed, "cache_prompt": False,
                 "chat_template_kwargs": {"enable_thinking": False},
                 "messages": [{"role": "user", "content": prompt}]}, **extra)
    r = urllib.request.Request(URL + "/v1/chat/completions", json.dumps(body).encode(),
                               {"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    t0 = time.time(); d = json.load(urllib.request.urlopen(r, timeout=300)); w = time.time() - t0
    n = d.get("usage", {}).get("completion_tokens", 0); t = d.get("timings") or {}
    return n, t.get("predicted_per_second") or n / w
for name, extra in SETTINGS:
    for p, text in PROMPTS.items():
        v = [ask(text, extra, 1000 + i) for i in range(RUNS)]
        print("%-40s %-5s %s tok/s (%s tokens)" % (name, p, " ".join("%.1f" % s for _, s in v), " ".join(str(n) for n, _ in v)), flush=True)
