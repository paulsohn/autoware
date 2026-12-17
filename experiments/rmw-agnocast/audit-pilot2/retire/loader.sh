#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell env ARM="${1:-retire-final}" bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
source "$ARM/install/local_setup.bash"
source "$base/require-pilot.sh" "$ARM"
export ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast
ulimit -c 0
p=loader-$ARM
colcon build --paths "$base/retire/loader" --executor sequential --build-base "$p/build" --install-base "$p/install" --cmake-args -DCMAKE_BUILD_TYPE=Release
run_loader() {
  timeout -k 1 9 env LD_PRELOAD=/hook/libagnocast_heaphook.so "$p/install/loader_audit/bin/loader_check" "$1" "$pilot_prefix/librmw_agnocast.so"
}
run_loader empty
run_loader external
ready_dir=$(mktemp -d)
for mode in inline exit; do
for trial in {1..10}; do
  export LOADER_READY="$ready_dir/$mode-$trial"
  run_loader "$mode" &
  receiver=$!
  for poll in {1..200}; do
    if [[ -s $LOADER_READY ]]; then break; fi
    sleep 0.01
  done
  test -s "$LOADER_READY"
  timeout -k 1 9 env LD_PRELOAD=/hook/libagnocast_heaphook.so "$p/install/loader_audit/bin/loader_sender"
  wait "$receiver"
done
done
'
