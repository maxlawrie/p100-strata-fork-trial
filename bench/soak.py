#!/usr/bin/env python3
"""soak.py URL KEY MINUTES OUT.jsonl: three conversations at once for MINUTES, with tool calls and thinking.

  big    one long conversation, the size of an agent's hourly check: a ~7k-token opening prompt, then a tool call each
         turn whose result is ~2.5k tokens of records, until the prompt passes ~70k tokens; then it starts again.
         Every 5th turn asks for the code word planted in the first tool result.
  chat1, chat2
         short conversations (a few thousand tokens): add two numbers with a tool, then a follow-up question about
         the result, then a 150-word story. New numbers each time.

Every request has thinking on. Each one is checked: the tool call names the right tool with the right arguments,
the answer holds this conversation's own number or code word (so a reply from another slot would show). A request
that takes longer than 15 minutes counts as a hang and ends the run. One JSON line a request in OUT.jsonl; a
summary at the end. Starts no new request once a card reaches HOT_C (81) until all are under COOL_C (74)."""
import json, os, random, subprocess, sys, threading, time, urllib.request

URL, KEY, MINUTES, OUT = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
END = time.time() + MINUTES * 60
HANG_S = 900
HOT_C, COOL_C = int(os.environ.get("HOT_C", "81")), int(os.environ.get("COOL_C", "74"))   # a P100 slows at 82 C and shuts down at 85
lock, stop, hot = threading.Lock(), threading.Event(), threading.Event()
out = open(OUT, "a")
TOOLS = [
    {"type": "function", "function": {"name": "add", "description": "Add two integers and return the sum",
     "parameters": {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                    "required": ["a", "b"]}}},
    {"type": "function", "function": {"name": "read_rack_log", "description": "Read one page of the rack log",
     "parameters": {"type": "object", "properties": {"page": {"type": "integer"}}, "required": ["page"]}}},
]


def records(r, n):
    return " ".join(f"Record {k}: rack {r.randint(0, 6)} temp {r.randint(30, 90)}C fan {r.randint(900, 1900)} rpm."
                    for k in range(n))


def log(**kw):
    kw["t"] = time.strftime("%T")
    with lock:
        out.write(json.dumps(kw) + "\n"); out.flush()
        print(" ".join(f"{k}={v}" for k, v in kw.items() if k != "text")[:300], flush=True)


