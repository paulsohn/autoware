#!/usr/bin/env bash
# Vary the RMW across the whole graph. Keep the receiver and workload
# fixed within each pair, and alternate which library runs first.
set -eu
s=experiments/rmw-agnocast/standalone
bash "$s/check-universe-o3.sh" lidar --cie-regression
export BUFFER_RUNTIME_ONLY=1 SYNC_SHORT_WAIT=1 ROS_DOMAIN_ID=173 SYNC_DOUBLE_RATE=1
unset SYNC_STAGE_TRACE SYNC_EXTENDED SYNC_DRAIN_TOP SYNC_RECORDER_DEEP_HISTORY
unset AGNOCAST_RMW_POLL_TOPIC AGNOCAST_RMW_READY_ROUTE AGNOCAST_RMW_REUSE_WAIT_FD
export SYNC_COMPLETION=executors SYNC_TYPED_CROP_CONTROL=1 SYNC_STANDALONE_OWNERSHIP=crop-view
export SYNC_CROP_COMPONENT_PREFIX=/ws/build/agnocast-lyrical/install/universe_crop_benchmark
export SYNC_CIE_EXECUTABLE=/ws/build/universe-pipeline/obj/universe_sync_benchmark/sync_standalone_cie
out=build/dispatch/universe/native-dual-history-reuse/"${1:-selective}"
mkdir "$out"
mkdir "$out"/{control,deferred}
rounds=6
if [[ ${2:-} == shapes ]]; then rounds=1; fi
for ((n=1; n<=rounds; ++n)); do
  variants=(baseline selective)
  modes=(control deferred)
  if ((n % 2 == 0)); then variants=(selective baseline); fi
  if ((n % 4 == 2 || n % 4 == 3)); then modes=(deferred control); fi
  if [[ ${2:-} == shapes ]]; then
    variants=(shapes)
    modes=(control)
  fi
  for mode in "${modes[@]}"; do
    arm=cie
    if [[ $mode == deferred ]]; then arm=single; fi
    for variant in "${variants[@]}"; do
      log="$out/$mode/double-$variant-$n.log"
      bash "${DISPATCH_RUNNER:-experiments/buffer/run-lyrical.sh}" --stripped \
        timeout -k 8 65 bash "$s/dispatch/universe.sh" inside dual history "$variant" \
        reuse-selective-trace "$mode" "$arm" > "$log" 2>&1 || { tail -12 "$log"; exit 1; }
      grep -q "mapped /ws/build/dispatch/pending/$variant/librmw_agnocast.so" "$log"
      grep -q 'verified 104 synchronized clouds and metadata, 52 complete and 52 timed out' "$log"
      echo "$log"
    done
  done
done
