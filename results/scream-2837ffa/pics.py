#!/usr/bin/env python3
"""pics.py URL PICTURES_DIR PICTURES_PY : seven made-up PNGs straight to the server, marked with the checks in PICTURES_PY
(neither is in this repo). Temperature 0, thinking on."""
import base64, json, sys, time, urllib.request
url, d, src = sys.argv[1:4]; ns = {}
exec(open(src).read().split("def make(")[0], ns)
Q = [q for q in ns["Q"] if q[0].endswith(".png")]; right = 0
for f, q, ok in Q:
    b = base64.b64encode(open(f"{d}/{f}", "rb").read()).decode()
    body = {"model": "x", "max_tokens": 6000, "temperature": 0, "messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b}}, {"type": "text", "text": q}]}]}
    t0 = time.time()
    try:
        r = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        a = json.load(urllib.request.urlopen(r, timeout=600))["choices"][0]["message"].get("content") or ""
    except Exception as e: a = f"ERROR {e}"
    good = not a.startswith("ERROR") and bool(ok(a)); right += good
    print("%-12s %-5s %4d s  %s" % (f, "ok" if good else "WRONG", time.time() - t0, a[:160].replace("\n", " ")), flush=True)
print("pictures: %d of %d" % (right, len(Q)))
