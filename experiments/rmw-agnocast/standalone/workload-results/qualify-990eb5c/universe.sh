set -eu
source build/early/generic/full-990eb5c/host.sh
h=$g/qualify-990eb5c
for runtime in pressure road; do
 sed 's|select-wait/testinstall/rmw_agnocast/lib/librmw_agnocast.so:|qualify-990eb5c/$BENCH_VERSION.so:|;s|full-990eb5c/cid|qualify-990eb5c/cid|' "$f/$runtime-runtime.sh" > "$h/$runtime-runtime.sh"
done
for task in sync pressure-sync; do
 sed 's|^f=build/early/generic/full-990eb5c|f=build/early/generic/qualify-990eb5c|; /source .*road-env.sh/a\ cmp "$ROAD_PREFIX/rmw_agnocast/lib/librmw_agnocast.so" "build/early/generic/qualify-990eb5c/$BENCH_VERSION.so"' "$f/$task.sh" > "$h/$task.sh"
done
sed -e 's|^out=.*|out=$g/qualify-990eb5c/road/$tag|' -e 's|full-990eb5c/road-runtime|qualify-990eb5c/road-runtime|g' -e 's|build/early/generic/select-wait/testinstall/rmw_agnocast/lib/librmw_agnocast.so|build/early/generic/qualify-990eb5c/$BENCH_VERSION.so|' "$f/road.sh" > "$h/road.sh"
chmod g+w "$h/road"
for job in "$@"; do
 IFS=: read -r kind mode arm round <<<"$job"
 export BENCH_VERSION=$arm
 stack=cpp
 if [[ $arm == native ]]; then stack=native;fi
 while (( $(awk '/MemAvailable:/{print int($2/1024)}' /proc/meminfo)<5000 )); do sleep 3; done
 echo "$(date -Iseconds) $job"
 if [[ $kind == road ]];then
  tag="$stack-$mode-$arm$round"
  p="$h/road/$tag"
  if test -e "$p.ok";then continue;fi
  if bash "$h/road.sh" "$tag";then touch "$p.ok";else echo "failed $job";fi
 else
  p="$h/sync/$arm-$mode-$round"
  if test -e "$p.ok";then continue;fi
  task=sync
  if [[ $mode == saturation && $arm != native ]];then task=pressure-sync;fi
  if bash "$h/$task.sh" "$stack" "$mode" >"$p.log" 2>&1;then
   touch "$p.ok"
  else
   tail -10 "$p.log"
   echo "failed $job"
  fi
 fi
done
