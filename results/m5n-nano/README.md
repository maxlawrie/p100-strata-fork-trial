# Mistral 5 Nano (95B-A7B preview) on Scream-P100's `engine-m5n`, two P100s, 24 Dec

**Measured again on 31 Dec with a newer engine:** [m5n-3d47b7a](../m5n-3d47b7a/README.md).

`NemoChonk-Nano-95B-A7B-Preview-MXFP4.gguf` (53.4 GB, ggml-org revision `f3fb9c7`, hash checked) on `engine-m5n` at `fbc4654`
([Dockerfile.m5n](Dockerfile.m5n), built from source), its own server, GPUs 1 and 2 on PCIe 3.0 x8, 140 W, 262,144 context,
one load, one run of each ([chain.sh](chain.sh)). Reasoning cannot be turned off, so it ran at `low`, as Muse Glimmer did.
The other columns are the 23 Dec runs in [scream-6b94698](../scream-6b94698/README.md), or 22 Dec in
[scream-90f961a](../scream-90f961a/README.md) where marked.

**These are figures for the engine as it was on 24 Dec.** It has had a lot of work since: on 31 Dec its author reports 170 tok/s writing code
and 1,700 reading at 125 W, on another machine with AVX-512 processors, and it now keeps waiting conversations in RAM by itself, which is what the
patch below was for. Not measured again here.

| | Mistral 5 Nano, `low` | Muse Glimmer 1.5, `low`, drafter | Qwen4-35B-A3B, q4e, thinking off |
|---|---|---|---|
| 21 hard tasks, one run | **18** | 21 | 14 |
| Tokens / time writing them | 48,097 / 526 s | 19,344 / 181 s (22 Dec) | |
| Eight easy tasks | 8/8, 74 s | 8/8, 35 s (22 Dec) | 8/8, 24 s |
| Greedy, story / code, tok/s | 103-109 / 102-103 | 70 / 106 | 138 / 172 (22 Dec) |
| Temperature 0.7, story / code, tok/s | 99-107 / 98-103 | 71 / 104 | 128 / 164 (22 Dec) |
| Read about 3K / 12K / 25K tokens, tok/s | 1,133 / 1,428 / 1,485 | 435 / 430 / 413 | 1,911 / 1,896 / 1,887 |
| Needle, about 29K tokens | found, 1,460 tok/s | found, 403 tok/s | found, 1,794 tok/s (22 Dec) |
| Needle, 220-240K tokens | found, 951 tok/s, 4 min | found, 187 tok/s, 19.6 min | found, 1,448 tok/s, 166 s |

- **Failed tasks:** `regex_match` (syntax error), `big_mul` (index error) and `lex_shortest_path`, which reached the 6,000-token
  limit with no code, so that one is a run-out and not a wrong answer.
- **Tool calls:** the engine's own chat test and the weather call here were well formed, and the reply after a tool result was right.
- **x8 links cost little here:** upstream has 104 tok/s writing and 1,540 reading 33.6K at 125 W on x16. The long read is further
  off: 951 tok/s on 223K tokens against their 1,371. Not looked into; GPU 2 reached 79 C and reported software thermal slowdown
  in 55 of 307 samples over the whole run.
- **Memory:** 15.4 GB on each card. The rig's RAM had 9 GB available of 60 after loading. Loaded in 107 s.
- The record-count prompts in [speed-nano-low.txt](speed-nano-low.txt) have empty answers: their 10-token limit went on reasoning. Their reading speeds
  stand; whether the counts would have been right is not known.

## As an agent, and an hour's soak (24 Dec)

The same two tests as Muse Glimmer on 23 Dec, effort `low`, 140 W, a fresh load for each ([agent-soak/](agent-soak/)).

**Agent benchmark** ([bench/agent.py](../../bench/agent.py), 22 tasks twice; the other rows are from
[scream-90f961a](../scream-90f961a/README.md)):

| | Passed of 44 | Time | Tool calls (16) | Projects (20) | Long reading (4) | Research (4) |
|---|---|---|---|---|---|---|
| Mistral 5 Nano, `engine-m5n` | 44 | 580 s | 16, 48 s | 20, 270 s | 4, 235 s | 4, 27 s |
| Muse Glimmer 1.5, `engine-mg` | 44 | 1,624 s | 16, 54 s | 20, 508 s | 4, 998 s | 4, 64 s |
| Qwen4, `strata-split-2` (serving) | 42 | 518 s | 14, 32 s | 20, 247 s | 4, 206 s | 4, 33 s |
| Qwen4, q4e | 44 | 627 s | 16, 31 s | 20, 345 s | 4, 219 s | 4, 32 s |

No malformed call. The second run took the same turns and calls on every task as the first, so it adds little.

**Soak** ([bench/soak.py](../../bench/soak.py), three conversations in turn for an hour):

| | Mistral 5 Nano | Muse Glimmer 1.5 |
|---|---|---|
| Requests | 192, all as expected | 407, 405 as expected |
| Hangs, errors in the log | 0 | 0 |
| Code-word recalls | 6 of 6, up to 68.7K tokens | 12 of 14 |
| Tokens written in the hour | 51,069 (14 tok/s) | 101,388 (28 tok/s) |
| Stories with thinking | median 65 s, longest 212 s | median 30 s, longest 69 s |
| Longest wait for any reply | 212 s | 93 s |
| Cards | 73 C and 80 C | 76 C and 80 C |

- **Stable and correct, but slow with more than one conversation.** The engine holds one conversation and drops it when another
  arrives: **no request in the soak reused a single token** (0 of 2.89M), so every reply read its whole history again. Reading
  took 3,246 s of the hour and writing 598 s. `engine-mg` does find its earlier conversations again.
- With one conversation at a time, as in the agent tasks, reuse works: 2.64M of 2.88M prompt tokens were not read again.
- **Heat:** GPU 2 reported software thermal slowdown in 409 of 764 samples, GPU 1 in none. Stories were written at a median
  98 tok/s in the first quarter of the run and 87 in the last.
- **RAM:** 8.8 to 9.0 GB available throughout, no steady loss that matters in an hour.
- The first soak attempt never started: the engine takes about 16 s to exit, `docker rm` gave up before that, and the script then
  met a name still in use. [chain-soak.sh](agent-soak/chain-soak.sh) waits for it.

**Later the same day:** a patch that keeps several conversations in RAM: 637 requests in the hour, 91% of prompt tokens reused, replies
unchanged. See [parking/](parking/README.md).

**On my own agent's work** (not in this repo): about level with Qwen4 at a higher effort. At `low` it once ended a long job without writing
the report it was asked for. The rig kept its Qwen4 setup.

## Pictures, and the rig stopping

llama.cpp's picture encoder for this model ran on the processor (a Ryzen 5 2600, 10 threads), 100 and 111 s a picture. Two of eight test
pictures were answered, both right. During the third the rig stopped and had to be started by hand. The logs show no shortage of memory, no
fault on the cards and no kernel panic; they just end. It was a very hot day, and a processor test later that day went from 58 to 81 C in
28 s before it was stopped, so overheating is likely and not proven. The other six pictures have no result.

Not run: the speed and coding tests at a higher reasoning effort, the MTP head (the server leaves it off), repeats of the speed and coding tests.
