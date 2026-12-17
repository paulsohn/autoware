#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
python3 experiments/rmw-agnocast/audit-pilot2/mapping/prepare.py
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
base=/repo/experiments/rmw-agnocast/audit-pilot2
source candidate/install/local_setup.bash
source "$base/require-pilot.sh" candidate
for arm in stop isolate; do
  p=mapping/$arm
  colcon --log-base "$p/log" build --paths "$p/agnocastlib" --executor sequential \
    --build-base "$p/build" --install-base "$p/install" --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
done
colcon build --paths "$base/mapping" --executor sequential --build-base mapping/build \
  --install-base mapping/install --cmake-args -DCMAKE_BUILD_TYPE=Release
export ROS_DOMAIN_ID=89
ulimit -c 0
python3 "$base/mapping/run.py"
export AGNOCAST_HOOK=/hook/libagnocast_heaphook.so RMW_IMPLEMENTATION=rmw_agnocast
export LD_LIBRARY_PATH=/work/mapping/isolate/install/agnocastlib/lib:$LD_LIBRARY_PATH
LD_PRELOAD=$AGNOCAST_HOOK mapping/isolate/build/agnocastlib/test_ipc
echo "PASS transport suite"
ctest --test-dir candidate/build/rmw_agnocast -j1 --output-on-failure
'
