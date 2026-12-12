#!/usr/bin/env bash
# Run from the colcon checkout. Keep runtime overlays identical across arms.
set -eu
out=${1:?fresh output directory relative to checkout}
runner=${DISPATCH_RUNNER:-experiments/buffer/run-lyrical.sh}
export BUFFER_RUNTIME_ONLY=1
mkdir "$out"
chmod g+w "$out"
case ${2:?candidate, lean, timed, inline, inline-timed, placement, verify, idle, matched, stacks, detail, initial, reference, self, self-timed, direct, direct-timed, release-timed, scale, scale-timed, groups, groups-timed, ownership-timed, events, events-timed, prefetch, prefetch-timed, pending, pending-reverse, pending-small, pending-small-reverse pending-timed, switch, switch-load switch-timed, index, index-timed, churn, churn-counted or churn-unread} in
  churn) rounds=6 ;;
  churn-counted|churn-unread|index-timed) rounds=3 ;;
  index) rounds=6 ;;
  switch-timed) rounds=4 ;;
  switch-load|switch|candidate|lean|inline) rounds=6 ;;
  inline-timed) rounds=4 ;;
  placement|verify|idle) rounds=4 ;;
  pending|pending-reverse|pending-small|pending-small-reverse|pending-timed|prefetch|prefetch-timed|events|events-timed|ownership-timed|groups|groups-timed|scale|scale-timed|initial|detail|self-timed|direct-timed|release-timed) rounds=4 ;;
  stacks|reference) rounds=6 ;;
  matched|self|direct) rounds=8 ;;
  timed) rounds=3 ;;
  *) exit 2 ;;
