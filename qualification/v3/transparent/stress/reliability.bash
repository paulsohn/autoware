#!/usr/bin/env bash
# Only run in the isolated qualification guest.
set -eo pipefail
test -f /driver.id
source /opt/ros/lyrical/setup.bash
source install/local_setup.bash
export RMW_IMPLEMENTATION=rmw_agnocast LOAN_PROBE=route ROS_DISABLE_LOANED_MESSAGES=0
export AGNOCAST_HOOK=/libagnocast_heaphook.so
LD_PRELOAD="$AGNOCAST_HOOK" install/rmw_agnocast/lib/rmw_agnocast/check_runtime --json --require-deferred-history
ulimit -c 0
bad=0
for mode in overlap cancel fill borrow fallback nested unwind direct handoff; do
  rc=0
  timeout 60 env LD_PRELOAD="$AGNOCAST_HOOK" install/route_tests/bin/stress "$mode" >"/logs/$mode" 2>&1 || rc=$?
  echo "mode=$mode exit=$rc"
  tail -8 "/logs/$mode"
  if [[ $rc != 0 ]] || ! grep -qx "PASS $mode" "/logs/$mode"; then bad=1;fi
done
python3 -u /ws/qualification/v3/crash.py
test "$bad" = 0
