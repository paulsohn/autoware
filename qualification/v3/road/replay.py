"""Run in the patched road workspace. Keep failed attempts out of paired timings."""
import json
import os
from pathlib import Path

from graph import launch, plan, require


def schedule():
    # Preserve the original order of the five controls, rotating the two
    # additional pilot comparisons around the current pilot within each grid.
    for k, case, arm, frames in plan(False):
        if not case.startswith('road-'):
            continue
        order = [arm]
        if arm == 'p5':
            order = [
                ('legacy', 'cpu', 'p5'), ('p5', 'cpu', 'legacy'),
                ('cpu', 'p5', 'legacy'), ('legacy', 'p5', 'cpu'),
                ('p5', 'legacy', 'cpu'), ('cpu', 'legacy', 'p5')
            ][k]
        for variant in order:
            yield k, case, variant, frames


def run(root, jobs):
    root.mkdir(exist_ok=True)
    (root/'plan.json').write_text(json.dumps(jobs))
    failures = []
    for job in jobs:
        if not launch(root, *job):
            failures.append(job)
            (root/'failures.json').write_text(json.dumps(failures))
    (root/'failures.json').write_text(json.dumps(failures))
    summary = dict(planned=len(jobs), validated=len(jobs)-len(failures), failed=len(failures))
    (root/'completion.json').write_text(json.dumps(summary))
    print(root, summary, flush=True)
    return failures


if __name__ == '__main__':
    jobs = list(schedule())
    require(len(jobs) == len(set(jobs)) == 84, 'unbalanced road plan')
    os.environ['SYNC_AUDIT'] = '1'
    arms = ('p5', 'cpu', 'legacy', 'native', 'coupled', 'zenoh', 'cyclone')
    failures = run(Path('smoke'), [(0,'road-coarse',a,6) for a in arms])
    require(all(f[2] == 'cyclone' for f in failures), failures)
    del os.environ['SYNC_AUDIT']
    run(Path('measure'), jobs)
