set -e
prefix=${1:-ros}
source "$prefix/install/local_setup.bash"
export AUDIT_SOURCE=/work/src/rmw_agnocast
if [[ $prefix == candidate ]]; then export AUDIT_SOURCE=/repo/src/rmw_agnocast; fi
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh "$prefix"
colcon build --base-paths /repo/experiments/rmw-agnocast/audit-pilot2/probe --executor sequential --build-base audit-$prefix/build --install-base audit-$prefix/install --cmake-args -DCMAKE_BUILD_TYPE=Release
export ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast
hook=/hook/libagnocast_heaphook.so
failed=0
ulimit -c 0
bin=audit-$prefix/install/pilot_audit/lib/pilot_audit
check() {
  local rc=0
  timeout -s KILL 6 env LD_PRELOAD=$hook "$@" || rc=$?
  echo "result $* $rc"
  if ((rc)); then failed=1; fi
}
for type in fixed string cloud; do
  for mode in same handoff; do
    check "$bin/ownership" "$type" "$mode" publish
    check "$bin/ownership" "$type" "$mode" return
  done
done
for type in shutdown_fixed shutdown_cloud; do
  check "$bin/ownership" "$type" return_first return
  check "$bin/ownership" "$type" shutdown_first return
done
check "$bin/ownership" reuse before_take release
check "$bin/ownership" reuse during_take release
check "$bin/reader_failure"
check FAIL_ALLOC=1 "$bin/reader_failure"
check AGNOCAST_RMW_POLL_TOPIC=/failure "$bin/reader_failure"
check AGNOCAST_RMW_POLL_TOPIC=/failure FAIL_ALLOC=1 "$bin/reader_failure"
if [[ $prefix == candidate ]]; then check "$bin/scope"; fi
exit "$failed"
