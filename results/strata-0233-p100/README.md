# Upstream Strata 0.2.33 on one P100, 18 Dec

Ticket #5. The one-card install of 11 Dec ([results/qwen4](../qwen4/README.md#one-card-with-upstream-strata-11-dec-2026),
Strata 0.2.29) updated in place with `strata update` to 0.2.33 (Control 0.1.83, `q4_lite` engine 0.1.83 for CUDA 12), then the same
setup again: Unsloth UD-IQ4_XS, 128K context, pictures off, GPU 1 alone, ready-made engine, no fork and no build.
One run of each. [chain2.sh](chain2.sh) ran it.

| | 0.2.29, MTP, 250 W (11 Dec) | 0.2.33, MTP, 250 W | 0.2.33, MTP, 140 W | 0.2.33, DFlash 2, 250 W |
|---|---|---|---|---|
| Read 4K / 16K / 32K prompt, tok/s | 697 / 714 / 700 | 696 / 711 / 698 | 612 / 620 / 602 | 692 / 714 / 701 |
| Stories, tok/s | 57–60 | 57–59 | 56–61 | 55–59 |
| Code replies, tok/s | 85–97 | 82–96 | 81–92 | 91–111 (first four tasks) |
| Eight coding tasks | 8/8, 38 s | 8/8, 36 s | 8/8, 34 s | stopped after 4 (all passed) |
| Hard set, eight tasks | not run | 5/8, 84 s | not run | not run |
| 12 min of non-stop writing, tok/s | not run | 56.9 | 56.1 | not run |
| Card in the 12 minutes | | 80 °C, slowdown in 95 of 360 samples, 140 W mean | 76 °C, no slowdown, 128 W mean | |

- **0.2.33 is no faster than 0.2.29 on one P100** with the same file and drafter: every line is within a few percent.
  The same was true on the RTX 5050 ([results/strata-0233-5050](../strata-0233-5050/)).
- **140 W costs nothing in writing and 13% in reading**, and it keeps the card out of thermal slowdown. Writing draws
  about 140 W whatever the limit; only prompt reading uses more. At 250 W the card sat at 80 °C for a quarter of the
  sustained run.
- **DFlash 2 looks 11–24% faster on code** on the four tasks it finished (91–111 against 82–92 tok/s for the same four
  with MTP) and no faster on stories. The run was cut short by this repo's own guard, which stops a benchmark when a
  card reaches 80 °C; it started straight after the sustained run. It needs repeating at 140 W.
- **Hard set 5/8** (fails `cron_next`, `regex_match`, `run_limited`), one run. The two-card service with the larger
  Q4_K_XL file scored 6/8 on 7 Dec.
- 6,716 of 10,240 experts sit on the card, as on 11 Dec; the expert cache answered 99.7% of lookups while writing.
- Loaded in 25–40 s.

## Not done

- The v3 tiers, ISTA's K-quant builds, UD-Q4_K_M and the Swift builds that 0.2.31–0.2.33 added: each is a download of
  20 GB or more.
- The hard set more than once, more than one conversation.

## DFlash 2 at 140 W (added later on 18 Dec)

The 250 W DFlash 2 run above was cut short by the temperature guard, so it was repeated at 140 W, where it finished.

| | 0.2.33, MTP, 140 W | 0.2.33, DFlash 2, 140 W |
|---|---|---|
| Read 4K / 16K / 32K prompt, tok/s | 612 / 620 / 602 | 617 / 631 / 614 |
| Stories, tok/s | 56–61 | 53.9–59.0 |
| Code replies, tok/s | 81–92 | 93–125 |
| Eight coding tasks | 8/8, 34 s | 7/8 (`calc` fails), 33 s |
| 12 min of non-stop writing, tok/s | 56.1 | 56.0 |
| Card in the 12 minutes | 76 °C, no slowdown, 128 W mean | 76 °C, no slowdown, 130 W mean |

DFlash 2 is 13–36% faster on code replies and the same on prose and reading. The eight tasks took the same time in
all because the one failure wrote more. One run.
