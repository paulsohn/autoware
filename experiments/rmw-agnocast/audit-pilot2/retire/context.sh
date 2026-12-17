#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell env ARM="${1:-retire-slot}" bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
source "$ARM/install/local_setup.bash"
source "$base/require-pilot.sh" "$ARM"
export READER_SOURCE="/work/$ARM/rmw_agnocast"
if [[ $ARM == candidate ]]; then export READER_SOURCE=/repo/src/rmw_agnocast; fi
export ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast
ulimit -c 0
p=context-$ARM
colcon build --paths "$base/retire/context" --executor sequential --build-base "$p/build" --install-base "$p/install" --cmake-args -DCMAKE_BUILD_TYPE=Release
for route in worker direct; do
  unset AGNOCAST_RMW_POLL_TOPIC
  if [[ $route == direct ]]; then export AGNOCAST_RMW_POLL_TOPIC=/retire; fi
  for api in rcl rclcpp; do
    for mode in external inline; do
      timeout -k 1 25 env LD_PRELOAD=/hook/libagnocast_heaphook.so "$p/install/context_audit/bin/context_check" "$ARM" "$api" "$mode"
    done
  done
done
'
