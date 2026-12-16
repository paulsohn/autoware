set -eu
source build/early/generic/full-990eb5c/host.sh
v=$g/reliability-19183e3
bash "$f/build-runtime.sh" bash "$v/build.sh" >"$v/control-build.log" 2>&1 || { tail -25 "$v/control-build.log";exit 1; }
bash build/early/runtime.sh --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
export LD_LIBRARY_PATH="$root/review-990eb5c/install/rmw_agnocast/lib:$LD_LIBRARY_PATH"
export ROS_DISABLE_LOANED_MESSAGES=0
cmp "$root/review-990eb5c/install/rmw_agnocast/lib/librmw_agnocast.so" "$root/final-19183e3/fixed.so"
cd /tmp
bin="$root/reliability-19183e3/install/loan_reliability/bin/check"
for rounds in "$@";do
  mkdir "$rounds"; cd "$rounds"
  echo "rounds=$rounds"
  if [[ "$rounds" == 3600 ]];then export CLEAN_ACK=1;else unset CLEAN_ACK;fi
  timeout -k 2 180 env LD_PRELOAD="$AGNOCAST_HOOK" "$bin" reader "$rounds" &
  reader=$!
  (
    while kill -0 "$reader" 2>/dev/null; do
      bytes=$(cat /sys/fs/cgroup/memory.current)
      echo "memory $SECONDS $bytes"
      grep -E "^(anon|file|kernel|shmem|slab) " /sys/fs/cgroup/memory.stat |paste -sd " "
      if (( bytes>1258291200 ));then
        echo "Stopping at memory guard"
        kill -TERM "$reader"
        break
      fi
      sleep 1
    done
  ) &
  monitor=$!
  status=0
  timeout -k 2 180 env LD_PRELOAD="$AGNOCAST_HOOK" "$bin" writer "$rounds" || status=$?
  touch exited
  wait "$reader" || status=$?
  wait "$monitor"
  if [[ $status != 0 ]];then exit "$status";fi
  cat /sys/fs/cgroup/memory.peak /sys/fs/cgroup/memory.events
  cd ..
done
' bash "$@"
