"""End-to-end replay. The processing components share a process, the road adapters do not."""
import json
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path.cwd()))
from graph import launch, ORDERS, require


def jobs():
    for k in range(3):
        for grid in ("fine", "coarse")[::1 if k % 2 == 0 else -1]:
            for i, arm in enumerate(ORDERS[k]):
                variants = ["off"] if arm in ("native", "coupled") else ["off","on"]
                if (i+k) % 2:
                    variants.reverse()
                for variant in variants:
                    yield k, "road-"+grid, arm, variant


plan = list(jobs())
if len(sys.argv) > 1:
    plan = [j for j in plan if re.search(sys.argv[1], "-".join(map(str,j)))]
    require(plan, "empty plan")
for attempt in range(5):
    failed = []
    for k,case,arm,variant in plan:
        root = Path(variant)
        root.mkdir(exist_ok=True)
        os.environ["LOCAL_IPC"] = "yes" if variant == "on" else "no"
        if not launch(root,k,case,arm,60):
            failed.append((k,case,arm,variant))
            require(sum(item[2] == arm for item in failed) < 3 or arm in ("cyclone", "native", "coupled"), failed)
    if not failed:
        break
require(not failed, failed)
for k, case, arm, variant in plan:
    if arm == "zenoh_shm":
        def traffic(stack):
            return json.loads((Path(variant)/f"{k}-{case}"/stack/"result.json").read_text())["loopback_bytes"]
        require(0 < traffic(arm) < .30 * traffic("zenoh"), (k,case,variant))
print("Validated",len(plan))
