#!/bin/bash
# Run after the staged path.sh. Keep the working packages unchanged.
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
audit=experiments/rmw-agnocast/audit-pilot2
out=build/composition/scoped
mkdir -p "$out"
if [[ ! -e $out/rmw_agnocast ]]; then
  cp -a src/rmw_agnocast "$out/"
  patch -d "$out/rmw_agnocast" -p1 < "$audit/scoped/loan.patch"
fi
runner=experiments/rmw-agnocast/composition/run.sh
bash "$runner" shell bash -ec '
source candidate/install/local_setup.bash
colcon --log-base scoped/log build --paths scoped/rmw_agnocast --executor sequential --build-base scoped/build --install-base scoped/install --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_POLICY_VERSION_MINIMUM=3.5
source scoped/install/local_setup.bash
export ROS_DOMAIN_ID=89 AGNOCAST_HOOK=/hook/libagnocast_heaphook.so
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh scoped
ctest --test-dir scoped/build/rmw_agnocast -j1 --output-on-failure
'
bash "$runner" shell bash "/repo/$audit/scoped/run.sh"
