#!/usr/bin/env bash
# Use the same baseline overlay, heaphook and guarded Lyrical image as replay_export.sh.
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
label=${1:-adoption-$(date +%Y%m%dT%H%M%S)}
standalone=${2:-../rmw_agnocast}
diff -qr src/rmw_agnocast "$standalone/src/rmw_agnocast"
mkdir -p build/float-copy-adoption/standalone-src
cp -a "$standalone/src/rmw_agnocast" build/float-copy-adoption/standalone-src/
experiments/buffer/run-lyrical.sh bash -ec 'source build/gateway-index-lookup/install/local_setup.bash
p=/ws/build/float-copy-adoption
for variant in experiment standalone; do
 src=/ws/src/rmw_agnocast
 packages=()
 if [[ $variant = experiment ]]; then packages+=(/ws/experiments/rmw-agnocast/plugin-comparison/float_copy_check); else src="$p/standalone-src/rmw_agnocast"; fi
 colcon --log-base "$p/$variant/log" build --paths "$src" "${packages[@]}" --allow-overriding rmw_agnocast --executor sequential --build-base "$p/$variant/build" --install-base "$p/$variant/install" --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=clang++-21 -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15
done'
for pair in 'original original' 'original experiment' 'experiment original' 'experiment experiment' 'standalone standalone' 'experiment standalone' 'standalone experiment'; do
 read -r reader writer <<< "$pair"
 experiments/buffer/run-lyrical.sh bash -ec '
  source build/gateway-index-lookup/install/local_setup.bash
  source build/float-copy-adoption/experiment/install/local_setup.bash
  python3 experiments/rmw-agnocast/plugin-comparison/float_copy_check/check_local.py "$@"
 ' bash "$reader" "$writer"
done
for trial in 1 2 3; do
 arms="original experiment"
 if [[ $trial = 2 ]]; then arms="experiment original"; fi
 for arm in $arms; do
  export BENCH_SCAN_WRITER_LIB=/ws/build/gateway-index-lookup/install/rmw_agnocast/lib
  if [[ $arm = experiment ]]; then export BENCH_SCAN_WRITER_LIB=/ws/build/float-copy-adoption/experiment/install/rmw_agnocast/lib; fi
  experiments/buffer/run-lyrical.sh bash -ec '
   source build/gateway-index-lookup/install/local_setup.bash
   python3 experiments/rmw-agnocast/plugin-comparison/run.py "$@"
  ' bash gateway export 65536 "$label-$arm-$trial"
 done
done
