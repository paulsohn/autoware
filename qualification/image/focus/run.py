"""Focused post-reliability replay. Run from build/image/focus."""
import csv
import fcntl
import json
import os
from pathlib import Path
import statistics as st
import subprocess
import sys

from stage9 import Monitor, digest, metrics, require, rows, verify
import watch

WARM, COUNT = 24, 74
MIB = 1 << 20
ARMS = ('native', 'p5', 'C')
DRIVER = '87B998E64119975CFE16348'


def plan():
    for size in (4*MIB-4096, 4*MIB-64, 4*MIB, 4*MIB+64, 1920*1080*3):
        for arm in ARMS:
            yield 'allocation_probe', 0, arm, 'image', 25, size
    for trial in range(6):
        start = trial // 2
        order = ARMS[start:] + ARMS[:start]
        cases = [('image', 10, 4*MIB), ('image', 50, 4*MIB),
                 ('path', 10, 64), ('path', 10, 512), ('sync', 0, 0)]
        if trial % 2:
            order = order[::-1]
            cases.reverse()
        for kind, hz, size in cases:
            for arm in order:
                yield 'timing', trial, arm, kind, hz, size


def allocations(folder, size, count):
    def read(name):
        return [list(map(int, line.split())) for line in (folder/name).read_text().splitlines()]
    releases, tx, rx = map(read, ('release', 'raw0', 'raw1'))
    require(len(releases) == len(tx) == len(rx) == count, folder)
    live, seen, result = {}, set(), []
    for frame, ((addr, *released), t, r) in enumerate(zip(releases, tx, rx)):
        base = r[5]
        require(addr and base and addr not in live, frame)
        require(all(abs(base-old) >= size for _, old in live.values()), frame)
        pages = set(range(base//4096, (base+size-1)//4096+1))
        live[addr] = (frame, base)
        old = [live.pop(p)[0] for p in released]
        result.append(dict(frame=frame, borrow=t[0], fill=t[3], publish=t[9],
                           released=old, live=len(live), new_pages=len(pages-seen)))
        seen.update(pages)
    return result


def score(data, arm, kind, hz):
    require([int(r['frame']) for r in data] == list(range(COUNT)), 'sequence')
    storage = ([1]*COUNT if arm == 'native' else
               [0] + [int(kind == 'image')]*(COUNT-1))
    require([int(r['same_storage']) for r in data] == storage, 'storage')
    require(all(abs(float(r['hz'])/hz-1) < .05 for r in data), 'rate')
    result = {}
    for phase, section in [('startup', data[:WARM]), ('steady', data[WARM:])]:
        for metric in ('prep', 'delivery', 'total'):
            values = [int(r[metric+'_ns']) / 1000 for r in section]
            require(min(values) >= 0, metric)
            result[phase+'_'+metric] = [len(values), st.median(values),
                                        st.quantiles(values, n=100, method='inclusive')[94]]
    return result


def validate(folder, arm, kind, hz, size, probe):
    if kind == 'sync':
        return metrics(folder, arm, 'sync-nominal', 24)
    usage = json.loads((folder/'usage.json').read_text())
    for path, sha in usage['hashes'].items():
        if path.startswith('/ws/'):
            require(digest(Path(arm)/path[4:]) == sha, path)
    libs = {Path(p).name for p in usage['hashes']}
    require({'libagnocast_heaphook.so', 'libagnocast.so',
             'libagnocast_client.so' if arm == 'native' else 'librmw_agnocast.so'} <= libs, libs)
    if arm != 'native':
        require(not {'librmw_cyclonedds_cpp.so','librmw_zenoh_cpp.so'} & libs, libs)
    path, = (folder/'sweep').glob('*.csv')
    stats = score(rows(path), arm, kind, hz)
    if probe == 'allocation_probe':
        counts = allocations(folder, size, COUNT)
        (folder/'counts.json').write_text(json.dumps(counts, indent=2))
        return dict(pages=sum(r['new_pages'] for r in counts),
                    live=max(r['live'] for r in counts),
                    late_faults=sum(r['borrow']+r['fill']+r['publish'] for r in counts[WARM:]))
    return dict(metrics=stats, cpu_s=usage['cpu_s'], peak_child_kib=usage['peak_child_kib'])


def preflight():
    require(watch.PILOT == DRIVER, 'monitor mismatch')
    require(Path('/sys/module/agnocast/srcversion').read_text().strip() == DRIVER,
            'Expected Pilot 5 module '+DRIVER)
    verify()


def run(root):
    require(root.parent == Path('.') and not root.exists(), root)
    with (Path('../p5').resolve().parent.parent/'qualification.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        preflight()
        monitor = Monitor(True)
        root.mkdir()
        (root/'inputs.sha256').write_bytes(Path('inputs.sha256').read_bytes())
        with (root/'host').open('w') as host, (root/'results.jsonl').open('w') as out:
            for probe, trial, arm, kind, hz, size in plan():
                require(not (root/'STOP').exists(), 'Stopped between launches')
                monitor.check(host)
                mode = 'view' if arm != 'native' and kind == 'image' else kind
                case = 'sync-nominal' if kind == 'sync' else f'micro-{mode}-{hz}-{size}'
                folder = root/f'{probe}-{trial}-{arm}-{case}'
                print(folder, flush=True)
                env = dict(os.environ, STACK='native' if arm == 'native' else 'p5',
                           SCANS='2', DEPTH='4', GAPS=' '.join(['40']*(COUNT-1)))
                with folder.with_suffix('.log').open('w') as log:
                    with subprocess.Popen(['bash','container',arm,case,str(folder),str(COUNT),probe],
                                          env=env,stdout=log,stderr=subprocess.STDOUT) as child:
                        while child.poll() is None:
                            try:
                                child.wait(2)
                            except subprocess.TimeoutExpired:
                                monitor.check(host)
                        require(child.returncode == 0, folder)
                monitor.check(host)
                result = validate(folder, arm, kind, hz, size, probe)
                print(json.dumps(dict(probe=probe, trial=trial, arm=arm, kind=kind,
                                      hz=hz, size=size, **result)), file=out, flush=True)
        preflight()
        (root/'COMPLETE').touch()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Usage: python3 run.py NEW_RESULT_DIRECTORY')
    run(Path(sys.argv[1]))
