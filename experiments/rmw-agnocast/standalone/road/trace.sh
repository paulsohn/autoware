#!/usr/bin/env bash
set -eu
x=$(dirname "$0")
b=build/road
for arm in "$@"; do
  args=()
  mode=standalone
  probe=${arm%%-*}
  runner=(bash)
  case $probe in
    clean) args=(--stripped); runner=(env ROAD_CLEAN_DIRECT=1 bash); probe= ;;
    candidate) args=(--stripped) ;;
    baseline) args=(--stripped); probe= ;;
    network) mode=zenoh; probe= ;;
    zenoh) mode=zenoh; probe=trace ;;
    trace|direct) args=(--stripped) ;;
    *) exit 2 ;;
  esac
  out="$b/pub-$arm"
  test ! -e "$out"
  bash build/dispatch/runtime.sh "${args[@]}" "${runner[@]}" "$x/run.sh" "$mode" "$out" 285 coarse ${probe:+"$probe"} >"$out.log" 2>&1
  experiments/buffer/run-lyrical.sh bash "$x/run.sh" check "$out" 285 >"$out.check" 2>&1
done
