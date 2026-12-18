#!/bin/bash
# chain4.sh : 18 Dec 2026, 140 W throughout, GPUs 1 and 2 (the search models on GPU 0 stay up).
#  3/1: strata-split-2 at d1fbd26 with the DFlash 2 drafter on: speed, the hard set, a 20-minute soak.
#  5:   Strata 0.2.33 on one P100 with DFlash 2 (the 250 W run was cut short by the temperature guard).
#  9:   Scream-P100 engine-inkling2 at d1fbd26: Inkling-2-Mini on two cards (128K) and on one (32K).
#  11:  Nanbeige4.3-3B on Kmic-68/llama.cpp p100-moe a85436b, one card, 128K, Q6_K and Q4_K_M.
# Serving (qwen4) is stopped for the duration and started again at the end. Output: ~/bench/chain4-1218/.
B=~/trial-1218/bench; R=~/bench/chain4-1218; mkdir -p $R; cd $R; : > chain.log; export QK=none
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 90); do [ "$(nvidia-smi -i 1,2 --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
watts() { sudo -n nvidia-smi -pl $1 >/dev/null; say "power limit $1 W: $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"; }
steps() { # label url steps...
  local L=$1 U=$2; shift 2; for s in "$@"; do say "$L: $s"
    case $s in
      megla)   python3 ~/Scream-P100/bench/bench.py --strata-dir /srv/qwen4/strata-v0.2.9 --url $U --tests fresh,edit,long --out megla-bench-$L.json > megla-bench-$L.txt 2>&1 ;;
      bench)   cool 62; $B/bench.sh $L $U none >/dev/null 2>&1 ;;
      code1)   cool 62; OUT_DIR=$R RUNS=1 ONLY=code python3 $B/quality.py $U none $L > quality-$L.txt 2>&1; say "$L: $(grep 'code total' quality-$L.txt | cut -c1-120)" ;;
      soak20)  cool 60; python3 $B/soak.py $U none 20 soak-$L.jsonl > soak-$L.txt 2>&1; say "$L: $(tail -1 soak-$L.txt | cut -c1-160)" ;;
      sustain) cool 55; $B/sustain.sh $L $U none >/dev/null 2>&1; cp ~/bench/sustain-$L*.* . ;;
    esac; done
}
docker stop -t 120 qwen4 qwen4-trial >/dev/null 2>&1; watts 140

# ---- tickets 3 and 1: the 17 Dec build with the drafter on
L=new-dflash2-140; docker rm -f qwen4-trial >/dev/null 2>&1; cool 60; say "$L: load (d1fbd26, profile-abl.json)"
IMG=local/scream-p100:q35-d1fbd26 /srv/qwen4/qwen4-load.sh $L profile-abl.json > load-$L.txt 2>&1
if grep -q '"loaded": tru' load-$L.txt; then steps $L http://127.0.0.1:8080 megla bench code1 soak20; else say "$L: LOAD FAILED"; fi
docker logs qwen4-trial > server-$L.txt 2>&1; docker stop -t 30 qwen4-trial >/dev/null 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1

# ---- ticket 5: Strata 0.2.33, one card, DFlash 2
SH=/srv/strata-1card/home; S=$SH/.local/bin/strata; U=http://127.0.0.1:8090; L=s0233-dflash2-140; cool 55; T0=$(date +%s)
HOME=$SH setsid $S launch --model-path /srv/strata-1card/models/qwen4-35b-a3b --model ud-iq4_xs --family qwen4-35b-a3b \
  --vision off --drafting dflash2 --gpu 1 --context 128k --access local --port 8090 --no-api-key --yes --no-tui > launch-$L.log 2>&1 &
for i in $(seq 1 120); do h=$(curl -s -m 5 $U/health); echo "$h" | grep -q '"loaded": *true' && break; sleep 5; done
say "$L loaded after $(( $(date +%s) - T0 )) s: $(echo $h | cut -c1-200)"
if echo "$h" | grep -q '"loaded": *true'; then steps $L $U bench sustain; else say "$L: LOAD FAILED"; fi
HOME=$SH $S runtime stop >/dev/null 2>&1; pkill -u $USER -f "strata-1card/home"; sleep 8
cp $SH/.local/state/strata/launch/*engine.log engine-$L.log 2>/dev/null; say "$L: done"

# ---- containers on host network
box() { # label name port wait-s docker-args... -- steps...   (the container must answer /health or /v1/models when ready)
  local L=$1 N=$2 P=$3 W=$4; shift 4; local A=(); while [ "$1" != -- ]; do A+=("$1"); shift; done; shift
  docker rm -f $N >/dev/null 2>&1; cool 55; local T0=$(date +%s) U=http://127.0.0.1:$P ok=
  docker run -d --name $N --network host --ulimit memlock=-1:-1 "${A[@]}" > run-$L.txt 2>&1
  for i in $(seq 1 $((W/5))); do { curl -sf -m 5 -o /dev/null $U/health || curl -sf -m 5 -o /dev/null $U/v1/models; } && { ok=1; break; }
    docker inspect -f '{{.State.Running}}' $N 2>/dev/null | grep -q true || break; sleep 5; done
  say "$L ready=${ok:-no} after $(( $(date +%s) - T0 )) s; gpu MiB $(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | tr '\n' ' '); mem $(free -g | awk 'NR==2{print "used "$3" avail "$7}')"
  [ -n "$ok" ] && steps $L $U "$@" || say "$L: LOAD FAILED"
  docker logs $N > server-$L.txt 2>&1; docker stop -t 20 $N >/dev/null 2>&1; docker rm -f $N >/dev/null 2>&1; say "$L: done"
}
ID="-u $(id -u):$(id -g)"

# ---- ticket 9: Inkling-2-Mini
INK=local/scream-p100:ink2-d1fbd26
box ink2-2card-128k ink-trial 8095 300 --gpus '"device=1,2"' $ID -e HOME=/data -v /srv/inkling2:/data $INK engine-inkling2/run.sh /data 131072 8095 -- megla bench code1 sustain
box ink2-1card-32k  ink-trial 8095 300 --gpus '"device=1"' $ID -e HOME=/data -e INK2_CARDS=1 -v /srv/inkling2:/data $INK engine-inkling2/run.sh /data 32768 8095 -- megla bench code1

# ---- ticket 11: Nanbeige4.3-3B
NB="-ngl 99 -np 1 -c 131072 -fa on -ctk q8_0 -ctv q4_0 -b 2048 -ub 1024 --fit off --cache-ram 0 --jinja --host 127.0.0.1 --port 8096"
box nanbeige-q6k  nb-trial 8096 240 --gpus '"device=1"' -v /srv/nanbeige:/m:ro local/llama-p100-moe:a85436b -m /m/Nanbeige4.3-3B-Q6_K.gguf $NB -- bench code1 sustain
box nanbeige-q4km nb-trial 8096 240 --gpus '"device=1"' -v /srv/nanbeige:/m:ro local/llama-p100-moe:a85436b -m /m/Nanbeige4.3-3B-Q4_K_M.gguf $NB -- bench code1

docker start qwen4 >/dev/null
for i in $(seq 1 60); do curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true' && break; sleep 5; done
say "CHAIN4-DONE serving: $(docker ps --filter name=^qwen4$ --format '{{.Status}}'); limits $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
