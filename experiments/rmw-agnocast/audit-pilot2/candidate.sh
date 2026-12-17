#!/bin/bash
# Run from the experiment checkout after the composition build.
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
out=build/composition/candidate
mkdir -p "$out"
cp -a ../rmw_agnocast/src/rcl "$out/"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
base=/repo/experiments/rmw-agnocast/audit-pilot2
build() {
  colcon --log-base candidate/log build --executor sequential --build-base candidate/build \
    --install-base candidate/install --paths "$@" --cmake-args -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DBUILD_TESTING="$testing"
}
testing=OFF
build candidate/rcl /repo/src/rclcpp/rclcpp src/agnocast_buffer
# The frozen composition snapshot predates transport error recovery.
colcon --log-base candidate/log build --executor sequential --build-base candidate/transport-build \
  --install-base candidate/install --paths /repo/src/core/agnocast/src/agnocastlib \
  --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DBUILD_TESTING=OFF
source candidate/install/local_setup.bash
testing=ON
build /repo/src/rmw_agnocast
source candidate/install/local_setup.bash
export ROS_DOMAIN_ID=89 AGNOCAST_HOOK=/hook/libagnocast_heaphook.so
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh candidate
result=0
bash "$base/inside.sh" candidate || result=1
ctest --test-dir candidate/build/rmw_agnocast -j1 --output-on-failure || result=1
exit "$result"
'
