#!/bin/bash
# Reuse the previously built pilot overlays. Run the frozen defects in isolated processes.
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
d=experiments/rmw-agnocast/audit-pilot2
out=$(mktemp -d build/composition/recheck.XXXXXXXX)
echo "$out"
runner=experiments/rmw-agnocast/composition/run.sh
bash "$d/run.sh" >"$out/frozen" 2>&1 || grep -q '^result .* [1-9]' "$out/frozen"
test "$(grep -c '^result ' "$out/frozen")" = 22
bash "$runner" shell bash /repo/$d/inside.sh candidate >"$out/candidate" 2>&1
for arm in candidate scoped planned portable; do
  echo "Contracts $arm"
  bash "$runner" shell bash -ec '
    source candidate/install/local_setup.bash
    source "$1/install/local_setup.bash"
    source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh "$1"
    export ROS_DOMAIN_ID=89 AGNOCAST_HOOK=/hook/libagnocast_heaphook.so
    ctest --test-dir "$1/build/rmw_agnocast" -j1 --output-on-failure
  ' bash "$arm" >"$out/$arm-contracts" 2>&1
  test "$(grep -c ' Passed ' "$out/$arm-contracts")" = 27
done
bash "$runner" shell env THROW_ON_WORKER=1 bash /repo/$d/portable/run.sh "$@" >"$out/portable" 2>&1
