#!/usr/bin/env bash
# Alternate order across rounds. Keep the instrumented and ordinary RMW separate.
set -eu
s=experiments/rmw-agnocast/standalone
u=build/dispatch/universe/history
bash "$s/check-universe-o3.sh" lidar --cie-regression
export BUFFER_RUNTIME_ONLY=1 SYNC_SHORT_WAIT=1 SYNC_TYPED_CROP_CONTROL=1
export SYNC_STANDALONE_OWNERSHIP=crop-view
export SYNC_CROP_COMPONENT_PREFIX=/ws/build/agnocast-lyrical/install/universe_crop_benchmark
export SYNC_CIE_EXECUTABLE=/ws/build/universe-pipeline/obj/universe_sync_benchmark/sync_standalone_cie
unset SYNC_STAGE_TRACE SYNC_DOUBLE_RATE SYNC_EXTENDED SYNC_DRAIN_TOP AGNOCAST_RMW_POLL_TOPIC
unset AGNOCAST_RMW_READY_ROUTE AGNOCAST_RMW_REUSE_WAIT_FD
mkdir "$u/results"
for lib in faults baseline; do
  for round in 1 2; do
    arms=(release deep hold)
    if ((round == 2)); then arms=(hold deep release); fi
    for arm in "${arms[@]}"; do
      log="$u/results/$lib-$arm-$round.log"
      bash "${DISPATCH_RUNNER:-experiments/buffer/run-lyrical.sh}" --stripped timeout -k 8 65 \
        bash "$s/dispatch/universe.sh" inside "faults-$arm" history "$lib" > "$log" 2>&1 ||
        { tail -10 "$log"; exit 1; }
      grep -q 'CIE benchmark announcement KeepLast(16)' "$log"
      grep -q 'sync_input views=260 copies=0' "$log"
      grep -Fq "$SYNC_CROP_COMPONENT_PREFIX/lib/libuniverse_crop.so" "$log"
      grep -q 'verified 104 synchronized clouds and metadata, 52 complete and 52 timed out' "$log"
      echo "$log"
    done
  done
done
