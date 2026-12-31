#!/bin/bash
# build-on-rig.sh : 31 Dec 2026. Builds local/scream-p100:m5n-3d47b7a on the rig. Starts no test. The light part runs beside serving, then
# serving (qwen4) is stopped for the engine's compile and started again however it ends. Ends the build at 75 C on the processor, two
# readings in a row. Output: build.log, heat.log, chain.log beside this script.
cd "$(dirname "$0")" || exit 1; C=$1; IMG=local/scream-p100:m5n-3d47b7a; STOPPED=; G=
exec 9> lock; flock -n 9 || exit 1
for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name)" = k10temp ] && CPU=$h/temp1_input; done
[ -n "$CPU" ] || { echo "no processor temperature, no build"; exit 1; }
say() { echo "$(date +%T) $* (cpu $(( $(cat $CPU)/1000 )) C)" >> chain.log; }
healthy() { curl -s -m 5 http://127.0.0.1:8080/health | grep -q '"loaded": *true'; }
finish() { trap - EXIT INT TERM HUP; [ -n "$G" ] && kill $G 2>/dev/null
  if [ -n "$STOPPED" ]; then docker start qwen4 >/dev/null; for i in $(seq 1 60); do healthy && break; sleep 5; done; say "serving loaded: $(healthy && echo yes || echo NO)"; fi
  say DONE; }
trap finish EXIT; trap 'exit 1' INT TERM HUP
build() { docker build --progress plain "$@" -f Dockerfile.m5n "$C" >> build.log 2>&1 & local B=$! bad=0 t
  while kill -0 $B 2>/dev/null; do t=$(( $(cat $CPU)/1000 )); echo "$(date +%T) $t" >> heat.log
    if [ $t -ge 75 ]; then bad=$((bad+1)); else bad=0; fi
    [ $bad -ge 2 ] && { say "TOO HOT, build stopped"; kill $B; wait $B; return 1; }; sleep 1; done; wait $B; }
: > build.log; : > heat.log; : > chain.log
say "light part"; build --target light -t $IMG-light || { say "LIGHT PART FAILED"; exit 1; }
say "stopping serving"; STOPPED=1; docker stop -t 120 qwen4 >/dev/null
for i in $(seq 1 60); do [ "$(awk '/^MemAvailable:/{print int($2/1048576)}' /proc/meminfo)" -ge 32 ] && break; sleep 1; done
say "engine, $(awk '/^MemAvailable:/{print int($2/1048576)}' /proc/meminfo) GiB free"
build -t $IMG && say "BUILT" || { say "ENGINE FAILED"; exit 1; }
