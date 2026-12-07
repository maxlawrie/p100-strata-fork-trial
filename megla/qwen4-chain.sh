#!/bin/bash
# qwen4-chain.sh : the 7 Dec 2026 follow-up arms on Scream-P100's Qwen4 engine, one fresh load each (GPUs 1 and 2):
#   dflash2-140  the DFlash 2 drafter (profile-dflash2.json), 140 W: author's bench, bench.sh, one coding round
#   base-140     the profile as setup.sh wrote it, 140 W: author's bench, bench.sh, 12 minutes of stories
#   base-175     the same at 175 W a card
# Stops the serving container (qwen4) for the duration and starts it again at the end, with the limit back at 140 W.
# Output: ~/bench/qwen4/ (megla-bench-<arm>.txt, out/<arm>.txt, quality-<arm>.*) and ~/bench/sustain-<arm>.txt.
B=~/p100-strata-fork-trial/bench; R=~/bench/qwen4; U=http://127.0.0.1:8080
mkdir -p $R; cd $R
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 60); do [ "$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
arm() { # label profile watts steps...
  local L=$1 CFG=$2 PL=$3; shift 3
  docker stop -t 120 qwen4 qwen4-trial >/dev/null 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1
  sudo -n nvidia-smi -i 1,2 -pl $PL >/dev/null; cool 60
  say "$L: load ($CFG, $PL W), GPU C $(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | tr '\n' ' ')"
  /srv/qwen4/qwen4-load.sh $L $CFG > load-$L.txt 2>&1
  grep -q '"loaded": tru' load-$L.txt || { docker logs qwen4-trial > server-$L.txt 2>&1; say "$L: LOAD FAILED"; return 1; }
  for s in "$@"; do
    say "$L: $s"
    case $s in
      megla)   python3 ~/Scream-P100/bench/bench.py --strata-dir /srv/qwen4/strata-v0.2.9 --url $U --tests fresh,edit,long --out megla-bench-$L.json > megla-bench-$L.txt 2>&1 ;;
      bench)   $B/bench.sh $L $U none >/dev/null 2>&1 ;;
      code1)   OUT_DIR=$R RUNS=1 ONLY=code python3 $B/quality.py $U none $L > quality-$L.txt 2>&1 ;;
      sustain) cool 62; STOP_C=84 $B/sustain.sh $L $U none >/dev/null 2>&1; cp ~/bench/sustain-$L.txt ~/bench/sustain-$L-gpu.log $R/ ;;
    esac
  done
  docker logs qwen4-trial > server-$L.txt 2>&1; say "$L: done"
}
: > $R/chain.log
arm dflash2-140 profile-dflash2.json 140 megla bench code1
arm base-140    profile.json         140 megla bench sustain
arm base-175    profile.json         175 megla bench sustain
docker rm -f qwen4-trial >/dev/null 2>&1; sudo -n nvidia-smi -i 1,2 -pl 140 >/dev/null; docker start qwen4 >/dev/null
say "CHAIN-DONE, limit $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
