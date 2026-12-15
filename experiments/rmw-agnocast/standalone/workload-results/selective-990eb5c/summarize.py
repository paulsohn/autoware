"""Describe all trials, including budget misses. No filtering on latency."""
import json
import sys
from collections import Counter
from pathlib import Path

def summarize(d):
    report = json.loads((d / 'load.json').read_text())
    start, end = report['window_ns']
    samples = json.loads((d / 'resources.json').read_text())['samples']
    rows = [row for row in samples if start <= (row['clock_ns'] or 0) <= end]
    duration = rows[-1]['wall'] - rows[0]['wall']
    cpu = Counter()
    for a, b in zip(rows, rows[1:]):
        for p in b['product']['processes']:
            key = ' '.join(p['node']).replace('__node:=', '').replace('__ns:=', '')
            cpu[key] += (b['wall'] - a['wall']) * p['cpu_cores'] / duration
    total = sum(cpu.values())
    assert abs(total - report['resources']['mean_cpu_cores']) < 1e-6
    mapped = [Path(line.split()[-1]).parent.name for line in (d / 'maps').read_text().splitlines()]
    assert set(mapped) == ({'base'} if d.name.startswith('a') else {'candidate'})
    memory = min(int(line.split()[0]) for line in (d / 'mem').read_text().splitlines()) // 1024
    streams = report['streams']
    cloud = streams['/sensing/lidar/concatenated/pointcloud']
    pose = streams['/localization/pose_estimator/pose_with_covariance']
    return dict(trial=d.name, mapped=len(mapped), functional=report['functional_passed'],
                violations=report['violations'], input=sum(s['observed'] for s in report['input_delivery'].values()),
                ndt=report['ndt_stamp_coverage'], product=round(total, 4),
                adapi=round(cpu['container /adapi'], 4),
                monitor=round(cpu['container /system/component_state_monitor'], 4),
                cloud_container=round(cpu['pointcloud_container /'], 4),
                cloud_p95_ms=round(cloud['p95_age_ms'], 2), pose_p95_ms=round(pose['p95_age_ms'], 2),
                min_available_mib=memory, startup_s=round(report['component_startup_seconds'], 1))

if __name__ == '__main__':
    print(json.dumps([summarize(Path(d)) for d in sys.argv[1:]], indent=2))
