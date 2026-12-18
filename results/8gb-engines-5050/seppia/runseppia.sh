#!/bin/bash
# runseppia.sh LABEL "SERVE ARGS" [steps...] : serve the K-quant file with seppia on the RTX 5050, run the steps, stop.
D=${D:-$HOME/seppia-5050}; M=${M:-$HOME/models/qwen4-35b-a3b}; B=$(dirname "$0")/../../../bench; U=http://127.0.0.1:8092; L=$1; A=$2; shift 2; cd $D/bench
docker rm -f seppia-trial >/dev/null 2>&1; T0=$(date +%s)
echo "$A" > args-$L.txt
docker run -d --name seppia-trial --gpus all --ulimit memlock=-1:-1 -e SEPPIA_HOST_PIN_LIMIT_MB=${PIN:-22000} -p 127.0.0.1:8092:8003 \
  -v $M:/m:ro -v $D/links:/mm:ro --entrypoint /opt/seppia/build/sm120/seppia \
  local/seppia:sm120-eeb73bc serve /mm/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf $A --host 0.0.0.0 --port 8003 >/dev/null
ok=0; for i in $(seq 1 120); do curl -s -m 5 $U/v1/models | grep -q '"id"' && { ok=1; break; }; docker inspect -f '{{.State.Running}}' seppia-trial 2>/dev/null | grep -q true || break; sleep 5; done
echo "$(date +%T) $L ready=$ok after $(( $(date +%s) - T0 )) s; mem $(free -g | awk 'NR==2{print "used "$3" avail "$7}') swap $(free -m | awk 'NR==3{print $3}') MiB; gpu $(nvidia-smi --query-gpu=memory.used,temperature.gpu --format=csv,noheader)" | tee -a chain.log
if [ $ok = 1 ]; then for s in "$@"; do echo "$(date +%T) $L: $s" >> chain.log
  case $s in
    bench)   $B/bench.sh $L $U none >/dev/null 2>&1 ;;
    hard)    CODING_SET=hard ONLY_CODE=1 $B/bench.sh $L $U none >/dev/null 2>&1 ;;
    sustain) mkdir -p ~/bench; $B/sustain.sh $L $U none >/dev/null 2>&1; cp ~/bench/sustain-$L*.* . ;;
  esac; done; fi
echo "$(date +%T) $L after: mem $(free -g | awk 'NR==2{print "used "$3" avail "$7}') swap $(free -m | awk 'NR==3{print $3}') MiB; gpu $(nvidia-smi --query-gpu=memory.used,temperature.gpu --format=csv,noheader)" >> chain.log
docker logs seppia-trial > server-$L.log 2>&1; docker rm -f seppia-trial >/dev/null
echo "$(date +%T) $L DONE" >> chain.log
