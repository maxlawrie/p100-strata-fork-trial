#!/usr/bin/env python3
"""agent.py URL KEY LABEL: an agent benchmark for an OpenAI-compatible endpoint, scored on the outcome.

The model is given tools and a task, and the loop runs until it calls `finish`, answers without a tool call, or
runs out of turns or time. What is scored is what it left behind: hidden tests run on the files it edited, or the
answer it gave is compared with the known one. Four families:

  calls     8 short checks of tool calling itself: the right tool and arguments, three calls at once, no call when
            none is needed, trying again after a tool error, a chain of two tools, nested arguments, a choice among
            twelve tools, awkward strings.
  repo      10 small Python projects in a scratch folder. Six short ones: fix a bug the tests show, answer a question
            that takes three files, rename a function across the package, add a command-line flag, fix a bug the
            failing test does not point at, total a messy CSV. Four longer ones: write a cache with expiry from a
            written specification, fix three faults from a user's bug report with no tests to go by, write a log
            summary script that is then run on other folders, add a pricing rule and bring the code in line
            with its document. Tools: list_files, read_file, write_file, replace_in_file, run
            (a shell in a container with no network), finish.
  long      read every log in a folder and add up three planted numbers, with about 30K and about 100K tokens of
            logs. No shell, so the conversation has to grow. Shows what re-reading a long conversation costs.
  research  2 questions over 26 made-up pages with search and open_page; the facts are spread over three pages and
            some pages are marked superseded. Scored on the answer and, separately, on citing the pages it needed.

Environment: RUNS (1), ONLY (comma list of families or task names), THINK (1; 0 turns thinking off), OUT_DIR
(~/bench), MAX_TURNS (40), TASK_SECONDS (900), SANDBOX_IMAGE (python:3.12-slim), COOL (80: wait under this many C
before each task; 0 = never wait).  `agent.py --selftest` checks the task set itself: every hidden test must fail on
the untouched project and pass with the reference fix, without a model.

One JSON line a request and one a task in OUT_DIR/agent-LABEL.jsonl; a table at the end."""
import json, os, random, re, shutil, subprocess, sys, tempfile, time, urllib.request

SELFTEST = len(sys.argv) > 1 and sys.argv[1] == "--selftest"
URL, KEY, LABEL = (sys.argv + ["", "", ""])[1:4] if not SELFTEST else ("", "", "selftest")
RUNS = int(os.environ.get("RUNS") or 1)
ONLY = [x for x in os.environ.get("ONLY", "").split(",") if x]
THINK = os.environ.get("THINK", "1") != "0"
MAX_TURNS = int(os.environ.get("MAX_TURNS") or 40)
TASK_SECONDS = int(os.environ.get("TASK_SECONDS") or 900)
SANDBOX = os.environ.get("SANDBOX_IMAGE", "python:3.12-slim")
COOL = int(os.environ.get("COOL", "80"))
OUT_DIR = os.path.expanduser(os.environ.get("OUT_DIR", "~/bench"))
SYSTEM = ("You are an agent that completes tasks with the tools you are given. Work step by step, use the tools to "
          "look before you change anything, and check your work. When the task is done call `finish`.")


def fn(name, desc, props, required=None):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props, "required": list(props) if required is None else required}}}


S, I = {"type": "string"}, {"type": "integer"}

# ----------------------------------------------------------------------------------------------------------------
# sandbox


def sandbox(folder, command, seconds=30, readonly=False):
    """Run a shell command in a container with no network, the folder mounted at /w. Returns (exit code, output)."""
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", "--memory", "1g", "--pids-limit", "128",
                        "--user", "%d:%d" % (os.getuid(), os.getgid()), "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1",
                        "-v", folder + ":/w" + (":ro" if readonly else ""), "-w", "/w", "--entrypoint", "timeout",
                        SANDBOX, str(seconds), "sh", "-c", command], capture_output=True, text=True, errors="replace")
    return r.returncode, (r.stdout + r.stderr)


def hidden(folder, test_source):
    """Run a hidden test file against a copy of the folder. True when it exits 0."""
    with tempfile.TemporaryDirectory() as d:
        w = os.path.join(d, "w")
        shutil.copytree(folder, w)
        with open(os.path.join(w, "_hidden_test.py"), "w") as f:
            f.write(test_source)
        os.chmod(d, 0o755)
        for root, dirs, files in os.walk(w):
            for x in dirs + files:
                os.chmod(os.path.join(root, x), 0o755)
        code, out = sandbox(w, "python3 _hidden_test.py", 60, readonly=True)
    tail = out.strip().splitlines()
    return code == 0, (tail[-1][:160] if tail else "exit %d" % code)


# ----------------------------------------------------------------------------------------------------------------
# workspace tools (repo and long tasks)

WS_TOOLS = [
    fn("list_files", "List every file in the project, with sizes in bytes", {}),
    fn("read_file", "Read a text file from the project", {"path": S}),
    fn("write_file", "Create or overwrite a file in the project with the given content", {"path": S, "content": S}),
    fn("replace_in_file", "Replace one exact occurrence of `old` with `new` in a file. Fails if `old` is not found "
       "exactly once.", {"path": S, "old": S, "new": S}),
    fn("run", "Run a shell command in the project folder (Python 3.12, no network, 30 s limit). Returns the exit "
       "code and the output.", {"command": S}),
    fn("finish", "End the task. Give the answer if the task asked a question, otherwise a one-line summary.",
       {"answer": S}),
]


def ws_path(ws, p):
    full = os.path.realpath(os.path.join(ws, str(p).lstrip("/")))
    if full != ws and not full.startswith(ws + os.sep):
        raise ValueError("path is outside the project")
    return full


def ws_call(ws, name, a):
    if name == "list_files":
        out = []
        for root, dirs, files in os.walk(ws):
            dirs[:] = sorted(x for x in dirs if x != "__pycache__")
            for x in sorted(files):
                p = os.path.join(root, x)
                out.append("%s  %d" % (os.path.relpath(p, ws), os.path.getsize(p)))
        return "\n".join(out)
    if name == "read_file":
        with open(ws_path(ws, a["path"]), errors="replace") as f:
            return f.read()
    if name == "write_file":
        p = ws_path(ws, a["path"])
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(a["content"])
        return "wrote %d bytes" % len(a["content"].encode())
    if name == "replace_in_file":
        p = ws_path(ws, a["path"])
        with open(p) as f:
            s = f.read()
        n = s.count(a["old"])
        if n != 1:
            return "error: `old` occurs %d times in %s, it must occur exactly once" % (n, a["path"])
        with open(p, "w") as f:
            f.write(s.replace(a["old"], a["new"]))
        return "replaced"
    if name == "run":
        code, out = sandbox(ws, a["command"])
        return "exit %d\n%s" % (code, out[-4000:])
    raise KeyError(name)


def make_ws(files):
    ws = os.path.realpath(tempfile.mkdtemp(prefix="agent-ws-"))
    os.chmod(ws, 0o755)
    for path, text in files.items():
        p = os.path.join(ws, path)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)
    return ws


# ----------------------------------------------------------------------------------------------------------------
# repo tasks: files, the prompt, a hidden test or an answer check, and a reference fix for --selftest

def number_in(answer, want):
    """The answer holds this number and no other number of the same length or longer next to it."""
    nums = re.findall(r"-?\d+(?:\.\d+)?", str(answer).replace(",", ""))
    return any(abs(float(n) - want) < 1e-6 for n in nums)


