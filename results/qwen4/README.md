# Qwen4-35B-A3B on two of the P100s with Scream-P100, 7 Dec 2026

[Megla123/Scream-P100](https://github.com/Megla123/Scream-P100) at `20e8f0b`, its Qwen4 build of the two-card split
engine (`MODEL=q35 bash build.sh`, `strata-split-2` behind Strata v0.2.9's server), with Unsloth's UD-Q4_K_XL file
(36.2 GB) and the 768k profile its `setup.sh` writes ([profile](../../megla/profiles/qwen4-768k.json)), no pictures.
GPUs 1 and 2 (PCIe 3.0 x8 each), 140 W limit, GPU 0 idle. Thinking off, temperature 0. One run of everything, on
one load of the engine, in the order below. How it was built and started: [megla/README.md](../../megla/README.md).

**Short version:** about three times the writing speed of the serving config (Flash-Next IQ3_S on three cards) and
four to six times its reading speed, with a coding score at least as good, on two cards and 33–42 GB of RAM. The
x8 slots cost nothing measurable against the author's x16 numbers. A planted code was found at every depth tried,
up to 646k tokens.

## Speed

The author's `bench/bench.py`, run first, on the freshly loaded engine ([megla-bench.txt](megla-bench.txt)):

| | Here (x8, 140 W) | Author, 5 Dec (x16, 125 W) |
|---|---|---|
| Fresh writing, 12 prompts, tok/s | 142.4 | 145.2 |
| Edits, Python / Markdown, tok/s | 261 / 283 | 272 / 285 |
| Reading 38,844 tokens, tok/s | 1,748 | 1,681 (36,406 tokens) |
| Writing right after that read, tok/s | 134.6 | 137.4 |

`bench/bench.sh` ([speed-qwen4-megla.txt](speed-qwen4-megla.txt)), against the serving config's numbers of 16 Nov:

| | Serving: Flash-Next IQ3_S, qr0n Strata, 3 cards | Qwen4-35B-A3B, Scream-P100, 2 cards |
|---|---|---|
| Reading a 4K / 16K / 32K prompt, tok/s | 236 / 375 / 471 | 1,379 / 1,791 / 1,766 |
| 300-token stories, tok/s | 41–46 | 122–130 |
| Code replies, easy set, tok/s | 63.5–64.4 (mean) | 158–197 |
| Easy coding set (8 tasks) | 8/8, 63 s | 8/8, 24 s |
| Tool call | correct | correct |
| Peaks GPU 1 / GPU 2, °C | 54 / 68 | 63 / 71 |

## Quality rounds

`bench/quality.py`, three rounds of 21 coding tasks and 40 arithmetic problems
([quality-qwen4-megla.txt](quality-qwen4-megla.txt), every answer in the `.jsonl`).

| | Serving: IQ3_S, qr0n Strata, 3 cards (16 Nov) | Qwen4-35B-A3B, Scream-P100, 2 cards |
|---|---|---|
| Coding, of 63 | 44 (13 / 15 / 16) | 48 (16 / 16 / 16) |
| Arithmetic, of 120 | 120 | 120 |
| Code replies in the run, tok/s | 64.7 (mean) | 164.9 (median and mean; 152–193) |
| Time for the three rounds | about 25 min | about 17 min (waits for GPU 2 to cool) |

- The engine is deterministic here: every round passed and failed the same tasks, so the three rounds are one
  sample repeated. 16 of 21 is the top of the 13–16 that serving's rounds span; this benchmark does not show Qwen4
  as better, only as not worse.
- It fails `json_parse`, `regex_match`, `fraction_to_decimal`, `knapsack_pick` and `kth_permutation` every round, and
  passes `parse_csv` and `glob_match`, which Flash-Next on Strata fails almost every round.

## Planted code in a long prompt

[`bench/needle.py`](../../bench/needle.py): a made-up access code in one sentence at the start (or the middle) of a
prompt of real text (the Strata checkout's docs and sources), asked for at the end. A different code each time, no
prompt cache ([needle-qwen4-megla.txt](needle-qwen4-megla.txt)).

| Prompt, tokens | Code at | Found | Reading, tok/s | Read time | Writing after it, tok/s | GPU 1 / GPU 2 at the end, °C |
|---|---|---|---|---|---|---|
| 30,576 | start | yes | 1,746 | 18 s | 147 | 60 / 74 |
| 125,272 | start | yes | 1,605 | 1 min 18 s | 126 | 64 / 78 |
| 239,251 | start | yes | 1,366 | 2 min 56 s | 87 | 66 / 79 |
| 239,251 | middle | yes | 1,350 | 2 min 58 s | 102 | 66 / 78 |
| 459,240 | start | yes | 1,132 | 6 min 47 s | 100 | 67 / 78 |
| 646,171 | start | yes | 998 | 10 min 49 s | 70 | 65 / 79 |

- The writing speeds are of an 11-token answer, so they are rough.
- GPU 2 peaked at 80 °C during the two longest reads and did not reach the script's 85 °C stop. Each read started
  with GPU 2 at 68–69 °C.
- The script estimates 3.1 characters a token; this text has more, so the "500k" and "700k" cases came out at 459k
  and 646k. The profile's limit of 786,432 was not reached.
- This tests looking one sentence up, not reasoning over the whole prompt.

## Memory and load

- Loads in 51 s. 15.9 GB on each card.
- RAM: 33 GiB in the container after loading, 38.5 GiB at its highest (during the 459k read), under a 58 GiB cap
  ([mem-watch-load.log](mem-watch-load.log)). The rig has 60 GiB usable; the author asks for 64 GB.
- Card power peaked at 157–167 W in `nvidia-smi`'s samples with the 140 W limit set.
- [`megla/qwen4-load.sh`](../../megla/qwen4-load.sh) started it for these runs (as the container `qwen4-trial`).

## Follow-ups the same day (11:54–12:38)

[`megla/qwen4-chain.sh`](../../megla/qwen4-chain.sh): three arms, a fresh load each, GPUs 1 and 2. The rig served
Qwen4 from 11:50 and again after the chain.

### The DFlash 2 drafter: code about 11% faster, the same answers

`FNX_DFLASH2` with `foobarbif/Qwen4-35B-A3B-DFlash2-GGUF`'s Q8_0 file (0.43 GB, SHA-256 `1e439e77…`) and
`FNX_ARENA_RESERVE_MIB=320` ([profile](../../megla/profiles/qwen4-768k-dflash2.json)), 140 W.

| | Profile as it is | With the drafter |
|---|---|---|
| One coding round (21 tasks), median tok/s | 164.9 | 185.4 |
| The same round, per task | | +5% to +23%, median +10.6% |
| Its answers | | byte for byte the same, 21 of 21 (16 pass) |
| Easy coding set | 8/8, 24 s | 8/8, 21 s |
| Author's bench: fresh / edits Py, Md | 142.4 / 261, 283 | 145.1 / 264, 281 |
| Author's bench: 38.8k read / writing after | 1,748 / 134.6 | 1,739 / 128.4 |
| 300-token stories, tok/s | 122–130 | 120–124 |
| Card memory | 15,897 MiB each | 15,961 MiB each |

- The author measured +12 to 18% on code at 150 W; here it is +11%. Stories, edits and reads are level, and the
  short answer after a long read is about 5% slower (one run).
- The profile still loads its 786,432 positions.

### Twelve minutes of stories, and 175 W against 140 W

`bench/sustain.sh` (300-token stories back to back, stop at 84 °C), after the author's bench and `bench.sh` on
the same load ([sustain-base-140.txt](sustain-base-140.txt), [sustain-base-175.txt](sustain-base-175.txt)).

| | 140 W | 175 W |
|---|---|---|
| Mean over 12 min, tok/s | 118.1 | 116.5 |
| Mean after the first 6 min, tok/s | 116.3 | 114.0 |
| Peaks GPU 1 / GPU 2, °C | 73 / 80 | 75 / 80 |
| GPU 2 samples with thermal slowdown | 149 of 358 | 187 of 358 |
| Mean power GPU 1 / GPU 2, W | 123 / 106 | 123 / 103 |
| Author's bench: fresh / edits Py, Md | 142.5 / 263, 280 | 142.6 / 261, 283 |
| Author's bench: 38.8k read, tok/s | 1,727 | 1,848 |
| Reading a 4K / 16K / 32K prompt, tok/s | 1,373 / 1,772 / 1,747 | 1,447 / 1,887 / 1,803 |

- **Writing holds at about 116 tok/s**, down from 125 in the first two minutes. GPU 2 reaches 79 °C after about
  2 minutes and throttles from then on; its mean power is 103–106 W under either limit. GPU 1 never throttles.
- **175 W reads 3–7% faster and writes no faster.** Writing draws about 123 W on GPU 1, under both limits. At
  175 W `bench.sh` stopped at its 80 °C guard after the three prompt reads, so that arm has no stories or coding
  set. The limit stays at 140 W.
- GPU 2's cooling, not the power limit or the x8 slots, is what holds sustained speed back.
- The second 140 W load repeated the first within 1% on the author's bench and gave 8/8 in 24 s again.

## Not done

- One run each; no thinking-on round, no pictures (`--no-pictures`).
- q4e, the author's other Qwen4 engine (four conversations at once), was not built.
- The benchmarks ran on 127.0.0.1 without an API key; serving uses the rig's usual port and key.
