#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
source recovery/clean/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" recovery/clean
p=recovery/direct
colcon build --paths "$base/recovery/direct" --executor sequential --build-base "$p/build" --install-base "$p/install" --cmake-args -DCMAKE_BUILD_TYPE=Release
for arm in clean report retry; do
  timeout 10 env LD_PRELOAD=/hook/libagnocast_heaphook.so ROS_DOMAIN_ID=89 \
    LD_LIBRARY_PATH=/work/recovery/$arm/install/agnocastlib/lib:$LD_LIBRARY_PATH \
    "$p/install/transport_recovery/bin/check_transport" "$arm"
done
'
