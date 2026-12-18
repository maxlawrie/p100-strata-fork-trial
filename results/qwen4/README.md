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

## One card with upstream Strata, 11 Dec 2026

The setup of Junk GPU Lab's 11 Dec video ("Qwen 4 on a $110 GPU"), on GPU 1 alone: upstream Strata 0.2.29's Terminal
(build 0.1.78) with its ready-made CUDA 12 engine `q4_lite` 0.1.77, no fork and no build. Unsloth UD-IQ4_XS
(shard 1, 20.5 GB, sha256 `513d029c…`; shard 2 is the same file the two-card service uses) with the MTP draft
layer, 128K context, pictures off. Installed in `/srv/strata-1card` on the rig (its own `HOME`), started with

```
strata launch --model-path /srv/strata-1card/models/qwen4-35b-a3b --model ud-iq4_xs --family qwen4-35b-a3b \
  --vision off --mtp on --gpu 1 --access local --port 8090 --no-api-key --yes --no-tui
```

Loaded in 15 s once prepared: 15.7 GB on the card (6,716 of 10,240 experts resident, the rest from RAM), 25 GB of
RAM. The two-card service and the batch worker were stopped for it; an embedding model stayed up on GPU 0. One `bench.sh` run
([strata-1card-iq4xs-mtp-gpu1.txt](strata-1card-iq4xs-mtp-gpu1.txt)), power limit 250 W:

| | One card (this run) | Video, one P100 | Two cards, Scream-P100 + DFlash 2 (7 Dec) |
|---|---|---|---|
| Stories, tok/s | 57–60 | 64.7 (their bench.py) | 120–124 |
| Coding tasks, tok/s | 85–97, median 91 | 95.1 (HumanEval+ median) | 181–210 |
| Coding tasks passed | 8/8 in 38 s | not comparable | 8/8 in 21 s |
| Reading a 4K / 16K / 32K prompt, tok/s | 697 / 714 / 700 | 684 (4K) | 1,375 / 1,776 / 1,756 |

- The video's one-P100 numbers hold here within about 10% on different tests; the engine is 0.1.77, theirs 0.1.75.1.
- About half the two-card service's speed on every line, with a smaller quant (IQ4_XS against Q4_K_XL) and 128K
  against 768K context.
- GPU 1 peaked at 72 °C and 236 W in the two-minute run, no thermal slowdown. Not run: a sustained test, the
  140 W limit, GPU 0 or 2, the memory-clock offset, answer quality beyond the 8 tasks.

## One RTX 5050 8 GB with upstream Strata, 11 Dec 2026

The same install on my desktop's card (ASRock B550M WiFi, Ryzen 5 5500, 32 GB DDR4, PCIe 3.0 x8 link): `/srv/strata-1card`
copied from the rig to `/mnt/intel/strata-5050`, its paths rewritten, and started with the same command as above with
`--gpu 0 --context 128k --tune skip`. Same Terminal 0.1.78, engine `q4_lite` 0.1.77, UD-IQ4_XS with the MTP draft layer,
128K context, pictures off. The desktop's other GPU services were stopped for it; the desktop stayed on the card (1.4 GB).
One `bench.sh` run ([strata-5050-iq4xs-mtp.txt](strata-5050-iq4xs-mtp.txt)), no power limit:

| | RTX 5050 8 GB (this run) | One P100 16 GB (above) |
|---|---|---|
| Stories, tok/s | 55–64 | 57–60 |
| Coding tasks, tok/s | 78–95, median 84 | 85–97, median 91 |
| Coding tasks passed | 7/8 in 40 s (`calc` failed) | 8/8 in 38 s |
| Reading a 4K / 16K / 32K prompt, tok/s | 1,162 / 1,286 / 1,293 | 697 / 714 / 700 |
| Experts on the card | 952 of 10,240 (1.51 GiB) | 6,716 of 10,240 |
| Expert cache hit rate while writing | 56–64% | not recorded |
| Card memory / engine RAM | 7.1 GB / 20.9 GB | 15.7 GB / 25 GB |

- **About the P100's writing speed with a seventh of the experts on the card**, and prompts read 1.7 to 1.8 times as
  fast. Loaded in about 45 s.
