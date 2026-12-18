# Nanbeige4.3-3B on one P100, 18 Dec

Ticket #11. Kmic-68/llama.cpp, branch `p100-moe` at `a85436b`, built from source ([Dockerfile](Dockerfile)), with the
flags its notes give: `-ngl 99 -np 1 -c 131072 -fa on -ctk q8_0 -ctv q4_0 -b 2048 -ub 1024 --fit off --cache-ram 0`.
GPU 1, 140 W, one run each. GGUFs from Nanbeige/Nanbeige4.3-3B-GGUF.

| | Q6_K | Q4_K_M |
|---|---|---|
| Card memory at 128K | 12.6 GiB | 11.9 GiB |
| Read 4K / 16K / 32K prompt, tok/s | 653 / 492 / 347 | 639 / 484 / 342 |
| Stories, tok/s | 49.3 | 55.7 |
| Eight coding tasks | 6/8, 75 s | 4/8, 69 s |
| 21 hard tasks, one run | 3 | 2 |
| 12 min of non-stop writing, tok/s | 49.0 (74 °C, no slowdown) | not run |

- It is no faster than Qwen4-35B-A3B on the same card (Strata 0.2.33: stories 56–61 tok/s, reads about 615 tok/s at
  140 W, Project-Neo 89–95) and far weaker: 2–3 of 21 hard tasks against 14.
- Reading slows as the prompt grows, to half the 4K rate at 32K.
- It miscounted all three record prompts by one (179, 719, 1,439 for 180, 720, 1,440).
- At 128K it needs 12–13 GiB, so it does not fit beside the search models on GPU 0 (about 6.9 GiB free there). A
  smaller context was not tried, because the result above gives no reason to.
- Loads in 5 s.

Script: [../scream-d1fbd26/drafter/chain4.sh](../scream-d1fbd26/drafter/chain4.sh).
