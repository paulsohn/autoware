#!/usr/bin/env bash
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
label=${1:?supply a fresh result label}
orders=('off idle hybrid queued' 'idle queued off hybrid' 'queued hybrid idle off' 'hybrid off queued idle')
for block in {1..8}; do
 for arm in ${orders[(block-1)%4]}; do
  experiments/buffer/run-lyrical.sh bash -ec '
   source build/gateway-index-lookup/install/local_setup.bash
   source build/float-copy-adoption/experiment/install/local_setup.bash
   export CYCLONEDDS_URI="<CycloneDDS><Domain><Internal><SocketReceiveBufferSize min=\"8MiB\" max=\"8MiB\"/></Internal></Domain></CycloneDDS>"
   exec python3 experiments/rmw-agnocast/plugin-comparison/burst_trial.py "$1" rmw_cyclonedds_cpp 3 131072 "$2"
  ' bash "$arm" "$label-$block-$arm"
 done
done
