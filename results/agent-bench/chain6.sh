#!/bin/bash
# chain6.sh : 18 Dec 2026, ticket 13. bench/agent.py, two runs, on five setups at 140 W. GPUs 1 and 2; the search
# models on GPU 0 stay up. Serving (qwen4) is stopped for the run and started again at the end. Output: ~/bench/agent-1218/.
B=~/trial-1218/bench; R=~/bench/agent-1218; mkdir -p $R; cd $R; export QK=none
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 90); do [ "$(nvidia-smi -i 1,2 --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
agent() { # label url
  cool 60; rm -f agent-$1.jsonl; nvidia-smi --query-gpu=index,temperature.gpu,power.draw --format=csv,noheader -l 5 > gpu-$1.log 2>&1 & local mon=$!
  OUT_DIR=$R RUNS=2 python3 $B/agent.py $2 none $1 > agent-$1.txt 2>&1; kill $mon 2>/dev/null
  say "$1: $(tail -1 agent-$1.txt | cut -c1-120); max C $(awk -F', ' '{if($2+0>m)m=$2+0} END{print m}' gpu-$1.log)"
}
docker stop -t 120 qwen4 qwen4-trial >/dev/null 2>&1; sudo -n nvidia-smi -pl 140 >/dev/null; say "power limit: $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
scream() { # label image profile
  docker rm -f qwen4-trial >/dev/null 2>&1; cool 60; say "$1: load ($2, $3)"
  IMG=$2 /srv/qwen4/qwen4-load.sh $1 $3 > load-$1.txt 2>&1
  if grep -q '"loaded": tru' load-$1.txt; then agent $1 http://127.0.0.1:8080; else say "$1: LOAD FAILED"; fi
  docker logs qwen4-trial 2>&1 | tail -400 > server-$1.txt; docker stop -t 30 qwen4-trial >/dev/null 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1
}
scream split-nodraft local/scream-p100:q35-20e8f0b p18-split-nodraft.json
scream split-dflash2 local/scream-p100:q35-d1fbd26 profile-abl.json
scream q4e           local/scream-p100:q35-d1fbd26 p18-q4e-one.json
box() { # label name port wait-s docker-args...
  local L=$1 N=$2 P=$3 W=$4; shift 4
  docker rm -f $N >/dev/null 2>&1; cool 55; local T0=$(date +%s) U=http://127.0.0.1:$P ok=
  docker run -d --name $N --network host --ulimit memlock=-1:-1 "$@" > run-$L.txt 2>&1
  for i in $(seq 1 $((W/5))); do curl -s -m 5 $U/health | grep -q '"loaded": *true' && { ok=1; break; }
    docker inspect -f '{{.State.Running}}' $N 2>/dev/null | grep -q true || break; sleep 5; done
  say "$L ready=${ok:-no} after $(( $(date +%s) - T0 )) s"
  [ -n "$ok" ] && { sleep 20; agent $L $U; } || say "$L: LOAD FAILED"
  docker logs $N 2>&1 | tail -400 > server-$L.txt; docker stop -t 20 $N >/dev/null 2>&1; docker rm -f $N >/dev/null 2>&1
}
ID="-u $(id -u):$(id -g)"; M=/srv/neo/models
box neo-1card neo-trial 8094 900 --gpus all $ID -e HOME=/tmp -e NEO_MODEL=/models/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf -e NEO_NGRAM=ram -v $M:/models:ro local/project-neo:aac8a09 /opt/neo/server/run.sh 131072 1 8094
box sk-1card sk-trial 8097 420 --gpus '"device=1"' $ID -e HOME=/tmp -v /srv/sk/data:/data -v /srv/qwen4/models:/srv/qwen4/models:ro local/p100-special-kernels:qwen4 /data/start_qwen4_q4.sh 8097
docker start qwen4 >/dev/null
for i in $(seq 1 60); do curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true' && break; sleep 5; done
say "CHAIN6-DONE serving: $(docker ps --filter name=^qwen4$ --format '{{.Status}}'); limits $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
