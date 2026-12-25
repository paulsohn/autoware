#!/usr/bin/env bash
# Run only in the disposable VM with a read-only /ws mount and writable /logs.
set -eo pipefail
test -f /driver.id
test "$(cat /sys/module/agnocast/version)" = 3.0.0
test "$(cat /sys/module/agnocast/srcversion)" = "$(cat /driver.id)"
cd /ws
source /opt/ros/lyrical/setup.bash
source install/local_setup.bash
export AGNOCAST_NO_DISCOVERY_AGENT=1 AGNOCAST_BRIDGE_MODE=off ENABLE_AGNOCAST=1
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces><AllowMulticast>false</AllowMulticast></General></Domain></CycloneDDS>'
export OPENBLAS_NUM_THREADS=1
hook=/libagnocast_heaphook.so
bin=install/agnocast_sample_application/lib/agnocast_sample_application
children=()
stop_children() {
  local child
  for child in "${children[@]}"; do kill -INT "$child" || true; done
  for child in "${children[@]}"; do wait "$child"; done
  children=()
}
trap stop_children EXIT
start() {
  LD_PRELOAD="$hook" "$bin/$1" >"/logs/$1.log" 2>&1 &
  children+=("$!")
}
expect() {
  for i in {1..150}; do
    if grep -m1 -F "$2" "/logs/$1.log"; then return; fi
    sleep 0.1
  done
  tail "/logs/$1.log"
  return 1
}
start listener
start talker
expect listener 'subscribe message: id='
stop_children
start server
start client
expect client 'Result1: 5050'
expect client 'Result2: 4950'
stop_children
for mode in fixed released held; do
  LD_PRELOAD="$hook" install/native_lifetime/bin/lifetime "$mode"
done
