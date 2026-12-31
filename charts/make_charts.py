#!/usr/bin/env python3
# Draws the three "since the rig was built" charts as plain SVG, no dependencies:
#   charts/<name>-light.svg and charts/<name>-dark.svg, shown through <picture> by the reader's colour scheme.
# Colours are attributes, not a <style> block, so the files also render under a strict Content-Security-Policy.
# Every number is a measurement from this repo or from the posts linked in README.md. Where a source gives a range
# the bar is drawn to its midpoint and the label shows the range.
#   python3 charts/make_charts.py
import os

HERE = os.path.dirname(os.path.abspath(__file__))
LIGHT = {"text": "#1d1d1b", "muted": "#6b6a64", "grid": "#e1ded5", "axis": "#c9c5b9", "prev": "#6aabf1", "now": "#257de0"}
DARK = {"text": "#e7e5de", "muted": "#9d9b93", "grid": "#2f2e2a", "axis": "#4a4842", "prev": "#1757ac", "now": "#338ced"}
FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'

# (setup, date and model, value drawn, label, highlighted)
CHARTS = {
    "writing-speed": {
        "title": "Writing speed, tokens per second",
        "sub": "Short prose answers, one request at a time. Each row is what the rig served from that date.",
        "ticks": [0, 25, 50, 75, 100, 125],
        "rows": [
            ("llama.cpp, 3 cards", "10 Oct · Qwen3.8-27B", 9.4, "9.2–9.6", False),
            ("Strata 0.1, 3 cards", "11 Oct · Flash-Next 125B IQ2_XS", 40, "38–42", False),
            ("Strata 0.1–0.2.1, 3 cards", "12 Oct · Flash-Next 125B IQ3_S", 34, "32–36", False),
            ("Strata, qr0n's P100 fork, 3 cards", "10 Nov · Flash-Next 125B IQ3_S", 43, "41–45", False),
            ("Scream-P100, 2 cards", "7 Dec · Qwen4-35B-A3B", 126, "122–130", True),
        ],
    },
    "reading-speed": {
        "title": "Reading a prompt, tokens per second",
        "sub": "A prompt of 15,000 to 16,000 tokens, nothing cached.",
        "ticks": [0, 500, 1000, 1500, 2000],
        "rows": [
            ("llama.cpp, 3 cards", "10 Oct · Qwen3.8-27B", 250, "about 250", False),
            ("Strata 0.1, 3 cards", "11 Oct · Flash-Next 125B IQ2_XS", 377, "377", False),
            ("Strata 0.1–0.2.1, 3 cards", "12 Oct · Flash-Next 125B IQ3_S", 366, "366", False),
            ("Strata, qr0n's P100 fork, 3 cards", "10 Nov · Flash-Next 125B IQ3_S", 366, "366", False),
            ("Scream-P100, 2 cards", "7 Dec · Qwen4-35B-A3B", 1791, "1,791", True),
        ],
    },
    "coding-set-time": {
        "title": "Time to answer eight coding tasks, seconds",
        "sub": "The easy set of bench/bench.sh, all eight passed in every row. Shorter is better.",
        "ticks": [0, 20, 40, 60, 80],
        "rows": [
            ("Strata 0.2.1, 3 cards", "10 Nov · Flash-Next 125B IQ3_S", 76, "76 s", False),
            ("Strata, qr0n's P100 fork, 3 cards", "10 Nov · Flash-Next 125B IQ3_S", 63, "63 s", False),
            ("Scream-P100, 2 cards", "7 Dec · Qwen4-35B-A3B", 24, "24 s", False),
            ("Scream-P100 with the DFlash 2 drafter", "7 Dec · Qwen4-35B-A3B", 21, "21 s", True),
        ],
    },
    "qwen4-one-card": {
        "title": "Qwen4-35B-A3B writing speed, one card against two",
        "sub": "Three 300-token stories of bench/bench.sh, tokens per second. One run each.",
        "ticks": [0, 25, 50, 75, 100, 125],
        "rows": [
            ("One Tesla P100 16 GB", "11 Dec · Strata 0.2.29, UD-IQ4_XS", 58.5, "57–60", False),
            ("One RTX 5050 8 GB", "11 Dec · Strata 0.2.29, UD-IQ4_XS", 59.5, "55–64", False),
            ("Two P100s, Scream-P100", "7 Dec · UD-Q4_K_XL", 126, "122–130", True),
        ],
    },
    "q4e-conversations": {
        "title": "Several conversations at once, tokens per second in all",
        "sub": "400-token stories sent together to q4e on two P100s, 11 Dec. One run each.",
        "ticks": [0, 50, 100, 150, 200],
        "rows": [
            ("One conversation", "133 tok/s", 126, "126", False),
            ("Two at once", "91 and 95 tok/s each", 179, "179", False),
            ("Three at once", "68, 73 and 77 tok/s each", 192, "192", True),
            ("Four sent, three slots", "64, 71, 77; the fourth waits", 177, "177", False),
        ],
    },
    "q4e-kernels": {
        "title": "Writing speed before and after, tokens per second",
        "sub": "Qwen4-35B-A3B on two P100s at 140 W, 30 Dec. One run each.",
        "ticks": [0, 100, 200, 300, 400, 500],
        "rows": [
            ("Fresh replies, before", "strata-split-2, served since 7 Dec", 143, "143", False),
            ("Fresh replies, after", "q4e at 2837ffa, --lookup 4", 244, "244", True),
            ("Stories, before", "temperature 0.7", 123, "123", False),
            ("Stories, after", "temperature 0.7", 197, "197", True),
            ("Editing a Python file, before", "most of the file is copied", 267, "267", False),
            ("Editing a Python file, after", "most of the file is copied", 421, "421", True),
        ],
    },
}

