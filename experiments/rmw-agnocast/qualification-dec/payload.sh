set -eo pipefail
o=build/composition/dec
mkdir -p "$o/sweep"
for item in "$@"; do
 echo "$(date -Is) $item"
 bash "$o/wrapper" shell bash -ec '
 source ros/install/local_setup.bash
 source candidate/install/local_setup.bash
 source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh candidate
 export ROS_DOMAIN_ID=87 AGNOCAST_BRIDGE_MODE=OFF AGNOCAST_NO_DISCOVERY_AGENT=1
 case $1 in
 build)
   source native/install/local_setup.bash
   colcon build --paths /repo/experiments/rmw-agnocast/standalone/workload-results/final-19183e3/scripts/probe --executor sequential --build-base dec/obj --install-base dec/install --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5
   touch dec/native-image.ok
   exit;;
 cpp) export RMW_IMPLEMENTATION=rmw_agnocast;;
 native) source native/install/local_setup.bash;;
 zenoh) export RMW_IMPLEMENTATION=rmw_zenoh_cpp
   /opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd &
   router=$!
   trap "kill -INT $router; wait $router" EXIT
   sleep .5;;
 esac
 python3 /repo/experiments/rmw-agnocast/qualification-dec/payload.py "$1" "$2"
 ' bash "${item%-*}" "${item#*-}"
done
