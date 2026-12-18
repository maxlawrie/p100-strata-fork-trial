#!/bin/bash
# qwen4-head.sh : 8 Dec 2026, Scream-P100 at e8cd05e (7 Dec evening) against the serving build (20e8f0b), Qwen4-35B-A3B
# UD-Q4_K_XL, GPUs 1 and 2, 140 W, a fresh load each:
#   head-oldmtp  strata-split-2, the serving profile and file (DFlash 2 drafter): the engine's changes alone
#   head-mtp     the same with Qwen's MTP update of 7 Dec (a copy of the first shard in /srv/qwen4/models-mtp)
#   q4e          the author's other engine, its release profile (--batch 4, no pictures), the updated file
# Stops the serving container (qwen4) for the duration and starts it again at the end.
# Output: ~/bench/qwen4-head/.
export IMG=${IMG:-local/scream-p100:q35-e8cd05e}
B=~/p100-strata-fork-trial/bench; R=~/bench/qwen4-head; U=http://127.0.0.1:8080
mkdir -p $R; cd $R
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 60); do [ "$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
arm() { # label profile steps...
  local L=$1 CFG=$2; shift 2
  docker stop -t 120 qwen4 qwen4-trial >/dev/null 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1; cool 60
  say "$L: load ($CFG), GPU C $(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | tr '\n' ' ')"
  /srv/qwen4/qwen4-load.sh $L $CFG > load-$L.txt 2>&1
  grep -q '"loaded": tru' load-$L.txt || { docker logs qwen4-trial > server-$L.txt 2>&1; cp /srv/qwen4/logs/q4e.log q4e-$L.log 2>/dev/null; say "$L: LOAD FAILED"; return 1; }
  for s in "$@"; do
    say "$L: $s"
    case $s in
      megla)  python3 ~/Scream-P100/bench/bench.py --strata-dir /srv/qwen4/strata-v0.2.9 --url $U --tests fresh,edit,long --out megla-bench-$L.json > megla-bench-$L.txt 2>&1 ;;
      bench)  $B/bench.sh $L $U none >/dev/null 2>&1 ;;
      code1)  OUT_DIR=$R RUNS=1 ONLY=code python3 $B/quality.py $U none $L > quality-$L.txt 2>&1 ;;
      needle) cool 66; OUT_DIR=$R python3 $B/needle.py $U none $L /srv/qwen4/strata-v0.2.9 30:0 250:0 > needle-$L.txt 2>&1 ;;
    esac
  done
  docker logs qwen4-trial > server-$L.txt 2>&1; say "$L: done"
}
: > $R/chain.log
arm head-oldmtp profile-dflash2.json     megla bench
arm head-mtp    profile-mtp-dflash2.json megla bench code1 needle
arm q4e         profile-q4e.json         megla bench code1 needle
docker rm -f qwen4-trial >/dev/null 2>&1; docker start qwen4 >/dev/null
say "serving started again: CHAIN-DONE"
