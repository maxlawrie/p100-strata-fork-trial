#!/bin/bash
# chain-mg2.sh : 23 Dec 2026. Muse Glimmer 1.5 on engine-mg (90f961a) with its drafter, MG_EFFORT=low, 262,144 context,
# GPUs 1 and 2, 140 W: bench/agent.py twice over (as on 18 Dec for Qwen4), then soak.py for an hour on a fresh load.
# The engine holds one conversation on the cards at a time, so the soak's three conversations take turns.
# Stops serving (qwen4) for the duration and starts it again at the end. Output: ~/bench/mg-1223/.
IMG=local/scream-p100:mg-90f961a; M=/models/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf; DR=/models/dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf
B=~/trial-1222/bench; R=~/bench/mg-1223; U=http://127.0.0.1:8080
mkdir -p $R; cd $R
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 90); do [ "$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
load() { # label
  docker stop -t 120 qwen4 >/dev/null 2>&1; docker rm -f mg-trial >/dev/null 2>&1; cool 60
  say "$1: load, GPU C $(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | tr '\n' ' ')"
  docker run -d --name mg-trial --gpus '"device=1,2"' --network host --memory 58g --memory-swap 58g --ulimit memlock=-1:-1 --shm-size 2g \
    -u $(id -u):$(id -g) -e HOME=/tmp -e MG_EFFORT=low -v /srv/models/muse-glimmer-1.5:/models:ro $IMG \
    -c "exec bash engine-mg/serve/run_server.sh --model $M --drafter $DR --alias muse-glimmer-1.5 --host 127.0.0.1 --port 8080 -c 262144" >/dev/null
  for i in $(seq 1 90); do
    curl -s -m 60 $U/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"x","max_tokens":4,"messages":[{"role":"user","content":"Hi"}]}' | grep -q '"choices"' && return 0
    docker inspect -f '{{.State.Running}}' mg-trial 2>/dev/null | grep -q true || break; sleep 5; done
  docker logs mg-trial > server-$1.txt 2>&1; say "$1: LOAD FAILED"; return 1
}
gpulog() { nvidia-smi --query-gpu=timestamp,index,temperature.gpu,power.draw,clocks_throttle_reasons.active --format=csv,noheader -l 5 > $1 & G=$!; }
: > $R/chain.log
say "power limit: $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
if load agent; then
  say "agent: start"; gpulog gpu-agent.log
  OUT_DIR=$R RUNS=2 python3 $B/agent.py $U none mg > agent-mg.txt 2>&1; kill $G 2>/dev/null
  docker logs mg-trial > server-agent.txt 2>&1; say "agent: done: $(tail -1 agent-mg.txt | cut -c1-160)"
fi
if load soak; then
  say "soak: start"; cool 62; gpulog gpu-soak.log
  python3 $B/soak.py $U none 60 $R/soak-mg.jsonl > soak-mg.txt 2>&1; kill $G 2>/dev/null
  docker logs mg-trial > server-soak.txt 2>&1; say "soak: done: $(tail -1 soak-mg.txt | cut -c1-160)"
fi
docker rm -f mg-trial >/dev/null 2>&1; docker start qwen4 >/dev/null
for i in $(seq 1 30); do curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true' && break; sleep 5; done
say "serving: $(docker ps --filter name=^qwen4$ --format '{{.Status}}') CHAIN-DONE"
