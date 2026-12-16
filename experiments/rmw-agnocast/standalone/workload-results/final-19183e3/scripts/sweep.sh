set -eu
source build/early/generic/final-19183e3/host.sh
mkdir -p -m775 "$f/sweep"
for item in "$@"; do
 arm=${item%-*}
 flags=()
 if [[ $arm == cpp ]];then flags=(--stripped);fi
 echo "$(date -Iseconds) $item"
 bash build/early/runtime.sh "${flags[@]}" bash -ec '
  source build/migration-guide/install/local_setup.bash
  source build/standalone/o3-install/local_setup.bash
  source build/standalone/release-path/install/local_setup.bash
  source build/standalone/release-cie/install/local_setup.bash
  export ROS_DOMAIN_ID=173 AGNOCAST_BRIDGE_MODE=OFF AGNOCAST_NO_DISCOVERY_AGENT=1
  export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"lo\"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address=\"127.0.0.1\"/></Peers></Discovery></Domain></CycloneDDS>"
  case $1 in
  cpp)
    arm=b; source build/early/generic/select-wait/env.sh
    export PATH_BENCH_EXPECT_RMW=/ws/build/early/generic/review-990eb5c/install/rmw_agnocast/lib/librmw_agnocast.so
    export LD_LIBRARY_PATH="${PATH_BENCH_EXPECT_RMW%/*}:$LD_LIBRARY_PATH"
    cmp "$PATH_BENCH_EXPECT_RMW" "$3/fixed.so";;
  native|cyclone) export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp;;
  zenoh) export RMW_IMPLEMENTATION=rmw_zenoh_cpp
    /opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd &
    router=$!
    trap "kill -INT $router; wait $router" EXIT
    sleep .5; kill -0 "$router";;
  esac
  python3 "$3/sweep.py" "$1" "$2"
  :
 ' bash "$arm" "${item#*-}" "$f"
done
