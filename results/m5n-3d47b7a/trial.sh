#!/bin/bash
# trial.sh UNTIL(HH:MM) : 31 Dec 2026, on the rig. Mistral 5 Nano on Scream-P100's engine-m5n at 3d47b7a, with the MTP head, pictures on the cards,
# M5N_CPU=0, GPUs 1 and 2, 140 W, 262,144 context, effort low unless a request says otherwise, on 127.0.0.1:8090. One load: speed, pictures,
# 21 hard coding tasks three times, long reads; then it touches "ready" and stays up for my agent's own tests until "stop" appears or UNTIL.
# Puts load on the cards: by hand only. Serving (qwen4) is stopped and started again however it ends.
# The guard ends it at 83 C on a card, 75 C on the processor, 70 C on a memory module (two readings in a row, 2 s apart) or under 2 GB of free RAM.
set -u
END=$(date -d "$1" +%s) || exit 2; IMG=local/scream-p100:m5n-3d47b7a; M=/srv/models/mistral5-nano; F=NemoChonk-Nano-95B-A7B-Preview-MXFP4.gguf
T=~/trial-1230; B=$T/bench; S=/srv/qwen4/strata-v0.2.9; R=~/bench/m5n-1231; U=http://127.0.0.1:8090; L=nano; C=m5n-trial; MON= GUARD=
for h in /sys/class/hwmon/hwmon*; do case $(cat $h/name) in k10temp) CPU=$h/temp1_input ;; jc42) DIMM=$h/temp1_input ;; esac; done
[ -n "${CPU:-}" ] && [ -n "${DIMM:-}" ] && [ -f $M/$F ] && [ -f $M/mtp-$F ] || { echo "a sensor or a model file is missing"; exit 1; }
mkdir -p $R; cd $R || exit 1; exec 9> lock; flock -n 9 || { echo "already running"; exit 1; }
rm -f ready stop; : > guard.log
say() { echo "$(date +%T) $*" >> chain.log; }
up() { [ "$(docker inspect -f '{{.State.Running}}' $C 2>/dev/null)" = true ]; }
avail() { awk '/^MemAvailable:/{print int($2/1024)}' /proc/meminfo; }
hot() { nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1; }
cool() { for i in $(seq 1 60); do [ "$(hot)" -le $1 ] && return; sleep 5; done; }
healthy() { curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true'; }
gone() { for i in $(seq 1 40); do docker inspect $C >/dev/null 2>&1 || return 0; docker rm -f $C >/dev/null 2>&1; sleep 3; done; say "$C WILL NOT GO"; return 1; }
finish() { trap - EXIT INT TERM HUP; rm -f ready; [ -n "$GUARD" ] && kill $GUARD 2>/dev/null; [ -n "$MON" ] && kill $MON 2>/dev/null
  docker logs $C > server-$L.txt 2>&1; gone; docker start qwen4 >/dev/null
  for i in $(seq 1 60); do healthy && break; sleep 5; done; say "serving loaded: $(healthy && echo yes || echo NO). DONE"; }
trap finish EXIT; trap 'exit 1' INT TERM HUP
guard() { local bad=0 n=0 g c d m why
  while sleep 2; do g=$(hot); c=$(( $(cat $CPU)/1000 )); d=$(( $(cat $DIMM)/1000 )); m=$(avail); why=
    [ $((n++ % 5)) = 0 ] && echo "$(date +%T) gpu $g cpu $c dimm $d avail_mb $m" >> guard.log
    [ "$g" -ge 83 ] && why="card $g C"; [ $c -ge 75 ] && why="$why processor $c C"; [ $d -ge 70 ] && why="$why memory module $d C"
    [ -n "$why" ] && bad=$((bad+1)) || bad=0
    [ $m -lt 2000 ] && { why="only $m MB of RAM left"; bad=2; }
    [ $bad -ge 2 ] && { echo "$(date +%T) STOP $why" >> guard.log; say "GUARD STOPPED IT: $why"; docker kill $C >/dev/null 2>&1; return; }
  done; }
step() { local n=$1 s=$2; shift 2; up || return; cool 66; say "$n, hottest card $(hot) C, $(avail) MB free"; timeout $s "$@" > $n-$L.txt 2>&1; local rc=$?; [ $rc = 0 ] || say "$n ENDED WITH $rc"; }
gone || exit 1; say "== stopping serving; power limit $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
docker stop -t 120 qwen4 >/dev/null; for i in $(seq 1 30); do [ $(avail) -ge 55000 ] && break; sleep 2; done; say "loading, $(avail) MB free"
guard & GUARD=$!
nvidia-smi --query-gpu=timestamp,index,temperature.gpu,power.draw,clocks_throttle_reasons.active --format=csv,noheader -l 5 > gpu.log & MON=$!
T0=$(date +%s)
docker run -d --name $C --gpus '"device=1,2"' --network host --memory 57g --memory-swap 57g --ulimit memlock=-1:-1 --shm-size 2g -u $(id -u):$(id -g) \
  -e HOME=/tmp -e M5N_EFFORT=low -e M5N_CPU=0 -e M5N_PARK_MIB=3072 -e M5N_PARK_FREE=4096 -e M5N_VIS_THREADS=4 -v $M:/models:ro $IMG \
  -c "exec bash engine-m5n/serve/run_server.sh --model /models/$F --mmproj /models/mmproj-NemoChonk-Nano-95B-A7B-Preview-Q8_0.gguf --alias mistral5-nano --host 127.0.0.1 --port 8090 -c 256k" >/dev/null || exit 1
ok=; for i in $(seq 1 90); do curl -s -m 60 $U/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"x","max_tokens":4,"messages":[{"role":"user","content":"Hi"}]}' | grep -q '"choices"' && { ok=1; break; }; up || break; sleep 3; done
[ -n "$ok" ] || { say "LOAD FAILED"; exit 1; }
say "loaded in $(( $(date +%s)-T0 )) s, $(avail) MB free, cards $(nvidia-smi --query-gpu=memory.used --format=csv,noheader | tr '\n' ' ')"
export OUT_DIR=$R RUNS=3 ONLY=code
step chat 180 docker exec $C /opt/py/bin/python engine-m5n/serve/test_chat.py 8090
step megla 600 python3 ~/Scream-P100/bench/bench.py --strata-dir $S --url $U --tests fresh,edit,long --out megla-$L.json
step sampled 300 python3 -I $B/sampled.py $U none
step pics 400 python3 $T/pics.py $U $T/pictures $T/pictures.py
step quality 2400 python3 $B/quality.py $U none $L
step needle 700 python3 $B/needle.py $U none $L $S 30:0 250:0
up || exit 1; touch ready; say "ready for my agent's tests, hottest card $(hot) C, $(avail) MB free"
while [ ! -e stop ] && [ $(date +%s) -lt $END ] && up; do sleep 2; done; say "ending: $([ -e stop ] && echo asked to || echo "time, or engine gone")"
