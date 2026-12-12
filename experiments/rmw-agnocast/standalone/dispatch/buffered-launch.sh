#!/usr/bin/env bash
# Inside a fresh container with private /tmp. Both arms use the same
# component binaries, including the private native stage build.
set -eu
u=/ws/build/dispatch/universe
arm=$1
mode=$2
shift 2
launch=$u/dual-history-reuse/sink.launch.py
if [[ $arm == native ]]; then launch=$u/native-dual-history-reuse/sink.launch.py; fi
if [[ $mode == buffered ]]; then
  export SYNC_STAGE_TRACE=1
  sed '/^    sync_env =/i\    env["LD_PRELOAD"] = env.get("LD_PRELOAD", os.environ.get("LD_PRELOAD", "")) + ":/ws/build/dispatch/universe/buffer-stages.so"' "$launch" > /tmp/buffered.launch.py
  launch=/tmp/buffered.launch.py
fi
if [[ $arm == native ]]; then
  export LD_LIBRARY_PATH="$u/native-stages:$LD_LIBRARY_PATH"
fi
ros2 launch "$launch" "$@"
if [[ $mode == buffered ]]; then
  echo buffered_events
  cat /tmp/stages-*.csv
fi
