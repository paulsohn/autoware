#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
p=release/ros
colcon build --paths "$base/release/ros" --executor sequential --build-base "$p/build" --install-base "$p/install" --cmake-args -DCMAKE_BUILD_TYPE=Release
export RMW_IMPLEMENTATION=rmw_agnocast ROS_DOMAIN_ID=89 ROS_DISABLE_LOANED_MESSAGES=0
ulimit -c 0
for arm in installed stop clean; do
  (
    if [[ $arm != installed ]]; then
      source "release/$arm/install/local_setup.bash"
      source "$base/require-pilot.sh" "release/$arm"
    fi
    modes=(normal)
    if [[ $arm == stop ]]; then modes=(once persistent invalid); fi
    for route in worker direct; do
      unset AGNOCAST_RMW_POLL_TOPIC
      if [[ $route == direct ]]; then export AGNOCAST_RMW_POLL_TOPIC=/release; fi
      for mode in "${modes[@]}"; do
        timeout 20 env LD_PRELOAD=/hook/libagnocast_heaphook.so "$p/install/release_ros/bin/release_ros_check" "$arm" "$mode"
      done
    done
  )
done
'
