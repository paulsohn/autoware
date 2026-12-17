#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
colcon build --paths "$base/release" --executor sequential --build-base release/base/build --install-base release/base/install --cmake-args -DCMAKE_BUILD_TYPE=Release
timeout 30 env ROS_DOMAIN_ID=89 LD_PRELOAD=/hook/libagnocast_heaphook.so release/base/install/release_audit/bin/release_probe installed race /work/candidate/install/agnocastlib/lib/libagnocast.so
'
