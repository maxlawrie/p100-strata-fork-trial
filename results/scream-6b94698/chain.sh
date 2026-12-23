#!/bin/bash
# chain.sh : 23 Dec 2026. Scream-P100 at 6b94698 (23 Dec) against 90f961a (22 Dec): q4e's faster read (k_gemm3) for
# Qwen4-35B-A3B, and engine-mg's faster read and drafter pauses for Muse Glimmer 1.5. GPUs 1 and 2, 140 W, a fresh load
# each, the same configs as on 22 Dec. Builds the Muse image first (it needs the RAM serving holds), so serving (qwen4)
# is stopped for the whole run and started again at the end. Output: ~/bench/scream-1223/.
QOLD=local/scream-p100:q35-90f961a; QNEW=local/scream-p100:q4e-6b94698
MOLD=local/scream-p100:mg-90f961a;  MNEW=local/scream-p100:mg-6b94698
M=/models/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf; DR=/models/dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf
B=~/trial-1222/bench; R=~/bench/scream-1223; U=http://127.0.0.1:8080
mkdir -p $R; cd $R
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 90); do [ "$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
steps() { # label steps...
  local L=$1; shift
  for s in "$@"; do
    say "$L: $s"
    case $s in
      megla)   python3 ~/Scream-P100/bench/bench.py --strata-dir /srv/qwen4/strata-v0.2.9 --url $U --tests fresh,edit,long --out megla-bench-$L.json > megla-bench-$L.txt 2>&1 ;;
      bench)   cool 66; $B/bench.sh $L $U none >/dev/null 2>&1 ;;
      sampled) cool 66; python3 -I $B/sampled.py $U none > sampled-$L.txt 2>&1 ;;
      code1)   cool 66; OUT_DIR=$R RUNS=1 ONLY=code python3 $B/quality.py $U none $L > quality-$L.txt 2>&1 ;;
      needle)  cool 66; OUT_DIR=$R python3 $B/needle.py $U none $L /srv/qwen4/strata-v0.2.9 30:0 250:0 > needle-$L.txt 2>&1 ;;
      needle30) cool 66; OUT_DIR=$R python3 $B/needle.py $U none $L /srv/qwen4/strata-v0.2.9 30:0 > needle-$L.txt 2>&1 ;;
    esac
  done
}
qarm() { # label image steps...
  local L=$1; export IMG=$2; shift 2
  docker rm -f qwen4-trial mg-trial >/dev/null 2>&1; cool 60
  say "$L: load ($IMG), GPU C $(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | tr '\n' ' ')"
  /srv/qwen4/qwen4-load.sh $L p18-q4e-one.json > load-$L.txt 2>&1
  grep -q '"loaded": tru' load-$L.txt || { docker logs qwen4-trial > server-$L.txt 2>&1; say "$L: LOAD FAILED"; return 1; }
  steps $L "$@"; docker logs qwen4-trial > server-$L.txt 2>&1; cp /srv/qwen4/logs/q4e.log q4e-$L.log 2>/dev/null; say "$L: done"
}
marm() { # label image drafter(1/0) steps...
  local L=$1 I=$2 D=$3; shift 3
  docker rm -f qwen4-trial mg-trial >/dev/null 2>&1; cool 60
  say "$L: load ($I, drafter $D), GPU C $(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | tr '\n' ' ')"
  docker run -d --name mg-trial --gpus '"device=1,2"' --network host --memory 58g --memory-swap 58g --ulimit memlock=-1:-1 --shm-size 2g \
    -u $(id -u):$(id -g) -e HOME=/tmp -e MG_EFFORT=low -v /srv/models/muse-glimmer-1.5:/models:ro $I \
    -c "exec bash engine-mg/serve/run_server.sh --model $M $([ $D = 1 ] && echo --drafter $DR) --alias muse-glimmer-1.5 --host 127.0.0.1 --port 8080 -c 262144" >/dev/null
  local ok=0
  for i in $(seq 1 90); do
    curl -s -m 60 $U/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"x","max_tokens":4,"messages":[{"role":"user","content":"Hi"}]}' | grep -q '"choices"' && { ok=1; break; }
    docker inspect -f '{{.State.Running}}' mg-trial 2>/dev/null | grep -q true || break; sleep 5; done
  [ $ok = 1 ] || { docker logs mg-trial > server-$L.txt 2>&1; say "$L: LOAD FAILED"; return 1; }
  steps $L "$@"; docker logs mg-trial > server-$L.txt 2>&1; say "$L: done"
}
: > $R/chain.log
say "power limit: $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
docker stop -t 120 qwen4 >/dev/null 2>&1
say "building $MNEW"
( cd ~/trial-1222/Scream-P100 && docker build -f Dockerfile.mg -t $MNEW . ) > $R/build-mg.log 2>&1 && say "built" || say "MG BUILD FAILED"
qarm q4e-base $QOLD megla bench
qarm q4e-head $QNEW megla bench sampled code1 needle
if docker image inspect $MNEW >/dev/null 2>&1; then
  marm mg-base         $MOLD 1 bench sampled
  marm mg-head         $MNEW 1 bench sampled code1 needle
  marm mg-head-nodraft $MNEW 0 sampled
fi
docker rm -f qwen4-trial mg-trial >/dev/null 2>&1; docker start qwen4 >/dev/null
for i in $(seq 1 30); do curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true' && break; sleep 5; done
say "serving: $(docker ps --filter name=^qwen4$ --format '{{.Status}}') CHAIN-DONE"