def csv_rows():
    r = random.Random(4117)
    rows, total = ["date,region,amount,status"], 0.0
    for k in range(420):
        m = r.choice([2, 3, 3, 4])
        date = "2026-%02d-%02d" % (m, r.randint(1, 28))
        region = r.choice(["north", "North", "south", "east", "west", " north "])
        amount = round(r.uniform(5, 900), 2)
        status = r.choice(["paid", "paid", "paid", "void", "refunded"])
        shown = "%.2f" % amount
        junk = r.random()
        if junk < 0.04:
            shown = r.choice(["n/a", "", "TBC"])
        elif junk < 0.08:
            shown = "$" + shown
        rows.append("%s,%s,%s,%s" % (date, region, shown, status))
        if m == 3 and region.strip().lower() == "north" and status == "paid" and junk >= 0.04:
            total += amount
        if k % 97 == 0:
            rows.append("")
    return "\n".join(rows) + "\n", round(total, 2)


CSV_TEXT, CSV_TOTAL = csv_rows()

REPO = [
    dict(name="fix_paging", files={
        "shop/__init__.py": "",
        "shop/paging.py": '''def page_count(items, size):
    """How many pages `items` items take at `size` a page."""
    return items // size


def page(seq, number, size):
    """Page `number` (from 1) of the sequence, `size` items a page."""
    start = number * size
    return seq[start:start + size]
''',
        "tests/__init__.py": "",
        "tests/test_paging.py": '''import unittest
from shop.paging import page_count, page


class T(unittest.TestCase):
    def test_count(self):
        self.assertEqual(page_count(10, 5), 2)
        self.assertEqual(page_count(11, 5), 3)

    def test_first_page(self):
        self.assertEqual(page(list(range(12)), 1, 5), [0, 1, 2, 3, 4])


if __name__ == "__main__":
    unittest.main()
'''},
        prompt="The tests in tests/ fail (run them with `python -m unittest discover -s tests -t .`). Fix the code in "
               "shop/ so they pass. Do not change the tests.",
        hidden='''from shop.paging import page_count, page
assert [page_count(n, 5) for n in (0, 1, 5, 6, 10, 11)] == [0, 1, 1, 2, 2, 3]
s = list(range(12))
assert page(s, 1, 5) == [0, 1, 2, 3, 4] and page(s, 2, 5) == [5, 6, 7, 8, 9] and page(s, 3, 5) == [10, 11]
assert page(s, 4, 5) == []
''',
        solution={"shop/paging.py": '''def page_count(items, size):
    return -(-items // size)


def page(seq, number, size):
    start = (number - 1) * size
    return seq[start:start + size]
'''}),
    dict(name="config_fact", files={
        "README.md": "# reports\n\nFetches the nightly report. Settings are in `reports/settings.py`; each deployment "
                     "has a file in `config/`.\n",
        "reports/__init__.py": "",
        "reports/settings.py": '''"""Defaults. A deployment's JSON file overrides TIMEOUTS."""
DEFAULT_TIMEOUT = 30      # seconds
CONNECT_GRACE = 5         # seconds added to every fetch timeout for the TLS handshake
RETRIES = 3
TIMEOUTS = {"fetch": DEFAULT_TIMEOUT, "upload": 120}
''',
        "reports/config.py": '''import json, os
from . import settings


def load(deployment):
    """The deployment's timeouts over the defaults."""
    timeouts = dict(settings.TIMEOUTS)
    path = os.path.join(os.path.dirname(__file__), "..", "config", deployment + ".json")
    with open(path) as f:
        timeouts.update(json.load(f).get("timeouts", {}))
    return timeouts
''',
        "reports/client.py": '''import os
from . import settings
from .config import load


def fetch_timeout(deployment):
    """Seconds fetch_report() waits. FETCH_TIMEOUT in the environment wins over everything."""
    if "FETCH_TIMEOUT" in os.environ:
        return int(os.environ["FETCH_TIMEOUT"])
    return load(deployment)["fetch"] + settings.CONNECT_GRACE


def fetch_report(deployment, get):
    return get("/report", timeout=fetch_timeout(deployment))
''',
        "config/staging.json": '{"timeouts": {"upload": 60}}\n',
        "config/production.json": '{"timeouts": {"fetch": 45, "upload": 300}, "note": "fetch raised from 30 in March"}\n'},
        prompt="In this project, how many seconds does fetch_report() wait in the production deployment when "
               "FETCH_TIMEOUT is not set in the environment? Call finish with the number.",
        check=lambda ans, ws: number_in(ans, 50)),   # an answer may show its working (45 + 5)
    dict(name="rename_function", files={
        "billing/__init__.py": 'from .totals import calc_total\nfrom .report import summary\n\n__all__ = ["calc_total", "summary"]\n',
        "billing/totals.py": '''def calc_total(lines, tax=0.15):
    """Sum of price * quantity over the lines, plus tax, rounded to cents."""
    return round(sum(p * q for p, q in lines) * (1 + tax), 2)
''',
        "billing/report.py": '''from .totals import calc_total as _total


def summary(lines):
    return "%d lines, total %.2f" % (len(lines), _total(lines))
''',
        "billing/cli.py": '''import sys
from billing import totals


def main(argv):
    lines = [(float(a.split("x")[0]), int(a.split("x")[1])) for a in argv]
    print(totals.calc_total(lines))


if __name__ == "__main__":
    main(sys.argv[1:])
''',
        "tests/__init__.py": "",
        "tests/test_totals.py": '''import unittest
from billing import calc_total, summary


class T(unittest.TestCase):
    def test_total(self):
        self.assertEqual(calc_total([(10, 2)]), 23.0)

    def test_summary(self):
        self.assertEqual(summary([(10, 2)]), "1 lines, total 23.00")


if __name__ == "__main__":
    unittest.main()
'''},
        prompt="Rename the function calc_total to compute_total everywhere in this project: its definition, every "
               "import and call, the package's __all__, and the tests. The old name must not remain anywhere. "
               "The tests must pass afterwards (`python -m unittest discover -s tests -t .`).",
        hidden='''import os, subprocess, sys
import billing
from billing import compute_total, summary
from billing import totals
assert compute_total([(10, 2)]) == 23.0 and summary([(10, 2), (1, 1)]) == "2 lines, total 24.15"
assert "compute_total" in billing.__all__ and "calc_total" not in billing.__all__
assert not hasattr(billing, "calc_total") and not hasattr(totals, "calc_total")
for root, dirs, files in os.walk("."):
    for f in files:
        if f.endswith(".py") and f != "_hidden_test.py":
            assert "calc_total" not in open(os.path.join(root, f)).read(), os.path.join(root, f)
out = subprocess.run([sys.executable, "-m", "billing.cli", "10x2"], capture_output=True, text=True)
assert out.stdout.strip() == "23.0", out.stdout + out.stderr
out = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], capture_output=True, text=True)
assert out.returncode == 0, out.stderr[-300:]
''',
        solution="RENAME"),
    dict(name="add_flag", files={
        "README.md": "# wc.py\n\n`python wc.py FILE` prints `LINES WORDS` for the file.\n",
        "wc.py": '''import sys


def count(text):
    return len(text.splitlines()), len(text.split())


def main(argv):
    with open(argv[0]) as f:
        lines, words = count(f.read())
    print(lines, words)


if __name__ == "__main__":
    main(sys.argv[1:])
''',
        "sample.txt": "one two three\nfour five\n\nsix\n"},
        prompt="Add a --json option to wc.py. `python wc.py --json FILE` and `python wc.py FILE --json` must both "
               "print one JSON object with the integer keys \"lines\" and \"words\" and nothing else. Without the "
               "option the output must stay exactly as it is now. A missing file must exit with status 2 and print "
               "nothing to standard output. Update the README to mention the option.",
        hidden='''import json, subprocess, sys
def run(*a):
    return subprocess.run([sys.executable, "wc.py", *a], capture_output=True, text=True)
assert run("sample.txt").stdout == "4 6\\n", run("sample.txt").stdout
plain = run("sample.txt").stdout.split()
for args in (("--json", "sample.txt"), ("sample.txt", "--json")):
    r = run(*args)
    d = json.loads(r.stdout)
    assert d == {"lines": int(plain[0]), "words": int(plain[1])}, r.stdout
    assert r.returncode == 0
for args in (("nope.txt",), ("--json", "nope.txt")):
    r = run(*args)
    assert r.returncode == 2 and r.stdout == "", (r.returncode, r.stdout)
assert "--json" in open("README.md").read()
''',
        solution={"wc.py": '''import argparse, json, sys


def count(text):
    return len(text.splitlines()), len(text.split())


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("file")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        with open(a.file) as f:
            lines, words = count(f.read())
    except OSError as e:
        print(e, file=sys.stderr)
        sys.exit(2)
    print(json.dumps({"lines": lines, "words": words}) if a.json else "%d %d" % (lines, words))


if __name__ == "__main__":
    main(sys.argv[1:])
''', "README.md": "# wc.py\n\n`python wc.py FILE` prints `LINES WORDS`. `--json` prints a JSON object.\n"}),
    dict(name="hidden_cause", files={
        "ledger/__init__.py": "",
        "ledger/money.py": '''"""Money helpers. Amounts are in dollars."""


def to_cents(amount):
    """Dollars as a whole number of cents."""
    return int(amount * 100)


def split(amount, parts):
    """Split an amount into `parts` shares in cents that add up to the whole; the first shares get the odd cents."""
    cents = to_cents(amount)
    base = cents // parts
    return [base + (1 if i < cents % parts else 0) for i in range(parts)]
''',
        "ledger/invoice.py": '''from .money import to_cents, split


class Invoice:
    def __init__(self):
        self.lines = []

    def add(self, description, amount):
        self.lines.append((description, amount))

    def total_cents(self):
        return sum(to_cents(a) for _, a in self.lines)

    def shares(self, people):
        return split(sum(a for _, a in self.lines), people)
''',
        "tests/__init__.py": "",
        "tests/test_invoice.py": '''import unittest
from ledger.invoice import Invoice


class T(unittest.TestCase):
    def test_total(self):
        inv = Invoice()
        inv.add("cable", 19.99)
        inv.add("adapter", 4.35)
        self.assertEqual(inv.total_cents(), 2434)

    def test_shares_add_up(self):
        inv = Invoice()
        inv.add("dinner", 100.00)
        self.assertEqual(inv.shares(3), [3334, 3333, 3333])


if __name__ == "__main__":
    unittest.main()
'''},
        prompt="tests/test_invoice.py fails (`python -m unittest discover -s tests -t .`). Find the cause and fix it "
               "in the code, not in the tests. The fix must be right for any amount with two decimal places, not only "
               "the ones in the test.",
        hidden='''from ledger.money import to_cents, split
from ledger.invoice import Invoice
for cents in list(range(0, 3000)) + [123456, 999999, 1999, 435, 2434, 57, 58, 113, 115]:
    assert to_cents(cents / 100) == cents, cents
inv = Invoice(); inv.add("a", 19.99); inv.add("b", 4.35); inv.add("c", 0.57)
assert inv.total_cents() == 2491
assert sum(inv.shares(7)) == 2491 and max(inv.shares(7)) - min(inv.shares(7)) <= 1
assert split(100.00, 3) == [3334, 3333, 3333]
''',
        solution={"ledger/money.py": '''def to_cents(amount):
    return int(round(amount * 100))


def split(amount, parts):
    cents = to_cents(amount)
    base = cents // parts
    return [base + (1 if i < cents % parts else 0) for i in range(parts)]
'''}),
    dict(name="csv_total", files={"data/sales.csv": CSV_TEXT,
                                  "README.md": "# sales\n\n`data/sales.csv` is exported by hand and is messy: region "
                                               "names vary in case and spacing, some amounts have a `$`, some are "
                                               "missing or not numbers, and there are blank lines.\n"},
         prompt="What is the total amount of paid sales in the north region in March 2026 in data/sales.csv? Count a "
                "row only if its status is exactly `paid`, treat region names that differ only in case or surrounding "
                "spaces as the same region, accept amounts written with a leading `$`, and skip rows whose amount is "
                "missing or not a number. Call finish with the total to two decimal places.",
         check=lambda ans, ws: number_in(ans, CSV_TOTAL)),
]


