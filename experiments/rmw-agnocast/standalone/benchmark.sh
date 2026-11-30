#!/usr/bin/env bash
# Run from the provisioned Autoware colcon experiment checkout.
set -euo pipefail
usage="usage: $0 {full|smoke} NEW_DIRECTORY_UNDER_BUILD STANDALONE_REPOSITORY [GIT_REVISION]"
[[ $# -ge 3 && $# -le 4 ]] || { echo "$usage" >&2; exit 2; }
if (( EUID == 0 )); then
  echo "Run as your normal host user. The benchmark uses that user's systemd memory scope." >&2
  exit 2
fi
mode=$1
[[ $mode == full || $mode == smoke ]] || { echo "$usage" >&2; exit 2; }
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
out=$(realpath -m --relative-to=. "$2")
[[ $out == build/* && ! -e $out ]] || { echo "Expected a new directory under build: $out" >&2; exit 2; }
repo=$(realpath "$3")
revision=$(git -C "$repo" rev-parse --verify "${4:-HEAD}^{commit}")
export LYRICAL_ROOT="$(cat build/agnocast-lyrical/universe-root)"
test -c /dev/agnocast
test "$(cat /sys/module/agnocast/version)" = 2.4.1
test -f build/rehearsal-confirm/schema/catalog.xml
export BUFFER_BENCHMARK_ENGINE=${BUFFER_BENCHMARK_ENGINE:-docker}
for prefix in full stripped; do
  isolate=()
  if [[ $prefix == stripped ]]; then isolate=(--stripped); fi
  BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh "${isolate[@]}" bash -ec '
    command -v clang++-21 >/dev/null
    test -c /dev/agnocast
    if [[ $1 == stripped ]]; then test ! -e /opt/ros/lyrical/lib/librmw_cyclonedds_cpp.so; else test -e /opt/ros/lyrical/lib/librmw_cyclonedds_cpp.so; fi
    if [[ $2 == full ]]; then
      source build/agnocast-lyrical/install/local_setup.bash
      crop=build/agnocast-lyrical/install/universe_crop_benchmark/lib
      for binary in "$crop/libuniverse_crop.so" "$crop/universe_crop_benchmark/endpoint" "$crop/universe_crop_benchmark/crop"; do
        if ! deps=$(ldd "$binary" 2>&1) || grep -Fq "not found" <<< "$deps"; then
          printf "Unresolved crop dependency in %s prefix: %s\n%s\n" "$1" "$binary" "$deps" >&2
          exit 1
        fi
      done
    fi
  ' bash "$prefix" "$mode"
done
exec 9>build/standalone-comprehensive.lock
flock -n 9 || { echo "Another comprehensive benchmark is active" >&2; exit 1; }
mkdir -p "$out/subject"
here=experiments/rmw-agnocast/standalone
subject="$out/subject"
status="$out/status.tsv"
printf 'stage\texit_code\n' > "$status"
failed=0
run() {
  local stage=$1 code=0
  shift
  echo "Running $stage"
  "$@" > "$out/$stage.stage.log" 2>&1 || code=$?
  printf '%s\t%d\n' "$stage" "$code" >> "$status"
  if ((code)); then tail -12 "$out/$stage.stage.log" >&2; failed=1; fi
  return "$code"
}
git -C "$repo" archive "$revision" src | tar -x -C "$subject"
cp -r build/rehearsal-confirm/schema "$subject/schema"
{
  echo "standalone=$revision"
  echo "experiment=$(git rev-parse HEAD)"
  echo "mode=$mode"
  echo "engine=$BUFFER_BENCHMARK_ENGINE"
  echo "baseline=524ad8a375937f919066c66d890c12c34930eaee"
  uname -a
  uptime
  cat /sys/module/agnocast/version
  git status --short --untracked-files=normal
} > "$out/provenance.txt"
unset BUFFER_BENCHMARK_SUBJECT SYNC_REHEARSAL_WORKSPACE BUFFER_RUNTIME_ONLY
run build experiments/buffer/run-lyrical.sh env -i HOME=/tmp PATH=/usr/bin:/bin bash   experiments/rmw-agnocast/rehearsal/build.sh "$subject" --middleware-only
export BUFFER_BENCHMARK_SUBJECT="$subject/install"
sha256sum "$subject"/install/{rmw_agnocast/lib/librmw_agnocast.so,rclcpp/lib/librclcpp.so,agnocastlib/lib/libagnocast.so} > "$out/binaries.sha256"
export BUFFER_RUNTIME_ONLY=1
if [[ $mode == smoke ]]; then
  run path bash "$here/bench-path-final.sh" "$out/path" --smoke
  run analyze python3 "$here/analyze-final.py" "$out" "$out/results"
  run compare python3 "$here/compare-benchmark.py" smoke "$out/results"
  exit 0
fi
for case in path path-repeat; do run "$case" bash "$here/bench-path-final.sh" "$out/$case" || :; done
for period in 100 20; do
  hz=$((1000 / period))
  for graph in crop branched; do
    profile=--final-cie
    if [[ $graph == branched ]]; then profile=--branched-cie; fi
    key="$graph$hz"
    run "$key" env CROP_PERIOD_MS="$period" bash "$here/bench-crop.sh" "$out/$key" "$profile" || :
  done
done
run nominal bash "$here/bench-universe.sh" "$out/nominal" --cie-nominal || :
run double bash "$here/bench-universe.sh" "$out/double" --cie-regression || :
for case in pressure extended overflow jitter regions regions-fast slow busy depth-5 depth-8 depth-16 fresh-keep fresh-reject; do
  condition=$case
  if [[ $case == pressure ]]; then condition=saturation; fi
  run "$case" bash "$here/bench-pressure.sh" "$out/$case" "$condition" || :
done
run churn bash "$here/bench-churn.sh" "$out/churn" || :
run sustained bash "$here/bench-sustained-final.sh" "$out/sustained" || :
isolated=(experiments/buffer/run-lyrical.sh --stripped)
for check in ownership check; do run "$check" "${isolated[@]}" bash "$here/run-universe.sh" "--$check" || :; done
run functional "${isolated[@]}" bash "$here/bench-functional-final.sh" || :
run analyze python3 "$here/analyze-final.py" "$out" "$out/results" || :
run analyze-pressure python3 "$here/analyze-pressure.py" "$out/pressure" "$out/churn" "$out/results" || :
run compare python3 "$here/compare-benchmark.py" full "$out/results" || :
exit "$failed"
