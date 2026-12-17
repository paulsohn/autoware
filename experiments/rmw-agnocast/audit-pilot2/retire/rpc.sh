#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
colcon build --paths "$base/retire/rpc" --executor sequential --build-base rpc-retire/build --install-base rpc-retire/install --cmake-args -DCMAKE_BUILD_TYPE=Release
for mode in inline_ack external_ack inline_now external_now; do
rc=0
timeout 60 env ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast LD_PRELOAD=/hook/libagnocast_heaphook.so rpc-retire/install/rpc_retirement/bin/rpc_probe "$mode" || rc=$?
echo "$mode exit=$rc"
if [[ $mode == *_ack || $rc != 4 ]]; then test "$rc" = 0; fi
done
'
