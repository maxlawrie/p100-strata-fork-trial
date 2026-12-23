# Scream-P100 at `90f961a` (22 Dec) on two P100s, 22 Dec

Two questions. Is Scream-P100's current main any different for Qwen4 from `d1fbd26` (17 Dec), the last commit tested
here ([results/scream-d1fbd26](../scream-d1fbd26/README.md))? And how does Meta's Muse Glimmer 1.5 run on the engine
the repository now has for it?

GPUs 1 and 2, 140 W a card unless noted, a fresh load for each arm, one run each. Both images are built from source
on the rig: [Dockerfile.q35](Dockerfile.q35) (Qwen4's two engines) and [Dockerfile.mg](Dockerfile.mg) (Muse Glimmer).

## Qwen4-35B-A3B: `90f961a` against `d1fbd26`

UD-Q4_K_XL (the refusal-removed copy the rig serves), no DFlash 2 drafter, the 18 Dec run configs (upstream's
templates have not changed since). [chain.sh](chain.sh) ran it.

| | q4e, `d1fbd26` (today) | q4e, `90f961a` | q4e, four chats, `90f961a` | `strata-split-2`, `90f961a` |
|---|---|---|---|---|
| Author's bench: fresh replies, tok/s | 148.5 | 148.5 | 148.3 | 143.8 |
| Author's bench: edit py / md, tok/s | 304 / 318 | 305 / 320 | 304 / 319 | 268 / 283 |
| Author's bench: 38.8K read, tok/s | 1,785 | 1,789 | 1,687 | 1,725 |
| Read 4K / 16K / 32K, tok/s | 1,838 / 1,811 / 1,794 | 1,834 / 1,819 / 1,801 | not run | not run |
| Stories (the server's default sampler), tok/s | 121–125 | 126–132 | not run | not run |
| Eight coding tasks | 8/8, 23 s | 8/8, 23 s | not run | not run |
| 21 hard tasks, one run | 12 (18 Dec) | 12, the same nine failing | not run | not run |

Writing 500 tokens with a sampler on ([bench/sampled.py](../../bench/sampled.py), two seeded runs of a story and a
coding prompt, thinking off; the mean of the two):

| tok/s, story / code | q4e, `d1fbd26` | q4e, `90f961a` | q4e, four chats, `90f961a` | `strata-split-2`, `90f961a` |
|---|---|---|---|---|
| greedy | 138 / 172 | 138 / 172 | 138 / 172 | 133 / 160 |
| temperature 0.7, top-p 0.95 | 120 / 152 | 128 / 164 | 128 / 164 | 124 / 156 |
| the same with top-k 20 and a presence penalty | 122 / 152 | 131 / 164 | 131 / 164 | 130 / 156 |

- **Sampled writing on q4e is 7–8% faster** (stories 120 → 128 tok/s, code 152 → 164). That is upstream's change of
  22 Dec, the sampler's picks made on the cards. They measured 16% at 125 W through the same server; here it is half
  that.
- **Everything greedy is the same**, within 1%: the author's bench, the reads, the eight coding tasks, the hard set
  (12 of 21 again, the same tasks failing as on 18 Dec).
- **`strata-split-2`, the engine the rig serves, is unchanged** from 18 Dec (143.8 fresh, 268 / 283 edits, a 1,725
  tok/s read against 144.6, 268 / 283 and 1,734).
- **Needle:** found at 30K (1,794 tok/s) and at 239K tokens (1,321 tok/s, 182 s; 1,411 tok/s and 170 s on 18 Dec, one
  run each).
- **Several conversations (16K slots, 250 W):** 129 / 187 / 216 / 233 tok/s in all for one to four, against
  129 / 187 / 211 / 233 on 18 Dec. Three 10K prompts at once in 22.9 s (22.8 s); a 42K read beside two writers took
  33 s with the writers at 16 tok/s each, as before.

Not run: the DFlash 2 drafter on q4e (new at this commit; upstream measured code 3–4% faster and everything else
1–3% slower and leaves it off), parked conversations, the soak, the four-card build (it refuses Qwen4).

## Muse Glimmer 1.5 30B on `engine-mg`

Meta's dense 30B, the INT4 weights as Q4_K (15.7 GB) with its DFlash 2 drafter (1.9 GB), from
`meta-models/Muse-Glimmer-1.5-30B-GGUF` at revision `916bf4e6`, both files checked against the repository's hashes
([fetch-muse-glimmer.sh](fetch-muse-glimmer.sh)). Scream-P100's own engine for it and that engine's own server, a
262,144-token context, 140 W. [chain-mg.sh](chain-mg.sh) ran it; files in [mg/](mg/). The server cannot turn
reasoning off (its lowest setting is `low`), so the speed arms ran at `low` and the hard tasks at `low` and `high`.
Qwen4's speeds beside it are with thinking off.

| | Muse Glimmer 1.5, drafter | Muse Glimmer 1.5, no drafter | Qwen4-35B-A3B on q4e (above) |
|---|---|---|---|
| Greedy, story / code, tok/s | 66 / 100 | 54 / 54 | 138 / 172 |
| Temperature 0.7, story / code, tok/s | 67 / 107 | 53 / 53 | 128 / 164 |
| Read 3K / 12K / 25K, tok/s | 407 / 407 / 390 | not run | 1,834 / 1,819 / 1,801 |
| Eight coding tasks | 8/8, 35 s | not run | 8/8, 23 s |
| 21 hard tasks, one run | **21** at `low` (181 s), 20 at `high` (28 min) | not run | 12 thinking off; 12 and 14 thinking on |
| Needle at 28K | found, 373 tok/s read, 78 s | not run | found, 1,794 tok/s, 17 s |
| Needle at 220K | found, 177 tok/s read, 21 min | not run | found at 239K, 1,321 tok/s, 3 min |
| Memory on each card | 10.7 GB | 9.6 GB | 15.9 GB |
| Load time | 36–47 s | 36 s | about 90 s |

- **It passed all 21 hard coding tasks** at the `low` reasoning setting, in 181 s of writing (19,344 tokens). Qwen4
  passes 12 on q4e and 14 on `strata-split-2` with thinking off, and no more with thinking on
  ([below](#qwen4-with-thinking-on-23-dec)). One run of each.
- **At `high` it passed 20**, and took 28 minutes over them (146,754 tokens). The one failure, `normpath`, ran to the
  22,000-token limit while still reasoning and gave no code.
- **Writing is about half Qwen4's speed with the drafter** and a third without it: 54 tok/s plain, 66 on prose and
  100–107 on code with drafts. The drafter is worth 23% on prose and about 90% on code. At `high` both prompts wrote
  at 84–98 tok/s; the 500 tokens there are mostly reasoning.
- **Reading is 4.5 times slower than Qwen4** (390–407 tok/s against 1,800), as expected of a dense 30B against 3B
  active.
- **The 220K read fell to 177 tok/s**, under half the short-read speed, and took 21 minutes. Upstream reports 376
  tok/s on a 98K document at 185 W. Not looked into: GPU 2 sat at 79 °C by the end, and the cards were at 140 W.
- **Tool calls work:** the engine's own chat test and the weather call here both came back well formed, and the
  answer after the tool result was right.
- **Upstream's figures** for comparison, at 125 W: 85 tok/s writing with the drafter averaged over 20 prompts (code up
  to 137), 52 without, 413 tok/s reading 3.6K. Ours agree: 54 without, 66–107 with, 407 reading.

Not run: pictures (the engine has none yet), the 1M context, `MG_READ_POWER`, the arithmetic set. The agent
benchmark and a soak followed on 23 Dec ([below](#muse-glimmer-as-an-agent-and-an-hours-soak-23-dec)).

## Qwen4 with thinking on (23 Dec)

Muse Glimmer always reasons, and Qwen4's 12 of 21 above is with thinking off. So the same 21 hard tasks again on
q4e at `90f961a`, thinking on, the same 16,000 extra tokens an answer, 140 W, one load, one run of each
([think/](think/), [chain-think.sh](think/chain-think.sh)):

| 21 hard tasks | Passed | Tokens written | Time writing |
|---|---|---|---|
| Qwen4, thinking off (22 Dec) | 12 | | |
| Qwen4, thinking on, `reasoning_effort` low | 12 | 53,624 | 374 s |
| Qwen4, thinking on, the template's default effort | 14 | 112,945 | 828 s |
| Muse Glimmer 1.5, `low` | 21 | 19,344 | 181 s |
| Muse Glimmer 1.5, `high` | 20 | 146,754 | 1,708 s |

- **Thinking does not close the gap.** Qwen4 gets 12 at low effort and 14 at its default, against Muse's 21 and 20.
- **Muse at `low` is also the quickest through the set**: half the time of Qwen4 at low effort, with a third of the
  tokens, although it writes at about half the speed.
- Qwen4's failures move about between the settings (nine fail at low, seven at the default, three in both:
  `cron_next`, `regex_match`, `parse_csv`), so one run of 21 tasks is a rough measure for it. `regex_match` used
  19,500 tokens both times and still failed.
- Still one run of each, one task set, and code only.

## Muse Glimmer as an agent, and an hour's soak (23 Dec)

The two tests Qwen4 went through on 18 Dec, on Muse Glimmer 1.5 with its drafter at `low`, 140 W, a fresh load for
each ([mg/agent-soak/](mg/agent-soak/), [chain-mg2.sh](mg/agent-soak/chain-mg2.sh)).

**Agent benchmark** ([bench/agent.py](../../bench/agent.py), 22 tasks twice; Qwen4's rows are from
[results/agent-bench](../agent-bench/README.md)):

| | Passed of 44 | Time | Tool calls (16) | Projects (20) | Long reading (4) | Research (4) |
|---|---|---|---|---|---|---|
| Muse Glimmer 1.5, `engine-mg` | 44 | 1,624 s | 16, 54 s | 20, 508 s | 4, 998 s | 4, 64 s |
| Qwen4, `strata-split-2` (serving) | 42 | 518 s | 14, 32 s | 20, 247 s | 4, 206 s | 4, 33 s |
| Qwen4, q4e | 44 | 627 s | 16, 31 s | 20, 345 s | 4, 219 s | 4, 32 s |

- **It passed all 44 with no malformed call** in 266 turns, the research answers with the right pages cited.
- **It took three times as long as the serving setup.** Most of that is reading: the two long-reading tasks took
  998 s against 206 s, the 95K-token one 383 s a run against 66–88 s. The projects took twice as long.
- As on 18 Dec, this task set does not separate the models on quality; it shows that Muse's tool calling is sound
  and what its reading speed costs an agent.

**The hour's soak** ([bench/soak.py](../../bench/soak.py): one conversation growing to 75K tokens with a tool call
a turn, two short ones, every reply checked). The engine holds one conversation on the cards at a time, so the
three take turns; q4e on 18 Dec ran them side by side in three slots at 250 W.

| | Muse Glimmer 1.5, 140 W | Qwen4 on q4e, 18 Dec, 250 W |
|---|---|---|
| Requests | 407, 405 as expected | 1,058, all as expected |
| Hangs, garbage replies, refusals | 0 | 0 |
| Stopped at max_tokens | 2, with no answer | 1, answer still correct |
| Code-word recalls | 12 of 14 | 70 of 70 |
| Tokens written in the hour | 101,388 (28 tok/s) | 226,065 (63 tok/s) |
| Stories with thinking | median 30 s, longest 69 s | median 66 s, longest 114 s |
| Longest wait for any reply | 93 s | |
| Cards | 76 °C and 80 °C, 176 W and 142 W peaks | 80 °C and 80 °C |

- **Nothing went wrong in the hour**: no hang, no garbage, every tool call right, no server error in the log.
- **The two misses are the test's limit, not wrong answers.** Both were the code-word recall at 17K tokens: the
  reply was still reasoning when it reached the test's 200-token cap. The other twelve recalls, up to 73.6K tokens
  deep, were right. With reasoning that cannot be turned off, a short `max_tokens` can cut a reply before the answer.
- **It did under half the work of q4e** (407 requests against 1,058), from slower reading and taking turns. Each
  story came back sooner, though (30 s against 66 s), because Muse thinks far less before writing one.
- GPU 2 reported a throttle reason in 482 of 725 samples at 80 °C and GPU 1 in 167; the same as with Qwen4 under load.

Not run: several days, a real client, pictures, anything past 75K tokens in the soak.
