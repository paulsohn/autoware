#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
python3 experiments/rmw-agnocast/audit-pilot2/recovery/prepare.py original retry report
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh candidate
for arm in original retry report; do
  p=recovery/$arm
  paths=("$p/agnocastlib")
  if [[ $arm == report ]]; then paths+=("$p/rmw_agnocast"); fi
  colcon --log-base "$p/log" build --executor sequential --build-base "$p/build" --install-base "$p/install" --paths "${paths[@]}" --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5
done
'