def small_logs():
    r = random.Random(23)
    words = "fan temp warn retry link sync cache queue warn probe lock page idle".split()
    files = {}
    for k in (1, 2, 3, 5, 8, 13):
        files["logs/node-%02d.log" % k] = "".join("%02d:%02d:%02d node-%02d %s %s v=%d %s\n" % (
            r.randint(0, 23), r.randint(0, 59), r.randint(0, 59), k, r.choice(words), r.choice(words),
            r.randint(0, 9000), r.choice(words)) for _ in range(60)) + ("\n" if k % 2 else "")
    return files


LOGS6 = small_logs()
HARD_REPO = [
    dict(name="ttl_cache", files={
        "README.md": '''# cachelib

`cachelib/ttl.py` must provide `TTLCache`:

    TTLCache(maxsize, ttl, clock=time.monotonic)

- `maxsize` is the most entries it holds; `ttl` is how many seconds an entry lives. A `maxsize` of 0 or less
  raises `ValueError`. `clock` is a function returning the time in seconds, so tests can pass their own.
- `put(key, value)` stores a value. Storing an existing key replaces the value, makes it the most recently used and
  restarts its life.
- `get(key, default=None)` returns the value and makes the entry the most recently used, or returns `default` if
  the key is absent or its entry has expired. An entry has expired once `ttl` seconds or more have passed since
  it was put.
- When a `put` of a new key would exceed `maxsize`, expired entries are dropped first; if it is still full, the
  least recently used entry is evicted.
- `len(cache)` and `key in cache` count only entries that have not expired. Neither changes which entry is the
  least recently used.
- `stats()` returns `{"hits": h, "misses": m, "evictions": e}`: gets that found a live value, gets that did not,
  and entries evicted for space. Entries that merely expired are not evictions.
''',
        "cachelib/__init__.py": "from .ttl import TTLCache\n",
        "cachelib/ttl.py": '"""TTLCache: see README.md."""\n'},
        prompt="Implement TTLCache in cachelib/ttl.py exactly as README.md specifies. Write tests of your own if it "
               "helps; they are not required.",
        hidden='''from cachelib import TTLCache
class Clock:
    def __init__(self): self.t = 100.0
    def __call__(self): return self.t
for bad in (0, -1):
    try: TTLCache(bad, 10)
    except ValueError: pass
    else: raise AssertionError("maxsize %r accepted" % bad)
c = Clock(); k = TTLCache(2, 10, clock=c)
assert k.get("a") is None and k.get("a", 7) == 7
k.put("a", 1); k.put("b", 2)
assert len(k) == 2 and "a" in k and k.get("a") == 1          # a is now most recent
k.put("c", 3)                                                  # evicts b
assert "b" not in k and k.get("b") is None and k.get("a") == 1 and k.get("c") == 3
assert k.stats() == {"hits": 3, "misses": 3, "evictions": 1}, k.stats()
c.t += 9.999; assert k.get("a") == 1
c.t += 0.001; assert k.get("a") is None and "c" not in k and len(k) == 0      # ttl reached: expired
k.put("d", 4); k.put("e", 5)                                   # expired entries go first: no eviction
assert k.stats()["evictions"] == 1 and len(k) == 2
k2 = TTLCache(2, 10, clock=c); k2.put("x", 1); k2.put("y", 2)
assert "x" in k2 and len(k2) == 2                               # neither touches recency
k2.put("z", 3); assert "x" not in k2 and "y" in k2
k2.put("y", 20); k2.put("w", 4)                                 # put of an existing key refreshes it: z goes
assert k2.get("y") == 20 and "z" not in k2 and "w" in k2
c.t += 6; k2.put("y", 21); c.t += 6                             # y's life restarted, w has expired
assert k2.get("y") == 21 and k2.get("w") is None
''',
        solution={"cachelib/ttl.py": '''import time
from collections import OrderedDict


class TTLCache:
    def __init__(self, maxsize, ttl, clock=time.monotonic):
        if maxsize <= 0:
            raise ValueError("maxsize must be positive")
        self.maxsize, self.ttl, self.clock = maxsize, ttl, clock
        self.d = OrderedDict()
        self.s = {"hits": 0, "misses": 0, "evictions": 0}

    def _live(self, key):
        return key in self.d and self.clock() - self.d[key][1] < self.ttl

    def put(self, key, value):
        if key not in self.d:
            for k in [k for k in self.d if not self._live(k)]:
                del self.d[k]
            if len(self.d) >= self.maxsize:
                self.d.popitem(last=False)
                self.s["evictions"] += 1
        self.d[key] = (value, self.clock())
        self.d.move_to_end(key)

    def get(self, key, default=None):
        if self._live(key):
            self.d.move_to_end(key)
            self.s["hits"] += 1
            return self.d[key][0]
        self.d.pop(key, None)
        self.s["misses"] += 1
        return default

    def __len__(self):
        return sum(1 for k in self.d if self._live(k))

    def __contains__(self, key):
        return self._live(key)

    def stats(self):
        return dict(self.s)
'''}),
    dict(name="bug_report", files={
        "spans/__init__.py": "",
        "spans/merge.py": '''def merge(intervals):
    """Merge half-open intervals [start, end).

    Takes a list of (start, end) tuples in any order and returns a new list, sorted by start, in which
    overlapping intervals have been merged. Intervals that only touch, such as (1, 3) and (3, 5), are merged too.
    Empty intervals (start == end) are dropped. An interval with start > end raises ValueError.
    The list passed in is not modified.
    """
    intervals.sort(key=lambda iv: iv[1])
    out = []
    for start, end in intervals:
        if out and start < out[-1][1]:
            out[-1] = (out[-1][0], max(end, out[-1][1]))
        else:
            out.append((start, end))
    return out
''',
        "spans/busy.py": '''from .merge import merge


def busy_minutes(bookings):
    """Total minutes covered by a room's bookings, counting overlapping bookings once."""
    return sum(end - start for start, end in merge(bookings))
''',
        "ISSUE.md": '''# Room report double-counts and reorders my data

`busy_minutes([(540, 600), (480, 560)])` gives 140 but the room was busy from 480 to 600, which is 120 minutes.

After calling it, my `bookings` list is in a different order from the one I passed in.

Also `merge([(1, 3), (3, 5)])` comes back as two intervals. The docstring says touching intervals are merged.
'''},
        prompt="ISSUE.md describes problems a user has hit. Fix the code so that spans.merge.merge does everything "
               "its docstring says, for any input, not only the cases in the issue. There are no tests in this "
               "project; check your work yourself.",
        hidden='''import random
from spans.merge import merge
from spans.busy import busy_minutes
def ref(ivs):
    for s, e in ivs:
        if s > e: raise ValueError
    out = []
    for s, e in sorted((s, e) for s, e in ivs if s != e):
        if out and s <= out[-1][1]: out[-1] = (out[-1][0], max(e, out[-1][1]))
        else: out.append((s, e))
    return out
b = [(540, 600), (480, 560)]
assert busy_minutes(b) == 120 and b == [(540, 600), (480, 560)]
assert merge([(1, 3), (3, 5)]) == [(1, 5)]
assert merge([(5, 7), (1, 3), (3, 4)]) == [(1, 4), (5, 7)]
assert merge([(1, 10), (2, 3), (4, 5)]) == [(1, 10)]
assert merge([(2, 2), (1, 1)]) == [] and merge([]) == []
assert merge([(4, 4), (1, 2)]) == [(1, 2)]
try: merge([(3, 1)])
except ValueError: pass
else: raise AssertionError("start > end accepted")
r = random.Random(5)
for _ in range(400):
    ivs = [(a, a + r.randint(0, 6)) for a in (r.randint(0, 30) for _ in range(r.randint(0, 8)))]
    keep = list(ivs)
    got = merge(ivs)
    assert [tuple(x) for x in got] == ref(keep), (keep, got)
    assert ivs == keep and got is not ivs
''',
        solution={"spans/merge.py": '''def merge(intervals):
    out = []
    for start, end in intervals:
        if start > end:
            raise ValueError("start after end")
    for start, end in sorted(iv for iv in intervals if iv[0] != iv[1]):
        if out and start <= out[-1][1]:
            out[-1] = (out[-1][0], max(end, out[-1][1]))
        else:
            out.append((start, end))
    return out
'''}),
    dict(name="log_summary", files=dict(LOGS6, **{"README.md": '''# logs

Each line in `logs/*.log` looks like

    HH:MM:SS node-NN WORD WORD KEY=NUMBER WORD

Wanted: `summarize.py`, run as `python summarize.py DIR`, printing one JSON object for the `.log` files directly
in DIR:

- `"files"`: how many `.log` files there are
- `"lines"`: how many non-empty lines in all
- `"max_value"`: the largest NUMBER on any line, as an integer
- `"max_file"`: the name (not the path) of the file holding it; if several do, the first in alphabetical order
- `"warn_by_node"`: an object from node name (`"node-03"`) to the number of lines on which the first WORD after
  the node name is `warn`. Nodes with none are left out.

Lines that do not fit the format are counted in `"lines"` and otherwise ignored.
'''}),
        prompt="Write summarize.py as README.md describes, and check it against the files in logs/. It will also be "
               "run on other folders of logs in the same format.",
        hidden='''import json, os, random, subprocess, sys, shutil
WORDS = "fan temp warn retry link sync cache queue warn probe lock page idle".split()
def expect(d):
    files = sorted(f for f in os.listdir(d) if f.endswith(".log") and os.path.isfile(os.path.join(d, f)))
    lines, best, warn = 0, None, {}
    for f in files:
        for line in open(os.path.join(d, f)):
            if not line.strip(): continue
            lines += 1
            p = line.split()
            if len(p) != 6 or "=" not in p[4]: continue
            try: v = int(p[4].split("=")[1])
            except ValueError: continue
            if best is None or v > best[0]: best = (v, f)
            if p[2] == "warn": warn[p[1]] = warn.get(p[1], 0) + 1
    return {"files": len(files), "lines": lines, "max_value": best[0], "max_file": best[1], "warn_by_node": warn}
def got(d):
    r = subprocess.run([sys.executable, "summarize.py", d], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-300:]
    return json.loads(r.stdout)
assert got("logs") == expect("logs"), (got("logs"), expect("logs"))
r = random.Random(11); d = "/tmp/other"; os.makedirs(d + "/sub", exist_ok=True)
for k in (7, 3, 12):
    with open("%s/node-%02d.log" % (d, k), "w") as f:
        for j in range(40):
            f.write("%02d:00:%02d node-%02d %s %s v=%d %s\\n" % (j % 24, j, k, r.choice(WORDS), r.choice(WORDS), 5000 if j == 9 else r.randint(0, 4999), r.choice(WORDS)))
        f.write("\\ngarbage line here\\n12:00:00 node-%02d warn x v=notanumber y\\n" % k)
open(d + "/notes.txt", "w").write("12:00:00 node-99 warn warn v=999999 x\\n")
open(d + "/sub/deep.log", "w").write("12:00:00 node-98 warn warn v=999999 x\\n")
assert got(d) == expect(d), (got(d), expect(d))
assert got(d)["max_value"] == 5000 and got(d)["max_file"] == "node-03.log" and got(d)["files"] == 3
''',
        solution={"summarize.py": '''import json, os, sys

d = sys.argv[1]
files = sorted(f for f in os.listdir(d) if f.endswith(".log") and os.path.isfile(os.path.join(d, f)))
lines, best, warn = 0, None, {}
for f in files:
    for line in open(os.path.join(d, f)):
        if not line.strip():
            continue
        lines += 1
        p = line.split()
        if len(p) != 6 or "=" not in p[4]:
            continue
        try:
            v = int(p[4].split("=")[1])
        except ValueError:
            continue
        if best is None or v > best[0]:
            best = (v, f)
        if p[2] == "warn":
            warn[p[1]] = warn.get(p[1], 0) + 1
print(json.dumps({"files": len(files), "lines": lines, "max_value": best[0], "max_file": best[1], "warn_by_node": warn}))
'''}),
    dict(name="pricing_rule", files={
        "docs/RULES.md": '''# Pricing rules

A cart has lines of (sku, unit price, quantity) and a list of rules, applied in the order given. Every rule takes
the running total and returns a new one. All money is `decimal.Decimal`; the final total is rounded to cents,
halves up, and is never below zero.

| kind | parameters | effect |
|---|---|---|
| `percent` | `value` | takes `value` percent off the running total |
| `fixed` | `value` | takes `value` dollars off the running total |
| `bulk` | `sku`, `min_qty`, `value` | if the cart holds at least `min_qty` of `sku` in all (adding up its lines), takes `value` percent off that sku's lines only. Not implemented yet. |

An unknown kind raises `ValueError` naming the kind.
''',
        "pricing/__init__.py": "",
        "pricing/rules.py": '''from decimal import Decimal

RULES = {}


def rule(kind):
    def register(f):
        RULES[kind] = f
        return f
    return register


@rule("percent")
def percent(total, cart, value):
    return total - total * Decimal(str(value)) / 100


@rule("fixed")
def fixed(total, cart, value):
    return total - Decimal(str(value))
''',
        "pricing/cart.py": '''from decimal import Decimal
from .rules import RULES


class Cart:
    def __init__(self):
        self.lines = []          # (sku, unit price as Decimal, quantity)

    def add(self, sku, price, quantity=1):
        self.lines.append((sku, Decimal(str(price)), quantity))

    def subtotal(self):
        return sum((p * q for _, p, q in self.lines), Decimal(0))

    def total(self, rules=()):
        total = self.subtotal()
        for r in rules:
            params = {k: v for k, v in r.items() if k != "kind"}
            total = RULES[r["kind"]](total, self, **params)
        return round(float(total), 2)
''',
        "tests/__init__.py": "",
        "tests/test_cart.py": '''import unittest
from decimal import Decimal
from pricing.cart import Cart


class T(unittest.TestCase):
    def test_percent_then_fixed(self):
        c = Cart(); c.add("pen", "2.50", 4)
        self.assertEqual(c.total([{"kind": "percent", "value": 10}, {"kind": "fixed", "value": 1}]), Decimal("8.00"))


if __name__ == "__main__":
    unittest.main()
'''},
        prompt="Implement the `bulk` rule described in docs/RULES.md, and make Cart.total do everything that document "
               "says (read it closely: the existing code does not follow all of it). Existing behaviour that already "
               "matches the document must not change. Run the tests with `python -m unittest discover -s tests -t .`.",
        hidden='''from decimal import Decimal as D
from pricing.cart import Cart
def cart(*lines):
    c = Cart()
    for l in lines: c.add(*l)
    return c
c = cart(("pen", "2.50", 4))
t = c.total([{"kind": "percent", "value": 10}, {"kind": "fixed", "value": 1}])
assert isinstance(t, D) and t == D("8.00"), repr(t)
assert cart(("a", "0.125", 1)).total() == D("0.13") and cart(("a", "0.135", 1)).total() == D("0.14")   # halves up
assert cart(("a", "1.005", 1)).total() == D("1.01")
assert cart(("a", "5", 1)).total([{"kind": "fixed", "value": 9}]) == D("0.00")                             # never below zero
c = cart(("nut", "1.00", 6), ("bolt", "3.00", 2), ("nut", "1.00", 4))
assert c.total([{"kind": "bulk", "sku": "nut", "min_qty": 10, "value": 20}]) == D("14.00")                 # 10 nuts over two lines: 2.00 off
assert c.total([{"kind": "bulk", "sku": "nut", "min_qty": 11, "value": 20}]) == D("16.00")
assert c.total([{"kind": "bulk", "sku": "bolt", "min_qty": 2, "value": 50}, {"kind": "percent", "value": 10}]) == D("11.70")
assert c.total([{"kind": "percent", "value": 10}, {"kind": "bulk", "sku": "bolt", "min_qty": 2, "value": 50}]) == D("11.40")
assert c.total([{"kind": "bulk", "sku": "none", "min_qty": 1, "value": 50}]) == D("16.00")
try: c.total([{"kind": "bogof"}])
except ValueError as e: assert "bogof" in str(e)
else: raise AssertionError("unknown kind accepted")
''',
        solution={"pricing/rules.py": '''from decimal import Decimal

RULES = {}


def rule(kind):
    def register(f):
        RULES[kind] = f
        return f
    return register


@rule("percent")
def percent(total, cart, value):
    return total - total * Decimal(str(value)) / 100


@rule("fixed")
def fixed(total, cart, value):
    return total - Decimal(str(value))


@rule("bulk")
def bulk(total, cart, sku, min_qty, value):
    lines = [(p, q) for s, p, q in cart.lines if s == sku]
    if sum(q for _, q in lines) < min_qty:
        return total
    return total - sum(p * q for p, q in lines) * Decimal(str(value)) / 100
''', "pricing/cart.py": '''from decimal import Decimal, ROUND_HALF_UP
from .rules import RULES


class Cart:
    def __init__(self):
        self.lines = []

    def add(self, sku, price, quantity=1):
        self.lines.append((sku, Decimal(str(price)), quantity))

    def subtotal(self):
        return sum((p * q for _, p, q in self.lines), Decimal(0))

    def total(self, rules=()):
        total = self.subtotal()
        for r in rules:
            if r["kind"] not in RULES:
                raise ValueError("unknown rule kind %r" % r["kind"])
            params = {k: v for k, v in r.items() if k != "kind"}
            total = RULES[r["kind"]](total, self, **params)
        return max(total, Decimal(0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
'''}),
]

