#!/bin/bash
# chain-think.sh : 23 Dec 2026. Qwen4-35B-A3B on q4e at 90f961a with thinking ON over the 21 hard coding tasks, to set
# beside Muse Glimmer 1.5 (which cannot turn reasoning off). One load, 140 W, GPUs 1 and 2; reasoning_effort low, then
# the template's default (none sent). 16,000 extra tokens an answer, as for Muse. Stops serving for the duration.
export IMG=local/scream-p100:q35-90f961a
B=~/trial-1222/bench; R=~/bench/q4e-1223-think; U=http://127.0.0.1:8080
mkdir -p $R; cd $R
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 90); do [ "$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
: > $R/chain.log
say "power limit: $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
docker stop -t 120 qwen4 >/dev/null 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1; cool 60
/srv/qwen4/qwen4-load.sh think p18-q4e-one.json > load-think.txt 2>&1
if grep -q '"loaded": tru' load-think.txt; then
  say "think-low"; cool 66; OUT_DIR=$R RUNS=1 ONLY=code THINK_CODE=1 EFFORT=low timeout 3600 python3 $B/quality.py $U none q4e-think-low > quality-q4e-think-low.txt 2>&1
  say "think-default"; cool 66; OUT_DIR=$R RUNS=1 ONLY=code THINK_CODE=1 timeout 3600 python3 $B/quality.py $U none q4e-think-default > quality-q4e-think-default.txt 2>&1
  docker logs qwen4-trial > server-think.txt 2>&1
else say "LOAD FAILED"; docker logs qwen4-trial > server-think.txt 2>&1; fi
docker rm -f qwen4-trial >/dev/null 2>&1; docker start qwen4 >/dev/null
for i in $(seq 1 30); do curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true' && break; sleep 5; done
say "serving: $(docker ps --filter name=^qwen4$ --format '{{.Status}}') CHAIN-DONE"
