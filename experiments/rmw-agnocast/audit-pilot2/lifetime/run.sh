#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
base=/repo/experiments/rmw-agnocast/audit-pilot2
source candidate/install/local_setup.bash
source "$base/require-pilot.sh" candidate
export AUDIT_SOURCE=/repo/src/rmw_agnocast
colcon build --base-paths "$base/probe" --executor sequential --build-base audit-candidate/build --install-base audit-candidate/install --cmake-args -DCMAKE_BUILD_TYPE=Release
export ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast ROS_DISABLE_LOANED_MESSAGES=0
ulimit -c 0
bin=audit-candidate/install/pilot_audit/lib/pilot_audit
hook=/hook/libagnocast_heaphook.so
LD_PRELOAD=$hook "$bin/scope"
result=0
for reader in background direct; do
  unset AGNOCAST_RMW_POLL_TOPIC
  if [[ $reader == direct ]]; then export AGNOCAST_RMW_POLL_TOPIC=/lifetime; fi
  for mode in registration retain shutdown footprint; do
    rc=0
    timeout -k 2 20 env LD_PRELOAD=$hook "$bin/lifetime" "$mode" || rc=$?
    echo "result $reader $mode $rc"
    if ((rc)); then result=1; fi
  done
done
exit "$result"
'
