# Scream-P100 at `6b94698` (23 Dec) against `90f961a` (22 Dec), two P100s

Upstream's changes of 22 and 23 Dec: a faster product for reading in q4e (`k_gemm3`, on by default), and for Muse
Glimmer 1.5 a faster read and a drafter that pauses where its drafts do not pay. Both builds on the same evening,
GPUs 1 and 2, 140 W, a fresh load each, the 22 Dec configs, one run each. [chain.sh](chain.sh) ran it;
[Dockerfile.q4e](Dockerfile.q4e) built q4e, and Muse's image is [../scream-90f961a/Dockerfile.mg](../scream-90f961a/Dockerfile.mg)
at the new commit.

## Qwen4-35B-A3B on q4e

| | `90f961a` | `6b94698` | |
|---|---|---|---|
| Author's bench: 38.8K read, tok/s | 1,787 | 1,877 | +5% |
| Read 4K / 16K / 32K, tok/s | 1,833 / 1,815 / 1,799 | 1,911 / 1,896 / 1,887 | +4–5% |
| Needle in 239K tokens, read tok/s | 1,321 (22 Dec) | 1,448 | +10% |
| Author's bench: fresh replies, tok/s | 148.4 | 150.1 | |
| Author's bench: edit py / md, tok/s | 305 / 318 | 303 / 319 | |
| Eight coding tasks | 8/8, 23 s | 8/8, 24 s | |
| 21 hard tasks, thinking off | 12 (22 Dec) | 14 | |

- **Reading is 4–5% faster, 10% on the 239K read** (166 s against 182 s). Upstream measured 7–10% at 125 W.
- Writing is unchanged.
- The new read does not give the same last bits, so answers can differ: the hard set gave 14 where the two earlier
  runs gave 12. That set moves by two between settings anyway ([22 Dec](../scream-90f961a/README.md#qwen4-with-thinking-on-23-dec)),
  so this is no evidence of better or worse.

## Muse Glimmer 1.5 on engine-mg (drafter, `low`)

| | `90f961a` | `6b94698` | |
|---|---|---|---|
| Read 3K / 12K / 25K, tok/s | 413 / 407 / 390 | 435 / 430 / 413 | +5–6% |
| Needle in 28K, read tok/s | 373 (22 Dec) | 403 | +8% |
| Needle in 220K, read tok/s | 177 (22 Dec) | 187 | +6% |
| Greedy, story / code, tok/s | 68 / 103 | 70 / 106 | +3% |
| Temperature 0.7, story / code, tok/s | 66 / 103 | 71 / 104 | story +7% |
| The same with top-k 20 and a presence penalty | 65 / 90 | 70 / 91 | story +7% |
| Without the drafter, tok/s | 54 (22 Dec) | 53 | |
| 21 hard tasks | 21 (22 Dec) | 21 | |

- **Reads are 5–8% faster and sampled prose 7% faster**; code and greedy writing gain about 3%.
- **All 21 hard tasks passed again**, on the new read, which is not bit for bit the old one.
- **The 220K read is still slow**: 187 tok/s, 19.6 minutes, under half the short-read speed, on both builds now.
- The eight easy coding tasks stopped after five (all five passed): GPU 2 reached 80 °C and the script's heat guard
  ended the run. Not a fault of the build.

So the update is a few percent everywhere it claims to be, and changes nothing in how the two models compare:
Qwen4 still reads 4.5 times faster and writes about twice as fast.

Not run: `strata-split-2` (not built; its sources have not changed), several conversations, the agent benchmark,
a soak, `Q4E_READ_POWER`, the new DeepSeek V4 Flash and Mistral 5 Nano engines.
