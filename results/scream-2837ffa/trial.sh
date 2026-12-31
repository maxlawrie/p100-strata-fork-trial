#!/bin/bash
# trial.sh quick|serving|soak : 30 Dec 2026. Scream-P100 at 2837ffa (q4e with 404 Engine's writing kernels) against what the rig serves
# (strata-split-2 at 20e8f0b, no drafter). GPUs 1 and 2, the picture encoder on GPU 0, the limit the cards have (140 W), a fresh
# load an arm. Puts load on the cards: only on max's go-ahead. Serving (qwen4) is stopped for the run and started again however it ends.
#   quick : speed, sampled writing, 21 hard coding tasks, the agent benchmark, pictures, a 30K and a 250K read; then --lookup 4
#   serving : only the serving setup's part of quick
#   soak  : an hour of three conversations taking turns, --lookup 4, 125 W, with heat and memory cut-offs
# Needs /srv/qwen4/p30-*.json. Output: ~/bench/scream-1230/.
set -u
NEW=local/scream-p100:q4e-2837ffa; OLD=local/scream-p100:q35-20e8f0b; D=/srv/qwen4
T=~/trial-1230; B=$T/bench; R=~/bench/scream-1230; U=http://127.0.0.1:8080; MON= GUARD=
for h in /sys/class/hwmon/hwmon*; do case $(cat $h/name) in k10temp) CPU=$h/temp1_input ;; jc42) DIMM=$h/temp1_input ;; esac; done
case "${1:-}" in quick|serving|soak) ;; *) echo "usage: trial.sh quick|serving|soak" >&2; exit 2 ;; esac
mkdir -p $R; cd $R || exit 1
exec 9> $R/lock; flock -n 9 || { echo "already running" >&2; exit 1; }
say() { echo "$(date +%T) $*" | tee -a $R/chain.log; }
temps() { nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | tr '\n' ' '; }
cool() { for i in $(seq 1 90); do [ "$(nvidia-smi -i 1,2 --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)" -le ${1:-60} ] && return; sleep 10; done; }
healthy() { curl -s -m 5 $U/health | grep -q '"loaded": *true'; }
gone() { # a loaded engine takes a while to let its RAM go: on 30 Dec one rm was not enough and the next arm could not start
  for i in $(seq 1 24); do docker inspect qwen4-trial >/dev/null 2>&1 || return 0; docker rm -f qwen4-trial >/dev/null 2>&1; sleep 5; done
  say "qwen4-trial WILL NOT GO"; return 1; }
restore() {
  trap - EXIT INT TERM HUP
  [ -n "$MON" ] && kill $MON 2>/dev/null; [ -n "$GUARD" ] && kill $GUARD 2>/dev/null; pkill -f "$B/soak.py"; gone
  sudo -n nvidia-smi -pl 140 >/dev/null
  for i in $(seq 1 60); do [ $(( $(cat $CPU) / 1000 )) -le 60 ] && break; sleep 10; done; cool 65; docker start qwen4 >/dev/null
  for i in $(seq 1 40); do healthy && break; sleep 5; done
  say "serving: $(docker ps --filter name=^qwen4$ --format '{{.Status}}'), loaded $(healthy && echo yes || echo NO). DONE"
}
trap restore EXIT; trap 'exit 1' INT TERM HUP
guard() { # hot garage (35 C day, no cooling; the rig cut out on 24 Dec): ends the soak on heat or low memory, two readings in a row
  local bad=0 g c d m why
  while sleep 5; do
    g=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | sort -n | tail -1)
    c=$(( $(cat $CPU) / 1000 )); d=$(( $(cat $DIMM) / 1000 )); m=$(free -m | awk 'NR==2{print $7}')
    echo "$(date +%T) gpu $g cpu $c dimm $d avail_mb $m box $(docker stats --no-stream --format '{{.MemUsage}}' qwen4-trial)" >> $R/guard.log
    why=; [ "$g" -ge 83 ] && why="card $g C"; [ $c -ge 75 ] && why="$why processor $c C"; [ $d -ge 70 ] && why="$why memory module $d C"; [ "$m" -lt 3000 ] && why="$why only $m MB of RAM left"
    if [ -n "$why" ]; then bad=$((bad+1)); else bad=0; fi
    [ $bad -ge 2 ] && { say "GUARD STOPPED THE SOAK: $why"; pkill -f "$B/soak.py"; docker kill qwen4-trial >/dev/null 2>&1; return; }
  done; }
