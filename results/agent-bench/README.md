# An agent benchmark on five setups, 18 Dec

Ticket #13. [`bench/agent.py`](../../bench/agent.py) gives the model tools and a task and scores what it leaves
behind: hidden tests on the files it edited, or its answer against the known one. 22 tasks in four families (8 checks
of tool calling, 10 small Python projects, 2 long reading tasks of about 31K and 95K tokens, 2 research questions
over made-up pages), run twice on each setup: 44 tasks. Qwen4-35B-A3B throughout, thinking on, temperature 0, 140 W.
Script: [chain6.sh](chain6.sh).

| | Cards | File | Passed | Time for the 44 | Turns | Tokens written |
|---|---|---|---|---|---|---|
| `strata-split-2` `20e8f0b`, no drafter (serving) | 2 | UD-Q4_K_XL | 42 | 518 s | 204 | 33,376 |
| `strata-split-2` `d1fbd26`, DFlash 2 | 2 | UD-Q4_K_XL | 42 | 526 s | 204 | 33,376 |
| q4e `d1fbd26` | 2 | UD-Q4_K_XL | 44 | 627 s | 284 | 50,130 |
| Special-Kernels | 1 | UD-Q4_K_XL | 44 | 982 s | 266 | 47,985 |
| Project-Neo | 1 | ISTA IQ3_XXS | 40 | 1,359 s | 364 | 103,945 |

By family, tasks passed and seconds:

| | Tool calls (16) | Projects (20) | Long reading (4) | Research (4) |
|---|---|---|---|---|
| `strata-split-2`, no drafter | 14, 32 s | 20, 247 s | 4, 206 s | 4, 33 s |
| `strata-split-2`, DFlash 2 | 14, 33 s | 20, 244 s | 4, 217 s | 4, 32 s |
| q4e | 16, 31 s | 20, 345 s | 4, 219 s | 4, 32 s |
| Special-Kernels | 16, 59 s | 20, 495 s | 4, 379 s | 4, 48 s |
| Project-Neo | 14, 54 s | 18, 930 s | 4, 330 s | 4, 46 s |

## What it shows

- **Every setup calls tools properly.** No malformed call in 1,322 turns, three calls in one step when asked, a retry
  after a tool error, and all four research answers with the right pages cited, on every engine.
- **The score does not separate them.** Each failure is one task failed the same way in both runs:
  - `strata-split-2`, both builds: asked what a customer's orders add up to, it used an integers-only `add` tool on
    decimal amounts and answered 509, not 510. The other three engines got 510.
  - Project-Neo: the note with awkward characters was not saved character for character, and in the log-summary
    project it stopped and answered without having written the script.
  - Two tasks in 44 is within what one seed can do; this set is too easy to rank the engines on quality.
- **Time does separate them.** The serving setup finished in 518 s; q4e took 21% longer, Special-Kernels on one card
  1.9 times as long, Project-Neo on one card 2.6 times.
- **Neo's time is mostly extra writing.** It wrote three times the tokens of the serving setup (103,945 against
  33,376) and its reasoning ran to eight times the characters. The request asks for a thinking budget of 2,048
  tokens; the Strata-based engines keep to it and Neo appears not to. With that fixed Neo would be closer, but I
  have not measured it.
- **The drafter does nothing for this work.** The two `strata-split-2` builds gave the same answers token for token
  and the same time (526 s against 518 s). Agent turns are short replies and long reads, and the drafter helps
  neither. Reading a 23K-token step took 15–17 s without it and 15–20 s with it.
- **How a setup batches its tool calls matters.** `strata-split-2` asked for two files a step in the long reading
  task and finished it in 16 turns; q4e and Special-Kernels read one file a step, Neo half a file's worth. All
  re-read only what was new each turn (320K to 370K tokens actually read of 1.1 to 4.7 million sent), so the
  conversation cache works on every engine.
- **Special-Kernels passed everything on one card**, at a little under twice the two-card time.

## Which engine for one fast agent

`strata-split-2` on two cards, which is what the rig serves now. It finished the same work fastest, batches its
tool calls, and nothing else scored meaningfully better. The drafter is not worth turning on for agent work. The
17 Dec build gives the same answers as the serving build, so moving to it is only worth it for the hang fix when
the drafter is loaded. Special-Kernels is the one to use if the agent must fit on one card.

## Limits

- Two runs at temperature 0 are nearly one run: every task gave the same result both times.
- One correction after the run: q4e's answer to the three-file question was right ("50 seconds", showing
  45 + 5) and my check rejected it for mentioning 45. The check is fixed and the table counts it as a pass; the raw
  log still says FAIL for that task.
- The tasks are small. Nothing here lasts more than about two minutes or 95K tokens, uses real web pages, or needs
  more than about twenty steps.
- Project-Neo was run on one card only; a single agent uses one card.

Files: `agent-*.txt` are the tables, `agent-*.jsonl` one line a request and a task, `gpu-*.log` temperatures and
power every 5 s, `server-*.txt` the last 400 lines of each engine's log.
