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
export RMW_AGNOCAST_TRANSIENT_HISTORY_LIMIT=3
ulimit -c 0
bin=audit-candidate/install/pilot_audit/lib/pilot_audit/recovery
for arm in original report retry; do
  libs=$LD_LIBRARY_PATH
  if [[ $arm != original ]]; then libs=/work/recovery/report/install/rmw_agnocast/lib:$libs; fi
  libs=/work/recovery/$arm/install/agnocastlib/lib:$libs
  for type in fixed text image; do
    for path in ordinary loan serialized; do
      for fault in 1 2 -1; do
        if [[ $arm == original && ( $type != fixed || $fault == 2 ) ]]; then continue; fi
        rc=0
        timeout -k 2 10 env LD_PRELOAD=/hook/libagnocast_heaphook.so LD_LIBRARY_PATH=$libs \
          "$bin" "$arm" "$type" "$path" "$fault" || rc=$?
        echo "exit $rc"
        if [[ $arm == original ]]; then test "$rc" = 1; else test "$rc" = 0; fi
      done
    done
  done
done
'
