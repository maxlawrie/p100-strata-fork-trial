#!/bin/bash
# qwen4-ista.sh : 8 Dec 2026, ISTA-DASLab's GSQ-RCO IQ3_XXS file of Qwen4-35B-A3B (its nine IQ2_XS expert tensors written
# again as Q8_0 by ista-iq2xs-to-q8.py) on Scream-P100's Qwen4 engine, GPUs 1 and 2, 140 W, with the DFlash 2 drafter:
# the steps of qwen4-chain.sh's dflash2-140 arm (the serving config, measured 7 Dec), then two planted-code reads.
# Stops the serving container (qwen4) for the duration and starts it again at the end, whatever happened.
# Output: ~/bench/qwen4-ista/.
B=~/p100-strata-fork-trial/bench; R=~/bench/qwen4-ista; U=http://127.0.0.1:8080; L=ista-dflash2-140; CFG=profile-ista-dflash2.json
# The engine is 20e8f0b with EC_POOLS (engine/src/model.hpp) 16 instead of 4: this file's layers have 13 pairs of expert sizes.
export IMG=${IMG:-local/scream-p100:q35-20e8f0b-pools16}
mkdir -p $R; cd $R
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 60); do [ "$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
back() { docker logs qwen4-trial > server-$L.txt 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1; docker start qwen4 >/dev/null; say "serving started again: $1"; }
: > $R/chain.log
docker stop -t 120 qwen4 qwen4-trial >/dev/null 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1
cool 60
say "$L: load ($CFG), GPU C $(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | tr '\n' ' ')"
/srv/qwen4/qwen4-load.sh $L $CFG > load-$L.txt 2>&1
grep -q '"loaded": tru' load-$L.txt || { back "LOAD FAILED"; exit 1; }
[ "$1" = load-only ] && { back "load only"; exit 0; }
say "$L: megla";  python3 ~/Scream-P100/bench/bench.py --strata-dir /srv/qwen4/strata-v0.2.9 --url $U --tests fresh,edit,long --out megla-bench-$L.json > megla-bench-$L.txt 2>&1
say "$L: bench";  $B/bench.sh $L $U none >/dev/null 2>&1
say "$L: code1";  OUT_DIR=$R RUNS=1 ONLY=code python3 $B/quality.py $U none $L > quality-$L.txt 2>&1
say "$L: needle"; OUT_DIR=$R python3 $B/needle.py $U none $L /srv/qwen4/strata-v0.2.9 30:0 250:0 > needle-$L.txt 2>&1
back "CHAIN-DONE"