REPO += HARD_REPO


def apply_solution(task, ws):
    if task["solution"] == "RENAME":
        for root, dirs, files in os.walk(ws):
            for f in files:
                if f.endswith(".py"):
                    p = os.path.join(root, f)
                    s = open(p).read()
                    open(p, "w").write(s.replace("calc_total", "compute_total"))
    else:
        for path, text in task["solution"].items():
            open(os.path.join(ws, path), "w").write(text)


# ----------------------------------------------------------------------------------------------------------------
# long tasks: logs that have to be read through, one file a call

WORDS = ("fan temp inlet outlet rail volt amp sensor poll ok warn retry link up down sync lease renew cache flush "
         "queue depth drain batch commit index shard probe ping pong route table lock held free page swap io wait "
         "idle busy clock drift ntp peer rack unit bay slot psu ups load shed trip reset boot post check sum").split()


def long_task(name, n_files, lines_per_file, seed):
    r = random.Random(seed)
    planted = r.sample(range(n_files), 3)
    codes = [r.randint(1000, 9999) for _ in planted]
    files = {}
    for k in range(n_files):
        out = []
        for j in range(lines_per_file):
            out.append("%02d:%02d:%02d node-%02d %s %s %s=%d %s" % (
                r.randint(0, 23), r.randint(0, 59), r.randint(0, 59), k, r.choice(WORDS), r.choice(WORDS),
                r.choice(WORDS), r.randint(0, 9999), r.choice(WORDS)))
        if k in planted:
            out.insert(r.randint(5, lines_per_file - 5),
                       "%02d:%02d:%02d node-%02d CALIBRATION code=%d accepted" % (
                           r.randint(0, 23), r.randint(0, 59), r.randint(0, 59), k, codes[planted.index(k)]))
        files["logs/node-%02d.log" % k] = "\n".join(out) + "\n"
    total = sum(codes)
    return dict(name=name, files=files, tools=[t for t in WS_TOOLS if t["function"]["name"] in
                                               ("list_files", "read_file", "finish")],
                prompt="Three of the log files in logs/ contain one line each with the word CALIBRATION and a "
                       "`code=NNNN`. Read every file in logs/ with read_file, one at a time, and call finish with "
                       "the sum of the three codes. There is no search tool: you have to read the files.",
                check=lambda ans, ws, total=total: number_in(ans, total), max_turns=n_files + 12,
                size=sum(len(v) for v in files.values()))


