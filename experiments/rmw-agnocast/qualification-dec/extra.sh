set -eu
f=build/early/generic/dec18
export BENCH_ARM=$1 BENCH_WIRE=option-b BENCH_SUBJECT=stage-c
opts=()
if [[ $1 == cpp ]];then opts=(--stripped);fi
bash "$f/road-runtime.sh" "${opts[@]}" timeout -k 8 150 bash -ec '
f=build/early/generic/dec18
mode=$1
if [[ $mode == cpp ]];then mode=standalone;fi
if [[ $2 == sustained ]];then
  export UNIVERSE_RELEASE_CONTROLS=1
  exec bash "$f/sustained.sh" "$mode" "$f/$BENCH_TAG"
fi
if [[ $mode != standalone ]];then
source build/agnocast-lyrical/install/local_setup.bash
source build/rmw-agnocast/load-install/local_setup.bash
source build/universe-sync/install/local_setup.bash
source build/universe-pipeline/install/local_setup.bash
source build/standalone/o3-install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
fi
export ROS_DOMAIN_ID=173 ENABLE_AGNOCAST=0
case "$mode" in
 standalone) source "$f/road-env.sh"; export LD_PRELOAD="$AGNOCAST_HOOK";;
 zenoh) export RMW_IMPLEMENTATION=rmw_zenoh_cpp;;
esac
exec python3 experiments/rmw-agnocast/dynamic-graph.py "$mode" "$f/$BENCH_TAG"
' bash "$1" "$2"
