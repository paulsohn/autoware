#!/usr/bin/env bash
# Use the fresh workspace for the complete run, including the MCAP reader.
set -e
here=$(dirname "$0")
source "$here/environment.sh"
if [[ $1 == check ]]; then exec python3 "$here/../road/check.py" "$2" "$3"; fi
test ! -e /opt/ros/lyrical/lib/libddsc.so
export RMW_IMPLEMENTATION=rmw_agnocast
export LD_PRELOAD=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
export ROAD_C_CLOUD=1 ROAD_PREFIX="$IPC_ROOT/install"
if [[ $1 == paired ]]; then export ROAD_EDGE=paired SYNC_SHORT_WAIT=1; fi
exec python3 -u "$here/../road/drive.py" "$1" "$2" "$3" "$4"
