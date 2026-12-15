"""Read the guest's serial output without extracting archive paths on the host."""
import base64
import csv
import io
from pathlib import Path
import statistics
import sys
import tarfile


frames_us = []


def percentile(xs, p):
    index = p * (len(xs) - 1)
    i = int(index)
    xs = sorted(xs)
    return xs[i] + (xs[i+1] - xs[i]) * (index-i)


def read_run(log, run):
    lines = Path(log).read_bytes().splitlines()
    assert b'VM_PASS' in lines
    assert not any(b'WARNING:' in l or b'BUG:' in l or b'Oops:' in l for l in lines)
    ids = [l.split()[1:] for l in lines if l.startswith(b'DRIVER ')]
    assert len(ids) == 8 and ids[::2] == ids[1::2]
    assert ids[0] == ids[6] and ids[2] == ids[4] and ids[0][1] != ids[2][1]
    blob = b''.join(lines[lines.index(b'BEGINARCH')+1:lines.index(b'ENDARCH')])
    with tarfile.open(fileobj=io.BytesIO(base64.b64decode(blob, validate=True))) as archive:
        files = {Path(m.name).name: archive.extractfile(m).read().decode().splitlines()
                 for m in archive if m.isfile()}
    for order, (variant, src) in enumerate(ids[::2], 1):
        for mode in ('native', 'rmw', 'profile'):
            for load in ('10', '50', 'pressure'):
                prefix = f'{variant.decode()}-{order}-{mode}-{load}'
                frames = list(csv.reader(files[prefix+'.csv']))
                assert [int(r[0]) for r in frames] == list(range(60))
                samples = [int(r[1])/1000 for r in frames]
                series = {mode: samples}
                if mode == 'profile':
                    keys = 'worker read batch lock ioctl received mapped construct constructed admit'.split()
                    events = sorted((int(t), k, tid) for t,k,tid in
                                    (l.split() for l in files[prefix+'.trace']) if k in keys)
                    windows = list(csv.reader(files[prefix+'.clocks']))
                    assert len(windows) == 60
                    series = {'ioctl': [], 'acquisition': []}
                    for i, (start, end, _) in enumerate(windows):
                        es = [e for e in events if int(start) <= e[0] <= int(end)]
                        assert [e[1] for e in es] == keys and len({e[2] for e in es}) == 1, (prefix,i,es)
                        assert (int(end)-int(start))/1000 == samples[i]
                        series['ioctl'].append((es[5][0] - es[4][0])/1000)
                        series['acquisition'].append((es[-1][0] - es[0][0])/1000)
                for metric, xs in series.items():
                    frames_us.extend([run, order, variant.decode(), metric, load, i, x]
                                     for i, x in enumerate(xs))
                    yield [run,order,variant.decode(),src.decode(),metric,load,xs[0],
                           statistics.median(xs[10:]), percentile(xs[10:], .95)]


rows = [row for i, log in enumerate(sys.argv[1:],1) for row in read_run(log,i)]
assert rows
with open('frames.csv', 'w') as f:
    writer = csv.writer(f, lineterminator='\n')
    writer.writerow('run order driver metric load seq elapsed_us'.split())
    writer.writerows(frames_us)
with open('timing.csv','w') as f:
    writer = csv.writer(f, lineterminator='\n')
    writer.writerow('run order driver srcversion metric load first_us p50_us p95_us'.split())
    writer.writerows([*r[:6], *[round(x,4) for x in r[6:]]] for r in rows)
for metric in ('ioctl','acquisition','native','rmw'):
    for load in ('10','50','pressure'):
        arms = [[r for r in rows if r[2] == v and r[4:6] == [metric, load]]
                for v in ('baseline','candidate')]
        for a,b in zip(*arms):
            assert a[0] == b[0] and abs(a[1]-b[1]) == 1
        def fmt(xs):
            return f'{statistics.median(xs):.2f}'
        print(metric, load, *[fmt([r[i] for r in arm]) for arm in arms for i in (7,8)],
              *[(fmt([b[i]-a[i] for a,b in zip(*arms)]),sum(b[i]<a[i] for a,b in zip(*arms))) for i in (7,8)])
