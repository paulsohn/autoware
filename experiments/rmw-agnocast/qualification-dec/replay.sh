#!/bin/bash
set -eu
q=experiments/rmw-agnocast/qualification-dec
u=../autoware-buffer-clean/build/early/generic/dec18
python3 "$q/watch.py" "$u" >>"$u/host" &
mon=$!
trap 'kill "$mon" 2>/dev/null || true' EXIT
python3 -u "$q/run.py" "$@"
