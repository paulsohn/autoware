#!/usr/bin/env bash
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
label=${1:-$(date +%Y%m%dT%H%M%S)}
runner=experiments/buffer/run-lyrical.sh
"$runner" bash -ec '
 source build/gateway-index-lookup/install/local_setup.bash
 d=experiments/rmw-agnocast/plugin-comparison
 b=build/plugin-comparison
 cmake -S "$d" -B "$b"
 cmake --build "$b" --target recorder_probe export_destination -j1
 python3 "$d/prepare_destination.py" build/gateway-index-lookup/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway "$b"
 python3 "$d/prepare_recorder.py" "$b"
'
run_trial() {
 "$runner" bash -ec '
  source build/gateway-index-lookup/install/local_setup.bash
  source build/float-copy-adoption/experiment/install/local_setup.bash
  exec python3 experiments/rmw-agnocast/plugin-comparison/recorder_trial.py "$@"
 ' bash "$1" "$label-$2" "$3"
}
if [[ ${2:-} == zenoh-handoff ]]; then
 export BENCH_SCAN_NETWORK=rmw_zenoh_cpp
 for pair in 'queued 1' 'hybrid 1' 'hybrid 2' 'queued 2' 'queued 3' 'hybrid 3'; do
  read -r arm n <<< "$pair"
  run_trial "$arm" "$n" recorder
 done
 for arm in queued hybrid; do run_trial "$arm" 1 destination; done
 exit
fi
if [[ ${2:-} == gather ]]; then
 for pair in 'gather 1' 'hybrid 1' 'native_cpu 1' 'hybrid 2' 'native_cpu 2' 'gather 2' 'native_cpu 3' 'gather 3' 'hybrid 3'; do
  read -r arm n <<< "$pair"
  run_trial "$arm" "$n" recorder
 done
 run_trial gather 1 destination
 exit
fi
if [[ ${2:-} == hybrid ]]; then
 PYTHONDONTWRITEBYTECODE=1 python3 experiments/rmw-agnocast/plugin-comparison/check_hybrid_sender.py
 for trial in 1 2 3 4; do
  arms=(queued hybrid)
  if ((trial % 2 == 0)); then arms=(hybrid queued); fi
  for fault in recorder destination; do
   for arm in "${arms[@]}"; do run_trial "$arm" "$trial" "$fault"; done
  done
 done
 exit
fi
for pair in 'queued 1' 'native_cpu 1' 'inline 1' 'inline 2' 'native_cpu 2' 'queued 2' 'native_cpu 3' 'queued 3' 'inline 3'; do
 read -r arm n <<< "$pair"
 run_trial "$arm" "$n" recorder
done
for pair in 'queued 1' 'inline 1' 'inline 2' 'queued 2' 'queued 3' 'inline 3'; do
 read -r arm n <<< "$pair"
 run_trial "$arm" "$n" destination
done
