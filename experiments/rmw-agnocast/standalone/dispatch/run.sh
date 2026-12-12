#!/usr/bin/env bash
# Run from the colcon checkout. Keep runtime overlays identical across arms.
set -eu
out=${1:?fresh output directory relative to checkout}
runner=${DISPATCH_RUNNER:-experiments/buffer/run-lyrical.sh}
export BUFFER_RUNTIME_ONLY=1
mkdir "$out"
chmod g+w "$out"
case ${2:?candidate, lean or timed} in
  candidate|lean) rounds=6 ;;
  timed) rounds=3 ;;
  *) exit 2 ;;
esac
for ((round=1; round<=rounds; ++round)); do
  arms=(control "$2")
  if ((round%2==0)); then arms=("$2" control); fi
  if [[ $2 == timed ]]; then
    case $round in
      1) arms=(control-timed candidate-timed lean-timed) ;;
      2) arms=(candidate-timed lean-timed control-timed) ;;
      3) arms=(lean-timed control-timed candidate-timed) ;;
    esac
  fi
  for tag in "${arms[@]}"; do
    prefix="$out/$tag-10hz-$round"
    bash "$runner" --stripped timeout -k 4 40 bash -ec '
      source build/migration-guide/install/local_setup.bash
      source build/standalone/o3-install/local_setup.bash
      source build/standalone/release-path/install/local_setup.bash
      source build/standalone/release-cie/install/local_setup.bash
      source build/standalone/poll-install/local_setup.bash
      source build/gateway-index-lookup/install/local_setup.bash
      source build/float-copy-adoption/experiment/install/local_setup.bash
      test ! -e /opt/ros/lyrical/lib/libddsc.so
      export PATH_BENCH_HZ=10 ROS_DOMAIN_ID=173 AGNOCAST_BRIDGE_MODE=OFF AGNOCAST_NO_DISCOVERY_AGENT=1
      export RMW_IMPLEMENTATION=rmw_agnocast ROS_DISABLE_LOANED_MESSAGES=0
      export AGNOCAST_RMW_POLL_TOPIC=/path_latency AGNOCAST_RMW_READY_ROUTE=1 AGNOCAST_RMW_REUSE_WAIT_FD=drain
      export LD_LIBRARY_PATH="/ws/build/dispatch/$1:$LD_LIBRARY_PATH"
      probe=/ws/build/standalone/release-cie/probe/path_benchmark
      ldd "$probe" | grep -F "librclcpp.so => /ws/build/dispatch/$1/"
      python3 experiments/rmw-agnocast/path-case.py "$probe" \
        /ws/build/rehearsal-confirm/libagnocast_heaphook.so standalone-cie "$2"
    ' bash "$tag" "$prefix" >"$prefix.log" 2>&1 || { tail -12 "$prefix.log"; exit 1; }
  done
done