arm() { # label image profile steps...
  local L=$1 I=$2 P=$3 ok=; shift 3
  gone || return 1; cool 60; say "$L: load ($I, $P), GPU C $(temps)"
  docker run -d --name qwen4-trial --gpus all --network host --memory 58g --memory-swap 58g --ulimit memlock=-1:-1 --shm-size 2g \
    -u $(id -u):$(id -g) -e HOME=/data -e LD_LIBRARY_PATH=/usr/local/cuda/lib64 -v $D:/data --entrypoint /bin/bash $I \
    -c "exec bash run.sh /data --config /data/$P --port 8080 --host 127.0.0.1" >/dev/null || { say "$L: DID NOT START"; return 1; }
  for i in $(seq 1 60); do healthy && { ok=1; break; }; docker inspect -f '{{.State.Running}}' qwen4-trial | grep -q true || break; sleep 5; done
  if [ -n "$ok" ]; then
    say "$L: loaded, $(docker stats --no-stream --format '{{.MemUsage}}' qwen4-trial), cards $(nvidia-smi --query-gpu=memory.used --format=csv,noheader | tr '\n' ' ')"
    nvidia-smi --query-gpu=timestamp,index,temperature.gpu,power.draw --format=csv,noheader -l 5 > gpu-$L.log 2>&1 & MON=$!
    for s in "$@"; do say "$L: $s, GPU C $(temps)"; step $L $s; done
    kill $MON 2>/dev/null; MON=
  else say "$L: LOAD FAILED"; fi
  docker logs qwen4-trial > server-$L.txt 2>&1; [ $I = $NEW ] && cp $D/logs/q4e.log q4e-$L.log 2>/dev/null
  say "$L: done, failures in the server's log: $(grep -ciE 'illegal memory|lost step|engine is running again|terminate called' server-$L.txt)"; [ -n "$ok" ]
}
step() { local L=$1; case $2 in
  megla)   python3 ~/Scream-P100/bench/bench.py --strata-dir $D/strata-v0.2.9 --url $U --tests fresh,edit,long --out megla-$L.json > megla-$L.txt 2>&1 ;;
  edit)    python3 ~/Scream-P100/bench/bench.py --strata-dir $D/strata-v0.2.9 --url $U --tests fresh,edit --out megla-$L.json > megla-$L.txt 2>&1 ;;
  sampled) cool 66; python3 -I $B/sampled.py $U none > sampled-$L.txt 2>&1 ;;
  code)    cool 66; OUT_DIR=$R RUNS=1 ONLY=code python3 $B/quality.py $U none $L > quality-$L.txt 2>&1 ;;
  agent)   cool 66; rm -f agent-$L.jsonl; OUT_DIR=$R RUNS=1 python3 $B/agent.py $U none $L > agent-$L.txt 2>&1 ;;
  pics)    python3 $T/pics.py $U $T/pictures $T/pictures.py > pics-$L.txt 2>&1 ;;
  needle)  cool 66; OUT_DIR=$R python3 $B/needle.py $U none $L $D/strata-v0.2.9 30:0 250:0 > needle-$L.txt 2>&1 ;;
  soak)    cool 60; rm -f soak-$L.jsonl guard.log; guard & GUARD=$!; python3 $B/soak.py $U none 60 soak-$L.jsonl > soak-$L.txt 2>&1; local src=$?; kill $GUARD 2>/dev/null; (exit $src) ;;
esac; local rc=$?; [ $rc = 0 ] || say "$L: $2 ENDED WITH $rc"; }
docker image inspect $NEW >/dev/null && ls $D/p30-q4e-one.json $D/p30-q4e-one-lk4.json $B/agent.py $T/pics.py >/dev/null || { trap - EXIT; exit 1; }
say "== $1; power limit $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
docker stop -t 120 qwen4 >/dev/null
if [ $1 = quick ]; then
  arm new      $NEW p30-q4e-one.json megla sampled pics agent code needle
  arm serving  $OLD profile-abl-pictures-gpu-nodraft.json megla sampled pics agent code
  arm new-lk4  $NEW p30-q4e-one-lk4.json edit sampled
elif [ $1 = serving ]; then
  arm serving  $OLD profile-abl-pictures-gpu-nodraft.json megla sampled pics agent code
else
  sudo -n nvidia-smi -pl 125 >/dev/null; say "power limit $(nvidia-smi --query-gpu=power.limit --format=csv,noheader | tr '\n' ' ')"
  arm soak     $NEW p30-q4e-one-lk4.json soak
fi
