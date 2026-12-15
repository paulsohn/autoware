#!/bin/bash
# Run only after the initial watch window has expired.
set -eu
cd "$HOME/workspace/autoware-buffer-clean"
y=build/early/generic/frequency-990eb5c
test -f "$y/road/cpp-coarse-pinAutoFull2.ok"
test ! -e "$y/road/cpp-coarse-pinFixedBase1"
if ! flock -n build/standalone-comprehensive.lock true; then
  echo 'Another replay is active.' >&2
  exit 1
fi
# Authenticate before starting the watcher. Never run the Docker replay as root.
test "$(id -u)" -ne 0
sudo -v
bash "$y/watch.sh" &
watcher=$!
if ! bash "$y/hold-clock.sh";then
  kill "$watcher" 2>/dev/null || true
  exit 1
fi
wait "$watcher"
cd "$y"
python3 clocks.py
python3 counts.py
python3 stages.py
python3 combined.py
python3 cpu.py
cat clocks.csv pairs.csv