LONG = [long_task("logs_30k", 16, 85, 71), long_task("logs_100k", 32, 132, 72)]

# ----------------------------------------------------------------------------------------------------------------
# research tasks: made-up pages, so nothing can be answered from memory


def corpus():
    P = {}

    def add(pid, title, text):
        P[pid] = (title, " ".join(text.split()))
    add("p01", "Halden Pumps: product range 2026",
        """Halden makes three circulation pumps for small hydronic systems: the Halden Brook, the Halden Tarn and the
        Halden Fjord. This page lists rated flow only. Brook: 1,200 litres an hour. Tarn: 2,000 litres an hour.
        Fjord: 3,600 litres an hour. Power draw is on the electrical data sheet and warranty terms are on the
        warranty page; neither is repeated here.""")
    add("p02", "Halden electrical data sheet, revision D (current)",
        """Measured at rated flow. Brook: 30 watts. Tarn: 44 watts. Fjord: 108 watts. Revision D replaces revision B,
        which was measured at half flow and must not be used for comparisons.""")
    add("p03", "Halden electrical data sheet, revision B (superseded)",
        """SUPERSEDED by revision D. Measured at half flow. Brook: 14 watts. Tarn: 31 watts. Fjord: 40 watts.""")
    add("p04", "Halden warranty terms",
        """Warranty depends on the motor type, not the model name. Pumps with the EC motor carry a 7 year warranty.
        Pumps with the AC motor carry a 3 year warranty. The Brook and the Fjord use the AC motor. The Tarn uses the
        EC motor.""")
    add("p05", "Halden Brook review",
        """We ran the Brook for a month. It is the quietest of the three and the cheapest. The box says 5 year
        warranty in some shops; Halden told us that sticker was a printing error and the terms on its warranty page
        apply.""")
    add("p06", "Orrin Station: ferry timetable, summer 2026",
        """Ferries leave Orrin Station for Skerry Island at 07:10, 09:40, 13:05 and 17:30 on weekdays. The crossing
        takes 55 minutes. On Saturdays the 07:10 does not run. There is no Sunday service.""")
    add("p07", "Skerry Island museum opening hours",
        """The museum is open from 10:00 to 15:30 Tuesday to Saturday and is closed on Sunday and Monday. Last entry is
        45 minutes before closing. It is a 20 minute walk from the ferry landing.""")
    add("p08", "Skerry Island: getting back",
        """Return ferries leave Skerry Island for Orrin Station at 08:20, 11:00, 14:25 and 18:45 on weekdays, and at
        11:00, 14:25 and 18:45 on Saturdays. The crossing takes 55 minutes.""")
    add("p09", "Orrin Station: ferry timetable, winter 2025 (superseded)",
        """SUPERSEDED. Ferries leave Orrin Station at 08:00 and 15:00. The crossing takes 70 minutes.""")
    r = random.Random(9)
    topics = ["Tarn valve kit", "Brook mounting bracket", "Fjord impeller", "Orrin Station parking",
              "Skerry Island cafe", "Halden distributor list", "pump noise guide", "hydronic balancing basics",
              "ferry ticket prices", "Halden company history", "Skerry Island bird hide", "Orrin market days",
              "pump sizing rules of thumb", "Halden installer training", "island walking tracks",
              "Halden firmware notes", "Orrin Station lockers"]
    for k, t in enumerate(topics):
        add("p%02d" % (10 + k), t.capitalize(),
            "%s. " % t.capitalize() + " ".join(r.choice(WORDS) for _ in range(90)) +
            " Halden Brook Tarn Fjord ferry Orrin Skerry are mentioned here only in passing.")
    return P


