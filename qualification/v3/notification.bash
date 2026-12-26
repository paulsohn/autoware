#!/usr/bin/env bash
# One guest per RMW library. Each process starts with a clean context.
set -eo pipefail
source /opt/ros/lyrical/setup.bash
source install/local_setup.bash
export RMW_IMPLEMENTATION=rmw_agnocast OPENBLAS_NUM_THREADS=1
export AGNOCAST_HOOK=/libagnocast_heaphook.so
LD_PRELOAD="$AGNOCAST_HOOK" install/rmw_agnocast/lib/rmw_agnocast/check_runtime --require-deferred-history
python3 -u - <<'PY'
import os
from pathlib import Path
import subprocess

arm = Path("notification-arm").read_text().strip()
assert arm in ("base", "wake")
print("notification arm", arm)
cpus = os.sched_getaffinity(0)
assert len(cpus) >= 2
for i, mask in enumerate((cpus, {min(cpus)}, cpus), 1):
    print("iteration", i, "cpus", sorted(mask))
    os.sched_setaffinity(0, mask)
    subprocess.run(["install/v3_notification/bin/notification_check", arm],
                   env=dict(os.environ, LD_PRELOAD=os.environ["AGNOCAST_HOOK"]),
                   timeout=90, check=True)
PY
