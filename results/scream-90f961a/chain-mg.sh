#!/bin/bash
# chain-mg.sh : 22 Dec 2026. Meta's Muse Glimmer 1.5 30B (INT4 as Q4_K) on Scream-P100's engine-mg at 90f961a, GPUs 1 and 2,
# 140 W, 262,144 context, through the engine's own server (image local/scream-p100:mg-90f961a, Dockerfile.mg).
# The server cannot turn reasoning off (lowest: low), so the speed arms run at MG_EFFORT=low and the hard tasks also at high.
# Stops serving (qwen4) for the duration and starts it again at the end. Output: ~/bench/mg-1222/.
IMG=local/scream-p100:mg-90f961a; M=/models/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf; DR=/models/dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf
B=~/trial-1222/bench; R=~/bench/mg-1222; U=http://127.0.0.1:8080
mkdir -p $R; cd $R
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 90); do [ "$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
arm() { # label effort drafter(1/0) steps...
  local L=$1 E=$2 D=$3; shift 3
  docker stop -t 120 qwen4 >/dev/null 2>&1; docker rm -f mg-trial >/dev/null 2>&1; cool 60
  say "$L: load (effort $E, drafter $D), GPU C $(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | tr '\n' ' ')"
  docker run -d --name mg-trial --gpus '"device=1,2"' --network host --memory 58g --memory-swap 58g --ulimit memlock=-1:-1 --shm-size 2g \
    -u $(id -u):$(id -g) -e HOME=/tmp -e MG_EFFORT=$E -v /srv/models/muse-glimmer-1.5:/models:ro $IMG \
    -c "exec bash engine-mg/serve/run_server.sh --model $M $([ $D = 1 ] && echo --drafter $DR) --alias muse-glimmer-1.5 --host 127.0.0.1 --port 8080 -c 262144" >/dev/null
  local T0=$(date +%s) ok=0
  for i in $(seq 1 90); do
    curl -s -m 60 $U/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"x","max_tokens":4,"messages":[{"role":"user","content":"Hi"}]}' | grep -q '"choices"' && { ok=1; break; }
    docker inspect -f '{{.State.Running}}' mg-trial 2>/dev/null | grep -q true || break; sleep 5; done
  { echo "ready=$ok after $(( $(date +%s) - T0 )) s"; curl -s -m 5 $U/health; echo; nvidia-smi --query-gpu=index,memory.used --format=csv,noheader; free -g | sed -n 2p; } > load-$L.txt 2>&1
  [ $ok = 1 ] || { docker logs mg-trial > server-$L.txt 2>&1; say "$L: LOAD FAILED"; return 1; }
  for s in "$@"; do
    say "$L: $s"
    case $s in
      bench)    cool 66; $B/bench.sh $L $U none >/dev/null 2>&1 ;;
      sampled)  cool 66; python3 -I $B/sampled.py $U none > sampled-$L.txt 2>&1 ;;
      code1)    cool 66; OUT_DIR=$R RUNS=1 ONLY=code python3 $B/quality.py $U none $L > quality-$L.txt 2>&1 ;;
      code1hi)  cool 66; OUT_DIR=$R RUNS=1 ONLY=code THINK_CODE=1 EFFORT=high timeout 3000 python3 $B/quality.py $U none $L > quality-$L.txt 2>&1 ;;
      needle)   cool 66; OUT_DIR=$R python3 $B/needle.py $U none $L /srv/qwen4/strata-v0.2.9 30:0 250:0 > needle-$L.txt 2>&1 ;;
      chat)     docker exec mg-trial /opt/py/bin/python engine-mg/serve/test_chat.py $U > chat-$L.txt 2>&1 ;;
    esac
  done
  docker logs mg-trial > server-$L.txt 2>&1; say "$L: done"
}
: > $R/chain.log
say "power limit: $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
arm mg-draft-low    low  1  chat bench sampled needle code1
arm mg-nodraft-low  low  0  sampled
arm mg-draft-high   high 1  sampled code1hi
docker rm -f mg-trial >/dev/null 2>&1; docker start qwen4 >/dev/null
for i in $(seq 1 30); do curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true' && break; sleep 5; done
say "serving: $(docker ps --filter name=^qwen4$ --format '{{.Status}}') CHAIN-DONE"
