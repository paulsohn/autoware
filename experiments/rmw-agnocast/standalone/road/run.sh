#!/usr/bin/env bash
# Inside the existing Lyrical memory guard.
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
set -e
if [[ ${BENCH_ROAD_ROS_ONLY:-0} == 1 ]]; then
  exec bash "$(dirname "$0")/../ipc/road.sh" "$@"
fi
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
if [[ ${5:-} == network-edge ]]; then
  [[ $1 == cyclone || $1 == zenoh ]] || exit 2
  export ROAD_EDGE=$1 SYNC_SHORT_WAIT=1
  set -- "$1" "$2" "$3" "$4"
fi
if [[ $1 == native || $1 == paired ]]; then
  export ROAD_EDGE=$1 SYNC_SHORT_WAIT=1
fi
if [[ $1 == native ]]; then
  source build/universe-pipeline-native/install/local_setup.bash
  export AGNOCAST_BRIDGE_MODE=OFF AGNOCAST_NO_DISCOVERY_AGENT=1 SYNC_AUDIT=1
fi
if [[ ( $1 == zenoh || $1 == cyclone ) && ( -n ${ROAD_EDGE:-} || ${BENCH_ROAD_CIE:-0} == 1 ) ]]; then
  source build/standalone/release-cie/install/local_setup.bash
  export SYNC_CIE_EXECUTABLE=/ws/build/universe-pipeline/obj/universe_sync_benchmark/sync_standalone_cie
fi
if [[ $1 == standalone || $1 == paired ]]; then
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
if [[ $1 == native ]]; then
  native=/ws/build/universe-pipeline-native/install
  export LD_LIBRARY_PATH="$native/universe_crop_benchmark/lib:$native/universe_sync_benchmark/lib:$LD_LIBRARY_PATH"
fi
if [[ ${5:-} == candidate ]]; then
  [[ $1 == standalone || $1 == paired ]] || exit 2
  if [[ -n ${BENCH_ROAD_APP:-} ]]; then
    source "$BENCH_ROAD_APP/local_setup.bash"
    export SYNC_CROP_COMPONENT_PREFIX="$BENCH_ROAD_APP/universe_crop_benchmark"
    export LD_LIBRARY_PATH="/ws/install/autoware_agnocast_wrapper/lib:$LD_LIBRARY_PATH"
  fi
  export ROAD_C_CLOUD=1
  export ROAD_PREFIX=${BENCH_ROAD_PREFIX:-/ws/build/road/c-cloud/install}
  export LD_LIBRARY_PATH="$ROAD_PREFIX/rmw_agnocast/lib:$ROAD_PREFIX/agnocastlib/lib:$LD_LIBRARY_PATH"
  set -- "$1" "$2" "$3" "$4"
fi
case $1 in
  standalone|cyclone|native|paired) ;;
  zenoh|zenoh-hook) export RMW_IMPLEMENTATION=rmw_zenoh_cpp ;;
  check) exec python3 "$(dirname "$0")/check.py" "$2" "$3" ;;
  *) exit 2 ;;
esac
if [[ ${5:-} == trace || ${5:-} == direct ]]; then
  export ROAD_PUBLISH_TRACE=$5
  set -- "$1" "$2" "$3" "$4"
fi
if [[ ${5:-} == audit ]]; then
  [[ $1 == zenoh-hook || $1 == standalone ]] || exit 2
  export ROAD_LOAN_AUDIT=1
  set -- "$1" "$2" "$3" "$4"
fi
python3 -u "$(dirname "$0")/drive.py" "$@"