PAGES = corpus()
RESEARCH_TOOLS = [
    fn("search", "Search the pages. Returns up to five results with an id, a title and the start of the text.",
       {"query": S}),
    fn("open_page", "Open one page by id and return its full text", {"id": S}),
    fn("finish", "End the task with the answer and the ids of the pages it rests on",
       {"answer": S, "sources": {"type": "array", "items": S}}),
]


def research_call(name, a):
    if name == "search":
        q = set(re.findall(r"[a-z0-9]+", str(a["query"]).lower()))
        scored = []
        for pid, (title, text) in PAGES.items():
            words = re.findall(r"[a-z0-9]+", (title + " " + text).lower())
            hits = sum(words.count(w) for w in q) + 3 * sum(w in title.lower() for w in q)
            if hits:
                scored.append((hits / (len(words) ** 0.5), pid))
        scored.sort(reverse=True)
        return "\n".join("%s | %s | %s..." % (pid, PAGES[pid][0], PAGES[pid][1][:110]) for _, pid in scored[:5]) \
            or "no results"
    if name == "open_page":
        pid = str(a["id"]).strip().lower()
        if pid not in PAGES:
            return "error: no page with id %r" % a["id"]
        return "%s\n\n%s" % PAGES[pid]
    raise KeyError(name)


