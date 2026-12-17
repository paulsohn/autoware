#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
colcon build --paths "$base/retire/rpc" --executor sequential --build-base rpc-retire/build --install-base rpc-retire/install --cmake-args -DCMAKE_BUILD_TYPE=Release
ulimit -c 0
python3 "$base/retire/rpc/delivery.py" rpc-retire/install/rpc_retirement/bin/delivery
'
