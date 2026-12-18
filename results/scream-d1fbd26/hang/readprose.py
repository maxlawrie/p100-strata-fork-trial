import json, os, sys, time, random, urllib.request
random.seed(7)
W = "the keeper walked along shore where gulls cried over grey water and a small boat drifted past rocks while wind carried salt through open windows of an old tower that had stood for many years beside harbour lights".split()
FILL = " ".join(random.choice(W) + ("." if i % 13 == 12 else "") for i in range(int(sys.argv[1])))
body = {"model": "x", "max_tokens": 5, "temperature": 0, "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False},
        "messages": [{"role": "user", "content": FILL + "\n\nWhat is the first word above? Answer with one word."}]}
req = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["QK"]})
t0 = time.time()
try:
    d = json.load(urllib.request.urlopen(req, timeout=int(sys.argv[2]))); t = d.get("timings", {})
    print("OK prose read %d tok @ %.0f tok/s in %.1f s" % (t.get("prompt_n", 0), t.get("prompt_per_second", 0), time.time() - t0))
except Exception as e:
    print("FAILED prose after %.0f s: %s" % (time.time() - t0, e))
