# P100-Strata-Special-Kernels on one P100, 18 Dec

Ticket #7. A patch set on Niko1221/Strata v0.2.25 for sm_60, built from source in a container ([Dockerfile](Dockerfile))
and set up with its own installer (`--quant q4 --drafter dflash2`): Unsloth UD-Q4_K_XL, the Q8_0 lookup table and
RadixArk's DFlash 2 drafter. GPU 1 alone, 140 W, the config the installer writes, one run each.
Script: [chain5.sh](chain5.sh).

| | Strata 0.2.33, UD-IQ4_XS, DFlash 2 | Special-Kernels, UD-Q4_K_XL, DFlash 2 | Project-Neo, IQ3_XXS |
|---|---|---|---|
| Author's benchmark: fresh, tok/s | | 90.5 | 113.2 |
| edits (py / md), tok/s | | 178 / 180 | 185 / 195 |
| long prompt read, tok/s | | 1,013 | 993 |
| Read 4K / 16K / 32K prompt, tok/s | 617 / 631 / 614 | 777 / 1,028 / 1,044 | 967 / 1,010 / 1,006 |
| Stories, tok/s | 53.9–59.0 | 72.4–79.8 | 88.8–95.2 |
| Code replies, tok/s | 93–125 | 117–170 | 133–180 (at 250 W) |
| Eight coding tasks | 7/8, 33 s | 8/8, 28 s | 7/8, 24 s |
| 21 hard tasks, one run | not run | 13 | 14 (at 250 W) |
| 12 min of non-stop writing, tok/s | 56.0 | 76.7 | 92.3 (at 250 W) |
| Card in the 12 minutes | 76 °C, 130 W mean | 74 °C, 130 W mean, no slowdown | |
| RAM used on the machine | | 47 GB | about 48 GB |

- 37% faster than upstream Strata at sustained writing on the same card and two thirds faster at reading, with a
  larger quant (Q4_K_XL against IQ4_XS).
- Slower than Project-Neo at writing (77 against 92 tok/s), level at reading, and it is the only one-card setup today
  that passed all eight coding tasks. Neo's file is a smaller quant.
- It keeps most of the experts in RAM: 47 GB used on a 60 GB machine, with an expert cache hit rate of 99.3% at the end
  of the sustained run.
- Setting up: the installer converts the GGUF into its own trunk and pack (45 GB of files with the lookup table),
  about 4 minutes. In a container it has to run as the user that built the tree, and with `--cuda-dir` matching the
  build, or it reconfigures and recompiles.

Not measured: 250 W, the MTP drafter, pictures, tool calls, more than one run.
