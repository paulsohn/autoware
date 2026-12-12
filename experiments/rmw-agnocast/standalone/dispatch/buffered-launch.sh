#!/usr/bin/env bash
# Inside a fresh container with private /tmp. Both arms use the same
# component binaries, including the private native stage build.
set -eu
u=/ws/build/dispatch/universe
arm=$1
mode=$2
shift 2
launch=$u/dual-history-reuse/sink.launch.py
if [[ -n ${SYNC_COMPLETION:-} ]]; then launch=$u/$SYNC_COMPLETION/sink.launch.py; fi
if [[ ${SYNC_COMPLETION:-} == executors ]]; then export SYNC_RECEIVER_EXECUTOR=$arm; fi
unset SYNC_DEFER_POINTS
if [[ $mode == deferred ]]; then
  export SYNC_DEFER_POINTS=1
  mode=control
fi
if [[ $arm == native ]]; then launch=$u/native-dual-history-reuse/sink.launch.py; fi
if [[ $mode != control ]]; then
  export SYNC_STAGE_TRACE=1
  sed '/^    sync_env =/i\    env["LD_PRELOAD"] = env.get("LD_PRELOAD", os.environ.get("LD_PRELOAD", "")) + ":/ws/build/dispatch/universe/buffer-stages.so"' "$launch" > /tmp/buffered.launch.py
  launch=/tmp/buffered.launch.py
  if [[ $mode == receiver ]]; then
    sed -i '/^    sink = Node/i\    sink_env.update(PATH_STACK_LOG="/tmp/receiver.csv", LD_PRELOAD=env["LD_PRELOAD"] + ":/ws/build/dispatch/universe/tagged/receiver.so:/ws/build/dispatch/universe/tagged/libagnocast.so")' "$launch"
    if [[ ${SYNC_COMPLETION:-} == completion ]]; then
      sed -i 's@universe/tagged/receiver.so@universe/completion/receiver.so@' "$launch"
    fi
  fi
fi
if [[ $arm == direct ]]; then
  sed '/^    sink = Node/i\    sink_env["AGNOCAST_RMW_POLL_TOPIC"] = "/output"' "$launch" > /tmp/direct.launch.py
  launch=/tmp/direct.launch.py
elif [[ $arm == fast ]]; then
  sed '/^    sink = Node/i\    sink_env.update(AGNOCAST_RMW_POLL_TOPIC="/output", AGNOCAST_RMW_READY_ROUTE="1", AGNOCAST_RMW_REUSE_WAIT_FD="drain")' "$launch" > /tmp/fast.launch.py
  launch=/tmp/fast.launch.py
fi
if [[ $arm == native ]]; then
  export LD_LIBRARY_PATH="$u/native-stages:$LD_LIBRARY_PATH"
fi
if [[ ${SYNC_CPU_WINDOW:-} == 1 ]]; then
  python3 experiments/rmw-agnocast/standalone/dispatch/cpu-window.py "$launch" "$@"
else
  ros2 launch "$launch" "$@"
fi
if [[ $mode != control ]]; then
  echo buffered_events
  cat /tmp/stages-*.csv
  if [[ $mode == receiver ]]; then
    echo receiver_events
    cat /tmp/receiver.csv
  fi
fi
