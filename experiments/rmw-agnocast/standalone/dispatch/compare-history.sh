#!/usr/bin/env bash
# Run the native and standalone stacks with matched callback-scoped receivers.
set -eu
s=experiments/rmw-agnocast/standalone
backend=${2:-release}
[[ $backend == release || $backend == cpu || $backend == dual ]]
u=build/dispatch/universe/native-history
if [[ $backend == cpu ]]; then u=build/dispatch/universe/native-cpu-history; fi
if [[ $backend == dual ]]; then u=build/dispatch/universe/native-dual-history; fi
rounds=6
if [[ ${3:-} == reuse* ]]; then
  [[ $backend == dual ]]
  u=$u-reuse
fi
if [[ ${3:-} == *faults ]]; then
  [[ $backend == dual ]]
  u=$u-faults
  rounds=2
fi
if [[ ${3:-} == reuse-profile ]]; then export SYNC_CPU_WINDOW=1; fi
if [[ ${1:-} == native ]]; then
  export UNIVERSE_RELEASE_CONTROLS=1 SYNC_SINK_BACKEND=$backend
  script=$(mktemp)
  sed "s|^ros2 launch .*|ros2 launch /ws/$u/sink.launch.py mode:=native fixture_directory:=\"\$dir\"|" \
    experiments/rmw-agnocast/run-pipeline.sh > "$script"
  if [[ ${3:-} == stages ]]; then
    sed -i '/^ros2 launch/i export LD_LIBRARY_PATH=/ws/build/dispatch/universe/native-stages:$LD_LIBRARY_PATH' "$script"
  fi
  if [[ ${3:-} == reuse-profile ]]; then set -- "$1" "$2" reuse-profile-trace control; fi
  if [[ ${3:-} == reuse-*trace ]]; then
    sed -i "s|^ros2 launch [^ ]*|bash $s/dispatch/buffered-launch.sh native $4|" "$script"
  fi
  TIMEFORMAT="graph_cpu %U %S"
  time bash "$script" native
  exit
fi
bash "$s/check-universe-o3.sh" lidar --cie-regression
export BUFFER_RUNTIME_ONLY=1 SYNC_SHORT_WAIT=1 ROS_DOMAIN_ID=173
unset SYNC_COMPLETION SYNC_STAGE_TRACE SYNC_EXTENDED SYNC_DRAIN_TOP SYNC_RECORDER_DEEP_HISTORY
unset AGNOCAST_RMW_POLL_TOPIC AGNOCAST_RMW_READY_ROUTE AGNOCAST_RMW_REUSE_WAIT_FD
unset SYNC_TYPED_CROP_CONTROL SYNC_STANDALONE_OWNERSHIP SYNC_CIE_EXECUTABLE
if [[ ${3:-} == stages ]]; then
  [[ $backend == release ]]
  export SYNC_STAGE_TRACE=1
  rounds=2
fi
if [[ ${3:-} == reuse-completion-trace || ${3:-} == reuse-pair-trace ]]; then
  export SYNC_COMPLETION=completion
  if [[ $3 == reuse-pair-trace ]]; then export SYNC_COMPLETION=completion-pair; fi
  set -- "$1" "$backend" reuse-fast-trace
