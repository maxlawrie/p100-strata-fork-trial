# Mistral 5 Nano again, on Scream-P100's `engine-m5n` of 31 Dec (`3d47b7a`)

**Short version:** about a third faster at writing than on 24 Dec, and level or better on everything but a very long read. On my own
agent's tests it is level with Qwen4. It still writes slower than Qwen4 and leaves the rig 3.5 to 4 GB of RAM. The rig still serves Qwen4.

31 Dec, 30 C outside, GPUs 1 and 2, 140 W, 262,144 context, one load for everything ([trial.sh](trial.sh)). New since 24 Dec: the MTP draft head
(its own 3.5 GB file), drafts from the conversation, pictures on the cards, waiting conversations parked in RAM (capped at 3 GB here).
`M5N_CPU=0`: it wants AVX-512, which the Ryzen 5 2600 lacks.

| | Nano, this build | Nano, 24 Dec (`fbc4654`) | Qwen4, q4e `2837ffa` (30 Dec) |
|---|---|---|---|
| Fresh replies, tok/s | 126 | not run | 245 |
| Edits py / md, tok/s | 189 / 177 | not run | 365 / 369 |
| Greedy, story / code, tok/s | 133-158 / 132-159 | 103-109 / 102-103 | |
| Temperature 0.7, story / code, tok/s | 119-162 / 122-153 | 99-107 / 98-103 | 196 / 254 |
| [21 hard coding tasks](run/quality-nano.txt) | 19 | 18 | 14 |
| Pictures, straight to the server | 6 of 7, 2 to 10 s each | not run | 6 of 7 |
| Read about 29K / 223K tokens, tok/s | 1,600 / 891 | 1,460 / 951 | 1,880 / 1,237 |

- The coding set ran three times at temperature 0 with the same outcome on every task, so it is one result, not three. Both failures
  (`regex_match`, `b64`) reached the 6,000-token limit with no code. Effort was `low`; Qwen4's 14 is with thinking off.
- The missed picture: `NTK-4471-0B80` for `NTK-4471-0B8Q`. Through my agent, which can zoom, it was read right.
- The writing range is wide because later replies to one prompt are faster than the first.
- **Heat:** cards 61 / 76 / 80 C, processor 66 C, memory module 44 C at most. GPU 2 reported software thermal slowdown in 166 of 944 samples.
  The guard was never needed.
- **RAM:** 7.7 GB available after loading, 3.5 GB at the lowest ([guard.log](run/guard.log)). No error in the server's log in 318 requests.

## My own agent's tests, both models the same day (not in this repo)

The agent runs on this rig's model all day. Effort medium, which Nano's server runs as high. One run each, Qwen4 on q4e `2837ffa` with `--lookup 4`.

| | Nano | Qwen4 |
|---|---|---|
| Weekly self-test, twice | 12, 12 of 12 | 12, 12 of 12 |
| Research answers right, of 20 (10 questions, twice) | 20 | 20 (marked 19) |
| Research sources right, of 20 | 19 | 17 |
| Research, all 20 | 767 s | 674 s |
| A long unattended job ending in a report | a report, 7 min | a report, 9 min |
| Eight made-up pictures | 8, 29 to 43 s each | 8, 38 to 66 s each |

- **Level.** 19 against 17 sources is too small a gap to tell from chance.
- Qwen4's answer marked wrong is right: the marker refuses an answer with "free" in its first 200 characters.
- Another job shared the rig during part of Qwen4's pictures, so those times are a little long.
- On 24 Dec, on the older engine: Nano 991 s for the research, 18 sources right, and 11 min for the long job.

Not run: an hour's soak, the agent benchmark, several conversations side by side.

## The build

[Dockerfile.m5n](Dockerfile.m5n) and [build-on-rig.sh](build-on-rig.sh), on the rig: 4.5 minutes, 4 of 12 threads, processor 55 C at most
([heat.log](heat.log)). The compile needs 30 GiB of free RAM, so serving was down for six minutes. The base image, `m5n-vis`, is [the 24 Dec build](../m5n-nano/Dockerfile.m5n) with llama.cpp's `mtmd` added.
