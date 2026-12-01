#!/usr/bin/env bash
# Compare limiting the bytes copied into the socket inside a subscription callback.
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
label=${1:?supply a fresh result label}
b=build/plugin-comparison
mkdir -p "$b/recorder-cap"
cp "$b/recorder-hybrid/topic_gateway" "$b/recorder-hybrid"/*.py "$b/recorder-cap/"
python3 - "$b/recorder-cap/hybrid_sender.py" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1])
old="self.channel.sendmsg([header, data], [], socket.MSG_DONTWAIT)"
s=p.read_text()
assert s.count(old)==1
p.write_text(s.replace(old,"self.channel.sendmsg([header, memoryview(data)[:256 * 1024]], [], socket.MSG_DONTWAIT)"))
PY
for backend in rmw_cyclonedds_cpp rmw_zenoh_cpp; do
 for trial in 1 2 3 4; do
  arms=(hybrid cap)
  if ((trial%2==0)); then arms=(cap hybrid); fi
  for arm in "${arms[@]}"; do
   experiments/buffer/run-lyrical.sh bash -ec '
    source build/gateway-index-lookup/install/local_setup.bash
    source build/float-copy-adoption/experiment/install/local_setup.bash
    exec python3 experiments/rmw-agnocast/plugin-comparison/burst_trial.py "$@"
   ' bash "$arm" "$backend" 3 131072 "$label-$backend-3-131072-$trial-$arm"
  done
 done
done
