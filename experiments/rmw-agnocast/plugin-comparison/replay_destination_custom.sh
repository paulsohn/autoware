#!/usr/bin/env bash
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
for network in rmw_cyclonedds_cpp rmw_zenoh_cpp; do
 for arm in python cpp; do
  experiments/buffer/run-lyrical.sh bash -ec '
   source build/gateway-index-lookup/install/local_setup.bash
   source build/float-copy-adoption/experiment/install/local_setup.bash
   exec python3 experiments/rmw-agnocast/plugin-comparison/check_destination_custom.py "$@"
  ' bash "$network" "$arm" "${1:-destination-custom}"
 done
done
