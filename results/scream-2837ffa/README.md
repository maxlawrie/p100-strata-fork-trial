# Scream-P100 at `2837ffa` (30 Dec): q4e with 404 Engine's writing kernels

**Short version:** about 1.6 times the serving setup's writing speed with the same score on the hard set, reading 10% faster,
agent tasks in 237 s against 304 s. No engine failure in either. An hour's soak at 125 W in a hot garage: 688 of 688 as expected.

30 Dec, 140 W, GPUs 1 and 2, pictures on GPU 0, a fresh load and one run each. "Serving" is `strata-split-2` at `20e8f0b`, no
drafter, in the profile the rig serves.

| | Serving | New | New, `--lookup 4` |
|---|---|---|---|
| Author's bench: fresh replies, tok/s | 143 | 245 | 244 |
| edits py / md, tok/s | 267 / 282 | 365 / 369 | 421 / 428 |
| 38.8K read, tok/s | 1,712 | 1,877 | not run |
| writing after that read, tok/s | 138 | 206 | not run |
| Temperature 0.7, story / code, tok/s | 123 / 157 | 196 / 254 | 197 / 254 |
| 21 hard coding tasks | 14 | 14 | not run |
| the same, median tok/s | 164 | 276 | not run |
| Agent tasks (22, one run) | 21, 304 s | 22, 237 s | not run |
| Pictures (7) | 7 | 6 | not run |
| Code word at 30K / 239K, read tok/s | not run | found, 1,880 / found, 1,237 | not run |
| Container memory after loading, GiB | 33.3 | 49.4 | 41.1 |
| Hottest card, C | 80 | 80 | 72 (short run) |

- The hard set's 14 are not the same 14: only the new build passes `parse_csv` and `add_days`, only serving passes `json_parse`
  and `b64`.
- Serving's one agent failure is the integers-only `add` on decimals, as on 18 Dec.
- The missed picture is the smudged serial number: the new build read 5830 and said nothing was hidden under the stain.
- Memory was measured once, just after loading, and includes file cache. The peak was not recorded; the cap is 58.
- The serving arm did not start in the first run: `docker rm` had not removed the container before it. trial.sh now waits for
  that, and the arm was run on its own at 18:40.
- Not run: conversations side by side (the four-chat config), and the stories of `bench/bench.sh`, so this has no bar in the
  README's charts of what the rig has served.

## The hour's soak (`--lookup 4`, 125 W)

Three conversations taking turns ([bench/soak.py](../../bench/soak.py)), 19:06 to 20:06 after a 35 C day, no cooling in the garage.
125 W is the least the cards take. [trial.sh](trial.sh)'s guard would have ended it at 83 C on a card, 75 C on the processor, 70 C on
a memory module or under 3 GB of free RAM, two readings in a row; `soak.py` now holds new requests from 81 C (it was 88 C, above
the P100's own 85 C shutdown). Neither was needed.

| | |
|---|---|
| Requests | 688, all as expected; no hang, no error in the server's log |
| Code-word recalls | 20 of 20, prompts up to 74.6K tokens |
| Tokens written | 301,530 (84 tok/s over the hour) |
| Stories with thinking | median 22 s, longest 53 s (the longest wait for any reply) |
| Writing speed in the stories, median | 157 tok/s in the first quarter, 146 in the last |
| Cards, peak | 54 / 75 / 80 C |
| Processor / memory module, peak | 56 / 44 C |
| Container memory | 40.9 GiB from start to end; 17 GB of RAM still available |

The stories were written slower than in the sampled test above (196 tok/s at 140 W, no thinking); not looked into.

## Serving since 30 Dec

The rig serves this build with `--lookup 4` at 140 W. In the first evening my agent's own twelve checks passed. On eight made-up
pictures through the agent it got 6, against 7 for the old setup on 24 Dec. All three misses were one fault that both engines show: the
model calls the agent's picture command as if it were a tool of its own, and the server, which was never told of such a tool, returns the
call as text. That is fixed on the agent's side. One run each, so 6 against 7 says nothing about the engines.

## Where the speed comes from

[404 Engine](https://github.com/junkgpulab/404-engine) by Junk GPU Lab is a changed copy of Scream-P100's q4e with the writing part
rewritten for the P100. Scream-P100 took those kernels in on 30 Dec. What is measured here is Scream-P100 with them, which keeps the 768K
context the rig serves, not 404 Engine itself.

The weights are the ones the rig serves, on both sides: a patched copy of unsloth's UD-Q4_K_XL, not the stock file.

- [Dockerfile.q4e](Dockerfile.q4e): `local/scream-p100:q4e-2837ffa`.
- [p30-q4e-one.json](p30-q4e-one.json): upstream's one-chat template, the weights the rig serves, cards 1 and 2, the picture
  encoder on card 0. [p30-q4e-one-lk4.json](p30-q4e-one-lk4.json): the same with `--lookup 4`, which 404 Engine moved to on
  29 Dec (upstream has 7).
- [trial.sh](trial.sh): `quick` runs it against the serving setup; `soak` is the hour of three conversations. Serving is
  stopped for either and started again at the end. [pics.py](pics.py) is the picture test, straight to the server.

Upstream's own figures at 125 W, tok/s, before and after: fresh replies 151 / 250, new programs 175 / 312, edits 294 / 356,
sampled prose 122 / 209, a 38.8K read 2,013 / 2,032. Known fault: it crashes on the first token where the cards have no peer
access (Scream-P100 issue 128); this rig's q4e logs show peer access working.
