#!/usr/bin/env bash
# Inside the existing Lyrical memory guard.
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
set -e
source build/agnocast-lyrical/install/local_setup.bash
source build/rmw-agnocast/install/local_setup.bash
source build/rmw-agnocast/load-install/local_setup.bash
source build/universe-sync/install/local_setup.bash
source build/universe-pipeline/install/local_setup.bash
source build/perception-replay/install/local_setup.bash
source build/tracker-replay/install/local_setup.bash
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address="127.0.0.1"/></Peers></Discovery></Domain></CycloneDDS>'
export LD_LIBRARY_PATH="/ws/build/standalone/o3-install/agnocastlib/lib:/ws/build/standalone/release-path/install/rclcpp/lib:$LD_LIBRARY_PATH"
export SYNC_CROP_COMPONENT_PREFIX=/ws/build/agnocast-lyrical/install/universe_crop_benchmark
if [[ $1 == standalone ]]; then
  source build/standalone/release-cie/install/local_setup.bash
  source build/standalone/poll-install/local_setup.bash
  test ! -e /opt/ros/lyrical/lib/libddsc.so
  export RMW_IMPLEMENTATION=rmw_agnocast
  export LD_PRELOAD=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
  export SYNC_CIE_EXECUTABLE=/ws/build/universe-pipeline/obj/universe_sync_benchmark/sync_standalone_cie
fi
source build/road/install/local_setup.bash
export TRACKER_PREFIX=/ws/build/tracker-replay/install/autoware_multi_object_tracker
export LD_LIBRARY_PATH="/ws/build/dispatch/pending/baseline:/ws/build/dispatch/control:/ws/build/perception-replay/install/universe_detection_replay/lib:/ws/build/universe-pipeline/install/universe_sync_benchmark/lib:$LD_LIBRARY_PATH"
case $1 in
  standalone|cyclone) ;;
  zenoh) export RMW_IMPLEMENTATION=rmw_zenoh_cpp ;;
  check) exec python3 "$(dirname "$0")/check.py" "$2" "$3" ;;
  *) exit 2 ;;
esac
python3 -u "$(dirname "$0")/drive.py" "$@"
