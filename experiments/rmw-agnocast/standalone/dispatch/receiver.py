"""Match cloud-only worker events and executor takes for the dual receiver."""
import csv
from pathlib import Path
import re
from statistics import median
import sys


def read(path, arm):
    log = path.read_text()
    before, records = log.split('receiver_events\n')
    startup, stages = before.split('buffered_events\n')
    assert 'stable_private_buffer=104' in startup and 'lidar_stage,' not in startup
    assert 'overflow' not in stages and stages.count('lidar_stage,') == 1144
    markers = {}
    for name, stamp, ns in re.findall(r'lidar_stage,(\w+),(\d+),(\d+)', stages):
        assert (name, int(stamp)) not in markers
        markers[name, int(stamp)] = int(ns)
    events = sorted((int(ns), name, thread) for name, ns, thread in re.findall(
        r'^(\w+),(\d+),-?\d+,(\d+)$', records, re.M))
    standalone = arm != 'native'
    assert sum(name == 'cloud' for _, name, _ in events) == 104
    assert sum(name == 'cloud_take' for _, name, _ in events) == 104 * standalone
    assert sum(name == 'take_out' for _, name, _ in events) == 104 * (1 + standalone)
    stamps = sorted(stamp for name, stamp in markers if name == 'sink')
    assert len(stamps) == 104
    for seq, stamp in enumerate(stamps):
        start = markers['out_start', stamp]
        returned = markers['out_return', stamp]
        sink = markers['sink', stamp]
        # Each 20 Hz group has one cloud and one metadata message. Include
        # metadata taken after the cloud, up to the next publication.
        end = markers['out_start', stamps[seq + 1]] if seq < 103 else sink + 100000000
        group = [(t, name, tid) for t, name, tid in events if start <= t < end]
        (invoke, worker), = [(t, tid) for t, name, tid in group if name == 'cloud']
        # Direct polling blocks in ppoll on the executor thread and then
        # uses a nonblocking epoll lookup to acquire the ready route.
        direct = arm in ('direct', 'fast')
        poll = 'ppoll' if direct else 'epoll'
        wake = max(t for t, name, tid in group if name == poll and tid == worker and t <= invoke)
        assert start <= wake <= invoke <= sink
        frame = dict(seq=seq, return_to_wake=wake - returned, wake_to_invoke=invoke - wake,
                     invoke_to_sink=sink - invoke, wake_to_sink=sink - wake, final_hop=sink - start)
        if arm == 'direct':
            lookup = max(t for t, name, tid in group
                         if name == 'epoll' and tid == worker and wake <= t <= invoke)
            frame.update(poll_to_lookup=lookup - wake, lookup_to_invoke=invoke - lookup)
        if arm == 'fast':
            assert not any(name == 'epoll' and tid == worker and wake <= t <= invoke
                           for t, name, tid in group)
        if standalone:
            (label, executor), = [(t, tid) for t, name, tid in group if name == 'cloud_take']
            assert (worker == executor) == direct, path
            assert invoke <= label <= sink
            thread = [(t, name) for t, name, tid in group if tid == executor]
            takes = [t for t, name in thread if name == 'take_out']
            assert len(takes) == 2
            out = max(t for t in takes if t <= label)
            entry = max(t for t, name in thread if name == 'take_in' and t <= out)
            rcl = max(t for t, name in thread if name == 'rcl' and t <= entry)
            rmw = max(t for t, name in thread if name == 'rmw' and t <= rcl)
            # A wait may return for metadata before the cloud is admitted.
            # Keep this signed span and distinguish which take ran first.
            frame.update(metadata_first=int(out == takes[1]), invoke_to_wait=rmw - invoke,
                         wait_to_rcl=rcl - rmw, rcl_to_take=entry - rcl, take=out - entry,
                         take_to_sink=sink - out)
        yield frame


rows = []
arms = ('native', 'standalone')
if '--direct' in sys.argv:
    arms += ('direct',)
elif '--fast' in sys.argv:
    arms = ('standalone', 'fast')
for arm in arms:
    for n in range(1, 7):
        frames = list(read(Path(sys.argv[1]) / f'double-{arm}-{n}.log', arm))
        for window, lo, hi in [('early', 4, 24), ('late', 72, 104)]:
            full = frames[lo:hi:2]
            row = dict(arm=arm, round=n, window=window, samples=len(full))
            for key in full[0]:
                if key == 'metadata_first':
                    row[key] = sum(f[key] for f in full)
                elif key != 'seq':
                    row[key + '_us'] = round(median(f[key] for f in full) / 1000, 3)
            if arm != 'native':
                for first, label in enumerate(('cloud', 'metadata')):
                    subset = [f for f in full if f['metadata_first'] == first]
                    for key in ('invoke_to_sink', 'wake_to_sink', 'final_hop'):
                        row[f'{label}_first_{key}_us'] = (
                            round(median(f[key] for f in subset) / 1000, 3) if subset else '')
            rows.append(row)
writer = csv.DictWriter(sys.stdout, rows[-1].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
