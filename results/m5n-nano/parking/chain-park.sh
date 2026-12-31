#!/bin/bash
# chain-park.sh : 24 Dec 2026. engine-m5n with conversation parking (parking.patch): build, the matching check (match.py: greedy replies
# with parking off and one conversation after another, against parking on and the conversations taking turns, every restored byte read
# back and compared), then, only if all replies are the same, soak.py for an hour as in ../agent-soak. GPUs 1 and 2, effort low, 256k.
# Serving (qwen4) is stopped for the duration and started again on any exit. Output: ~/bench/m5n-park-1224/.
IMG=local/scream-p100:m5n-park; F=NemoChonk-Nano-95B-A7B-Preview-MXFP4.gguf
T=~/trial-1224; B=~/trial-1222/bench; R=~/bench/m5n-park-1224; U=http://127.0.0.1:8090
mkdir -p $R; cd $R; L=chain.log; : > $L; W=; G=
say() { echo "$(date +%T) $*" >> $R/chain.log; }
temps() { nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | tr '\n' ' '; }
cool() { for i in $(seq 1 90); do [ "$(nvidia-smi -i 1,2 --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
gone() { for i in $(seq 1 30); do docker rm -f m5n-trial >/dev/null 2>&1; docker container inspect m5n-trial >/dev/null 2>&1 || return 0; sleep 3; done; say 'old container will not go'; return 1; }
finish() {
  kill $W $G 2>/dev/null; gone; docker start qwen4 >/dev/null
  for i in $(seq 1 40); do curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true' && break; sleep 5; done
  say "serving: $(docker ps --filter name=^qwen4$ --format '{{.Status}}') CHAIN-DONE"
}
trap finish EXIT; trap 'exit 1' INT TERM
load() { # label
  gone || return 1; cool 60; say "$1: load, GPU C $(temps)"
  docker run -d --name m5n-trial --gpus '"device=1,2"' --network host --memory 57g --memory-swap 57g --ulimit memlock=-1:-1 --shm-size 2g \
    -u $(id -u):$(id -g) -e HOME=/tmp -e M5N_EFFORT=low $2 -v /srv/models/mistral5-nano:/models:ro $IMG \
    -c "exec bash engine-m5n/serve/run_server.sh --model /models/$F --alias mistral5-nano --host 127.0.0.1 --port 8090 -c 256k" >/dev/null
  for i in $(seq 1 90); do
    curl -s -m 60 $U/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"x","max_tokens":4,"messages":[{"role":"user","content":"Hi"}]}' | grep -q '"choices"' && return 0
    docker inspect -f '{{.State.Running}}' m5n-trial 2>/dev/null | grep -q true || break; sleep 5; done
  docker logs m5n-trial > server-$1.txt 2>&1; say "$1: LOAD FAILED"; return 1
}
gpulog() { nvidia-smi --query-gpu=timestamp,index,temperature.gpu,power.draw,clocks_throttle_reasons.active --format=csv,noheader -l 5 > $1 & G=$!; }
say "power limit $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
docker stop -t 120 qwen4 >/dev/null 2>&1
( while sleep 1; do A=$(awk '/^MemAvailable:/{print int($2/1024)}' /proc/meminfo); [ $A -lt 1200 ] && { say "RAM LOW ($A MB), engine stopped"; docker kill m5n-trial; }
  [ $((++n % 30)) = 0 ] && echo "$(date +%T) $A" >> ram.log; done ) >/dev/null 2>&1 & W=$!
say "build"; docker build -f $T/Dockerfile.park -t $IMG $T/Scream-P100-park > build.log 2>&1 || { say "BUILD FAILED"; exit 1; }; say "built"
gpulog gpu-match.log; GM=$G
for m in cont inter; do
  [ $m = cont ] && E="-e M5N_PARK_MIB=0" || E="-e M5N_PARK_MIB=4096 -e M5N_PARK_CHECK=1"
  load $m "$E" || exit 1
  say "match $m"; python3 -I $T/match.py $U /srv/qwen4/strata-v0.2.9 $m $R/match-$m.json > match-$m.txt 2>&1 || { docker logs m5n-trial > server-$m.txt 2>&1; say "MATCH RUN FAILED ($m)"; exit 1; }
  docker logs m5n-trial > server-$m.txt 2>&1
done
kill $GM 2>/dev/null
python3 -I $T/match.py --compare match-cont.json match-inter.json > match.txt 2>&1; ok=$?; say "$(tail -1 match.txt)"
[ $ok = 0 ] || { say "NOT THE SAME, no soak"; exit 1; }
if load soak "-e M5N_PARK_MIB=4096"; then
  say "soak: start"; cool 62; gpulog gpu-soak.log
  python3 $B/soak.py $U none 60 $R/soak-nano.jsonl > soak-nano.txt 2>&1; kill $G 2>/dev/null
  docker logs m5n-trial > server-soak.txt 2>&1; say "soak: done: $(tail -1 soak-nano.txt | cut -c1-160)"
fi
