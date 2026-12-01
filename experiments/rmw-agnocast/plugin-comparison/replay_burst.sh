#!/usr/bin/env bash
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
runner=experiments/buffer/run-lyrical.sh
d=experiments/rmw-agnocast/plugin-comparison
label=${1:?supply a fresh result label}
"$runner" bash -ec '
 source build/gateway-index-lookup/install/local_setup.bash
 cmake --build build/plugin-comparison --target recorder_probe -j1
 python3 experiments/rmw-agnocast/plugin-comparison/prepare_recorder.py build/plugin-comparison
'
for backend in rmw_cyclonedds_cpp rmw_zenoh_cpp; do
 for shape in '1 131072' '3 32768' '3 131072'; do
  read -r lanes points <<< "$shape"
  for trial in 1 2 3 4; do
   arms=(queued hybrid)
   if ((trial%2==0)); then arms=(hybrid queued); fi
   for arm in "${arms[@]}"; do
    "$runner" bash -ec '
     source build/gateway-index-lookup/install/local_setup.bash
     source build/float-copy-adoption/experiment/install/local_setup.bash
     exec python3 experiments/rmw-agnocast/plugin-comparison/burst_trial.py "$@"
    ' bash "$arm" "$backend" "$lanes" "$points" "$label-$backend-$lanes-$points-$trial-$arm"
   done
  done
 done
done
