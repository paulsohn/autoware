#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
python3 experiments/rmw-agnocast/audit-pilot2/recovery/prepare.py clean
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh candidate
p=recovery/clean
colcon --log-base "$p/log" build --executor sequential --build-base "$p/build" --install-base "$p/install" --paths "$p/agnocastlib" "$p/rmw_agnocast" --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_POLICY_VERSION_MINIMUM=3.5
source "$p/install/local_setup.bash"
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh "$p"
export AGNOCAST_HOOK=/hook/libagnocast_heaphook.so ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast
ldd "$p/build/rmw_agnocast/librmw_agnocast.so" | grep "/work/recovery/clean/install/agnocastlib/"
LD_PRELOAD=$AGNOCAST_HOOK "$p/build/agnocastlib/test_ipc"
echo "PASS transport"
ctest --test-dir "$p/build/rmw_agnocast" -j1 --output-on-failure
'
