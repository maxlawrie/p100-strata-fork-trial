#!/bin/bash
# chain2.sh : 18 Dec 2026, tickets 5 and 3. Waits for chain1 to finish.
#  5: upstream Strata updated from 0.2.29 to 0.2.33 in /srv/strata-1card, UD-IQ4_XS, 128K, GPU 1 alone (250 W, then 140 W).
#  3: the 9 Dec DFlash 2 hang prompts on the serving build (20e8f0b) and on d1fbd26, drafter on, GPUs 1 and 2, 140 W.
# Serving (qwen4) is stopped for the duration and started again at the end. Output: ~/bench/chain2-1218/.
until grep -q CHAIN-DONE ~/bench/q4e-1218/chain.log; do sleep 30; done
OLD=local/scream-p100:q35-20e8f0b; NEW=local/scream-p100:q35-d1fbd26
B=~/trial-1218/bench; R=~/bench/chain2-1218; mkdir -p $R; cd $R; : > chain.log
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 90); do [ "$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
watts() { sudo -n nvidia-smi -pl $1 >/dev/null; say "power limit $1 W: $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"; }
docker stop -t 120 qwen4 qwen4-trial >/dev/null 2>&1

# ---- ticket 5
SH=/srv/strata-1card/home; S=$SH/.local/bin/strata; U=http://127.0.0.1:8090
HOME=$SH $S --version > version-before.txt 2>&1
for i in 1 2; do HOME=$SH $S update --feed https://github.com/Niko1221/Strata/releases/latest/download --yes > update-$i.txt 2>&1; done
HOME=$SH $S --version > version-after.txt 2>&1; say "strata: $(tr '\n' ' ' < version-before.txt | cut -c1-80) -> $(tr '\n' ' ' < version-after.txt | cut -c1-80)"
one() { # label draft-args steps...
  local L=$1 DR=$2; shift 2; cool 55; local T0=$(date +%s)
  HOME=$SH setsid $S launch --model-path /srv/strata-1card/models/qwen4-35b-a3b --model ud-iq4_xs --family qwen4-35b-a3b \
    --vision off $DR --gpu 1 --context 128k --access local --port 8090 --no-api-key --yes --no-tui > launch-$L.log 2>&1 &
  local h; for i in $(seq 1 120); do h=$(curl -s -m 5 $U/health); echo "$h" | grep -q '"loaded": *true' && break; sleep 5; done
  say "$L loaded after $(( $(date +%s) - T0 )) s: $(echo $h | cut -c1-200); gpu1 $(nvidia-smi -i 1 --query-gpu=memory.used --format=csv,noheader); mem $(free -g | awk 'NR==2{print "used "$3" avail "$7}')"
  if echo "$h" | grep -q '"loaded": *true'; then for s in "$@"; do say "$L: $s"
    case $s in
      bench)   cool 62; $B/bench.sh $L $U none >/dev/null 2>&1 ;;
      hard)    cool 62; CODING_SET=hard ONLY_CODE=1 $B/bench.sh $L $U none >/dev/null 2>&1 ;;
      sustain) cool 55; $B/sustain.sh $L $U none >/dev/null 2>&1; cp ~/bench/sustain-$L*.* . ;;
    esac; done; else say "$L: LOAD FAILED"; fi
  HOME=$SH $S runtime stop >/dev/null 2>&1; pkill -u $USER -f "strata-1card/home"; sleep 8
  cp $SH/.local/state/strata/launch/*engine.log engine-$L.log 2>/dev/null; say "$L: done"
}
watts 250
one s0233-mtp-250     "--mtp on"           bench hard sustain
one s0233-dflash2-250 "--drafting dflash2" bench
watts 140
one s0233-mtp-140     "--mtp on"           bench sustain

# ---- ticket 3
export QK=none
load() { IMG=$2 /srv/qwen4/qwen4-load.sh $1 profile-abl.json > load-$1.txt 2>&1; grep -q '"loaded": tru' load-$1.txt || say "$1: LOAD FAILED"; }
hang() { # label image
  local L=$1 I=$2; docker rm -f qwen4-trial >/dev/null 2>&1; cool 60; say "== $L ($I, profile-abl.json: DFlash 2 on)"; load $L $I
  while read -r cmd; do [ -n "$cmd" ] || continue
    out=$(python3 ~/$cmd 2>&1 | tail -1); say "$L: $cmd -> $out"
    case "$out" in OK*) ;; *) docker logs --tail 40 qwen4-trial > hung-$L-$(date +%H%M%S).txt 2>&1; load $L $I ;; esac
  done
  docker logs qwen4-trial > server-$L.txt 2>&1
}
PROMPTS='
readonce.py 1150 75
readonce.py 800 75
readprose.py 24000 75
readvar.py 1150 10 0 75
readvar.py 800 10 0 75
readvar.py 1300 10 0 75
readonce.py 1150 75
readprose.py 24000 75
readonce.py 950 75
readprose.py 19000 75
'
echo "$PROMPTS" | hang hang-old $OLD
echo "$PROMPTS" | hang hang-new $NEW

docker stop -t 30 qwen4-trial >/dev/null 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1; docker start qwen4 >/dev/null
for i in $(seq 1 60); do curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true' && break; sleep 5; done
say "CHAIN2-DONE serving: $(docker ps --filter name=^qwen4$ --format '{{.Status}}'); limits $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
