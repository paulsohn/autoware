#!/usr/bin/env bash
# Run after replay_destination.sh. Supply a fresh label when repeating.
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
export BENCH_SCAN_WRITER_LIB=/ws/build/float-copy-adoption/experiment/install/rmw_agnocast/lib
runner=experiments/buffer/run-lyrical.sh
label=${1:-destination-stage}
"$runner" bash -ec '
 source build/gateway-index-lookup/install/local_setup.bash
 d=experiments/rmw-agnocast/plugin-comparison
 b=build/plugin-comparison
 cmake -S "$d" -B "$b"
 cmake --build "$b" --target export_destination export_destination_trace -j1
 python3 "$d/trace_export.py" build/gateway-index-lookup/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway "$b/trace"
 python3 "$d/prepare_destination.py" "$b/trace/topic_gateway" "$b" trace
 python3 "$d/check_destination_frame.py"
'
for arm in python cpp; do
 "$runner" bash -ec '
  source build/gateway-index-lookup/install/local_setup.bash
  python3 experiments/rmw-agnocast/plugin-comparison/check_destination_demand.py "$@"
 ' bash "$arm" "$label"
done
for trial in 1 2 3; do
 arms=(cpp python)
 if [[ $trial = 2 ]]; then arms=(python cpp); fi
 for arm in "${arms[@]}"; do
  export BENCH_SCAN_GATEWAY=/ws/build/plugin-comparison/trace/topic_gateway
  if [[ $arm = cpp ]]; then export BENCH_SCAN_GATEWAY=/ws/build/plugin-comparison/cpp-destination-trace/topic_gateway; fi
  "$runner" bash -ec '
   source build/gateway-index-lookup/install/local_setup.bash
   exec python3 experiments/rmw-agnocast/plugin-comparison/run.py "$@"
  ' bash gateway export 65536 "$label-$arm-$trial"
 done
done
