#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell env BASELINE="${BASELINE:-0}" ARM="${1:-candidate}" bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
export READER_SOURCE=/repo/src/rmw_agnocast
if [[ $ARM != candidate ]]; then
  source "$ARM/install/local_setup.bash"
  source "$base/require-pilot.sh" "$ARM"
  export READER_SOURCE="/work/$ARM/rmw_agnocast"
fi
export ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast ROS_DISABLE_LOANED_MESSAGES=0
ulimit -c 0
colcon build --paths "$base/retire" --executor sequential --build-base probe-$ARM/build --install-base probe-$ARM/install --cmake-args -DCMAKE_BUILD_TYPE=Release
for route in worker direct; do
  unset AGNOCAST_RMW_POLL_TOPIC
  if [[ $route == direct ]]; then export AGNOCAST_RMW_POLL_TOPIC=/retire; fi
  if [[ $BASELINE == 0 ]]; then
    timeout -k 1 15 env LD_PRELOAD=/hook/libagnocast_heaphook.so probe-$ARM/install/retire_audit/bin/barrier_check "$ARM"
  fi
  for mode in single multi events retain clear shutdown pin raw last batch; do
    rc=0
    timeout -k 1 12 env LD_PRELOAD=/hook/libagnocast_heaphook.so probe-$ARM/install/retire_audit/bin/retire_check "$ARM" "$mode" || rc=$?
    echo "exit $route $mode $rc"
    expected=0
    if [[ $BASELINE == 1 && $mode =~ ^(raw|last|batch)$ ]]; then expected=86; fi
    test "$rc" = "$expected"
  done
done
'
