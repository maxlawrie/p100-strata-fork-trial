import json, os, sys, time, urllib.request
FILL = " ".join("Record %d: sensor %d read %d units at minute %d." % (i, i % 37, (i * 7919) % 1000, i % 60) for i in range(int(sys.argv[1])))
body = {"model": "x", "max_tokens": 5, "temperature": 0, "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False},
        "messages": [{"role": "user", "content": FILL + "\n\nHow many records are listed above? Answer with the number only."}]}
req = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["QK"]})
t0 = time.time()
try:
    d = json.load(urllib.request.urlopen(req, timeout=int(sys.argv[2]))); t = d.get("timings", {})
    print("OK read %d tok @ %.0f tok/s in %.1f s: %r" % (t.get("prompt_n", 0), t.get("prompt_per_second", 0), time.time() - t0, d["choices"][0]["message"]["content"][:20]))
except Exception as e:
    print("FAILED after %.0f s: %s" % (time.time() - t0, e))
