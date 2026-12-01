#!/usr/bin/env bash
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
export BENCH_SCAN_WRITER_LIB=/ws/build/float-copy-adoption/experiment/install/rmw_agnocast/lib
label=${1:-destination-$(date +%Y%m%dT%H%M%S)}
runner=experiments/buffer/run-lyrical.sh
"$runner" bash -ec '
 source build/gateway-index-lookup/install/local_setup.bash
 dir=experiments/rmw-agnocast/plugin-comparison
 cmake -S "$dir" -B build/plugin-comparison
 cmake --build build/plugin-comparison --target export_destination -j1
 python3 "$dir/prepare_destination.py" build/gateway-index-lookup/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway build/plugin-comparison
'
for trial in 1 2 3 4; do
 for size in 65536 1080; do
  arms=(python cpp)
  if ((trial % 2 == 0)); then arms=(cpp python); fi
  for arm in "${arms[@]}"; do
   unset BENCH_SCAN_GATEWAY
   if [[ $arm = cpp ]]; then export BENCH_SCAN_GATEWAY=/ws/build/plugin-comparison/cpp-destination/topic_gateway; fi
   "$runner" bash -ec '
    source build/gateway-index-lookup/install/local_setup.bash
    exec python3 experiments/rmw-agnocast/plugin-comparison/run.py "$@"
   ' bash gateway export "$size" "$label-$arm-$trial"
  done
 done
done
