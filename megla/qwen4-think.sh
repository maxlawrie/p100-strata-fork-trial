#!/bin/bash
# qwen4-think.sh : 8 Dec 2026, one coding round (21 tasks) with thinking at reasoning effort xhigh, the level ISTA-DASLab's
# scores are measured at, on Scream-P100's Qwen4 engine (GPUs 1 and 2, 140 W, DFlash 2 drafter), a fresh load each:
#   ista-xhigh  ISTA's GSQ-RCO IQ3_XXS file (IQ2_XS experts as Q8_0), the EC_POOLS 16 build
#   q4-xhigh    Unsloth's UD-Q4_K_XL, the serving image and profile
# Up to 32,000 thinking tokens an answer. Stops the serving container (qwen4) and starts it again at the end.
# Output: ~/bench/qwen4-think/.
B=~/p100-strata-fork-trial/bench; R=~/bench/qwen4-think; U=http://127.0.0.1:8080
mkdir -p $R; cd $R
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 60); do [ "$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
arm() { # label image profile
  local L=$1
  docker stop -t 120 qwen4 qwen4-trial >/dev/null 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1; cool 60
  say "$L: load ($2, $3)"
  IMG=$2 /srv/qwen4/qwen4-load.sh $L $3 > load-$L.txt 2>&1
  grep -q '"loaded": tru' load-$L.txt || { docker logs qwen4-trial > server-$L.txt 2>&1; say "$L: LOAD FAILED"; return 1; }
  say "$L: code round"
  OUT_DIR=$R RUNS=1 ONLY=code THINK_CODE=1 EFFORT=xhigh THINK_TOKENS=32000 COOL=74 python3 $B/quality.py $U none $L > quality-$L.txt 2>&1
  docker logs qwen4-trial > server-$L.txt 2>&1; say "$L: done"
}
: > $R/chain.log
arm ista-xhigh local/scream-p100:q35-20e8f0b-pools16 profile-ista-dflash2.json
arm q4-xhigh   local/scream-p100:q35-20e8f0b         profile-dflash2.json
docker rm -f qwen4-trial >/dev/null 2>&1; docker start qwen4 >/dev/null
say "serving started again: CHAIN-DONE"
