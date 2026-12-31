# Several conversations at once in `engine-m5n`: the parking patch, 24 Dec

`engine-m5n` (Scream-P100 `fbc4654`) holds one conversation and re-reads everything when another arrives. [parking.patch](parking.patch)
copies the conversation on the cards to page-locked RAM before another one writes over it, and copies it back when it goes on.
10 KB a token and 32 MB for each of up to three state snapshots; at most 4 GB (`M5N_PARK_MIB`, 0 = off), longest unused dropped first.
`M5N_PARK_CHECK=1` reads every restored conversation back from the cards and compares. Not sent upstream.

**Only of use on that commit:** `engine-m5n` has since gained its own way of keeping waiting conversations in RAM (its README, seen 31 Dec).

**The replies are the same with it as without it:**

| Check (greedy, saving on against off) | Same word for word |
|---|---|
| [match.py](match.py): five conversations taking turns, and a 94,728-token prompt | 21 of 21 |
| [match-long.py](match-long.py): a 134,960-token prompt (rows moved to RAM) cuts in on two others | 10 of 10 |
| [match-soak.py](match-soak.py): the soak's long conversation, eight fixed texts, 1 GB limit so that old ones are dropped | 88 of 88 |

No restored copy differed from the saved one in any of the three. The soak itself ran without that comparison.

**An hour's soak** (bench/soak.py, single run each; the texts are random, so the two runs did not have the same ones):

| | Without | With |
|---|---|---|
| Requests | 192 | 637 |
| As expected | 192 | 624 |
| Prompt tokens not read again | 0 of 2.89M | 9.09M of 10.00M |
| Time spent reading | 3,246 s | 1,268 s |
| Tokens written | 51,069 | 180,383 |
| Stories, median | 65 s | 25 s |
| Longest wait | 212 s | 54 s |
| Hottest, GPU 1 / GPU 2 | 73 / 80 C | 79 / 80 C |
| Lowest free RAM | 8.8 GB | 4.7 GB |

**The 13 that failed** all ran into the reply limit while still thinking; none gave a wrong code word. 11 were the code-word question
(200-token limit). match-soak.py shows the same with saving off: 9 of its 40 code-word questions ran out, the same 9 with saving on.
In the replies read, the model takes "The code word for this log is ..." in a tool result for a prompt injection and argues with itself
about whether it may repeat it. So it is the model, not the patch. The other 2 were "hottest temperature" answers at 66.6K and 70.7K tokens
(300-token limit); the soak did not keep its thinking and the replay stops at about 16K, so the cause of those two is not shown.

**Limits**
- One reply at a time still; the others wait.
- A conversation of more than about 130K tokens is not saved: when another cuts in, its next turn reads it all again (94-103 s for 134,960).
- Taking up to 4 GB more RAM leaves less for anything else on the rig.

Runs: [chain-park.sh](chain-park.sh), [chain-long.sh](chain-long.sh), [chain-replay.sh](chain-replay.sh); output in [run/](run/).
