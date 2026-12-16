set -eu
source build/early/generic/full-990eb5c/host.sh
w=$g/recovery-19183e3
bash build/early/runtime.sh --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
w=$root/recovery-19183e3
lib=$root/review-990eb5c/install/rmw_agnocast/lib
cmp "$lib/librmw_agnocast.so" "$root/final-19183e3/fixed.so"
pre=$AGNOCAST_HOOK:libtsan.so.2
export LD_LIBRARY_PATH="$lib:$LD_LIBRARY_PATH" ROS_DISABLE_LOANED_MESSAGES=0
ulimit -c 0
cd /tmp
for i in {1..40};do
  rc=0
  timeout -k 2 8 env LD_PRELOAD="$pre" "$w/install/loan_reliability/bin/check" pool 1 "$lib/librmw_agnocast.so" >out 2>&1 || rc=$?
  if grep -q "^FATAL: ThreadSanitizer: encountered an incompatible memory layout" out;then echo "layout conflict $i";continue;fi
  cat out
  echo "exit=$rc"
  exit "$rc"
done
exit 1
' bash release
