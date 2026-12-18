#!/bin/bash
# chain3.sh : 18 Dec 2026, ticket 4 (Project Neo at aac8a09 = 0.10.2, built from source) and ticket 1's hard-task repeat.
#  Neo: ISTA GSQ-RCO IQ3_XXS + the BF16 n-gram table in RAM, 128K context. One card (GPU 1) at 250 W and 140 W, then all
#  three cards (the search models on GPU 0 are stopped for that arm and started again after it).
#  Hard tasks: 21 tasks x 3 runs on strata-split-2 (20e8f0b) and on q4e (d1fbd26), 140 W, GPUs 1 and 2.
# Waits for chain2. Serving (qwen4) is stopped for the duration and started again at the end. Output: ~/bench/chain3-1218/.
until grep -q CHAIN2-DONE ~/bench/chain2-1218/chain.log; do sleep 30; done
until docker image inspect local/project-neo:aac8a09 >/dev/null 2>&1; do sleep 30; done
B=~/trial-1218/bench; R=~/bench/chain3-1218; mkdir -p $R; cd $R; : > chain.log; U=http://127.0.0.1:8094
say() { echo "$(date +%T) $*" >> $R/chain.log; }
cool() { for i in $(seq 1 90); do [ "$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
watts() { sudo -n nvidia-smi -pl $1 >/dev/null; say "power limit $1 W: $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"; }
docker stop -t 120 qwen4 qwen4-trial >/dev/null 2>&1
M=/srv/neo/models; ln -sf ngram/Qwen4-35B-A3B-ngram-BF16.gguf $M/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00002-of-00002.gguf
neo() { # label gpus steps...
  local L=$1 G=$2; shift 2; docker rm -f neo-trial >/dev/null 2>&1; cool 55; local T0=$(date +%s) S=run.sh
  case $G in *,*) S=run_unity.sh ;; esac
  docker run -d --name neo-trial --gpus all --network host --ulimit memlock=-1:-1 -u $(id -u):$(id -g) -e HOME=/tmp \
    -e NEO_MODEL=/models/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf -e NEO_NGRAM=ram -v $M:/models:ro \
    local/project-neo:aac8a09 /opt/neo/server/$S 131072 $G 8094 >/dev/null
  local h; for i in $(seq 1 180); do h=$(curl -s -m 5 $U/health); echo "$h" | grep -q '"loaded": *true' && break; docker inspect -f '{{.State.Running}}' neo-trial 2>/dev/null | grep -q true || break; sleep 5; done
  say "$L ($S, GPU $G) after $(( $(date +%s) - T0 )) s: $(echo $h | cut -c1-120); gpu MiB $(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | tr '\n' ' '); mem $(free -g | awk 'NR==2{print "used "$3" avail "$7}')"
  if echo "$h" | grep -q '"loaded": *true'; then for s in "$@"; do say "$L: $s"
    case $s in
      megla)   python3 ~/Scream-P100/bench/bench.py --strata-dir /srv/qwen4/strata-v0.2.9 --url $U --tests fresh,edit,long --out megla-bench-$L.json > megla-bench-$L.txt 2>&1 ;;
      bench)   cool 62; $B/bench.sh $L $U none >/dev/null 2>&1 ;;
      code1)   cool 62; OUT_DIR=$R RUNS=1 ONLY=code python3 $B/quality.py $U none $L > quality-$L.txt 2>&1 ;;
      sustain) cool 55; $B/sustain.sh $L $U none >/dev/null 2>&1; cp ~/bench/sustain-$L*.* . ;;
      conc)    { for n in 1 2 3; do cool 66; python3 $B/conc.py $U $n 0 400; done
                 echo "--- 20K prompts"; cool 66; python3 $B/conc.py $U 3 20000 300; } > conc-$L.txt 2>&1 ;;
    esac; done; else say "$L: LOAD FAILED"; fi
  docker logs neo-trial > server-$L.txt 2>&1; docker stop -t 20 neo-trial >/dev/null 2>&1; docker rm -f neo-trial >/dev/null 2>&1; say "$L: done"
}
watts 250
neo neo-1card-250 1 megla bench code1 sustain
watts 140
neo neo-1card-140 1 megla bench
watts 250
docker stop -t 30 search-embed search-rerank >/dev/null 2>&1; say "search models stopped: GPU 0 $(nvidia-smi -i 0 --query-gpu=memory.used --format=csv,noheader)"
neo neo-3card-250 0,1,2 megla conc bench
docker start search-embed search-rerank >/dev/null 2>&1; sleep 30
say "search models started: $(curl -s -m 5 -o /dev/null -w %{http_code} http://127.0.0.1:8082/health) $(curl -s -m 5 -o /dev/null -w %{http_code} http://127.0.0.1:8083/health)"

# ---- ticket 1: the hard tasks three times on each engine
watts 140
hard() { # label image profile
  export IMG=$2; docker rm -f qwen4-trial >/dev/null 2>&1; cool 60; say "$1: load ($2, $3)"
  /srv/qwen4/qwen4-load.sh $1 $3 > load-$1.txt 2>&1
  grep -q '"loaded": tru' load-$1.txt || { say "$1: LOAD FAILED"; return 1; }
  OUT_DIR=$R RUNS=3 ONLY=code python3 $B/quality.py http://127.0.0.1:8080 none $1 > quality-$1.txt 2>&1; say "$1: $(grep 'code total' quality-$1.txt | cut -c1-120)"
}
hard hard3-split local/scream-p100:q35-20e8f0b p18-split-nodraft.json
hard hard3-q4e   local/scream-p100:q35-d1fbd26 p18-q4e-one.json

docker stop -t 30 qwen4-trial >/dev/null 2>&1; docker rm -f qwen4-trial >/dev/null 2>&1; docker start qwen4 >/dev/null
for i in $(seq 1 60); do curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true' && break; sleep 5; done
say "CHAIN3-DONE serving: $(docker ps --filter name=^qwen4$ --format '{{.Status}}'); limits $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
