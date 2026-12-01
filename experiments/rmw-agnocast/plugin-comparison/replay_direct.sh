#!/usr/bin/env bash
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
label=${1:?supply fresh result label}
d=experiments/rmw-agnocast/plugin-comparison
for trial in 1 2 3 4; do
 arms=(direct hybrid-trace)
 if ((trial%2==0)); then arms=(hybrid-trace direct); fi
 for arm in "${arms[@]}"; do
  id="$label-$trial-$arm"
  python3 "$d/host_pressure.py" "build/plugin-comparison/burst-results/$id.psi.csv" experiments/buffer/run-lyrical.sh bash -ec '
   source build/gateway-index-lookup/install/local_setup.bash
   source build/float-copy-adoption/experiment/install/local_setup.bash
   exec python3 experiments/rmw-agnocast/plugin-comparison/burst_trial.py "$1" rmw_cyclonedds_cpp 3 131072 "$2"
  ' bash "$arm" "$id"
 done
done
