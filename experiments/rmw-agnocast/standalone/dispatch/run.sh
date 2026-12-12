#!/usr/bin/env bash
# Run from the colcon checkout. Keep runtime overlays identical across arms.
set -eu
out=${1:?fresh output directory relative to checkout}
runner=${DISPATCH_RUNNER:-experiments/buffer/run-lyrical.sh}
export BUFFER_RUNTIME_ONLY=1
mkdir "$out"
chmod g+w "$out"
case ${2:?candidate, lean, timed, inline or inline-timed} in
  candidate|lean|inline) rounds=6 ;;
  inline-timed) rounds=4 ;;
  timed) rounds=3 ;;
  *) exit 2 ;;
esac
for ((round=1; round<=rounds; ++round)); do
  base=control
  if [[ $2 == inline* ]]; then base=baseline${2#inline}; fi
  arms=("$base" "$2")
  if (((round + ${REVERSE_ORDER:-0}) % 2 == 0)); then arms=("$2" "$base"); fi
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
      dispatch=/ws/build/dispatch
      cpp=$1
      case $1 in
        baseline*|inline*)
          cpp=control
          if [[ $1 == *-timed ]]; then cpp=control-timed; fi
          rcl="$dispatch/rcl/${1%-timed}"
          export LD_LIBRARY_PATH="$rcl:$LD_LIBRARY_PATH" ;;
      esac
      export LD_LIBRARY_PATH="$dispatch/$cpp:$LD_LIBRARY_PATH"
      probe=/ws/build/standalone/release-cie/probe/path_benchmark
      ldd "$probe" | grep -F "librclcpp.so => $dispatch/$cpp/"
      if [[ -n ${rcl:-} ]]; then ldd "$probe" | grep -F "librcl.so => $rcl/"; fi
      python3 experiments/rmw-agnocast/path-case.py "$probe" \
        /ws/build/rehearsal-confirm/libagnocast_heaphook.so standalone-cie "$2"
    ' bash "$tag" "$prefix" >"$prefix.log" 2>&1 || { tail -12 "$prefix.log"; exit 1; }
  done
done
