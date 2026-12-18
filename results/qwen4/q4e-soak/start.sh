#!/bin/bash
# q4e (3 slots: 768k + 2 x 16k) in place of the serving engine, on the usual port with the usual key, GPUs 1 and 2.
# Back to serving: docker rm -f qwen4-trial && docker start qwen4
D=/srv/qwen4
docker stop -t 120 qwen4 >/dev/null 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1; sleep 3
docker run -d --name qwen4-trial --gpus "\"device=1,2\"" --network host --memory 58g --memory-swap 58g --ulimit memlock=-1:-1 \
  --shm-size 2g -u 1000:1000 -e HOME=/data --env-file .env -v $D:/data local/scream-p100:q35-20e8f0b \
  -c "export LD_LIBRARY_PATH=/usr/local/cuda/lib64; exec bash run.sh /data --config /data/profile-q4e-slot16k.json --port 8080 --host 0.0.0.0" >/dev/null
for i in $(seq 1 60); do h=$(curl -s -m 5 http://127.0.0.1:8080/health); echo "$h" | grep -q "\"loaded\": *true" && break
  docker inspect -f "{{.State.Running}}" qwen4-trial 2>/dev/null | grep -q true || break; sleep 10; done
date +%T; echo "$h" | cut -c1-200; docker ps -a --filter name=qwen4-trial --format "{{.Names}} {{.Status}}"
grep -iE "slots|K/V|error|failed" $D/logs/q4e.log | tail -8 | cut -c1-220
