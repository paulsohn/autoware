#!/usr/bin/env bash
# Diagnostic replay of the largest load using destination timestamps instead of the normal binary.
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
label=${1:?supply a fresh result label}
runner=experiments/buffer/run-lyrical.sh
for backend in rmw_cyclonedds_cpp rmw_zenoh_cpp; do
 for arm in queued hybrid; do
  "$runner" bash -ec '
   source build/gateway-index-lookup/install/local_setup.bash
   source build/float-copy-adoption/experiment/install/local_setup.bash
   b=build/plugin-comparison
   original="$b/recorder-$1"
   traced="$original-trace"
   mkdir -p "$traced"
   cp "$original"/*.py "$traced/"
   sed "s@/export_destination\x27@/export_destination_trace\x27@g" "$original/topic_gateway" > "$traced/topic_gateway"
   chmod +x "$traced/topic_gateway"
   exec python3 experiments/rmw-agnocast/plugin-comparison/burst_trial.py "$1-trace" "$2" 3 131072 "$3"
  ' bash "$arm" "$backend" "$label-$backend-3-131072-1-$arm"
 done
done
