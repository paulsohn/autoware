#!/usr/bin/env bash
# Time the environment setup and dependency checks before ros2 launch.
# This is a separate control, not subtracted from a particular timed run.
set -eu
s=experiments/rmw-agnocast/standalone
if [[ ${1:-} == inside ]]; then
  script=$(mktemp)
  if [[ $2 == native ]]; then
    export UNIVERSE_RELEASE_CONTROLS=1 SYNC_SINK_BACKEND=dual
    sed '/^ros2 launch /c exit 0' experiments/rmw-agnocast/run-pipeline.sh > "$script"
  else
    export SYNC_TYPED_CROP_CONTROL=1 SYNC_STANDALONE_OWNERSHIP=crop-view
    export SYNC_CROP_COMPONENT_PREFIX=/ws/build/agnocast-lyrical/install/universe_crop_benchmark
    export SYNC_CIE_EXECUTABLE=/ws/build/universe-pipeline/obj/universe_sync_benchmark/sync_standalone_cie
    prefix=$(mktemp -d)
    mkdir "$prefix/lib"
    ln -s /ws/build/standalone/poll-install/rmw_agnocast/share "$prefix/share"
    ln -s "/ws/build/dispatch/pending/$2/librmw_agnocast.so" "$prefix/lib/"
    sed -e '/^runtime=/a runtime='"$prefix"'\nexport AMENT_PREFIX_PATH="$runtime:$AMENT_PREFIX_PATH" LD_LIBRARY_PATH="$runtime/lib:$LD_LIBRARY_PATH"' \
        -e '/^exec ros2 launch /c exit 0' "$s/run-universe.sh" > "$script"
  fi
  grep -q '^exit 0$' "$script"
  TIMEFORMAT="setup_cpu,$2,%U,%S"
  time bash "$script" "$2"
  exit
fi
export BUFFER_RUNTIME_ONLY=1 SYNC_SHORT_WAIT=1 ROS_DOMAIN_ID=173 SYNC_DOUBLE_RATE=1
for order in 'native baseline watch' 'baseline watch native' 'watch native baseline'; do
  for arm in $order; do
    isolate=(--stripped)
    if [[ $arm == native ]]; then isolate=(); fi
    bash "${DISPATCH_RUNNER:-experiments/buffer/run-lyrical.sh}" "${isolate[@]}" bash "$0" inside "$arm"
  done
done
