#!/usr/bin/env bash
# Run from the experiment worktree, after building the gateway-index-lookup overlay.
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
runner=experiments/buffer/run-lyrical.sh
"$runner" bash -ec '
  source build/gateway-index-lookup/install/local_setup.bash
  cmake -S experiments/rmw-agnocast/plugin-comparison -B build/plugin-comparison \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=clang++-21 \
    -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15
  cmake --build build/plugin-comparison -j1
'
label=${1:-$(date +%Y%m%dT%H%M%S)}
for size in 65536 1080; do
  for trial in 1 2 3; do
    case "$trial" in
      1) arms=(plugin gateway generic);;
      2) arms=(gateway generic plugin);;
      3) arms=(generic plugin gateway);;
    esac
    for direction in export import; do
      for arm in "${arms[@]}"; do
        "$runner" bash -ec '
          source build/gateway-index-lookup/install/local_setup.bash
          exec python3 experiments/rmw-agnocast/plugin-comparison/run.py "$@"
        ' bash "$arm" "$direction" "$size" "$label-$trial"
      done
    done
  done
done