def ask(who, msgs, max_tokens=600, tools=True):
    """One request. Returns the reply message (dict) or None; logs the request."""
    while hot.is_set() and not stop.is_set():
        time.sleep(5)
    body = {"model": "x", "max_tokens": max_tokens, "temperature": 0.2, "messages": msgs,
            "chat_template_kwargs": {"enable_thinking": True}, "thinking_budget": 1024}
    if tools:
        body["tools"] = TOOLS
    t0 = time.time()
    try:
        q = urllib.request.Request(URL + "/v1/chat/completions", json.dumps(body).encode(),
                                   {"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
        d = json.load(urllib.request.urlopen(q, timeout=HANG_S))
    except Exception as e:
        w = time.time() - t0
        msg = e.read().decode()[:300] if hasattr(e, "read") else repr(e)[:300]
        log(who=who, ok=False, err=msg, wall=round(w, 1), hang=w >= HANG_S - 5)
        if w >= HANG_S - 5:
            stop.set()
        return None
    u, tm, m = d.get("usage", {}), d.get("timings", {}), d["choices"][0]["message"]
    m["_meta"] = dict(who=who, p=u.get("prompt_tokens", 0), g=u.get("completion_tokens", 0),
                      read=round(tm.get("prompt_per_second", 0)), write=round(tm.get("predicted_per_second", 0), 1),
                      wall=round(time.time() - t0, 1), finish=d["choices"][0].get("finish_reason"),
                      think=len(m.get("reasoning_content") or ""))
    return m


def clean(m):
    return {k: v for k, v in m.items() if k in ("role", "content", "tool_calls")}


def call_of(m, name):
    for c in (m or {}).get("tool_calls") or []:
        if c["function"]["name"] == name:
            try:
                return c, json.loads(c["function"]["arguments"])
            except Exception:
                return c, None
    return None, None


def big(who):
    r = random.Random(time.time_ns())
    while time.time() < END and not stop.is_set():
        code = f"{r.choice(['KESTREL', 'OSPREY', 'HERON', 'CURLEW'])}-{r.randint(1000, 9999)}"
        msgs = [{"role": "system", "content": "You are the rack monitor. Use read_rack_log to read pages when asked. "
                 "Background notes follow.\n" + records(r, 330)},
                {"role": "user", "content": "Read page 1 of the rack log and tell me the hottest temperature on it."}]
        page, turn, ptok = 1, 0, 0
        while ptok < 70000 and time.time() < END and not stop.is_set():
            turn += 1
            m = ask(who, msgs)
            if m is None:
                break
            c, a = call_of(m, "read_rack_log")
            ok = bool(c) and a is not None and a.get("page") == page
            log(**m["_meta"], kind="tool", turn=turn, ok=ok, text=(m.get("content") or "")[:120])
            ptok = m["_meta"]["p"]
            if not ok:
                break
            body = records(r, 120)
            if page == 1:
                body = f"The code word for this log is {code}. " + body
            msgs += [clean(m), {"role": "tool", "tool_call_id": c["id"], "content": body}]
            m = ask(who, msgs, 300)
            if m is None:
                break
            log(**m["_meta"], kind="answer", turn=turn, ok=bool((m.get("content") or "").strip()),
                text=(m.get("content") or "")[:120])
            msgs.append(clean(m))
            if turn % 5 == 0:
                msgs.append({"role": "user", "content": "What is the code word for this log? Answer with the code word only."})
                m = ask(who, msgs, 200)
                if m is None:
                    break
                log(**m["_meta"], kind="recall", turn=turn, ok=code in (m.get("content") or ""),
                    text=(m.get("content") or "")[:120])
                msgs.append(clean(m))
            page += 1
            msgs.append({"role": "user", "content": f"Now read page {page} and tell me the hottest temperature on it."})


def chat(who):
    r = random.Random(time.time_ns() + hash(who))
    subj = ["a lighthouse keeper", "a night-shift baker", "a river ferry pilot", "a clock repairer"]
    while time.time() < END and not stop.is_set():
        a, b = r.randint(100000, 999999), r.randint(100000, 999999)
        msgs = [{"role": "system", "content": "You are a careful assistant. Use the add tool for sums. Notes:\n" + records(r, r.choice([40, 150, 300]))},
                {"role": "user", "content": f"Use the add tool to add {a} and {b}."}]
        m = ask(who, msgs)
        if m is None:
            continue
        c, args = call_of(m, "add")
        ok = bool(c) and args is not None and {args.get("a"), args.get("b")} == {a, b}
        log(**m["_meta"], kind="tool", ok=ok, text=(m.get("content") or "")[:120])
        if not ok:
            continue
        msgs += [clean(m), {"role": "tool", "tool_call_id": c["id"], "content": str(a + b)}]
        m = ask(who, msgs, 300)
        if m is None:
            continue
        txt = (m.get("content") or "").replace(",", "")
        log(**m["_meta"], kind="sum", ok=str(a + b) in txt, text=txt[:120])
        msgs += [clean(m), {"role": "user", "content": f"Thanks. Now write a 150-word story about {r.choice(subj)}."}]
        m = ask(who, msgs, 2500, tools=False)
        if m is None:
            continue
        txt = m.get("content") or ""
        log(**m["_meta"], kind="story", ok=len(txt.split()) > 80, text=txt[:120])


def heat():
    while time.time() < END and not stop.is_set():
        try:
            t = [int(x) for x in subprocess.check_output(
                ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"]).split()]
            if max(t) >= HOT_C and not hot.is_set():
                hot.set(); log(who="heat", ok=True, pause=t)
            elif hot.is_set() and max(t) < COOL_C:
                hot.clear(); log(who="heat", ok=True, resume=t)
        except Exception:
            pass
        time.sleep(3)


th = [threading.Thread(target=big, args=("big",)), threading.Thread(target=chat, args=("chat1",)),
      threading.Thread(target=chat, args=("chat2",)), threading.Thread(target=heat, daemon=True)]
[t.start() for t in th]
[t.join() for t in th[:3]]
log(who="end", ok=not stop.is_set(), stopped_for_hang=stop.is_set())
