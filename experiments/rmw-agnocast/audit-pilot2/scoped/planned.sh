#!/bin/bash
# Run after scoped/replay.sh, keeping the same application binary.
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
audit=experiments/rmw-agnocast/audit-pilot2
out=build/composition/planned
mkdir -p "$out"
if [[ ! -e $out/rmw_agnocast ]]; then
  cp -a src/rmw_agnocast "$out/"
  patch -d "$out/rmw_agnocast" -p1 < "$audit/scoped/planned.patch"
fi
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source ros/install/local_setup.bash
source candidate/install/local_setup.bash
export ROS_DOMAIN_ID=89 AGNOCAST_HOOK=/hook/libagnocast_heaphook.so
colcon --log-base planned/log build --paths planned/rmw_agnocast --executor sequential --build-base planned/build --install-base planned/install --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_POLICY_VERSION_MINIMUM=3.5
source planned/install/local_setup.bash
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh planned
ctest --test-dir planned/build/rmw_agnocast -j1 --output-on-failure
ulimit -c 0
python3 -u /repo/experiments/rmw-agnocast/audit-pilot2/path-run.py planned
'
