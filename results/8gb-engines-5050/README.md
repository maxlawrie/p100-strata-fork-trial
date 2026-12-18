# Other engines on an RTX 5050 8 GB, 18 Dec

Ticket #8. The same card, file and benchmark as [results/strata-0233-5050](../strata-0233-5050/): RTX 5050 8 GB,
Ryzen 5 5500, 32 GB RAM, Unsloth UD-IQ4_XS, 128K context, one `bench.sh` run each. Both engines built from source
for sm_120 in containers.

| | Strata 0.2.33, MTP | Basalt, NVFP4 file, MTP | seppia `eeb73bc`, no drafter | ik_llama.cpp `91c0fc1`, no drafter |
|---|---|---|---|---|
| Read 4K / 16K / 32K prompt, tok/s | 1,181 / 1,288 / 1,295 | 1,425 / 2,011 / 2,176 | 708 / 925 / 964 | 113 / 251 / 252 |
| Stories, tok/s | 56.8–63.0 | 81.5–87.9 | 31.0–32.7 | 45.3–52.4 |
| Code replies, tok/s | 78–90 | 88–121 | 23.7–27.4 | 42.7–51.3 |
| Eight coding tasks | 7/8, 41 s | 8/8, 30 s | 7/8, 117 s | 8/8, 81 s |
| RAM used on the machine | 25–26 GB | 25 GB | 25 GB | 9 GB |

Strata and Basalt are the fast ones on this card; the Basalt column is from
[results/nvfp4-basalt-5050](../nvfp4-basalt-5050/) and uses a different file.

## seppia

seppia v0.8.0 at `eeb73bc`, low-VRAM mode: `--drafter none --quant kv=seal2 --embed-host
--vram-budget auto --ctx 131072 --no-vision`. Its README documents this mode for 12 and 16 GiB cards.

- It would not start until `SEPPIA_HOST_PIN_LIMIT_MB` was raised (22000 here): it pins 16.7 GiB of experts in RAM
  and its default limit on this machine was 14.4 GiB.
- With the MTP drafter the plan is infeasible at any context (it wants 4.56 GiB of scratch on the card and finds
  2.98 GiB), so this is an undrafted run. 31 of 256 expert slots per layer fit on the card (2.61 GiB).
- About half of Strata's writing speed and 60–75% of its reading speed.

## ik_llama.cpp with qwen4-turing-lab's settings

[luisfelrib/qwen4-turing-lab](https://github.com/luisfelrib/qwen4-turing-lab) at `e5f238d` is a setup wizard and
launcher around stock [ik_llama.cpp](https://github.com/ikawrakow/ik_llama.cpp) plus one small patch for RTX 20-series
cards. I built ik_llama.cpp at `91c0fc1` with that patch and asked the lab's launcher (dry run) for its command on
this card:

```
-ngl 99 -ot per_layer_token_embd=CPU -dple -dexp --n-cpu-moe 40 -c 131072 -t 6 -fa on -ctk iq4_nl -ctv iq4_nl
-ictk q8_0 --moe-cache-mib 2048 --moe-cache-policy classlru --moe-cache-cpu-share 0.92 --jinja
```

- Writes at 45–52 tok/s with no drafter, which is 80% of Strata with its drafter, and passes 8/8.
- Reads prompts at about 250 tok/s, a fifth of Strata's rate. A 32K prompt takes over two minutes.
- Uses far less RAM (9 GB used on the machine) because the experts and the lookup table stay mapped from the SSD;
  swap grew by 0.8 GB during the run.
- The launcher classed the card as its "6 GB with a monitor" profile (6.7 of 8 GB were free).

## Not tried

- **Qwen4-Max-Astra:** its engine is Basalt, covered by the NVFP4 run. Its weights are a merged Traditional Chinese
  fine-tune that needs another 46 GB base pack and three adapters to build; not built.
- **SmallTide:** documented for 12 GB and up, and a further 47 GB download.
- A drafter with either engine, more than one run, the hard set.
