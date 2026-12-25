#!/usr/bin/env bash
set -eo pipefail
source /opt/ros/lyrical/setup.bash
source install/local_setup.bash
export AGNOCAST_HOOK=/libagnocast_heaphook.so OPENBLAS_NUM_THREADS=1
export EXPECTED_DRIVER_ID=$(cat /driver.id) HOOK_SHA256=$(cat /hook.id)
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><Peers><Peer Address="127.0.0.1"/></Peers></Discovery></Domain></CycloneDDS>'
if [[ -d install/agnocast_transport ]]; then
  for stack in native rmw view cyclone; do
    python3 /payload.py "$stack" "/logs/$stack" --smoke
  done
  /opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd >/logs/router.log 2>&1 &
  router=$!
  trap 'kill -INT "$router" || true; wait "$router" || true' EXIT
  sleep 1
  kill -0 "$router"
  python3 /payload.py zenoh /logs/zenoh --smoke
else
  python3 /payload.py coupled /logs/coupled --smoke
fi
