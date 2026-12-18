# Project-Neo on the P100s, 18 Dec

Ticket #4. Project-Neo 0.10.2 at `aac8a09`, built from source in a container ([Dockerfile](Dockerfile)), with the
files its README names: the ISTA GSQ-RCO IQ3_XXS quant (14.5 GB on the card) and the 41 GB BF16 n-gram table held in
RAM (`NEO_NGRAM=ram`). It puts a whole copy of the model on each card, so one card serves one conversation at a time
and three cards serve three. 128K context, one run of each test. Script: [chain3.sh](chain3.sh).

## One card (GPU 1)

| | Strata 0.2.33, UD-IQ4_XS, MTP, 250 W | Neo, 250 W | Neo, 140 W | `strata-split-2`, two cards, UD-Q4_K_XL, no drafter, 140 W |
|---|---|---|---|---|
| Author's benchmark: fresh reply, tok/s | | 108.2 | 113.2 | 143.2 |
| edits (py / md), tok/s | | 194 / 204 | 185 / 195 | |
| long prompt read, tok/s | | 1,138 | 993 | 1,763 |
| Read 4K / 16K / 32K prompt, tok/s | 696 / 711 / 698 | 1,076 / 1,145 / 1,152 | 967 / 1,010 / 1,006 | |
| Stories, tok/s | 57–59 | 92.3–95.0 | 88.8–95.2 | |
| Eight coding tasks | 8/8, 36 s | 7/8, 23 s | 7/8, 24 s | 8/8, 22 s |
| 21 hard tasks | | 14 (one run) | | 14, 14, 14 |
| 12 minutes non-stop, tok/s | 56.9 | 92.3 (second half 91.9) | | |
| Card during that | 80 °C, slowdown 95/360 | 80 °C, slowdown 43/358, mean 142 W | | |

- About 60% faster than Strata on the same single card, writing and reading.
- 14 of 21 on the hard set, the same count as the two-card serving engine with a larger quant, but not the same
  tasks: Neo fails `fraction_to_decimal` and `big_mul`, which the serving engine passes, and passes `cron_next` and
  `parse_csv`, which it fails. One run.
- It fails `calc` in the eight-task set at both power limits.
- At 140 W it writes at the same speed and reads 12% slower. The card stayed at 69 °C in the short benchmark.
- It needs the RAM: 42 GB for the table plus up to 6 GB of parked conversations. Loading takes 21–51 s once the
  table is in the page cache.

## Three cards, 250 W

The search models that normally live on GPU 0 were stopped for this (8 minutes).

| Conversations at once | Total, tok/s | Each, tok/s |
|---|---|---|
| 1 | 92.2 | 92.2 |
| 2 | 186.8 | 93.4 |
| 3 | 273.8 | 91.3 |

- Each conversation keeps a whole card. For comparison q4e on two cards gave 233 tok/s to four conversations, 58 each
  ([results/scream-d1fbd26](../scream-d1fbd26/)).
- Three 20K-token prompts sent together were all read in 23 s, each at about 1,075 tok/s, and 900 reply tokens were
  back after 23.1 s.
- GPU 0 reached 79–80 °C within 30 s of the single-conversation benchmark and the benchmark's own guard stopped it
  after the three reads, so there are no story or coding numbers for the three-card arm. GPU 0 is the hottest slot.
  Not measured: three cards at 140 W, several conversations for more than a few seconds, a soak.

## Not tested

Pictures, tool calls, anything over 39K tokens of prompt, more than one run, and a second conversation arriving at a
busy single card.
