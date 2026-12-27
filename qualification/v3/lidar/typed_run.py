"""Use the typed projection path, varying only the two downstream subscriptions in the Pilot control."""
import json
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path.cwd()))
from graph import ORDERS, launch, require

jobs = []
for k in range(3):
    for case in ("road-fine", "road-coarse")[::1 if k%2 == 0 else -1]:
        for arm in ORDERS[k]:
            variants = ["typed", "copy"] if arm == "p5" else ["typed"]
            for profile in (variants if k%2 == 0 else reversed(variants)):
                jobs.append((k, case, arm, profile))
if len(sys.argv)>1:
    jobs = [j for j in jobs if re.search(sys.argv[1], "-".join(map(str,j)))]
    require(jobs, "selection")
for attempt in range(5):
    failed = []
    for k, case, arm, profile in jobs:
        os.environ.pop("CPU_DIAGNOSTIC", None)
        if profile == "copy":
            os.environ["CPU_DIAGNOSTIC"] = "1"
        root = Path(profile)
        root.mkdir(exist_ok=True)
        if not launch(root, k, case, arm, 60):
            failed.append((k, case, arm, profile))
            require(sum(item[2] == arm for item in failed) < 3 or arm in ("cyclone", "native", "coupled"), failed)
    if not failed:
        break
require(not failed, failed)
for k, case, arm, profile in jobs:
    if arm == "zenoh_shm":
        def traffic(stack):
            return json.loads((Path(profile)/f"{k}-{case}"/stack/"result.json").read_text())["loopback_bytes"]
        require(0 < traffic(arm) < .30 * traffic("zenoh"), (k,case,profile))
print("Validated", len(jobs))