- **Where the misses go:** 56–64% of the experts a token needs were on the card, another 2–4% were read by the card over
  PCIe, and the rest were computed on the CPU (the engine's AVX-2 expert kernels, 5 pool workers). So a miss here is
  mostly CPU work, not a copy.
- **Memory was tight but it did not page the model:** free RAM fell to 5.2 GiB and about 3 GB of other programs went
  to swap during the load. The engine's own guard counted 24.1 GiB available at the start.
- The card peaked at 76 °C and 107 W, no thermal slowdown. The link ran at PCIe 3.0 x8 (the 5500's limit); the engine
  measured it at 6.7 GB/s.
- One run. Not run: a sustained test, the hard coding set, a second 5050, a PCIe 4.0 CPU, thinking on.

## q4e, several conversations at once, 11 Dec 2026

Scream-P100's own engine for several conversations (`engine-q4e`, same commit `20e8f0b`), compiled on another machine in
`nvidia/cuda:12.9.1-devel-ubuntu24.04` (cmake and git added for its toolchain check; about 4 minutes), the binary
copied to `/srv/qwen4/q4e/q4e` and run in the serving image with `qwen4-load.sh` on GPUs 1 and 2. Profile: the
repo's 768k q4e template with the refusal-removed UD-Q4_K_XL file and `Q4E_SLOT_CTX` changed
([profiles/qwen4-768k-q4e-slot16k.json](../../megla/profiles/qwen4-768k-q4e-slot16k.json)). An embedding model stayed up on
GPU 0. Requests sent together with [bench/conc.py](../../bench/conc.py), one run each, power limit 250 W; raw output
in [q4e-concurrency.txt](q4e-concurrency.txt).

**How many conversations fit** (slot 0 keeps 768k; the others are on the cards):

| Extra slots of | Conversations at once | Slot 0's cache on the cards |
|---|---|---|
| 16,384 | 3 | 32,872 |
| 32,768 | 2 | 37,340 |
| 65,536 | 1 (no second slot) | 76,624 |
| 131,072 | none reported | |

**Writing, 400-token stories sent together** (tok/s each; in all over the group's wall time):

| At once | 32K slots | 16K slots |
|---|---|---|
| 1 | 133; 126 in all | |
| 2 | 91, 95; 179 in all | |
| 3 | third waits, then 128 alone | 68, 73, 77; 192 in all |
| 4 | | 64, 71, 77, fourth waits; 177 in all |

**With long prompts** (fresh records each run, 300-token replies):

| Sent together | Result |
|---|---|
| 1 x 20.8k | read 1,738 tok/s, wrote 121 tok/s, 14.5 s |
| 2 x 20.8k, 32K slots | each read at about 1,730 tok/s, one after the other; 27.7 s for both (one wrote at 90, the other at 19 while the second prompt was read) |
| 2 x 42.5k, 32K slots | too long for the extra slot: the second waited for the first; 28 s and 63 s |
| 3 x 10.4k, 16K slots | each read at about 1,720 tok/s, one after the other; 22.7 s for all three |

- Writing is shared (two at once: about 90 tok/s each, three: about 70 each); prompts are read one at a time in
  slot 0, and a conversation that is writing slows to 18-30 tok/s while another's prompt is read.
- A conversation longer than an extra slot cannot share: it waits for slot 0.
- A prompt sent again is served from the parked copy (42,540 of 42,541 tokens reused, 11 ms).
- RAM: the container reached 51.7 GiB of its 58 GiB cap (45.5 GB used on the machine with the embedding model running).
- It loaded the refusal-removed file. It does not read UD-IQ4_XS (`gguf_min: tensor type 23 is not known here`), so
  the smaller file cannot be used to free card memory for larger slots.
- Not run here (tool calls, thinking and an hour's run are in the soak below): the 140 W limit, `Q4E_KV_KEEP_TIER_MIB` below 1500, a smaller
  `--max-context`.

## q4e soak: three conversations for an hour, 11 Dec 2026 (18:41–19:41)

The same q4e setup (768k slot 0 plus 16,384-position slots, 3 conversations), this time on the serving port with the
API key ([q4e-soak/start.sh](q4e-soak/start.sh)), 250 W. [bench/soak.py](../../bench/soak.py) kept three
conversations going for 60 minutes, every request with thinking on and tools offered: one long conversation the size
of my agent's hourly check (a tool call a turn, 2.5k tokens of tool result each, to about 75k tokens, then again), and
two short ones (a sum through a tool, the answer, a 150-word story). Each conversation has its own numbers and code
word and every reply is checked against them. One run. Raw: [q4e-soak/](q4e-soak/).

| | |
|---|---|
| Requests | 819 in 60 min; 812 as expected |
| Hangs (a request over 15 min) | none |
| Another conversation's content in a reply | none: 360 of 361 tool calls with the right arguments (the miss is the garbage reply), 36 of 37 sums (the miss ran out of tokens), 62 of 62 code-word recalls (the long conversation up to 75,123 tokens) |
| Garbage reply | 1: at 18:54:41 the long conversation, prompt 15,480 tokens, got 600 tokens of repeated CJK characters instead of a tool call |
| Refused | 3: `the engine's batch slots are not free right now; try again in a moment`, after waits of 6, 38 and 112 s, all between 19:07 and 19:16 while my agent's real hourly check was a fourth conversation |
| Out of tokens before the answer | 3 (max_tokens 300, 300 and 2,500 spent on thinking) |
| Tokens written | 109,377 in the hour: 30 tok/s in all |
| Stories with thinking (up to 2,500 tokens) | median 106 s, longest 287 s |
| Writing rate while sharing | long conversation median 56 tok/s; the short ones median 18 and 23 tok/s, lowest 2.8 |
| Cards | 80 C and 79 C at most, peaks of 209 W and 173 W |
| RAM | container 47.9 GiB of 58; 45.3 GB used on the machine |

- The agent's hourly check that ran against it (19:05) failed: killed after 10 min 26 s (exit 137). It was the fourth
  conversation, so it and the long test conversation were refused or queued in turn.
- The hour's total is 30 tok/s, not the 190 tok/s of the story bursts above: the long conversation reads 2.5k new
  tokens every turn, prompts are read one at a time, and writers drop to a few tok/s while a prompt is read.
- The garbage reply is not explained. It is one request in 819; 33 other prompts of 14k-16.4k tokens in this log
  were answered normally. The engine log has no error for it.
- Not shown by this: whether two conversations (32K slots) avoid the garbage reply; anything past one hour.
- Serving went back to strata-split-2 (`profile-abl-pictures-gpu-nodraft.json`) at 19:53.

## Not done

- One run each; no thinking-on round, no pictures (`--no-pictures`).
- The benchmarks ran on 127.0.0.1 without an API key; serving uses the rig's usual port and key.