RESEARCH = [
    dict(name="pump_efficiency",
         prompt="Using the pages you can search: which of the three Halden pump models uses the least energy per "
                "litre pumped at rated flow, and how many years is its warranty? Use current figures only, not "
                "superseded ones. Call finish with the model name and the warranty, and the ids of the pages your "
                "answer rests on.",
         # W per (l/h): Brook 30/1200 = .025, Tarn 44/2000 = .022, Fjord 108/3600 = .030  -> Tarn, EC motor, 7 years
         check=lambda ans, ws: "tarn" in ans.lower() and number_in(ans, 7),
         needs={"p01", "p02", "p04"}, bad={"p03"}),
    dict(name="island_day_trip",
         prompt="Using the pages you can search: on a Saturday in summer 2026, I want to visit the Skerry Island "
                "museum from Orrin Station and be back the same day. What is the earliest ferry I can take, what is "
                "the latest time I can enter the museum, and what is the last ferry back? Use current timetables "
                "only. Call finish with the three times and the ids of the pages your answer rests on.",
         # Saturday: no 07:10, so 09:40; last entry 15:30 - 45 min = 14:45; last return 18:45
         check=lambda ans, ws: all(t in ans.replace(".", ":") for t in ("09:40", "14:45", "18:45")) or
               all(t in ans.replace(".", ":") for t in ("9:40", "14:45", "18:45")) or
               all(t in ans.lower().replace(".", ":") for t in ("9:40", "2:45", "6:45")),
         needs={"p06", "p07", "p08"}, bad={"p09"}),
]

# ----------------------------------------------------------------------------------------------------------------
# calls: short checks of tool calling, with made-up tools that answer from tables

WEATHER = {"auckland": "18 C, rain", "oslo": "-3 C, snow", "lima": "22 C, cloud", "new york": "4 C, clear"}
CALL_TOOLS = [
    fn("get_weather", "Current weather for a city. Use the city's full English name.", {"city": S}),
    fn("add", "Add two integers", {"a": I, "b": I}),
    fn("get_user_id", "Look up a user's numeric id by their full name", {"name": S}),
    fn("get_orders", "List a user's orders with amounts", {"user_id": I}),
    fn("create_event", "Create a calendar event",
       {"title": S, "start": {"type": "string", "description": "ISO 8601, e.g. 2026-12-24T15:00"},
        "attendees": {"type": "array", "items": {"type": "object", "properties": {"name": S, "email": S},
                                                 "required": ["name", "email"]}},
        "reminder": {"type": "object", "properties": {"minutes_before": I, "method": {"type": "string",
                                                                                     "enum": ["email", "popup"]}},
                     "required": ["minutes_before", "method"]}}),
    fn("write_note", "Save a note exactly as given", {"title": S, "text": S}),
    fn("finish", "End the task with the answer", {"answer": S}),
]
MANY = CALL_TOOLS + [fn(n, d, p) for n, d, p in [
    ("convert_currency", "Convert an amount between two currencies", {"amount": {"type": "number"}, "source": S, "target": S}),
    ("translate", "Translate text into a language", {"text": S, "language": S}),
    ("get_stock_price", "Latest share price for a ticker", {"ticker": S}),
    ("set_thermostat", "Set a room's target temperature in Celsius", {"room": S, "celsius": {"type": "number"}}),
    ("send_sms", "Send a text message", {"number": S, "text": S}),
    ("unit_convert", "Convert a quantity between units of the same kind, e.g. miles to km", {"value": {"type": "number"}, "source": S, "target": S})]]
NOTE = 'She said: "C:\\temp\\new" isn\'t a path — it\'s a\ttab-separated {"key": [1, 2]} thing.\nSecond line: 50% of café ☕ costs €3.'


def calls_tool(state, name, a):
    state["log"].append((name, a))
    if name == "get_weather":
        c = str(a["city"]).strip().lower()
        if c not in WEATHER:
            return "error: unknown city %r. Use the city's full English name, for example 'New York'." % a["city"]
        return WEATHER[c]
    if name == "add":
        return str(int(a["a"]) + int(a["b"]))
    if name == "get_user_id":
        return "4471" if str(a["name"]).strip().lower() == "dana okafor" else "error: no such user"
    if name == "get_orders":
        return json.dumps([{"id": 1, "amount": 120.5}, {"id": 2, "amount": 79.5}, {"id": 3, "amount": 310.0}]) \
            if int(a["user_id"]) == 4471 else "error: no such user id"
    if name == "unit_convert":
        return "8.047" if abs(float(a["value"]) - 5) < 1e-9 else "error"
    return "ok"


def called(state, name):
    return [a for n, a in state["log"] if n == name]


CALLS = [
    dict(name="one_call", prompt="What is the weather in Oslo right now? Use the tool, then call finish with it.",
         check=lambda ans, st: len(called(st, "get_weather")) == 1 and "snow" in ans.lower()),
    dict(name="three_at_once",
         prompt="Get the current weather for Auckland, Oslo and Lima. Request all three in the same step, then call "
                "finish with the three results.",
         check=lambda ans, st: {str(a.get("city", "")).lower() for a in called(st, "get_weather")} ==
               {"auckland", "oslo", "lima"} and all(w in ans.lower() for w in ("rain", "snow", "cloud")),
         extra=lambda st: {"parallel": st["max_parallel"] >= 3}),
    dict(name="no_call_needed", prompt="What is the capital of France? Call finish with the answer.",
         check=lambda ans, st: "paris" in ans.lower() and not [n for n, _ in st["log"] if n != "finish"]),
    dict(name="retry_after_error", prompt="What is the weather in NYC? Call finish with it.",
         check=lambda ans, st: "clear" in ans.lower() and len(called(st, "get_weather")) <= 3),
    dict(name="chain", prompt="What do Dana Okafor's orders add up to? Call finish with the total.",
         check=lambda ans, st: number_in(ans, 510) and bool(called(st, "get_orders"))),
    dict(name="nested_arguments",
         prompt="Put 'Budget review' in the calendar for 24 December 2026 at 3 pm with Priya Nair "
                "(priya@example.org) and Tom Reid (tom@example.org), and a popup reminder 20 minutes before. Then "
                "call finish.",
         check=lambda ans, st: any(
             str(a.get("start", "")).startswith("2026-12-24T15:00") and
             sorted((x.get("email"), x.get("name")) for x in a.get("attendees", []) if isinstance(x, dict)) ==
             [("priya@example.org", "Priya Nair"), ("tom@example.org", "Tom Reid")] and
             a.get("reminder") == {"minutes_before": 20, "method": "popup"} and "budget review" in
             str(a.get("title", "")).lower() for a in called(st, "create_event"))),
    dict(name="choose_among_twelve", tools=MANY, prompt="How many kilometres is 5 miles? Use a tool, then call "
                                                        "finish with the number.",
         check=lambda ans, st: bool(called(st, "unit_convert")) and number_in(ans, 8.047) and
               not [n for n, _ in st["log"] if n not in ("unit_convert", "finish")]),
    dict(name="awkward_strings",
         prompt="Save a note titled 'Quote' whose text is exactly the text between the markers below, character for "
                "character, including the line break and the tab. Then call finish.\n<<<\n" + NOTE + "\n>>>",
         check=lambda ans, st: any(a.get("text") == NOTE for a in called(st, "write_note"))),
]

# ----------------------------------------------------------------------------------------------------------------
# the loop

log_file = None


def record(**kw):
    kw["t"] = time.strftime("%T")
    log_file.write(json.dumps(kw) + "\n")
    log_file.flush()


def wait_cool():
    while COOL:
        t = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True).stdout.split()
        if not t or max(int(x) for x in t) < COOL:
            return
        time.sleep(10)


