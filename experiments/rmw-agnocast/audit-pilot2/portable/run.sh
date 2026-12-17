set -eo pipefail
source ros/install/local_setup.bash
source candidate/install/local_setup.bash
ulimit -c 0
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh portable
python3 -u /repo/experiments/rmw-agnocast/audit-pilot2/portable/run.py "$@"
