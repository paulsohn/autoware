#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell env ARMS="${1:-retire-slot retire-join}" bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
export ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast RMW_AGNOCAST_TRANSIENT_HISTORY_LIMIT=1
ulimit -c 0
colcon build --paths "$base/retire/group" --executor sequential --build-base retire-group/build --install-base retire-group/install --cmake-args -DCMAKE_BUILD_TYPE=Release
for arm in $ARMS; do
  (
    source "$arm/install/local_setup.bash"
    source "$base/require-pilot.sh" "$arm"
    for mode in group loss; do
      rc=0
      timeout -k 1 25 env LD_PRELOAD=/hook/libagnocast_heaphook.so retire-group/install/group_audit/bin/group_check "$arm" "$mode" || rc=$?
      echo "exit $arm $mode $rc"
      expected=0
      if [[ $arm == retire-join && $mode == loss ]]; then expected=4; fi
      test "$rc" = "$expected"
    done
  )
done
'
