#!/usr/bin/env bash
# Use a private ament prefix so even absolute library lookups select this build.
set -eu
s=experiments/rmw-agnocast/standalone
u=build/dispatch/universe
if [[ $1 == inside ]]; then
  arm=$2
  fixture=sink
  if [[ $arm == faults-* ]]; then
    export SYNC_SINK_BACKEND=${arm#faults-}
    unset SYNC_RECORDER_DEEP_HISTORY
    if [[ $SYNC_SINK_BACKEND == deep ]]; then
      export SYNC_RECORDER_DEEP_HISTORY=1 SYNC_SINK_BACKEND=release
    fi
    arm=faults
    fixture=retention
  fi
  if [[ $arm == hold || $arm == release ]]; then fixture=retention; fi
  if [[ $arm == dual || $arm == cpu || $arm == view || $arm == hold || $arm == release ]]; then
    export SYNC_SINK_BACKEND=$arm
    echo "sink_backend=$arm"
    arm=baseline
  fi
  if [[ ${3:-} == history ]]; then
    fixture=history
    if [[ ${SYNC_SINK_BACKEND:-} == dual ]]; then fixture=dual-history; fi
    if [[ $arm == baseline && ${SYNC_SINK_BACKEND:-} == cpu ]]; then fixture=cpu-history; fi
    if [[ ${5:-} == reuse* ]]; then fixture=$fixture-reuse; fi
    if [[ ${5:-} == *faults ]]; then fixture=$fixture-faults; fi
    arm=$4
  fi
  prefix=$(mktemp -d)
  mkdir "$prefix/lib"
  ln -s /ws/build/standalone/poll-install/rmw_agnocast/share "$prefix/share"
  lib=/ws/build/dispatch/pending/$arm/librmw_agnocast.so
  ln -s "$lib" "$prefix/lib/librmw_agnocast.so"
  sed '/^runtime=/a runtime='"$prefix"'\nexport AMENT_PREFIX_PATH="$runtime:$AMENT_PREFIX_PATH" LD_LIBRARY_PATH="$runtime/lib:$LD_LIBRARY_PATH"' \
    "$s/run-universe.sh" > "$prefix/run.sh"
  if [[ -n ${SYNC_SINK_BACKEND:-} ]]; then
    sed -i "s|/ws/src/universe_sync_benchmark/launch/three_lidar.launch.py|/ws/$u/$fixture/sink.launch.py|" "$prefix/run.sh"
  fi
  if [[ ${5:-} == reuse-*trace ]]; then
    sed -i "s|^exec ros2 launch [^ ]*|exec bash $s/dispatch/buffered-launch.sh ${7:-standalone} $6|" "$prefix/run.sh"
  fi
  # Check the live processes once, without polling throughout the measurement.
  python3 "$s/dispatch/universe-maps.py" "$lib" &
  watcher=$!
  TIMEFORMAT="graph_cpu %U %S"
  time bash "$prefix/run.sh"
  wait "$watcher"
  exit
fi
if [[ $1 == control ]]; then
  # Replay one unread-match Path launch with the same diagnostic library.
  sed -e 's/^  churn-counted|churn-unread|index-timed) rounds=3/  churn-counted|churn-unread|index-timed) rounds=1/' \
      -e 's/1) arms=(stock counter slots)/1) arms=(slots)/' \
      -e 's/slots) folder=index/slots) folder=observed/' "$s/dispatch/run.sh" > "$u/control.sh"
  exec bash "$u/control.sh" "$u/control" churn-unread
fi
[[ $1 == timing || $1 == trace || $1 == stages || $1 == sink-pairs || $1 == sink-stages || $1 == retention-pairs || $1 == retention-stages || $1 == faults ]]
unset SYNC_STAGE_TRACE SYNC_SINK_BACKEND
if [[ $1 == *stages ]]; then export SYNC_STAGE_TRACE=1; fi
bash "$s/check-universe-o3.sh" lidar --cie-regression
export BUFFER_RUNTIME_ONLY=1 SYNC_SHORT_WAIT=1 SYNC_TYPED_CROP_CONTROL=1
export SYNC_STANDALONE_OWNERSHIP=crop-view
export SYNC_CROP_COMPONENT_PREFIX=/ws/build/agnocast-lyrical/install/universe_crop_benchmark
export SYNC_CIE_EXECUTABLE=/ws/build/universe-pipeline/obj/universe_sync_benchmark/sync_standalone_cie
unset SYNC_DRAIN_TOP AGNOCAST_RMW_POLL_TOPIC AGNOCAST_RMW_READY_ROUTE AGNOCAST_RMW_REUSE_WAIT_FD
mkdir -p "$u"
mkdir "$u/$1"
for round in {1..6}; do
  rates=(nominal double)
  if ((round % 2 == 0)); then rates=(double nominal); fi
  if [[ $1 == faults ]]; then rates=(nominal); fi
  for rate in "${rates[@]}"; do
    unset SYNC_DOUBLE_RATE
    if [[ $rate == double ]]; then export SYNC_DOUBLE_RATE=1; fi
    arms=(baseline index)
    if ((round % 2 == 0)); then arms=(index baseline); fi
    if [[ $1 == sink-* ]]; then
      arms=(cpu view)
      if ((round % 2 == 0)); then arms=(view cpu); fi
    fi
    if [[ $1 == retention-* ]]; then
      arms=(hold release)
      if ((round % 2 == 0)); then arms=(release hold); fi
    fi
    if [[ $1 == stages ]]; then arms=(baseline); fi
    if [[ $1 == trace ]]; then arms=(observed); fi
    if [[ $1 == faults ]]; then
      arms=(faults-hold faults-release faults-deep)
      if ((round == 2)); then arms=(faults-deep faults-release faults-hold); fi
    fi
    for arm in "${arms[@]}"; do
      log="$u/$1/$rate-$arm-$round.log"
      if [[ $1 == *-stages ]]; then log="$u/$1/$rate-$arm-trace-$round.log"; fi
      if [[ $1 == stages ]]; then log="$u/$1/$rate-trace-$round.log"; fi
      bash "${DISPATCH_RUNNER:-experiments/buffer/run-lyrical.sh}" --stripped timeout -k 8 65 \
        bash "$0" inside "$arm" > "$log" 2>&1 || { tail -12 "$log"; exit 1; }
      grep -q 'CIE benchmark announcement KeepLast(16)' "$log"
      grep -q 'sync_input views=60 copies=0' "$log"
      grep -Fq "$SYNC_CROP_COMPONENT_PREFIX/lib/libuniverse_crop.so" "$log"
      grep -q 'verified 24 synchronized clouds and metadata, 12 complete and 12 timed out' "$log"
      echo "$log"
    done
  done
  if [[ ( $1 == stages || $1 == *-pairs ) && $round == 4 ]]; then break; fi
  if [[ ( $1 == faults || $1 == trace || $1 == *-stages ) && $round == 2 ]]; then break; fi
done
