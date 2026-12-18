# NVFP4 on an RTX 5050 8 GB, with Basalt (18 Dec)

Ticket #12. Does the NVFP4 build of Qwen4-35B-A3B run on an 8 GB Blackwell card with 32 GB of system RAM, and how
does it compare with the K-quant file under Strata on the same card ([results/strata-0233-5050](../strata-0233-5050/))?

It runs. With the MTP drafter it writes prose about 35% faster than Strata does and reads long prompts 50–65% faster;
code replies are level with Strata's DFlash 2 run.

## Setup

- RTX 5050 8 GB, Ryzen 5 5500 (no AVX-512), 32 GB RAM, driver 595.112.07 (reports CUDA 13.2).
- Engine: [Basalt](https://github.com/jesdga95/basalt) at `33fbafcc4` (the commit
  [aktor-lab/Qwen4-Basalt-NVFP4](https://github.com/aktor-lab/Qwen4-Basalt-NVFP4) pins for 16 GB consumer cards),
  engine 0.6.2, built from source with the repository's own Dockerfile.
- File: `aktor-lab/Qwen4-35B-A3B-Basalt-NVFP4`, one 46.2 GB `.basalt` pack (NVFP4 experts, Q6_K dense weights).
  SHA-256 checked against Hugging Face's record.
- Config: 128K context, one conversation, `kv: nvfp4`, `resident-experts`, `ple-io: direct` (the lookup table is read
  from the SSD, not held in RAM), 256 MiB VRAM reserve, 1 GiB RAM reserve. The three `config-*.json` files are the
  exact configs.
- The image asks for CUDA 13.4 and this driver reports 13.2, so the container runs with `NVIDIA_DISABLE_REQUIRE=1`.
  Nothing failed because of it.
- Neither repository documents 8 GB: their smallest tier is 16 GB.

## Results

One run of each. Strata columns are from the same day on the same card (UD-IQ4_XS file, 128K).

| | Strata 0.2.33, MTP | Strata 0.2.33, DFlash 2 | Basalt NVFP4, default | Basalt NVFP4, `drafter: mtp` |
|---|---|---|---|---|
| Read 4K / 16K / 32K prompt, tok/s | 1,181 / 1,288 / 1,295 | 1,208 / 1,314 / 1,328 | 1,468 / 2,196 / 2,219 | 1,425 / 2,011 / 2,176 |
| Stories, tok/s | 56.8–63.0 | 58.5–67.5 | 70.3–73.2 | 81.5–87.9 |
| Code replies, tok/s | 78–90 | 93–124 | 64–70 | 88–121 |
| Eight coding tasks | 7/8, 41 s | 7/8, 33 s | 8/8, 48 s | 8/8, 30 s |
| Hard set, eight tasks | 7/8, 87 s | not run | not run | 5/8, 92 s |
| 12 min of non-stop writing, tok/s | 61.6 | not run | not run | 84.8 |

- **Memory.** 5.8–6.1 GiB of the model on the card and 13.3–13.9 GiB in RAM; the machine showed 25 GB used and 5 GB
  available during the runs, and swap did not grow. 2,089 experts sit on the card with the MTP draft head loaded
  (2,472 without it). The expert cache answered 84% of lookups on average in the MTP run; no experts were sent over
  PCIe.
- **Load time.** About 36 s once the file is in the page cache; 97 s on the first start.
- **Sustained.** 84.8 tok/s over 12 minutes, the same in the second half as the first, 74 °C at most, 114 W mean, no
  thermal slowdown in 361 samples.
- **Drafter.** With no `drafter` setting, and with `drafter: dflash2`, the engine made no drafts at all
  (`drafts accepted 0 of 0` on every request), although the pack is described as bundling a DFlash 2 drafter. I did
  not find out why. `drafter: mtp` drafts normally. So the "default" column is an undrafted run, and DFlash 2 under
  Basalt is untested here.
- **Hard set.** 5 of 8 (fails `cron_next`, `regex_match`, `run_limited`) against 7 of 8 for the K-quant under
  Strata. One run of eight tasks at temperature 1.0 does not separate the two files; the 21-task set several times
  over would.

## Files

- `out/` benchmark output per run, `sustain-nvfp4-mtp.txt` the 12-minute run, `chain.log` timings and memory.
- `server-*.log`, `engine.log` the engine's own logs for the three runs.
- `runbasalt.sh` what ran them.

## Not tried

- seppia with NVFP4 (documented for 24 GB and up), Quasar and tortoise (need 38 GB or more on the card).
- More than one conversation, images, contexts past 128K.
- Qwen4-Max-Astra's own capped 25.9 GiB pack, which is built for this size of machine and a fine-tune.
