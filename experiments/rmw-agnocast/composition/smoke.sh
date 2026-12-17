#!/bin/bash
# All cells run sequentially, including builds.
set -eo pipefail
cd "$(dirname "$0")"
if [[ ${1:-} == --build ]]; then
  bash run.sh build
  bash run.sh probe native
  bash run.sh probe ros
fi
for executor in cie single; do
  for stack in native agnocast cyclone zenoh; do
    bash run.sh check "$stack" --executor "$executor"
  done
  bash run.sh check agnocast --executor "$executor" --view
  bash run.sh check agnocast --executor "$executor" --view --loan --cases separate off
done
