set -e
f=build/early/generic/compose18
export AGNOCAST_NO_DISCOVERY_AGENT=1 AGNOCAST_BRIDGE_MODE=OFF ROS_DOMAIN_ID=87 SYNC_SHORT_WAIT=1
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address="127.0.0.1"/></Peers></Discovery></Domain></CycloneDDS>'
case "$BENCH_VARIANT" in
 candidate)
  source build/early/a2/environment.sh
  source "$f/env.sh"
  export BENCH_BIN=candidate ROS_DISABLE_LOANED_MESSAGES=0
  ;;
 *)
  source build/agnocast-lyrical/install/local_setup.bash
  source build/rmw-agnocast/install/local_setup.bash
  source build/rmw-agnocast/load-install/local_setup.bash
  source build/universe-sync/install/local_setup.bash
  source build/universe-pipeline/install/local_setup.bash
  if [[ $BENCH_VARIANT == native ]];then
    source build/universe-pipeline-native/install/local_setup.bash
    export BENCH_BIN=native
  else
    export BENCH_BIN=network
    if [[ $BENCH_VARIANT == zenoh ]];then export RMW_IMPLEMENTATION=rmw_zenoh_cpp;fi
    export LD_LIBRARY_PATH="/ws/build/agnocast-lyrical/install/universe_crop_benchmark/lib:$LD_LIBRARY_PATH"
  fi
  source build/standalone/release-cie/install/local_setup.bash
  export LD_LIBRARY_PATH="/ws/build/standalone/o3-install/agnocastlib/lib:/ws/build/standalone/release-path/install/rclcpp/lib:$LD_LIBRARY_PATH"
  ;;
esac
exec python3 -u "$f/graph.py" "$@"
