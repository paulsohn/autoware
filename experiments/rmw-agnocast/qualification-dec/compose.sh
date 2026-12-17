#!/bin/bash
set -eo pipefail
q=experiments/rmw-agnocast/qualification-dec
o=build/composition/dec
mkdir -p "$o"
sed '3d;s/--cpus 2 //g' experiments/rmw-agnocast/composition/run.sh > "$o/wrapper"
bash "$o/wrapper" shell bash -ec '
source ros/install/local_setup.bash
source candidate/install/local_setup.bash
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh candidate
export ROS_DOMAIN_ID=87 AGNOCAST_NO_DISCOVERY_AGENT=1 AGNOCAST_BRIDGE_MODE=OFF
if [[ $1 == build ]];then
 cp -r /repo/experiments/rmw-agnocast/composition/probe dec/
 sed -i "s/create_wall_timer(100ms/create_wall_timer(std::chrono::milliseconds(std::stoi(std::getenv(\"PERIOD\")))/" dec/probe/probe.cpp
 for stack in ros native;do
 (
 if [[ $stack == native ]];then source native/install/local_setup.bash; export ENABLE_AGNOCAST=1; fi
 colcon build --paths dec/probe --executor sequential --build-base dec/$stack/build --install-base dec/$stack/install --cmake-args -DCMAKE_BUILD_TYPE=Release
 )
 done
 exit
fi
stack=$1; shift
if [[ $stack == native ]];then source native/install/local_setup.bash; source dec/native/install/local_setup.bash; export ENABLE_AGNOCAST=1; else source dec/ros/install/local_setup.bash; fi
case $stack in
 agnocast) export LD_PRELOAD=/hook/libagnocast_heaphook.so RMW_IMPLEMENTATION=rmw_agnocast ROS_DISABLE_LOANED_MESSAGES=0;;
 zenoh) export RMW_IMPLEMENTATION=rmw_zenoh_cpp;;
esac
exec python3 -u /work/dec/check.py "$stack" "$@"
' bash "$@"