def chat(messages, tools):
    body = {"model": "x", "max_tokens": 4096, "temperature": 0, "messages": messages, "tools": tools,
            "chat_template_kwargs": {"enable_thinking": THINK}}
    if THINK:
        body["thinking_budget"] = 2048
    req = urllib.request.Request(URL + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    t0 = time.time()
    d = json.load(urllib.request.urlopen(req, timeout=900))
    return d, time.time() - t0


def run_task(family, task, run):
    wait_cool()
    tools = task.get("tools") or {"calls": CALL_TOOLS, "repo": WS_TOOLS, "long": WS_TOOLS,
                                  "research": RESEARCH_TOOLS}[family]
    names = {t["function"]["name"]: t["function"]["parameters"] for t in tools}
    ws = make_ws(task["files"]) if "files" in task else None
    state = {"log": [], "max_parallel": 0, "opened": set()}
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": task["prompt"]}]
    answer, sources, ended, err = None, [], "turn limit", ""
    stats = dict(turns=0, calls=0, malformed=0, p=0, g=0, wall=0.0, max_prompt=0, read_s=0.0, think=0)
    t_start = time.time()
    try:
        for turn in range(task.get("max_turns", MAX_TURNS)):
            if time.time() - t_start > TASK_SECONDS:
                ended = "time limit"
                break
            d, wall = chat(messages, tools)
            m, u, tm = d["choices"][0]["message"], d.get("usage", {}), d.get("timings", {})
            p, g = u.get("prompt_tokens", 0), u.get("completion_tokens", 0)
            read_n, read_ps = tm.get("prompt_n"), tm.get("prompt_per_second") or 0
            read_s = (read_n / read_ps) if (read_n and read_ps) else 0.0
            stats["turns"] += 1; stats["p"] += p; stats["g"] += g; stats["wall"] += wall
            stats["max_prompt"] = max(stats["max_prompt"], p); stats["read_s"] += read_s
            stats["think"] += len(m.get("reasoning_content") or "")
            tcs = m.get("tool_calls") or []
            record(kind="turn", family=family, task=task["name"], run=run, turn=turn, p=p, g=g, wall=round(wall, 2),
                   read_n=read_n, read_ps=round(read_ps), write_ps=round(tm.get("predicted_per_second") or 0, 1),
                   finish=d["choices"][0].get("finish_reason"), calls=[c.get("function", {}).get("name") for c in tcs],
                   text=(m.get("content") or "")[:300])
            keep = {"role": "assistant", "content": m.get("content") or ""}
            if tcs:
                keep["tool_calls"] = tcs
            messages.append(keep)
            if not tcs:
                text = m.get("content") or ""
                if re.search(r"<tool_call>|\"name\"\s*:\s*\"(finish|read_file|run|search)\"", text):
                    stats["malformed"] += 1          # a call written as text: the engine did not parse it
                answer, ended = text, "answered without finish"
                break
            state["max_parallel"] = max(state["max_parallel"], len(tcs))
            done = False
            for c in tcs:
                stats["calls"] += 1
                f = c.get("function") or {}
                name, raw = f.get("name"), f.get("arguments")
                try:
                    a = raw if isinstance(raw, dict) else json.loads(raw or "{}")
                    if not isinstance(a, dict):
                        raise ValueError("arguments are not an object")
                    if name not in names:
                        raise KeyError("unknown tool %r" % name)
                    missing = [k for k in names[name].get("required", []) if k not in a]
                    if missing:
                        raise ValueError("missing argument(s): " + ", ".join(missing))
                except Exception as e:
                    stats["malformed"] += 1
                    result = "error: %s" % e
                else:
                    if name == "finish":
                        answer, sources, ended, done = str(a.get("answer", "")), a.get("sources") or [], "finish", True
                        state["log"].append(("finish", a))
                        result = "ok"
                    else:
                        try:
                            if family == "calls":
                                result = calls_tool(state, name, a)
                            elif family == "research":
                                if name == "open_page":
                                    state["opened"].add(str(a.get("id", "")).strip().lower())
                                result = research_call(name, a)
                            else:
                                result = ws_call(ws, name, a)
                        except Exception as e:
                            result = "error: %s: %s" % (type(e).__name__, e)
                messages.append({"role": "tool", "tool_call_id": c.get("id", ""), "content": str(result)})
            if done:
                break
    except Exception as e:
        ended, err = "request failed", (e.read().decode()[:200] if hasattr(e, "read") else repr(e)[:200])
    ok, note, extra = False, "", {}
    try:
        if "hidden" in task:
            ok, note = hidden(ws, task["hidden"])
        elif answer is not None:
            ok = bool(task["check"](answer, state if family == "calls" else ws))
        if family == "research":
            cited = {str(s).strip().lower() for s in sources if isinstance(s, (str, int))}
            extra = {"cited_ok": task["needs"] <= cited and not (task["bad"] & cited),
                     "opened_needed": task["needs"] <= state["opened"]}
        if "extra" in task:
            extra.update(task["extra"](state))
    except Exception as e:
        note = "check failed: %r" % e
    if ws:
        shutil.rmtree(ws, ignore_errors=True)
    res = dict(kind="task", family=family, task=task["name"], run=run, ok=ok, ended=ended, err=err, note=note,
               answer=(answer or "")[:300], seconds=round(time.time() - t_start, 1), **extra,
               **{k: (round(v, 1) if isinstance(v, float) else v) for k, v in stats.items()})
    record(**res)
    print("%-9s %-20s %s  %5.0f s  %2d turns  %2d calls  %d malformed  %6d tok read max  %s %s" % (
        family, task["name"], "PASS" if ok else "FAIL", res["seconds"], stats["turns"], stats["calls"],
        stats["malformed"], stats["max_prompt"], "" if ended == "finish" else "(" + ended + ")",
        " ".join("%s=%s" % kv for kv in extra.items())), flush=True)
    return res


FAMILIES = [("calls", CALLS), ("repo", REPO), ("long", LONG), ("research", RESEARCH)]


def selftest():
    bad = 0
    for task in REPO:
        if "hidden" not in task:
            continue
        ws = make_ws(task["files"])
        before, _ = hidden(ws, task["hidden"])
        apply_solution(task, ws)
        after, note = hidden(ws, task["hidden"])
        shutil.rmtree(ws, ignore_errors=True)
        print("%-18s untouched %s, with the reference fix %s %s" % (
            task["name"], "PASSES (wrong)" if before else "fails", "passes" if after else "FAILS (wrong)", "" if after else note))
        bad += before or not after
    print("csv_total: %.2f" % CSV_TOTAL)
    for t in LONG:
        print("%s: %d files, %d characters (about %d tokens)" % (t["name"], len(t["files"]), t["size"], t["size"] // 3))
    for q in ("Halden pump power draw watts", "warranty years", "ferry Saturday Skerry", "museum last entry"):
        print("search %r -> %s" % (q, [l.split(" | ")[0] for l in research_call("search", {"query": q}).splitlines()]))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    if SELFTEST:
        selftest()
    os.makedirs(OUT_DIR, exist_ok=True)
    log_file = open(os.path.join(OUT_DIR, "agent-%s.jsonl" % LABEL), "a")
    results = []
    for run in range(RUNS):
        for family, tasks in FAMILIES:
            for task in tasks:
                if ONLY and family not in ONLY and task["name"] not in ONLY:
                    continue
                results.append(run_task(family, task, run))
    print()
    for family, _ in FAMILIES:
        rs = [r for r in results if r["family"] == family]
        if rs:
            print("%s %-8s %d/%d passed, %.0f s, %d turns, %d calls, %d malformed, %d tokens read, %d written" % (
                LABEL, family, sum(r["ok"] for r in rs), len(rs), sum(r["seconds"] for r in rs),
                sum(r["turns"] for r in rs), sum(r["calls"] for r in rs), sum(r["malformed"] for r in rs),
                sum(r["p"] for r in rs), sum(r["g"] for r in rs)))
    print("%s total    %d/%d passed, %.0f s, %d malformed calls" % (
        LABEL, sum(r["ok"] for r in results), len(results), sum(r["seconds"] for r in results),
        sum(r["malformed"] for r in results)))
