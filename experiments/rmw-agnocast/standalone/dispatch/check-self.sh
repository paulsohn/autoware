#!/usr/bin/env bash
# In the stripped Lyrical runtime, run one private RMW at a time.
set -e
source build/standalone/release-path/install/local_setup.bash
source build/gateway-index-lookup/install/local_setup.bash
source build/float-copy-adoption/experiment/install/local_setup.bash
test ! -e /opt/ros/lyrical/lib/libddsc.so
export RMW_IMPLEMENTATION=rmw_agnocast ROS_DOMAIN_ID=176 ROS_DISABLE_LOANED_MESSAGES=0
export AGNOCAST_RMW_POLL_TOPIC=/poll_check_topic AGNOCAST_BRIDGE_MODE=OFF
export LD_LIBRARY_PATH="/ws/build/dispatch/self/$1:/ws/build/dispatch/control:$LD_LIBRARY_PATH"
export EXPECT_SKIP=0
if [[ $1 == skip ]]; then export EXPECT_SKIP=1; fi
for route in 0 1; do
  for reuse in 0 1 drain; do
    export AGNOCAST_RMW_READY_ROUTE=$route AGNOCAST_RMW_REUSE_WAIT_FD=$reuse
    echo "$1 route=$route reuse=$reuse"
    timeout -k 2 18 env LD_PRELOAD=/ws/build/rehearsal-confirm/libagnocast_heaphook.so \
      "${2:-build/standalone/poll-probe/poll_check}"
  done
done
