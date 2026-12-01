#!/usr/bin/env bash
# Run after replay_burst.sh on the same built fixture.
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
label=${1:?supply a fresh result label}
for trial in 1 2 3 4; do
 arms=(native_cpu hybrid)
 if ((trial%2==0)); then arms=(hybrid native_cpu); fi
 for arm in "${arms[@]}"; do
  experiments/buffer/run-lyrical.sh bash -ec '
   source build/gateway-index-lookup/install/local_setup.bash
   source build/float-copy-adoption/experiment/install/local_setup.bash
   exec python3 experiments/rmw-agnocast/plugin-comparison/burst_trial.py "$@"
  ' bash "$arm" rmw_cyclonedds_cpp 3 131072 "$label-rmw_cyclonedds_cpp-3-131072-$trial-$arm"
 done
done