esac
for ((round=1; round<=rounds; ++round)); do
  base=control
  if [[ $2 == inline* ]]; then base=baseline${2#inline}; fi
  arms=("$base" "$2")
  if (((round + ${REVERSE_ORDER:-0}) % 2 == 0)); then arms=("$2" "$base"); fi
  if [[ $2 == churn* ]]; then
    case $round in
      1) arms=(stock counter slots) ;;
      2) arms=(counter slots stock) ;;
      3) arms=(slots stock counter) ;;
      4) arms=(stock slots counter) ;;
      5) arms=(slots counter stock) ;;
      6) arms=(counter stock slots) ;;
    esac
  elif [[ $2 == switch-load ]]; then
    arms=(deadline)
  elif [[ $2 == switch* || $2 == index* ]]; then
    case $round in
      1) arms=(large busy small) ;;
      2) arms=(busy small large) ;;
      3) arms=(small large busy) ;;
      4) arms=(small busy large) ;;
      5) arms=(large small busy) ;;
      6) arms=(busy large small) ;;
    esac
    if [[ $2 == index ]]; then arms+=(deadline); fi
  elif [[ $2 == pending* ]]; then
    arms=(stock fast)
    offset=0
    if [[ $2 == *-reverse ]]; then offset=1; fi
    if (((round + offset) % 2 == 0)); then arms=(fast stock); fi
  elif [[ $2 == prefetch* ]]; then
    arms=(original hint)
    if ((round%2==0)); then arms=(hint original); fi
  elif [[ $2 == events || $2 == events-timed ]]; then
    arms=(defaults quiet)
    if ((round%2==0)); then arms=(quiet defaults); fi
  elif [[ $2 == ownership-timed ]]; then
    arms=(n0 n64)
    if ((round%2==0)); then arms=(n64 n0); fi
  elif [[ $2 == groups || $2 == groups-timed ]]; then
    arms=(shared split)
    if ((round%2==0)); then arms=(split shared); fi
  elif [[ $2 == scale || $2 == scale-timed ]]; then
    case $round in
      1) arms=(n0 n8 n64 n32) ;;
      2) arms=(n8 n32 n0 n64) ;;
      3) arms=(n32 n64 n8 n0) ;;
      4) arms=(n64 n0 n32 n8) ;;
    esac
  elif [[ $2 == release-timed ]]; then
    arms=(release-timed release-direct-timed)
    if ((round%2==0)); then arms=(release-direct-timed, release-timed); fi
  elif [[ $2 == direct-timed ]]; then
    arms=(control-timed direct-timed)
    if ((round%2==0)); then arms=(direct-timed control-timed); fi
  fi
  if [[ $2 == self || $2 == self-timed ]]; then
    arms=(base skip)
    if (((round + ${REVERSE_ORDER:-0}) % 2 == 0)); then arms=(skip base); fi
  fi
  if [[ $2 == timed ]]; then
    case $round in
      1) arms=(control-timed candidate-timed lean-timed) ;;
      2) arms=(candidate-timed lean-timed control-timed) ;;
      3) arms=(lean-timed control-timed candidate-timed) ;;
    esac
  fi
  if [[ $2 == placement ]]; then
    case $round in
      1) arms=(free separate same sibling) ;;
      2) arms=(separate sibling free same) ;;
      3) arms=(sibling same separate free) ;;
      4) arms=(same free sibling separate) ;;
    esac
  elif [[ $2 == idle ]]; then
    arms=(remote nearby)
    if (((round + ${REVERSE_ORDER:-0}) % 2 == 0)); then arms=(nearby remote); fi
  elif [[ $2 == detail || $2 == initial ]]; then
    arms=(separate)
  elif [[ $2 == stacks || $2 == reference ]]; then
    arms=(native_separate separate)
    if ((round%2==0)); then arms=(separate native_separate); fi
  elif [[ $2 == matched ]]; then
    # Balance position and immediate predecessor, then reverse the order of rounds.
    case $round in
      1|8) arms=(remote nearby native_nearby native_remote) ;;
      2|7) arms=(nearby native_remote remote native_nearby) ;;
      3|6) arms=(native_remote native_nearby nearby remote) ;;
      4|5) arms=(native_nearby remote native_remote nearby) ;;
    esac
  elif [[ $2 == verify ]]; then
    case $round in
      1) arms=(free sibling native_free native_sibling) ;;
      2) arms=(sibling native_sibling free native_free) ;;
      3) arms=(native_sibling native_free sibling free) ;;
      4) arms=(native_free free native_sibling sibling) ;;
    esac
  fi
  for tag in "${arms[@]}"; do
    prefix="$out/$tag-10hz-$round"
    isolate=(--stripped)
    if [[ $tag == native_* ]]; then isolate=(); fi
    launch=(bash "$runner")
    if [[ $2 == idle || $2 == matched ]]; then
      cpu=${REMOTE_CPU:-23}
      if [[ ${tag#native_} == nearby ]]; then cpu=${NEARBY_CPU:-21}; fi
      launch=(python3 experiments/rmw-agnocast/standalone/dispatch/idle.py
              "$prefix" "${SEPARATE_CPU:-5}" "${NEARBY_CPU:-21}" "$cpu" "${launch[@]}")
    fi
    "${launch[@]}" "${isolate[@]}" timeout -k 4 40 bash -ec '
      source build/migration-guide/install/local_setup.bash
      source build/standalone/o3-install/local_setup.bash
      source build/standalone/release-path/install/local_setup.bash
      source build/standalone/release-cie/install/local_setup.bash
      source build/standalone/poll-install/local_setup.bash
      source build/gateway-index-lookup/install/local_setup.bash
      source build/float-copy-adoption/experiment/install/local_setup.bash

      export PATH_BENCH_HZ=10 ROS_DOMAIN_ID=173 AGNOCAST_BRIDGE_MODE=OFF AGNOCAST_NO_DISCOVERY_AGENT=1
      export RMW_IMPLEMENTATION=rmw_agnocast ROS_DISABLE_LOANED_MESSAGES=0
      export AGNOCAST_RMW_POLL_TOPIC=/path_latency AGNOCAST_RMW_READY_ROUTE=1 AGNOCAST_RMW_REUSE_WAIT_FD=drain
      mode=standalone-cie
      if [[ $1 == native_* ]]; then
        mode=native-cie
        export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
        unset AGNOCAST_RMW_POLL_TOPIC AGNOCAST_RMW_READY_ROUTE AGNOCAST_RMW_REUSE_WAIT_FD
        export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"lo\"/></Interfaces><AllowMulticast>false</AllowMulticast></General></Domain></CycloneDDS>"
      else
        test ! -e /opt/ros/lyrical/lib/libddsc.so
      fi
      dispatch=/ws/build/dispatch
      cpp=$1
      case ${1#native_} in
        free|same|separate|sibling|remote|nearby)
          cpp=control
          if [[ $3 == placement || ($3 == idle && $7 == 1) ]]; then
            cpp=control-timed
            export PATH_BENCH_WAKEUP="$dispatch/placement/wakeup.so"
          fi
          export PATH_BENCH_WRITER_CPU=$4
          case ${1#native_} in
            free) export PATH_BENCH_READER_CPU=free ;;
            same) export PATH_BENCH_READER_CPU=$4 ;;
            separate|remote|nearby) export PATH_BENCH_READER_CPU=$5 ;;
            sibling) export PATH_BENCH_READER_CPU=$6 ;;
          esac ;;
        base|skip)
          cpp=control
          export PATH_BENCH_WRITER_CPU=$4 PATH_BENCH_READER_CPU=$5
          export PATH_BENCH_EXPECT_RMW="$dispatch/self/$1/librmw_agnocast.so"
          export LD_LIBRARY_PATH="$dispatch/self/$1:$LD_LIBRARY_PATH" ;;
        baseline*|inline*)
          cpp=control
          if [[ $1 == *-timed ]]; then cpp=control-timed; fi
          rcl="$dispatch/rcl/${1%-timed}"
          export LD_LIBRARY_PATH="$rcl:$LD_LIBRARY_PATH" ;;
      esac
      if [[ $3 == stacks || $3 == initial || $3 == detail || $3 == self-timed ]]; then
        cpp=control-timed
        export PATH_BENCH_STACK="$dispatch/stacks"
        if [[ $3 == detail ]]; then PATH_BENCH_STACK="$PATH_BENCH_STACK/detail"; fi
        if [[ $3 == initial ]]; then PATH_BENCH_STACK="$PATH_BENCH_STACK/return"; fi
        if [[ $3 == self-timed ]]; then
          if [[ $1 == base ]]; then folder=detail; else folder=skip; fi
          PATH_BENCH_STACK="$PATH_BENCH_STACK/$folder"
          export PATH_BENCH_EXPECT_RMW="$PATH_BENCH_STACK/librmw_agnocast.so"
        fi
        export LD_LIBRARY_PATH="$PATH_BENCH_STACK:$LD_LIBRARY_PATH"
      fi
      if [[ $3 == direct || $3 == direct-timed || $3 == release-timed ]]; then
        export PATH_BENCH_WRITER_CPU=$4 PATH_BENCH_READER_CPU=$5
        if [[ $3 == direct-timed || $3 == release-timed ]]; then
          export PATH_BENCH_STACK="$dispatch/stacks/return"
          export LD_LIBRARY_PATH="$PATH_BENCH_STACK:$LD_LIBRARY_PATH"
        fi
      fi
      probe=/ws/build/standalone/release-cie/probe/path_benchmark
      if [[ $3 == churn* ]]; then
        probe=$dispatch/churn/path_benchmark
        if [[ $3 == churn-counted ]]; then probe=$dispatch/churn/counted; fi
        unset PATH_UNREAD
        if [[ $3 == churn-unread ]]; then export PATH_UNREAD=1; fi
        export PATH_BENCH_WRITER_CPU=$4 PATH_BENCH_READER_CPU=$5
        cpp=control
        case $1 in
          stock) folder=baseline ;;
          counter) folder=pending ;;
          slots) folder=index ;;
        esac
        folder=$dispatch/pending/$folder
        export PATH_BENCH_EXPECT_RMW=$folder/librmw_agnocast.so
        export LD_LIBRARY_PATH="$folder:$LD_LIBRARY_PATH"
        echo "churn_rmw=$folder"
      elif [[ $3 == switch* || $3 == index* ]]; then
        probe=$dispatch/switch-probe/path_benchmark
        if [[ $1 == deadline ]]; then probe=$dispatch/switch-load/path_benchmark; fi
        export PATH_IDLE_COUNT=64 PATH_EVENTS=defaults PATH_BUSY=0 PATH_ORDER=forward
        export PATH_BENCH_WRITER_CPU=$4 PATH_BENCH_READER_CPU=$5
        if [[ $1 == small ]]; then export PATH_IDLE_COUNT=0; fi
        if [[ $1 == busy ]]; then export PATH_BUSY=1; fi
        if (($8 % 2 == 0)); then export PATH_ORDER=reverse; fi
        test_dir=$dispatch/switch
        if [[ $3 == index* ]]; then
          orders=(sfi fis isf sif ifs fsi)
          export PATH_ORDER=${orders[$8-1]}
          test_dir=$dispatch/index
        fi
        cpp=control
        folder=$test_dir/plain
        if [[ $3 == *-timed ]]; then
          cpp=release-timed
          folder=$test_dir/timed
          export PATH_BENCH_STACK=$folder
        fi
        export PATH_BENCH_EXPECT_RMW=$folder/librmw_agnocast.so
        export LD_LIBRARY_PATH="$folder:$LD_LIBRARY_PATH"
      fi
      if [[ $3 == pending* ]]; then
        probe=$dispatch/events/path_benchmark
        export PATH_IDLE_COUNT=64 PATH_EVENTS=defaults PATH_BENCH_WRITER_CPU=$4 PATH_BENCH_READER_CPU=$5
        if [[ $3 == pending-small* ]]; then export PATH_IDLE_COUNT=0; fi
        cpp=control
        folder=$dispatch/pending/baseline
        if [[ $1 == fast ]]; then folder=$dispatch/pending/pending; fi
        if [[ $3 == pending-timed ]]; then
          cpp=release-timed
          folder=$folder-timed
          export PATH_BENCH_STACK=$folder
        fi
        export PATH_BENCH_EXPECT_RMW=$folder/librmw_agnocast.so
        export LD_LIBRARY_PATH="$folder:$LD_LIBRARY_PATH"
      fi
      if [[ $3 == prefetch* || $3 == events* || $3 == ownership-timed || $3 == scale* || $3 == groups* ]]; then
        probe=$dispatch/scaling/path_benchmark
        export PATH_IDLE_COUNT=${1#n} PATH_BENCH_WRITER_CPU=$4 PATH_BENCH_READER_CPU=$5
        cpp=control
        if [[ $3 == prefetch* ]]; then
          export PATH_IDLE_COUNT=64
          if [[ $1 == hint ]]; then cpp=prefetch; fi
        fi
        if [[ $3 == events* ]]; then
          probe=$dispatch/events/path_benchmark
          export PATH_IDLE_COUNT=64 PATH_EVENTS=$1
        fi
        if [[ $3 == groups* ]]; then
          probe=$dispatch/groups/path_benchmark
          export PATH_IDLE_COUNT=64 PATH_LAYOUT=$1
        fi
        if [[ $3 == *-timed ]]; then
          cpp=release-timed
          if [[ $3 == ownership-timed || $3 == events-timed ]]; then cpp=ownership-timed; fi
          if [[ $3 == prefetch-timed ]]; then
            cpp=ownership-timed
            if [[ $1 == hint ]]; then cpp=prefetch-timed; fi
          fi
          export PATH_BENCH_STACK="$dispatch/stacks/return"
          export LD_LIBRARY_PATH="$PATH_BENCH_STACK:$LD_LIBRARY_PATH"
        fi
      fi
      export LD_LIBRARY_PATH="$dispatch/$cpp:$LD_LIBRARY_PATH"
      ldd "$probe" | grep -F "librclcpp.so => $dispatch/$cpp/"
      if [[ -n ${PATH_BENCH_STACK:-} ]]; then
        ldd "$probe" | grep -F "libagnocast.so => $PATH_BENCH_STACK/"
      fi
      if [[ -n ${rcl:-} ]]; then ldd "$probe" | grep -F "librcl.so => $rcl/"; fi
      python3 experiments/rmw-agnocast/path-case.py "$probe" \
        /ws/build/rehearsal-confirm/libagnocast_heaphook.so "$mode" "$2"
    ' bash "$tag" "$prefix" "$2" "${WRITER_CPU:-4}" "${SEPARATE_CPU:-5}" "${SIBLING_CPU:-20}" "${TRACE_IDLE:-0}" "$round" >"$prefix.log" 2>&1 || { tail -12 "$prefix.log"; exit 1; }
  done
done
