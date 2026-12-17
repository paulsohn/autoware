#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
export ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast EXTENDED_MATCH_CHECK=1
colcon build --paths "$base/matches" --executor sequential --build-base matches/build --install-base matches/install --cmake-args -DCMAKE_BUILD_TYPE=Release
timeout 45 python3 "$base/matches/check.py" candidate
'
