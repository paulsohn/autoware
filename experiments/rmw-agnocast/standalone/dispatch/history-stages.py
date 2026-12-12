"""Compare matched event times on the 104-group native and standalone graphs."""
import csv
from pathlib import Path
import re
from statistics import median
import sys


def read(path, arm):
    log = path.read_text()
    assert 'verified 104 synchronized clouds and metadata, 52 complete and 52 timed out' in log
    assert 'sync_input views=260 copies=0' in log and 'retention live=0 ' in log
    if arm == 'standalone':
        assert 'mapped /ws/build/dispatch/pending/baseline/librmw_agnocast.so' in log
    else:
        assert 'native_route /output writers=1 readers=1' in log
    age = re.findall(r'sample,(\d+),(full|partial),(\d+)', log)
    assert [(int(i), kind) for i, kind, _ in age] == [
        (i, 'partial' if i % 2 else 'full') for i in range(104)]
    release = re.findall(r'top_release_ns,(\d+),(\d+)', log)
    assert [int(i) for i, _ in release] == list(range(0, 104, 2))
    marks = {}
    for name, stamp, when in re.findall(r'lidar_stage,(\w+),(\d+),(\d+)', log):
        by_stamp = marks.setdefault(name, {})
        assert int(stamp) not in by_stamp, (name, stamp)
        by_stamp[int(stamp)] = int(when)
    stamps = sorted(marks['sink'])
    assert len(stamps) == 104
    for name in ('crop_in', 'crop_out', 'sync_in'):
        assert len(marks[name]) == 260, name
    assert set(marks['top_return']) == set(stamps[::2])
    for name in ('out_start', 'out_return'):
        assert set(marks[name]) == set(stamps)
    for seq, stamp in enumerate(stamps):
        sensors = [stamp + j * 1000000 for j in range(2 if seq % 2 else 3)]
        for sensor in sensors:
            assert marks['crop_in'][sensor] < marks['crop_out'][sensor]
            assert marks['crop_in'][sensor] < marks['sync_in'][sensor]
        if seq % 2:
            continue
        top = sensors[2]
        last = max(sensors, key=marks['sync_in'].__getitem__)
        start = stamp + int(release[seq // 2][1])
        crop = marks['crop_in'][top]
        sync = marks['sync_in'][last]
        publish = marks['out_start'][stamp]
        returned = marks['out_return'][stamp]
        sink = marks['sink'][stamp]
        assert stamp < start < crop < sync < publish < sink
        assert start < marks['top_return'][stamp] and publish < returned
        assert 0 <= int(age[seq][2]) - (sink - stamp) < 10000000
        yield dict(seq=seq, last_top=int(top == last), to_top=start - stamp,
                   top_to_crop=crop - start, crop_to_last=sync - crop,
                   sync_work=publish - sync, final_hop=sink - publish,
                   publish=returned - publish, after_return=sink - returned,
                   total=sink - stamp)


rows = []
for rate in ('nominal', 'double'):
    for n in (1, 2):
        for arm in ('native', 'standalone'):
            path = Path(sys.argv[1]) / f'{rate}-{arm}-{n}.log'
            frames = list(read(path, arm))
            for name, start, end in [('early', 4, 24), ('late', 72, 104)]:
                group = [f for f in frames if start <= f['seq'] < end]
                row = dict(rate=rate, round=n, arm=arm, window=name, samples=len(group),
                           last_top=sum(f['last_top'] for f in group))
                for key in group[0]:
                    if key not in ('seq', 'last_top'):
                        row[key + '_us'] = median(f[key] for f in group) / 1000
                rows.append(row)
writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
writer.writeheader()
writer.writerows(rows)
