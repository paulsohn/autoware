#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
colcon build --paths "$base/creation" --executor sequential --build-base creation/build --install-base creation/install --cmake-args -DCMAKE_BUILD_TYPE=Release
timeout 60 env ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast LD_PRELOAD=/hook/libagnocast_heaphook.so creation/install/creation_audit/bin/creation_check
'
