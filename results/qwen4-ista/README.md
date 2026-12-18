# ISTA-DASLab's GSQ-RCO IQ3_XXS file of Qwen4-35B-A3B on Scream-P100, 8 Dec 2026

**Short version:** it runs after two changes, and it is slower than the serving file with no better score: writing
13–17% slower, reading level, 15 of 21 coding tasks against 16 with thinking off and 11 against 15 with thinking at
`xhigh`. Serving stays on Unsloth's UD-Q4_K_XL.

[ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF)'s
`…IQ3_XXS-00001-of-00002.gguf` (3.25 bits a weight, 15.54 GB, SHA-256 `6c9edd5e…` checked), with Unsloth's lookup
table (the UD-Q4_K_XL's second shard, IQ4_NL) linked beside it as its second file. Same cards (GPUs 1 and 2),
140 W, the serving profile with the DFlash 2 drafter and the model path changed
([profile](../../megla/profiles/qwen4-768k-ista-dflash2.json)). One run, one load,
[`megla/qwen4-ista.sh`](../../megla/qwen4-ista.sh).

## What it took to load

The engine at `20e8f0b` refuses the file as published, twice over:

1. **No kernel for IQ2_XS experts** (`check_supported`, `engine/src/model.cpp`; the same at upstream's `e8cd05e`).
   Nine of the file's expert tensors are IQ2_XS (layers 2, 5, 12, 22, 26). All four of ISTA's sizes have some.
   [`megla/ista-iq2xs-to-q8.py`](../../megla/ista-iq2xs-to-q8.py) writes those nine again as Q8_0 and copies the
   rest: 17.41 GB. Not exact (IQ2_XS's grid is not inside IQ2_S's: 380 of 512 rows; Q8_0 has one scale for 32
   values where IQ2_XS has one for 16): each tensor's values moved by 0.5–0.6% of its RMS, 0.006 at most. The other
   902 tensors and the 68 metadata entries read back identical.
2. **"expert cache: more than 4 expert sizes"**: the file's 40 layers have 13 pairs of (gate|up, down) expert
   sizes and `EC_POOLS` is 4. Built with `EC_POOLS = 16` (`engine/src/model.hpp`, nothing else changed), image
   `local/scream-p100:q35-20e8f0b-pools16`, built on another machine.

The loader converts the file's BF16, K-quant and IQ4_XS dense tensors to Q8_0 / F32 itself (295 of them). It
then loads in 50 s with the profile's 786,432 positions; each card shows 16,075 MiB, as with UD-Q4_K_XL (the
engine fills the cards either way). RAM 26 GiB after loading, 31 GiB at the highest (33 / 38.5 with UD-Q4_K_XL).

## Numbers

Against the serving config's run of 7 Dec (`dflash2-140` in [../qwen4/](../qwen4/README.md): the same engine
commit, profile, cards and limit).

| | UD-Q4_K_XL (7 Dec) | GSQ-RCO IQ3_XXS |
|---|---|---|
| Author's bench: fresh writing, tok/s | 145.1 | 124.0 |
| Author's bench: edits Python / Markdown | 264 / 281 | 224 / 232 |
| Author's bench: 38.8k read / writing after | 1,739 / 128.4 | 1,739 / 112.1 |
| Reading a 4K / 16K / 32K prompt, tok/s | (base profile: 1,379 / 1,791 / 1,766) | 1,369 / 1,774 / 1,754 |
| 300-token stories, tok/s | 120–124 | 100–104 |
| Easy coding set | 8/8, 21 s | 7/8, 21 s (`calc` fails) |
| One coding round (21 tasks) | 16 | 15 |
| The same round, median tok/s | 185.4 | 160.9 |
| Planted code, 30k: found / read tok/s | (base profile: yes / 1,746) | yes / 1,755 |
| Planted code, 239k: found / read tok/s | (base profile: yes / 1,366) | yes / 1,302 |
| Tool call | correct | correct |

- **Writing is 13–17% slower** in every test; reading is the same. The expert rows are what changed: the IQ types'
  decode kernels against Q4_K / Q5_K / Q6_K's.
- **The coding round is not better:** it passes `fraction_to_decimal` (UD-Q4_K_XL fails it) and fails `b64` and
  `big_mul` (UD-Q4_K_XL passes both). One task either way is inside this set's noise.
- The smaller experts did not make a long read faster (239k: 1,302 against 1,366 tok/s; the baseline there is the
  profile without the drafter).
- GPU 2 peaked at 80 °C, as before.

## Thinking at `xhigh` (19:20–20:02)

ISTA's scores are all measured at reasoning effort `xhigh`, so the coding round again with it, on both files, a
fresh load each ([`megla/qwen4-think.sh`](../../megla/qwen4-think.sh); `bench/quality.py` with `THINK_CODE=1
EFFORT=xhigh THINK_TOKENS=32000`, which sends `reasoning_effort: "xhigh"`; files in [think/](think/)).

| | UD-Q4_K_XL | GSQ-RCO IQ3_XXS |
|---|---|---|
| Coding round, of 21, thinking `xhigh` | 15 | 11 |
| The same round, thinking off (above) | 16 | 15 |
| Tokens written in the round (thinking and answers) | 126,516 | 91,211 |
| Time in requests | 14 min 0 s | 11 min 1 s |
| Answers cut off by the token limit | 0 | 0 |

- **With thinking the smaller file is 4 tasks behind**, not level: it loses `cron_next`, `parse_csv`, `b64`,
  `text_justify` and `normpath` to UD-Q4_K_XL and wins `semver_sort`. Two of its failures are a rule broken
  (`import re` where the task forbids it), which UD-Q4_K_XL did not do.
- **Thinking did not help either file on this set:** 16 → 15 and 15 → 11.
- It thinks less: 252k characters of thinking against 346k.
- One round of 21 tasks each. The engine is deterministic, so a second round would repeat it; the sample is the 21
  tasks, and a gap of 4 is at the edge of what that can show.

## Not done

- One run of everything.
- ISTA's Q8_0 or BF16 lookup table (their results use BF16); Unsloth's IQ4_NL table was used for both files.
- The nine tensors as Q8_0 instead of an IQ2_XS kernel; at about half a percent of those tensors' RMS this should
  not show, but it was not measured apart.
- Upstream's later commits (every pool lending to a long conversation, 7 Dec) and anything past 239k tokens.
