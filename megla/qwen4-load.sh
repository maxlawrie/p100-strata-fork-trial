#!/bin/bash
# qwen4-load.sh [label] [profile.json] : stop serving, start Scream-P100's Qwen4-35B-A3B engine (strata-split-2,
# build-q35) on cards 1 and 2 under a 58 GB cap as the container qwen4-trial, wait for it. Data folder /srv/qwen4
# (setup.sh's profile.json, or another run config there). On 127.0.0.1 with no API key, for the benchmarks.
# Back to serving:  docker rm -f qwen4-trial && docker start qwen4
IMG=${IMG:-local/scream-p100:q35-20e8f0b}; L=${1:-load}; CFG=${2:-profile.json}; D=/srv/qwen4
docker stop -t 120 strata qwen4 >/dev/null 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1; sleep 3
docker run -d --name qwen4-trial --gpus '"device=1,2"' --network host --memory 58g --memory-swap 58g --ulimit memlock=-1:-1 \
  --shm-size 2g -u $(id -u):$(id -g) -e HOME=/data -v $D:/data $IMG \
  -c "export LD_LIBRARY_PATH=/usr/local/cuda/lib64; exec bash run.sh /data --config /data/$CFG --port 8080 --host 127.0.0.1" >/dev/null
( while docker inspect -f '{{.State.Running}}' qwen4-trial 2>/dev/null | grep -q true; do
    echo "$(date +%T) $(free -m | awk 'NR==2{print "used " $3 " avail " $7}') $(docker stats --no-stream --format '{{.MemUsage}}' qwen4-trial 2>/dev/null) gpu $(nvidia-smi --query-gpu=memory.used,temperature.gpu --format=csv,noheader,nounits | tr '\n' ' ')"
    sleep 10; done > $D/logs/mem-watch-$L.log 2>&1 & )
T0=$(date +%s)
for i in $(seq 1 60); do h=$(curl -s -m 5 http://127.0.0.1:8080/health); echo "$h" | grep -q '"loaded": *true' && break
  docker inspect -f '{{.State.Running}}' qwen4-trial 2>/dev/null | grep -q true || break; sleep 10; done
echo "$(date +%T) after $(( $(date +%s) - T0 )) s"; echo "health: $h" | cut -c1-200
docker ps -a --filter name=qwen4-trial --format '{{.Names}} {{.Status}}'
sort -t' ' -k3 -n $D/logs/mem-watch-$L.log | tail -1; tail -1 $D/logs/mem-watch-$L.log
docker logs qwen4-trial 2>&1 | grep -iE 'failed|error|ready|arena|experts|slots|context|positions|kv|dflash' | tail -20 | cut -c1-230
