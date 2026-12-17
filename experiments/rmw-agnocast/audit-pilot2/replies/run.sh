#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
colcon build --paths "$base/retire/rpc" --executor sequential --build-base rpc-retire/build --install-base rpc-retire/install --cmake-args -DCMAKE_BUILD_TYPE=Release
ulimit -c 0
for arm in candidate reply-window; do
  source "$arm/install/local_setup.bash"
  source "$base/require-pilot.sh" "$arm"
  export REPLY_ARM="$arm" ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast
  python3 "$base/replies/window.py" rpc-retire/install/rpc_retirement/bin/delivery
  for mode in inline_ack inline_now external_now; do
    rc=0
    timeout 30 env LD_PRELOAD=/hook/libagnocast_heaphook.so rpc-retire/install/rpc_retirement/bin/rpc_probe "$mode" || rc=$?
    echo "$arm $mode exit=$rc"
    if [[ $mode == inline_ack || $rc != 4 ]]; then test "$rc" = 0; fi
  done
done
'
