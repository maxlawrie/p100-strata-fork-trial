# Scream-P100 at `e8cd05e` against the serving build, 8 Dec 2026

**Short version:** nothing here is worth changing serving for. The newer `strata-split-2` and Qwen's MTP update of
7 Dec measure the same as the serving build, with the same answers. q4e, the author's other engine, writes fresh
text 6% and edits 12% faster, reads 5–7% slower, and passed 12 of the 21 coding tasks against 16.

[Megla123/Scream-P100](https://github.com/Megla123/Scream-P100) at `e8cd05e` (7 Dec, evening; serving runs
`20e8f0b` of 6 Dec), `MODEL=q35 bash build.sh` and `bash engine-q4e/build.sh` in one image
(`local/scream-p100:q35-e8cd05e`, [Dockerfile.q35](../../megla/Dockerfile.q35) with the second build added, built on
another machine). Qwen4-35B-A3B UD-Q4_K_XL, GPUs 1 and 2, 140 W, a fresh load each, one run,
[`megla/qwen4-head.sh`](../../megla/qwen4-head.sh). Thinking off, temperature 0.

- **head-oldmtp:** `strata-split-2`, the serving profile and file (DFlash 2 drafter).
- **head-mtp:** the same with Qwen's MTP update: a copy of the first shard with the draft layer's 594 MB from
  Unsloth's revision `400b9113` written in (`/srv/qwen4/models-mtp`; the whole file's SHA-256 is the new release's,
  `df7f699d…`). [Profile](../../megla/profiles/qwen4-768k-mtp-dflash2.json).
- **q4e:** the release profile without pictures (`--batch 4`, `--spec 2`, no DFlash 2 drafter: q4e has none), the
  updated file. [Profile](../../megla/profiles/qwen4-768k-q4e.json).

| | Serving, 7 Dec (`20e8f0b`) | head-oldmtp | head-mtp | q4e |
|---|---|---|---|---|
| Author's bench: fresh writing, tok/s | 145.1 | 145.0 | 145.4 | 153.2 |
| Author's bench: edits Python / Markdown | 264 / 281 | 263 / 277 | 259 / 278 | 297 / 311 |
| Author's bench: 38.8k read, tok/s | 1,739 | 1,715 | 1,716 | 1,626 |
| Author's bench: writing after that read | 128.4 | 130.2 | 129.2 | 125.7 |
| Reading a 4K / 16K / 32K prompt, tok/s | | 1,355 / 1,761 / 1,735 | 1,358 / 1,763 / 1,736 | 1,677 / 1,652 / 1,634 |
| 300-token stories, tok/s | 120–124 | 121–126 | 123–126 | 117–123 |
| Easy coding set | 8/8, 21 s | | 8/8, 22 s | 8/8, 21 s |
| One coding round (21 tasks) | 16 | | 16 | 12 |
| The same round, median tok/s | 185.4 | | 187.4 | 177.0 |
| Its answers against serving's | | | the same text, 21 of 21 | different text, 21 of 21 |
| Planted code, 30k: found / read tok/s | | | yes / 1,751 | yes / 1,629 |
| Planted code, 239k: found / read tok/s | | | yes / 1,296 | yes / 1,202 |
| Loads in | 51 s | 50 s | 50 s | 91 s |
| RAM in the container, highest seen | 38.5 GiB | 36.2 GiB | 38.3 GiB | 41.0 GiB |

- **`strata-split-2` did not change** between the two commits for this profile, within 1–2%.
- **The MTP update gave nothing here.** The author measured +5% on fresh writing with it (144.2 → 151.5 at 125 W,
  without the DFlash 2 drafter); with the drafter on, this rig shows 145.0 → 145.4. The answers are the same text.
- **q4e is faster at writing and slower at reading**, as its page says, though the author's read was level
  (1,729 against 1,718) and here it is 5–7% behind at every depth tried. A 4K prompt reads faster (1,677 against
  1,358).
- **q4e's coding round is 4 tasks lower.** It is the same file, so the weights are the same; its sums are in a
  different order and its answers part from `strata-split-2`'s on every task. It fails `cron_next`, `run_limited`,
  `glob_match`, `normpath` and `big_mul`, which serving passes, and passes `fraction_to_decimal`. One deterministic
  round of 21 tasks: 4 is at the edge of what it can show, and it does not point q4e's way.
- The 11-token answers after the planted-code reads (115 and 74 tok/s on `strata-split-2`, 194 and 116 on q4e) are
  too short to compare.

## Not done

- Several conversations at once, which is what q4e is for (my agent and a batch worker share this server).
- Contexts past 239k, where the author has q4e 17–27% ahead at writing.
- A second quality sample for q4e (the arithmetic set, thinking on).
