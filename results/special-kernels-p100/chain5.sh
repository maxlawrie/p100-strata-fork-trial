#!/bin/bash
# chain5.sh : 18 Dec 2026, 140 W, GPUs 1 and 2 (the search models on GPU 0 stay up). Tickets 7 and 10.
# Waits for the Special-Kernels file preparation. Serving (qwen4) is stopped for the run and started again at the end.
until grep -q "PREP-EXIT" /srv/sk/prep.log; do sleep 30; done
B=~/trial-1218/bench; R=~/bench/chain5-1218; mkdir -p $R; cd $R; : > chain.log; export QK=none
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

# ---- ticket 7: P100-Strata-Special-Kernels (patched Strata v0.2.25, UD-Q4_K_XL, DFlash 2, one card)
box sk-q4-dflash2 sk-trial 8097 420 --gpus '"device=1"' $ID -e HOME=/tmp -v /srv/sk/data:/data -v /srv/qwen4/models:/srv/qwen4/models:ro local/p100-special-kernels:qwen4 /data/start_qwen4_q4.sh 8097 -- megla bench code1 sustain

# ---- ticket 10: Sage-A1.5 Q4_K_M on ptown99's llama.cpp patches (0001-0037), with and without the Sage branch patch
SG="--model /m/Sage-A1.5.i1-Q4_K_M.gguf --alias sage-a1.5 --fit off --load-mode none --host 127.0.0.1 --port 8098 -sm layer -ts 0.9,1 -ngl 999 -fa on -c 131072 -ctk q8_0 -ctv q8_0 -np 1 -b 4096 -ub 512 --cache-ram 0 --jinja --reasoning-format deepseek --spec-type ngram-mod --spec-ngram-mod-n-match 12 --spec-ngram-mod-n-max 2 --spec-ngram-mod-n-min 1 --threads 4 --threads-batch 4"
EV="-e CUDA_DEVICE_ORDER=PCI_BUS_ID -e GGML_CUDA_GRAPHS_PRE_VOLTA=1 -e GGML_CUDA_P60_MMVQ=1 -e GGML_CUDA_P60_MEGA=1"
box sage-fused sage-trial 8098 300 --gpus '"device=1,2"' $EV -v /srv/ptown:/m:ro local/ptown-p100:sage -c "LD_LIBRARY_PATH=/opt/llama-sage/build/bin exec /opt/llama-sage/build/bin/llama-server $SG" -- bench code1 sustain
box sage-base  sage-trial 8098 300 --gpus '"device=1,2"' $EV -v /srv/ptown:/m:ro local/ptown-p100:sage -c "LD_LIBRARY_PATH=/opt/llama-base/build/bin exec /opt/llama-base/build/bin/llama-server $SG" -- bench

docker start qwen4 >/dev/null
for i in $(seq 1 60); do curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true' && break; sleep 5; done
say "CHAIN5-DONE serving: $(docker ps --filter name=^qwen4$ --format '{{.Status}}'); limits $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
