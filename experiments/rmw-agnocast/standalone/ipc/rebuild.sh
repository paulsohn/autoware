#!/usr/bin/env bash
# Host entry point. Keep the original packages in separate build prefixes.
set -eu
here=$(dirname "$0")
dest=build/ipc-stage/$1
mkdir -p build/ipc-stage
if [[ $1 == baseline || $1 == A ]]; then
  mkdir -p "$dest"
  git archive 503078aff src/core/agnocast/src/agnocastlib src/rmw_agnocast | tar -xC "$dest"
  if [[ $1 == A ]]; then python3 "$here/trim.py" "$dest/src/core/agnocast/src/agnocastlib"; fi
fi
for pkg in agnocastlib rmw_agnocast; do
  time experiments/buffer/run-lyrical.sh bash "$here/build.sh" "$1" "$pkg" >"$dest-$pkg.log" 2>&1
done
