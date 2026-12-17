#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
base=/repo/experiments/rmw-agnocast/audit-pilot2
source candidate/install/local_setup.bash
source "$base/require-pilot.sh" candidate
colcon build --paths "$base/mapping" --executor sequential --build-base mapping/build \
  --install-base mapping/install --cmake-args -DCMAKE_BUILD_TYPE=Release
export ROS_DOMAIN_ID=89
ulimit -c 0
python3 "$base/mapping/run.py"
'
