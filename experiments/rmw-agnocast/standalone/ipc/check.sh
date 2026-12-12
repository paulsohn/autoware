#!/usr/bin/env bash
# Run in the stripped Lyrical test environment.
set -e
if [[ $1 == ros ]]; then
  source "$(dirname "$0")/environment.sh"
else
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/perception-replay/install/local_setup.bash
  source build/migration-guide/install/local_setup.bash
  source build/standalone/release-path/install/local_setup.bash
fi
prefix=/ws/build/ipc-stage/$1/install
source "$prefix/local_setup.bash"
export RMW_IMPLEMENTATION=rmw_agnocast
export LD_PRELOAD=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
test "$(ros2 pkg prefix rmw_agnocast)" = "$prefix/rmw_agnocast"
ldd "$prefix/rmw_agnocast/lib/librmw_agnocast.so" | grep -F "libagnocast.so => $prefix/agnocastlib/lib/libagnocast.so"
here=$(dirname "$0")/..
bash "$here/check.sh" build/standalone/qualified-probe/topic_check
python3 "$here/check-cloud.py" --nested
for mode in contract mixed; do
  build/road/c-cloud/contract "$mode"
done
export AGNOCAST_RMW_POLL_TOPIC=/poll_check_topic ROS_DOMAIN_ID=176
for reuse in '' 1 drain; do
  AGNOCAST_RMW_REUSE_WAIT_FD=$reuse timeout -k 2 12 build/standalone/poll-probe/poll_check
done
unset AGNOCAST_RMW_POLL_TOPIC
probe=/ws/build/rmw-agnocast/load-install/agnocast_rmw_loan_probe/lib/agnocast_rmw_loan_probe/loadable_probe
export AGNOCAST_RMW_HOST_VIEW=1 AGNOCAST_VIEW_ADDRESS_FILE=view-address ROS_DISABLE_LOANED_MESSAGES=0
for mode in view loan; do
  cd "$(mktemp -d)"
  if [[ $mode == loan ]]; then export AGNOCAST_RMW_HOST_LOAN=1; fi
  timeout 25 "$probe" reader host-cloud &
  reader=$!
  timeout 25 "$probe" writer host-cloud
  wait "$reader"
done
