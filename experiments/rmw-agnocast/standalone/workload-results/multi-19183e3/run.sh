set -eu
source build/early/generic/full-990eb5c/host.sh
bash build/early/runtime.sh --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
lib=$root/review-990eb5c/install/rmw_agnocast/lib
cmp "$lib/librmw_agnocast.so" "$root/final-19183e3/fixed.so"
if [[ $1 == ub ]];then
  lib=$root/recovery-19183e3/ubinstall/rmw_agnocast/lib
  AGNOCAST_HOOK=$AGNOCAST_HOOK:libubsan.so.1
  export UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
fi
export LD_LIBRARY_PATH="$lib:$LD_LIBRARY_PATH" ROS_DISABLE_LOANED_MESSAGES=0
ulimit -c 0
cd /tmp
bin=$root/multi-19183e3/install/loan_reliability/bin/check
echo "$@"
if [[ $1 == control ]];then export CONTROL=1;fi
roles=(fast slow)
if [[ $2 == shared ]];then roles+=(shared);else roles+=(writer0 writer1 writer2 writer3);fi
pids=()
for role in "${roles[@]}";do
  timeout -k 3 720 env LD_PRELOAD="$AGNOCAST_HOOK" "$bin" "$role" "$3" "$4" "$lib/librmw_agnocast.so" &
  pids+=($!)
done
(
  while kill -0 "${pids[0]}" 2>/dev/null;do
    if ((SECONDS>=next));then python3 "$root/multi-19183e3/pages.py" || :; next=$((SECONDS+15));fi
    bytes=$(cat /sys/fs/cgroup/memory.current)
    echo "memory $SECONDS $bytes"
    grep -E "^(anon|shmem|slab) " /sys/fs/cgroup/memory.stat |paste -sd " "
    if ((bytes>1258291200));then
      echo "guard stop"
      kill -TERM "${pids[@]}"
      exit 1
    fi
    sleep 1
  done
) &
monitor=$!
rc=0
for pid in "${pids[@]:2}"; do wait "$pid" || rc=$?; done
touch writers_exited
for pid in "${pids[@]:0:2}" "$monitor";do wait "$pid" || rc=$?;done
cat /sys/fs/cgroup/memory.peak /sys/fs/cgroup/memory.events
exit "$rc"
' bash "$@"
