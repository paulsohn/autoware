#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
p=build/composition/retire-final
mkdir -p "$p"
cp -a src/rmw_agnocast "$p/"
git apply -p2 --directory="$p" experiments/rmw-agnocast/audit-pilot2/retire/final.patch
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
p=retire-final
colcon --log-base "$p/log" build --paths "$p/rmw_agnocast" --executor sequential --build-base "$p/build" --install-base "$p/install" --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
source "$p/install/local_setup.bash"
source "$base/require-pilot.sh" "$p"
export ROS_DOMAIN_ID=89 AGNOCAST_HOOK=/hook/libagnocast_heaphook.so
ctest --test-dir "$p/build/rmw_agnocast" -j1 --output-on-failure
'
