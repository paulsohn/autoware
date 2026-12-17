#!/bin/bash
# Requires the frozen composition build and the completed audit candidate.
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
audit=experiments/rmw-agnocast/audit-pilot2
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
audit=/repo/experiments/rmw-agnocast/audit-pilot2
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh candidate
bash "$audit/path-build.sh"
source ros/install/local_setup.bash
source candidate/install/local_setup.bash
ulimit -c 0
python3 -u "$audit/path-run.py"
' | tee build/composition/path-latest.log
folder=$(sed -n 's|^/work/path-|path-|p' build/composition/path-latest.log)
python3 "$audit/path-summary.py" "build/composition/$folder/samples.csv"
