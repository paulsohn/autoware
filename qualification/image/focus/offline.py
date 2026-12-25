"""Run from build/image/focus. No device access or ROS launches."""
import itertools
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path.cwd()))
import run

subprocess.run(['sha256sum','--quiet','-c','inputs.sha256'], check=True)
cases = list(run.plan())
assert len(set(cases)) == len(cases) == 105
assert run.watch.PILOT == run.DRIVER
assert run.DRIVER in Path('container').read_text()
old = 'A4F95CFDB5923B6F25E2BA4'
assert list(run.watch.problems(True, True, old, 0, 16384, 8192))
assert not list(run.watch.problems(True, True, run.DRIVER, 0, 16384, 8192))
for kind in ('image', 'sync', 'path'):
    order = [arm for probe, _, arm, name, hz, size in cases
             if probe == 'timing' and name == kind and hz != 50 and size != 512]
    assert set(zip(*[iter(order)]*3)) == set(itertools.permutations(run.ARMS))
for arm in run.ARMS:
    for kind in ('image', 'path'):
        data = [dict(frame=i, same_storage=int(arm == 'native' or (kind=='image' and i>0)),
                     hz=10, prep_ns=1000, delivery_ns=9000 if i < 24 else 1000,
                     total_ns=10000 if i < 24 else 2000) for i in range(74)]
        s = run.score(data, arm, kind, 10)
        assert s['startup_delivery'] == [24,9,9]
        assert s['steady_delivery'] == [50,1,1]
        for damaged in (data[:-1], [dict(data[0], same_storage=2)] + data[1:]):
            try:
                run.score(damaged, arm, kind, 10)
            except RuntimeError:
                continue
            raise AssertionError('bad input accepted')
base = Path('../alloc')
checked = 0
for key, group in itertools.groupby(run.rows(base/'counts.csv'), lambda r:(r['trial'], r['arm'])):
    original = list(group)
    result = run.allocations(base/'-'.join(key), 4194304, 60)
    assert len(original)==len(result)
    for raw, counts in zip(original,result):
        assert counts['new_pages'] == int(raw['pages_new'])
        assert counts['live'] == int(raw['live'])
        assert ':'.join(map(str,counts['released'])) == raw['released']
        for name in ('borrow','fill','publish'):
            assert counts[name] == int(raw[name+'_faults'])
        checked += 1
assert checked == 540
print('Offline checks passed, including', checked, 'historical allocation frames')
