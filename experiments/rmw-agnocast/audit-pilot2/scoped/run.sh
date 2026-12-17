set -eo pipefail
base=/repo/experiments/rmw-agnocast/audit-pilot2
source ros/install/local_setup.bash
source candidate/install/local_setup.bash
ulimit -c 0
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh scoped
python3 "$base/scoped/prepare.py"
colcon --log-base scoped/log build --paths scoped/probe --build-base scoped/build \
  --install-base scoped/install --executor sequential --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5
export ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast
export AGNOCAST_HOOK=/hook/libagnocast_heaphook.so
# Same Reader and Writer layout as the staged arm. Use the candidate probe binaries.
export LD_LIBRARY_PATH=/work/scoped/install/rmw_agnocast/lib:$LD_LIBRARY_PATH
bin=audit-candidate/install/pilot_audit/lib/pilot_audit
for type in fixed string cloud; do
  for mode in same handoff; do
    for action in publish return; do
      timeout 6 env LD_PRELOAD=$AGNOCAST_HOOK "$bin/ownership" "$type" "$mode" "$action"
    done
  done
done
for type in shutdown_fixed shutdown_cloud; do
  for mode in return_first shutdown_first; do
    timeout 6 env LD_PRELOAD=$AGNOCAST_HOOK "$bin/ownership" "$type" "$mode" return
  done
done
for mode in before_take during_take; do
  timeout 6 env LD_PRELOAD=$AGNOCAST_HOOK "$bin/ownership" reuse "$mode" release
done
python3 -u "$base/path-run.py" scoped