W, LEFT, RIGHT, TOP, ROW, BAR = 720, 268, 78, 70, 46, 20


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;")


def draw(name, c, mode):
    rows, ticks = c["rows"], c["ticks"]
    k = LIGHT if mode == "light" else DARK
    cls = {"t": 'fill="%s"' % k["text"], "m": 'fill="%s"' % k["muted"], "g": 'stroke="%s"' % k["grid"],
           "a": 'stroke="%s"' % k["axis"], "p": 'fill="%s"' % k["prev"], "n": 'fill="%s"' % k["now"]}
    plot = W - LEFT - RIGHT
    H = TOP + ROW * len(rows) + 34
    x = lambda v: LEFT + plot * v / ticks[-1]
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-labelledby="t d" font-family=\'%s\'>'
         % (W, H, W, H, FONT),
         '<title id="t">%s</title>' % esc(c["title"]),
         '<desc id="d">%s %s</desc>' % (esc(c["sub"]), esc("; ".join("%s (%s): %s" % (r[0], r[1], r[3]) for r in rows))),
         '<text class="t" x="0" y="20" font-size="16" font-weight="650">%s</text>' % esc(c["title"]),
         '<text class="m" x="0" y="40" font-size="12.5">%s</text>' % esc(c["sub"])]
    bottom = TOP + ROW * len(rows)
    for t in ticks:
        o.append('<line class="%s" x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke-width="1"/>'
                 % ("a" if t == 0 else "g", x(t), x(t), TOP - 6, bottom))
        o.append('<text class="m" x="%.1f" y="%d" font-size="11.5" text-anchor="middle">%s</text>'
                 % (x(t), bottom + 18, "{:,}".format(t)))
    for i, (setup, when, v, label, now) in enumerate(rows):
        cy = TOP + ROW * i + ROW / 2
        o.append('<text class="t" x="%d" y="%.1f" font-size="13" font-weight="%s" text-anchor="end">%s</text>'
                 % (LEFT - 12, cy - 2, "650" if now else "500", esc(setup)))
        o.append('<text class="m" x="%d" y="%.1f" font-size="11.5" text-anchor="end">%s</text>' % (LEFT - 12, cy + 13, esc(when)))
        x0, x1, y0, y1, r = x(0), x(v), cy - BAR / 2, cy + BAR / 2, min(4, (x(v) - x(0)) / 2)
        o.append('<path class="%s" d="M%.1f %.1fH%.1fQ%.1f %.1f %.1f %.1fV%.1fQ%.1f %.1f %.1f %.1fH%.1fZ"><title>%s, %s: %s</title></path>'
                 % ("n" if now else "p", x0, y0, x1 - r, x1, y0, x1, y0 + r, y1 - r, x1, y1, x1 - r, y1, x0,
                    esc(setup), esc(when), esc(label)))
        o.append('<text class="t" x="%.1f" y="%.1f" font-size="13" font-weight="%s">%s</text>'
                 % (x1 + 8, cy + 4.5, "650" if now else "500", esc(label)))
    o.append("</svg>")
    out = "\n".join(o) + "\n"
    for key, attr in cls.items():
        out = out.replace('class="%s"' % key, attr)
    open(os.path.join(HERE, "%s-%s.svg" % (name, mode)), "w").write(out)


for name, c in CHARTS.items():
    for mode in ("light", "dark"):
        draw(name, c, mode)
print("wrote", len(CHARTS) * 2, "files to", HERE)
