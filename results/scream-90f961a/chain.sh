#!/bin/bash
# chain.sh : 22 Dec 2026. Scream-P100 at 90f961a (22 Dec) against d1fbd26 (17 Dec), Qwen4-35B-A3B UD-Q4_K_XL (the serving file),
# GPUs 1 and 2, a fresh load each, the 18 Dec profiles (p18-*.json in /srv/qwen4; upstream's templates have not changed).
# 140 W; the several-conversation arm at 250 W as on 18 Dec. Stops serving (qwen4) for the duration and starts it again
# at the end. bench.py is the 20e8f0b copy for every arm, as on 18 Dec. Output: ~/bench/q4e-1222/.
OLD=local/scream-p100:q35-d1fbd26; NEW=local/scream-p100:q35-90f961a
B=~/trial-1222/bench; R=~/bench/q4e-1222; U=http://127.0.0.1:8080
mkdir -p $R; cd $R
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 90); do [ "$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
watts() { sudo -n nvidia-smi -pl $1 >/dev/null; say "power limit $1 W: $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"; }
arm() { # label image profile steps...
  local L=$1; export IMG=$2; local CFG=$3; shift 3
  docker stop -t 120 qwen4 qwen4-trial >/dev/null 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1; cool 60
  say "$L: load ($IMG, $CFG), GPU C $(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | tr '\n' ' ')"
  /srv/qwen4/qwen4-load.sh $L $CFG > load-$L.txt 2>&1
  grep -q '"loaded": tru' load-$L.txt || { docker logs qwen4-trial > server-$L.txt 2>&1; cp /srv/qwen4/logs/q4e.log q4e-$L.log 2>/dev/null; say "$L: LOAD FAILED"; return 1; }
  for s in "$@"; do
    say "$L: $s"
    case $s in
      megla)   python3 ~/Scream-P100/bench/bench.py --strata-dir /srv/qwen4/strata-v0.2.9 --url $U --tests fresh,edit,long --out megla-bench-$L.json > megla-bench-$L.txt 2>&1 ;;
      bench)   cool 66; $B/bench.sh $L $U none >/dev/null 2>&1 ;;
      sampled) cool 66; python3 -I $B/sampled.py $U none > sampled-$L.txt 2>&1 ;;
      code1)   cool 66; OUT_DIR=$R RUNS=1 ONLY=code python3 $B/quality.py $U none $L > quality-$L.txt 2>&1 ;;
      needle)  cool 66; OUT_DIR=$R python3 $B/needle.py $U none $L /srv/qwen4/strata-v0.2.9 30:0 250:0 > needle-$L.txt 2>&1 ;;
      conc16)  { for n in 1 2 3 4; do cool 70; python3 $B/conc.py $U $n 0 400; done
                 echo "--- 10K prompts"; cool 70; python3 $B/conc.py $U 3 10000 300
                 echo "--- one 42K read beside two writers"; cool 70; python3 $B/conc.py $U 3 0 1200 & sleep 1; python3 $B/conc.py $U 1 42000 300; wait; } > conc-$L.txt 2>&1 ;;
    esac
  done
  docker logs qwen4-trial > server-$L.txt 2>&1; cp /srv/qwen4/logs/q4e.log q4e-$L.log 2>/dev/null; say "$L: done"
}
: > $R/chain.log
W0=$(nvidia-smi --query-gpu=power.limit --format=csv,noheader,nounits -i 1 | cut -d. -f1)
watts 140
arm base-q4e-one  $OLD p18-q4e-one.json        megla bench sampled
arm head-q4e-one  $NEW p18-q4e-one.json        megla bench sampled code1 needle
arm head-q4e-four $NEW p18-q4e-four.json       megla sampled
arm head-split    $NEW p18-split-nodraft.json  megla sampled
watts 250
arm head-q4e-16k  $NEW p18-q4e-16k.json        conc16
watts $W0
docker rm -f qwen4-trial >/dev/null 2>&1; docker start qwen4 >/dev/null
for i in $(seq 1 30); do curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true' && break; sleep 5; done
say "serving: $(docker ps --filter name=^qwen4$ --format '{{.Status}}') CHAIN-DONE"