fi
if [[ ${3:-} == reuse-executor-trace ]]; then export SYNC_COMPLETION=executors; fi
out="$u/${1:-results}"
mkdir "$out"
second=buffered
if [[ ${SYNC_COMPLETION:-} == completion-pair || ${SYNC_COMPLETION:-} == executors ]]; then second=deferred; fi
if [[ ${3:-} == reuse-*trace ]]; then mkdir "$out/control" "$out/$second"; fi
for ((round=1; round<=rounds; ++round)); do
  candidate=
  rates=(nominal double)
  arms=(native standalone)
  if ((round % 2 == 0)); then rates=(double nominal); arms=(standalone native); fi
  if [[ ${3:-} == reuse-receiver-trace ]]; then rates=(double); fi
  if [[ ${3:-} == reuse-direct-trace ]]; then
    rates=(double)
    # Use all permutations so each stack runs twice in each position.
    case $round in
      1) arms=(native standalone direct) ;;
      2) arms=(direct standalone native) ;;
      3) arms=(standalone direct native) ;;
      4) arms=(native direct standalone) ;;
      5) arms=(direct native standalone) ;;
      6) arms=(standalone native direct) ;;
    esac
  fi
  if [[ ${3:-} == reuse-fast-trace ]]; then
    rates=(double)
    arms=(standalone fast)
    if ((round % 2 == 0)); then arms=(fast standalone); fi
  fi
  if [[ ${3:-} == reuse-executor-trace ]]; then
    rates=(double)
    case $round in
      1) arms=(cie single two) ;;
      2) arms=(two single cie) ;;
      3) arms=(single two cie) ;;
      4) arms=(cie two single) ;;
      5) arms=(two cie single) ;;
      6) arms=(single cie two) ;;
    esac
  fi
  if [[ ${3:-} == reuse-owned || ${3:-} == reuse-profile || ${3:-} == reuse-watch ]]; then
    rates=(double)
    candidate=owned
    if [[ $3 != reuse-owned ]]; then candidate=watch; fi
    case $round in
      1) arms=(native baseline "$candidate") ;;
      2) arms=("$candidate" baseline native) ;;
      3) arms=(baseline "$candidate" native) ;;
      4) arms=(native "$candidate" baseline) ;;
      5) arms=("$candidate" native baseline) ;;
      6) arms=(baseline native "$candidate") ;;
    esac
  fi
  if [[ ${3:-} == reuse-watch-pairs || ${3:-} == reuse-bounded-pairs ]]; then
    candidate=watch
    if [[ $3 == reuse-bounded-pairs ]]; then candidate=bounded; fi
    rates=(double)
    arms=(baseline "$candidate")
    if ((round % 2 == 0)); then arms=("$candidate" baseline); fi
  fi
  for rate in "${rates[@]}"; do
    unset SYNC_DOUBLE_RATE
    if [[ $rate == double ]]; then export SYNC_DOUBLE_RATE=1; fi
    modes=(original)
    if [[ ${3:-} == reuse-*trace ]]; then
      modes=(control "$second")
      if ((round % 4 == 2 || round % 4 == 3)); then modes=("$second" control); fi
    fi
    for mode in "${modes[@]}"; do
      folder=$out
      if [[ $mode != original ]]; then folder=$out/$mode; fi
      if [[ $mode == buffered && ( ${3:-} == reuse-receiver-trace || ${3:-} == reuse-direct-trace || ${3:-} == reuse-fast-trace ) ]]; then
        mode=receiver
      fi
      for arm in "${arms[@]}"; do
        log="$folder/$rate-$arm-$round.log"
        (
          isolate=()
          command=(bash "$0" native "$backend" "${3:-}" "$mode")
          if [[ $arm != native ]]; then
            export SYNC_TYPED_CROP_CONTROL=1 SYNC_STANDALONE_OWNERSHIP=crop-view
            export SYNC_CROP_COMPONENT_PREFIX=/ws/build/agnocast-lyrical/install/universe_crop_benchmark
            export SYNC_CIE_EXECUTABLE=/ws/build/universe-pipeline/obj/universe_sync_benchmark/sync_standalone_cie
            isolate=(--stripped)
            command=(bash "$s/dispatch/universe.sh" inside "$backend" history baseline "${3:-}" "$mode" "$arm")
            if [[ -n ${candidate:-} ]]; then
              export SYNC_COMPLETION=executors
              command=(bash "$s/dispatch/universe.sh" inside dual history "$arm" reuse-owned-trace control cie)
            fi
          fi
          bash "${DISPATCH_RUNNER:-experiments/buffer/run-lyrical.sh}" "${isolate[@]}" \
            timeout -k 8 65 "${command[@]}"
        ) > "$log" 2>&1 || { tail -10 "$log"; exit 1; }
        grep -q 'sync_input views=260 copies=0' "$log"
        grep -q 'retention live=0 ' "$log"
        grep -q 'verified 104 synchronized clouds and metadata, 52 complete and 52 timed out' "$log"
        if [[ ${3:-} == reuse* ]]; then grep -q 'stable_private_buffer=104' "$log"; fi
        echo "$log"
      done
    done
  done
done
