"""Confirm the cold and steady road contrast with the original frozen fixture."""
import json
from pathlib import Path
from graph import launch, plan

WARMUP = 10
root = Path("results")
root.mkdir(exist_ok=True)
jobs = [j for j in plan(False) if j[1].startswith("road")]
(root/"plan.json").write_text(json.dumps(dict(warmup=WARMUP, jobs=jobs)))
for attempt in range(3):
    failed = [job for job in jobs if not launch(root, *job)]
    (root/"failures.json").write_text(json.dumps(failed))
    if not failed:
        break
for k, case, arm, _ in jobs:
    if arm == "zenoh_shm":
        def traffic(stack):
            return json.loads((root/f"{k}-{case}"/stack/"result.json").read_text())["loopback_bytes"]
        assert 0 < traffic(arm) < .30 * traffic("zenoh")
assert not failed, failed
print("Passed", len(jobs))
