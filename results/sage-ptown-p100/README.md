# Sage-A1.5 on ptown99's llama.cpp patches, two P100s, 18 Dec

Ticket #10. ptown99/dual-tesla-p100-llm: llama.cpp at `c21284c` with the shinbunbun P100 baseline and this repo's
patches `0001`–`0037` (its build script stops at `0038`, as its README warns), built from source
([Dockerfile](Dockerfile)). Two builds: that base, and the base plus `patches/branches/gp100-sage-p60km.patch`
("fused"), which its author had checked with `git apply --check` but not compiled from a clean rebuild. It applied and
compiled here. Model: mradermacher's Sage-A1.5 i1 Q4_K_M (21.7 GB), GPUs 1 and 2, 140 W, 128K context, one slot, the
flags and switches of the repo's `llama-sage-a1.5-gp100-fused.service` (`GGML_CUDA_P60_MEGA=1`, `GGML_CUDA_P60_MMVQ=1`,
`GGML_CUDA_GRAPHS_PRE_VOLTA=1`, layer split 0.9/1, Q8_0 KV, n-gram drafting). One run each.

| | Base (0001–0037) | Fused (+ Sage patch) |
|---|---|---|
| Read 4K / 16K / 32K prompt, tok/s | 1,183 / 1,148 / 972 | 1,171 / 1,131 / 958 |
| Stories, tok/s | 72.7–73.2 | 73.4–74.2 |
| Code replies, tok/s | 69–76 | 69–76 |
| Eight coding tasks | 4/8, 42 s | 4/8, 42 s |
| 21 hard tasks, one run | not run | 8 |
| 12 min of non-stop writing, tok/s | not run | 68.4 |
| Cards | 11.6 and 12.0 GiB | GPU 2 at 80 °C, slowdown in 47 of 360 samples |

- The Sage patch made no measurable difference here: both builds write at 73 tok/s. The repo reports 119–125 tok/s for
  the fused build on its own machine. The server logs nothing about which kernels it used, so I cannot say whether the
  fused path ran; the two builds answering at the same speed suggests it did not.
- Sage-A1.5 itself is weak on these tasks: 4 of 8 and 8 of 21, against 8 of 8 and 14 of 21 for Qwen4-35B-A3B on the
  same cards. It is a science model, so that may be the wrong test for it.
- n-gram drafting made few drafts and about half were accepted (13 of 24 in the last request).

Not run: Nemotron 3.5 Lightning. The repo's Nemotron patches apply only to the author's private working tree, so it
would have run on the base build alone, and the rig had no room for the 19 GB file beside today's others. 250 W, the
other llama-server flags, and the tensor-parallel layout the repo's other units use were also not tried.
