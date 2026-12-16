set -eu
source build/early/generic/full-990eb5c/host.sh
bash build/early/runtime.sh --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
lib=$root/tsan-19183e3/install/rmw_agnocast
export LD_LIBRARY_PATH=$lib/lib:$LD_LIBRARY_PATH
export TSAN_OPTIONS=halt_on_error=1:exitcode=67
ulimit -c 0
cd /tmp
ldd "$lib/bin/wait_race" | grep -E "libtsan|librmw_agnocast"
for i in {1..40};do
  rc=0
  timeout -k 2 40 "$lib/bin/wait_race" >out 2>&1 || rc=$?
  if grep -q "^FATAL: ThreadSanitizer: encountered an incompatible memory layout" out;then echo "layout conflict $i";continue;fi
  cat out
  cat /sys/fs/cgroup/memory.peak /sys/fs/cgroup/memory.events
  exit "$rc"
done
exit 1
'
