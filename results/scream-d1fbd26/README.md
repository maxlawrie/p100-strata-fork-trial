# Scream-P100 at `d1fbd26` (17 Dec) on two P100s, 18 Dec

Tickets #1 and #2. The rig serves Scream-P100's `strata-split-2` at `20e8f0b` (6 Dec). Upstream is 44 commits on.
Two questions: is the same engine at the new commit any different (#2), and is `q4e`, the engine with several
conversations at once, better than it was on 11 Dec ([results/qwen4](../qwen4/README.md)) (#1)?

Qwen4-35B-A3B UD-Q4_K_XL (the refusal-removed copy the rig serves), GPUs 1 and 2, no DFlash 2 drafter, a fresh load
for each arm, 140 W a card unless noted. Both builds are from source in the same container recipe. One run each.
[chain1.sh](chain1.sh) ran it; [mkprofiles.py](mkprofiles.py) wrote the profiles.

## One conversation

| | `strata-split-2`, `20e8f0b` | `strata-split-2`, `d1fbd26` | q4e, one chat | q4e, four chats | q4e, one chat, 250 W |
|---|---|---|---|---|---|
| Author's bench: fresh replies, tok/s | 143.2 | 144.6 | 148.6 | 148.6 | 148.7 |
| Author's bench: edit py / md, tok/s | 266 / 284 | 268 / 283 | 306 / 320 | 306 / 320 | 317 / 334 |
| Author's bench: 38.8K read, tok/s | 1,763 | 1,734 | 1,786 | 1,686 | 1,941 |
| Read 4K / 16K / 32K, tok/s | 1,396 / 1,787 / 1,774 | 1,377 / 1,787 / 1,765 | 1,831 / 1,808 / 1,792 | 1,717 / 1,717 / 1,706 | not run |
| Stories, tok/s | 122–125 | 123–130 | 121–128 | 115–122 | not run |
| Eight coding tasks | 8/8, 22 s | 8/8, 22 s | 8/8, 23 s | 8/8, 23 s | not run |
| 21 hard tasks, one run | 14 | 14 | 12 | not run | not run |

- **#2: the new commit changes nothing for `strata-split-2`.** The answer text of all 21 hard tasks is byte for byte
  the same on both builds, and every speed is within 2%.
- **q4e is 4% faster on fresh replies and 13–15% on edits**, the same on stories and long reads, and a 4K prompt is
  read 31% faster (1,831 against 1,396 tok/s).
- **`Q4E_PF_QSA2`** (the new read kernel) made no measurable difference: with it removed from the profile the
  author's bench gave 148.6 fresh and a 1,758 tok/s read against 1,786 with it. I did not check whether this commit
  turns it on by default.
- **250 W** buys 9% on the long read and 4% on edits; nothing on fresh replies.
- **Hard tasks:** 12 against 14 of 21 is one run of each, so not yet a difference.
- **Needle:** found at 30K (1,783 tok/s) and at 239K tokens (1,411 tok/s, 170 s) with q4e.

## Several conversations (q4e, 250 W)

`conc.py`, each conversation writing 400 tokens from a short prompt, all started together.

| Conversations | 32K slots, 11 Dec | 32K slots, today | 16K slots, 11 Dec | 16K slots, today |
|---|---|---|---|---|
| 1 | 126 tok/s | 129 | | 129 |
| 2 | 179 in all (90 each) | 177 (89 each) | | 187 (93 each) |
| 3 | 155 (52 each) | 161 (54 each) | 192 (64 each) | 211 (70 each) |
| 4 | | | 177 (44 each) | 233 (58 each) |

- Four conversations now add up to 233 tok/s where they gave 177; three to 211 from 192.
- Long prompts still take turns, about as on 11 Dec: two 20K prompts at once finished in 28.0 s, two 42K prompts in
  59 s, three 10K prompts in 22.8 s (22.7 s on 11 Dec).
- One 42K read beside two writers: the read took 33 s and the writers averaged 16 tok/s each while it ran.

## The hour's soak (16K slots, three conversations, 250 W)

The same `soak.py` as on 11 Dec: one long agent-style conversation growing to 75K tokens with a tool call a turn, and
two short ones (a sum through a tool, the answer, a 150-word story), thinking on, every reply checked against that
conversation's own numbers and code word. On 127.0.0.1 without an API key this time; no real client was using it.

| | 11 Dec | 18 Dec |
|---|---|---|
| Requests | 819, 812 as expected | 1,058, all as expected |
| Garbage reply | 1 | 0 |
| Refused (`batch slots are not free`) | 3 | 0 |
| Stopped at max_tokens | 3, with no answer | 1, answer still correct |
| Code-word recalls | 62 of 62 | 70 of 70 |
| Tokens written in the hour | 109,377 (30 tok/s) | 226,065 (63 tok/s) |
| Stories with thinking | median 106 s, longest 287 s | median 66 s, longest 114 s |
| Writing while sharing, median | long 56 tok/s; short 18 and 23 | long 48 tok/s; short 34 and 34 |
| Lowest writing rate of a short conversation | 2.8 tok/s | 12.3 tok/s |
| Cards | 80 °C and 79 °C, 209 W and 173 W peaks | 80 °C and 80 °C, 211 W and 187 W peaks |

- Twice the work in the hour and none of the three faults of 11 Dec. The three refusals then came while a fourth,
  real client was connected; nothing else used the engine today, so that case is not retested.
- The short conversations no longer drop to a few tok/s during the long one's reads (lowest 12.3 against 2.8), which
  is what the 12 Dec change (`Q4E_READ_SLICE_MS`) was for.
- GPU 2 reported a throttle reason in 313 of 727 samples and GPU 1 in 12, at 80 °C.

## Not done

- One run of everything. The hard tasks need repeating before 12 against 14 means anything.
- The drafter (DFlash 2) with either engine: ticket #3.
- A fourth client during the soak, pictures, an API key on the port, anything past an hour.
- `Q4E_READ_POWER`, the two-agent slot layout, the Q5_K_XL and Q3_K_XL files.

## The DFlash 2 hang (ticket #3)

On 9 Dec `strata-split-2` at `20e8f0b` hung while reading some prompts with the DFlash 2 drafter on, and the rig has
served without the drafter since 11 Dec. The same prompts again today, drafter on (`profile-abl.json`), GPUs 1 and 2,
140 W, 75 s allowed per request, the engine reloaded after each failure. Log and prompts: [hang/](hang/).

| | `20e8f0b` (serving) | `d1fbd26` |
|---|---|---|
| Prompts that reached a loaded engine | 6 | 10 |
| Answered | 2 | 10 |
| Hung until the timeout | 4 | 0 |

- **Still there on the serving build:** the 1,150-record prompt, the 24,733-token prose prompt (stuck at 16,384 of
  24,733 tokens read, both times it was sent) and the 1,300-record prompt hung; the 800-record and 19,000-word ones
  were answered. Four more prompts hit an engine that had not come back after a hang and are not counted.
- **Gone at `d1fbd26`:** all ten answered, first time, on one load. Upstream's `3b7e190` ("DFlash 2: no cuBLASLt
  kernel loaded in the middle of a read", their issue #42) is the fix. The engine log confirms the drafter was loaded
  on both cards for this run.
- One pass of ten prompts; two of the ten were answered from the conversation cache and two partly, so six full
  cold reads. Not yet measured: speed with the drafter on at `d1fbd26`.
- This changes the answer to #2: the new commit is worth building for serving, not for speed without the drafter but
  because it makes the drafter usable again (181–210 tok/s on code with it on 7 Dec against 155–198 without).

## The drafter at `d1fbd26` (tickets #3 and #1)

`strata-split-2` at `d1fbd26`, `profile-abl.json` (DFlash 2 on), GPUs 1 and 2, 140 W. Files: [drafter/](drafter/).

| | `20e8f0b`, no drafter (serving) | `d1fbd26`, DFlash 2 |
|---|---|---|
| Author's benchmark: fresh, tok/s | 143.2 | 141.8 |
| edits (py / md), tok/s | | 266 / 282 |
| long prompt read, tok/s | 1,763 | 1,736 |
| Stories, tok/s | 122–125 | 124–132 |
| Code replies, tok/s | | 181–233 |
| Eight coding tasks | 8/8, 22 s | 8/8, 19 s |
| 21 hard tasks | 14, 14, 14 | 14 (one run) |

**Twenty-minute soak** (the mixed prompts of 11 Dec: three conversations, one growing past 40K tokens, tool calls,
stories, summaries, recalls): 260 requests, all answered, none hung, 110,449 reply tokens, which is 92 tok/s over the
20 minutes. For scale the hour on q4e gave 63 tok/s and the hour on 11 Dec 30 tok/s; those were an hour and this is
twenty minutes, so the conversations here are shorter on average.

So at `d1fbd26` the drafter is safe on everything thrown at it today (the ten hang prompts and this soak), is 13%
faster through the eight coding tasks, and costs nothing on prose, reading or the hard set. Not measured: an hour,
several days, and the hard set more than once with the drafter on.
