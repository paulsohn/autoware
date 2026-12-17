#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
d=experiments/rmw-agnocast/audit-pilot2
out=build/composition/portable
mkdir -p "$out"
if [[ ! -e $out/source ]]; then
  cp -a src/rmw_agnocast "$out/source"
  patch -d "$out/source" -p1 < "$d/scoped/planned.patch"
fi
cp "$d/portable/hook.cpp" "$out/source/src/"
grep -q "src/hook.cpp" "$out/source/CMakeLists.txt" || sed -i '/^  src\/rmw.cpp$/a\  src/hook.cpp' "$out/source/CMakeLists.txt"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
colcon --log-base portable/log build --paths portable/source --executor sequential --build-base portable/build --install-base portable/install --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_POLICY_VERSION_MINIMUM=3.5
source portable/install/local_setup.bash
export ROS_DOMAIN_ID=89 AGNOCAST_HOOK=/hook/libagnocast_heaphook.so
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh portable
ctest --test-dir portable/build/rmw_agnocast -j1 --output-on-failure
'
