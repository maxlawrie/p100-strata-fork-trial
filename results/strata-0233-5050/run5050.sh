#!/bin/bash
# run5050.sh LABEL [steps...] : start Strata's Qwen4 (UD-IQ4_XS + MTP, 128K, pictures off) on the RTX 5050, run the steps, stop it.
# steps: bench hard sustain. Stops the other GPU services ($OTHER_GPU_SERVICES) for the run and starts them again.
export HOME=/data/home; S=$HOME/.local/bin/strata
B=../bench; R=/data/bench1218; U=http://127.0.0.1:8090
L=$1; shift; cd $R
docker stop $OTHER_GPU_SERVICES >/dev/null 2>&1
T0=$(date +%s)
setsid $S launch --model-path /data/models/qwen4-35b-a3b --model ${MODEL:-ud-iq4_xs} --family qwen4-35b-a3b \
  --vision off ${DRAFT:---mtp on} --gpu 0 --context 128k --tune skip --access local --port 8090 --no-api-key --yes --no-tui ${EXTRA:-} > launch-$L.log 2>&1 &
for i in $(seq 1 90); do h=$(curl -s -m 5 $U/health); echo "$h" | grep -q '"loaded": *true' && break; sleep 5; done
echo "$(date +%T) $L loaded after $(( $(date +%s) - T0 )) s: $(echo $h | cut -c1-220)" | tee -a chain.log
echo "$(date +%T) $L mem: $(free -g | awk 'NR==2{print "used "$3" avail "$7}') gpu $(nvidia-smi --query-gpu=memory.used,temperature.gpu --format=csv,noheader)" >> chain.log
if echo "$h" | grep -q '"loaded": *true'; then
  for s in "$@"; do echo "$(date +%T) $L: $s" >> chain.log
    case $s in
      bench)   $B/bench.sh $L $U none >/dev/null 2>&1 ;;
      hard)    CODING_SET=hard ONLY_CODE=1 $B/bench.sh $L $U none >/dev/null 2>&1 ;;
      sustain) mkdir -p $HOME/bench; $B/sustain.sh $L $U none >/dev/null 2>&1; cp $HOME/bench/sustain-$L*.* . ;;
    esac; done
fi
echo "$(date +%T) $L mem after: $(free -g | awk 'NR==2{print "used "$3" avail "$7}') swap $(free -m | awk 'NR==3{print $3}') MiB gpu $(nvidia-smi --query-gpu=memory.used,temperature.gpu --format=csv,noheader)" >> chain.log
$S runtime stop >/dev/null 2>&1; pkill -u $USER -f "strata-5050/home" ; sleep 5
cp $HOME/.local/state/strata/launch/*engine.log engine-$L.log 2>/dev/null
docker start $OTHER_GPU_SERVICES >/dev/null 2>&1
echo "$(date +%T) $L DONE" >> chain.log
