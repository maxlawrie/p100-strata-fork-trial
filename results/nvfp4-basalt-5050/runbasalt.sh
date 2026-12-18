#!/bin/bash
# runbasalt.sh LABEL [steps...] : serve the NVFP4 pack with Basalt on the RTX 5050 (config in data/), run the steps, stop.
D=${D:-$HOME/basalt-5050}; B=$(dirname "$0")/../../bench; U=http://127.0.0.1:8091; L=$1; shift; cd $D/bench
docker rm -f basalt-trial >/dev/null 2>&1
cp $D/data/basalt_config.json config-$L.json; T0=$(date +%s)
docker run -d --name basalt-trial --gpus all -e NVIDIA_DISABLE_REQUIRE=1 -u $(id -u):$(id -g) --ulimit memlock=-1:-1 \
  -p 127.0.0.1:8091:8080 -v $D/weights:/models:ro -v $D/data:/data local/basalt:${TAG:-33fbafcc4} >/dev/null
ok=0; for i in $(seq 1 120); do curl -s -m 5 $U/v1/models | grep -q '"id"' && { ok=1; break; }; docker inspect -f '{{.State.Running}}' basalt-trial 2>/dev/null | grep -q true || break; sleep 5; done
echo "$(date +%T) $L ready=$ok after $(( $(date +%s) - T0 )) s; mem $(free -g | awk 'NR==2{print "used "$3" avail "$7}') swap $(free -m | awk 'NR==3{print $3}') MiB; gpu $(nvidia-smi --query-gpu=memory.used,temperature.gpu --format=csv,noheader)" | tee -a chain.log
if [ $ok = 1 ]; then for s in "$@"; do echo "$(date +%T) $L: $s" >> chain.log
  case $s in
    bench)   $B/bench.sh $L $U none >/dev/null 2>&1 ;;
    hard)    CODING_SET=hard ONLY_CODE=1 $B/bench.sh $L $U none >/dev/null 2>&1 ;;
    sustain) mkdir -p ~/bench; $B/sustain.sh $L $U none >/dev/null 2>&1; cp ~/bench/sustain-$L*.* . ;;
  esac; done; fi
echo "$(date +%T) $L after: mem $(free -g | awk 'NR==2{print "used "$3" avail "$7}') swap $(free -m | awk 'NR==3{print $3}') MiB; gpu $(nvidia-smi --query-gpu=memory.used,temperature.gpu --format=csv,noheader)" >> chain.log
docker logs basalt-trial > server-$L.log 2>&1; cp $D/data/.cache/basalt/*/*.log . 2>/dev/null; docker rm -f basalt-trial >/dev/null
echo "$(date +%T) $L DONE" >> chain.log
