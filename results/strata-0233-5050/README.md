# Upstream Strata 0.2.33 on one RTX 5050 8 GB, 18 Dec 2026

**Short version:** the update changes nothing measurable for this card with the same file and the MTP draft layer.
The DFlash 2 drafter, which 0.2.33 starts on this engine, writes code 20–35% faster and stories the same. Twelve
minutes of non-stop writing held 61.6 tok/s at 72 °C with no thermal slowdown.

The install of 11 Dec ([../qwen4/README.md](../qwen4/README.md#one-rtx-5050-8-gb-with-upstream-strata-11-dec-2026)),
copied again from the rig: Qwen4-35B-A3B UD-IQ4_XS with the MTP draft layer, 128K context, pictures off, the desktop
on the same card (about 1.1 GB). Ryzen 5 5500, 32 GB DDR4, PCIe 3.0 x8. First a run as installed (Strata 0.2.29,
Terminal 0.1.78, engine `q4_lite` 0.1.77, CUDA 12), then `strata update` twice from the project's signed feed
(Strata 0.2.33, Control 0.1.83, engine `q4_lite` 0.1.83, CUDA 13) and the same again. [run5050.sh](run5050.sh)
starts it, runs the steps and stops it. One run each, no power limit, thinking off, temperature 0.

| | 0.2.29, MTP (11 Dec) | 0.2.29, MTP (today) | 0.2.33, MTP | 0.2.33, DFlash 2 |
|---|---|---|---|---|
| Reading a 4K / 16K / 32K prompt, tok/s | 1,162 / 1,286 / 1,293 | 1,176 / 1,276 / 1,282 | 1,181 / 1,288 / 1,295 | 1,208 / 1,314 / 1,328 |
| 300-token stories, tok/s | 55–64 | 57.0–63.3 | 56.8–63.0 | 58.5–67.5 |
| Code replies, easy set, tok/s | 78–95 | 76–90 | 78–90 | 93–124 |
| Easy coding set (8 tasks) | 7/8, 40 s | 7/8, 39 s | 7/8, 41 s | 7/8, 33 s |
| Hard coding set (8 tasks) | not run | not run | 7/8, 87 s | not run |
| Twelve minutes of stories, mean tok/s | not run | not run | 61.6 | not run |
| Experts on the card, of 10,240 | 952 | | 801 | 983 |
| Card memory once loaded | 7.1 GB | 7.1 GB | 7.1 GB | 7.0 GB |
| Loaded in | about 45 s | 50 s | 60 s | 65 s |
| Hottest | 76 °C, 107 W | 77 °C, 105 W | 72 °C, 105 W (sustained) | 69 °C, 107 W |

- **0.2.29 repeats.** Today's run as installed is within 2% of 11 Dec on every line, with the same task failing.
- **0.2.33 with the MTP layer is the same as 0.2.29:** every line within 2%. The update keeps this file on
  `q4_lite`; it also installed the main `strata` engine for Qwen4 (0.1.83), which this file on this card did not use.
- **The drafter is worth having for code.** Per task it is 19% to 40% faster than the MTP layer (93–124 against
  78–90 tok/s), and the eight tasks take 33 s against 41 s. Stories and prompt reading move by 2–3%, inside a single
  run's spread. The engine's own note at start says that on a 12 GB card the MTP layer was faster in most of its
  measurements; here it was not.
- **The failing task differs.** With the MTP layer `calc` fails in all three runs; with the drafter `calc` passes and
  `lru_cache` fails. Strata's drafters are checked against the main model, so the answers should not depend on them;
  the engine computes experts on the card or on the CPU depending on what is cached, and those round differently.
  One task either way in eight says nothing about quality.
- **The hard set: 7 of 8** (`regex_match` fails), in 87 s. The two-card service on the rig scored 6 of 8 on these
  tasks inside the 21-task round of 7 Dec, with a larger file. Different days and one run; not a ranking.
- **Sustained: 61.6 tok/s** over 145 stories in 12 minutes, 61.7 over the second half. The card rose from 54 °C to
  72 °C and never flagged thermal slowdown, at a mean of 105 W.
- **Where the experts come from:** 65–67% of the experts a token needs were on the card during the sustained run,
  about 1% more were read by the card over PCIe, and the rest were computed on the CPU. The same as on 11 Dec.
- **Memory:** 25–26 GB of the machine's 31 GiB in use with 5 GiB available, no swap used (on 11 Dec about 3 GB of
  other programs were swapped out).

## Not done

- The v3 `.strata` tiers that 0.2.30 added, and ISTA's K-quant builds of 0.2.32: each is a new download of 37 GB or
  more. This run only answers whether the update changes the file already here.
- The drafter on the hard set and in the sustained run.
- A second run of anything.
