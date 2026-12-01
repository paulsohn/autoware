#!/usr/bin/env bash
# Run after replay.sh has built the comparison fixture and the gateway overlay is available.
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
fixture=experiments/rmw-agnocast/plugin-comparison
build=build/plugin-comparison
runner=experiments/buffer/run-lyrical.sh
python3 "$fixture/trace_export.py" build/gateway-index-lookup/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway "$build/trace"
"$runner" bash -ec 'source build/gateway-index-lookup/install/local_setup.bash; cmake --build build/plugin-comparison -j1'
"$runner" bash -ec 'source build/gateway-index-lookup/install/local_setup.bash; python3 experiments/rmw-agnocast/plugin-comparison/build_bulk_copy.py'
for series in stage writer copy confirm; do
  for i in 1 2 3; do
    for size in 65536 1080; do
      if [[ $series = confirm && $size = 1080 ]]; then continue; fi
      arms=(control trace)
      if [[ $series = writer ]]; then arms=(loan ordinary); fi
      if [[ $series = copy ]]; then arms=(original bulk); fi
      if [[ $series = confirm ]]; then arms=(bulk original); fi
      if [[ $i = 2 ]]; then arms=("${arms[1]}" "${arms[0]}"); fi
      for arm in "${arms[@]}"; do
        unset BENCH_SCAN_GATEWAY BENCH_SCAN_LOAN_WRITER BENCH_SCAN_WRITER_LIB
        if [[ $arm != control && $series != confirm ]]; then export BENCH_SCAN_GATEWAY="/ws/$build/trace/topic_gateway"; fi
        if [[ $arm = loan ]]; then export BENCH_SCAN_LOAN_WRITER=1; fi
        if [[ $arm = original ]]; then export BENCH_SCAN_WRITER_LIB=/ws/build/gateway-index-lookup/install/rmw_agnocast/lib; fi
        if [[ $arm = bulk ]]; then export BENCH_SCAN_WRITER_LIB=/ws/build/plugin-comparison/bulk; fi
        "$runner" bash -ec '
          source build/gateway-index-lookup/install/local_setup.bash
          exec python3 experiments/rmw-agnocast/plugin-comparison/run.py "$@"
        ' bash gateway export "$size" "$series-$arm-$i"
      done
    done
  done
  python3 "$fixture/export_stages.py" "$build/results" "$series"
done
