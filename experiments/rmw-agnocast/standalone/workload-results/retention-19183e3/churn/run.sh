set -eu
source build/early/generic/full-990eb5c/host.sh
h=$g/retention-19183e3/churn
bash "$f/build-runtime.sh" bash "$h/build.sh" >"$h/build.log" 2>&1 || { tail -20 "$h/build.log"; exit 1; }
bash build/early/runtime.sh --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
lib=$root/review-990eb5c/install/rmw_agnocast/lib
cmp "$lib/librmw_agnocast.so" "$root/final-19183e3/fixed.so"
export LD_LIBRARY_PATH="$lib:$LD_LIBRARY_PATH" ROS_DISABLE_LOANED_MESSAGES=0
ulimit -c 0
cd /tmp
for mode in steady cancel native ordinary loan take;do
  for depth in 1 4; do
    echo "run $mode $depth"
    timeout -k 2 20 env LD_PRELOAD="$AGNOCAST_HOOK" "$root/retention-19183e3/churn/install/loan_reliability/bin/check" "$mode" "$depth" "$lib/librmw_agnocast.so"
    cat /sys/fs/cgroup/memory.current
  done
done
cat /sys/fs/cgroup/memory.peak /sys/fs/cgroup/memory.events
'
