#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
base=/repo/experiments/rmw-agnocast/audit-pilot2
source candidate/install/local_setup.bash
source "$base/require-pilot.sh" candidate
export AUDIT_SOURCE=/repo/src/rmw_agnocast
colcon build --base-paths "$base/probe" --executor sequential --build-base audit-candidate/build \
  --install-base audit-candidate/install --cmake-args -DCMAKE_BUILD_TYPE=Release
export ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast ROS_DISABLE_LOANED_MESSAGES=0
ulimit -c 0
bin=audit-candidate/install/pilot_audit/lib/pilot_audit
hook=/hook/libagnocast_heaphook.so
for reader in background direct; do
  unset AGNOCAST_RMW_POLL_TOPIC
  if [[ $reader == direct ]]; then export AGNOCAST_RMW_POLL_TOPIC=/lifetime; fi
  echo "$reader"
  for mode in automatic explicit snapshot overlap; do
    timeout -k 2 25 env LD_PRELOAD=$hook "$bin/retirement" "$mode"
  done
  for mode in registration retain shutdown footprint; do
    timeout -k 2 20 env LD_PRELOAD=$hook "$bin/lifetime" "$mode"
  done
done
unset AGNOCAST_RMW_POLL_TOPIC ROS_DISABLE_LOANED_MESSAGES
export AGNOCAST_HOOK=$hook
ctest --test-dir candidate/build/rmw_agnocast -j1 --output-on-failure
'
