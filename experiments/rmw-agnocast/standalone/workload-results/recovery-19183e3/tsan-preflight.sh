set -eu
source build/early/generic/full-990eb5c/host.sh
w=$g/recovery-19183e3
if [[ $1 == build ]]; then
  bash "$f/build-runtime.sh" bash "$w/build.sh"
  exit
fi
bash build/early/runtime.sh --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
w=$root/recovery-19183e3
lib=$root/review-990eb5c/install/rmw_agnocast/lib
cmp "$lib/librmw_agnocast.so" "$root/final-19183e3/fixed.so"
pre=$AGNOCAST_HOOK:libtsan.so.2
if [[ $1 == ub ]];then
  lib=$w/ubinstall/rmw_agnocast/lib
  pre=$pre:libubsan.so.1
  export UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
  test -f "$lib/librmw_agnocast.so"
fi
export LD_LIBRARY_PATH="$lib:$LD_LIBRARY_PATH" ROS_DISABLE_LOANED_MESSAGES=0
ulimit -c 0
cd /tmp
shift
rc=0
for kind in "$@"; do
  echo "Testing $kind"
  timeout -k 3 60 env LD_PRELOAD="$pre" "$w/install/loan_reliability/bin/check" "$kind" 2 "$lib/librmw_agnocast.so" || { rc=$?; echo "failed $kind $rc"; }
done
cat /sys/fs/cgroup/memory.peak /sys/fs/cgroup/memory.events
exit "$rc"
' bash "$@"
