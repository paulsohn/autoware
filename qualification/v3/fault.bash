#!/usr/bin/env bash
# Only for the disposable guest with a deliberate /active receive failure.
set -eo pipefail
source /opt/ros/lyrical/setup.bash
source install/local_setup.bash
export RMW_IMPLEMENTATION=rmw_agnocast ROS_DISABLE_LOANED_MESSAGES=1
bad=0
LD_PRELOAD=/libagnocast_heaphook.so install/v3_reliability/bin/fault_isolation || bad=1
for mode in admission_single admission_multi admission_events; do
  status=0
  timeout 15 env LD_PRELOAD=/libagnocast_heaphook.so build/rmw_agnocast/test/admission_check "$mode" 2>&1 |
    awk '/receive IPC batch: Cannot allocate memory/ {n++} NR<=3 {print} END {print n+0}' >"/logs/$mode" || status=$?
  count=$(tail -1 "/logs/$mode")
  echo "$mode exit=$status errors=$count"
  test "$status" = 1 || bad=1
  test "$count" = 1 || bad=1
done
test "$bad" = 0
