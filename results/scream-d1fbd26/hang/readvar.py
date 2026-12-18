import json, os, sys, time, random, urllib.request
# readvar.py N_RECORDS MAX_TOKENS TEMP(none|0) TIMEOUT : bench.sh-style record prompt against Qwen4 on :8080
n, mt, temp, to = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], int(sys.argv[4])
random.seed(3)
f = " ".join(f"Record {i}: rack {random.randint(0,6)} temp {random.randint(30,90)}C fan {random.randint(900,1900)} rpm." for i in range(n))
body = {"model": "x", "max_tokens": mt, "chat_template_kwargs": {"enable_thinking": False}, "cache_prompt": False,
        "messages": [{"role": "user", "content": f + " How many records are there? Just the number."}]}
if temp != "none": body["temperature"] = float(temp)
req = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["QK"]})
t0 = time.time()
try:
    d = json.load(urllib.request.urlopen(req, timeout=to)); t = d.get("timings", {})
    print("OK   n=%d max_tokens=%d temp=%s: %d tok @ %.0f tok/s" % (n, mt, temp, t.get("prompt_n", 0), t.get("prompt_per_second", 0)), flush=True)
except Exception as e:
    print("HUNG n=%d max_tokens=%d temp=%s after %.0f s" % (n, mt, temp, time.time() - t0), flush=True); sys.exit(1)
