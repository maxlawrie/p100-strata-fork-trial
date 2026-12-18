# Inkling-2-Mini on the P100s, 18 Dec

Ticket #9. Scream-P100's `engine-inkling2` at `d1fbd26`, built from source, with the files its `setup.sh` fetches and
checks (Inkling-2-Mini NVFP4-Q8_0, 17.6 GB, and its DFlash 2 drafter). 140 W, GPUs 1 and 2, one run each. A different
model from Qwen4, with its own tokenizer: the same prompts are about 22% fewer tokens here, so tok/s are not like for
like with the Qwen4 tables.

| | Two cards, 128K, DFlash 2 | One card, 32K, no drafter |
|---|---|---|
| Author's benchmark: fresh, tok/s | 87.3 | 46–54 |
| edits (py / md), tok/s | 157 / 156 | 74 / 68 |
| long prompt read, tok/s | 708 | failed: the prompt is longer than 32K |
| Read 3K / 12K / 25K-token prompt, tok/s | 792 / 873 / 804 | 421 / 408 / 374 |
| Stories, tok/s | 68.8–69.2 | 48.6–49.4 |
| Code replies, tok/s | 105–131 | 46–59 |
| Eight coding tasks | 8/8, 32 s | 8/8, 80 s |
| 21 hard tasks, one run | 11 | 14 |
| 12 min of non-stop writing, tok/s | 63.1 | not run |
| Cards | 13.6 GiB each; GPU 2 at 80 °C with slowdown in 151 of 359 samples | 16.1 GiB, 69 °C |

- Slower than Qwen4 on the same two cards at everything measured (Qwen4 on `strata-split-2`: stories 122–125, reads
  about 1,760 tok/s, 8/8 in 22 s, 14 of 21).
- The two arrangements do not give the same answers on the hard set: 11 with both cards and the drafter, 14 on one
  card without it. Six tasks differ. The docs say drafts are exact, so this is either the two builds differing or
  something else; not investigated.
- GPU 2 ran into its temperature limit in the sustained run even at 140 W.
- Loads in 51–56 s. The one-card default context is 32K; larger was not tried.

Script: [../scream-d1fbd26/drafter/chain4.sh](../scream-d1fbd26/drafter/chain4.sh).
