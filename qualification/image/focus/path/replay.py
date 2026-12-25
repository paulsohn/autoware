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
    # Every permutation once per condition, alternating label order.
    for i,arms in enumerate([("native","p5","recycle"),("recycle","p5","native"),
                             ("p5","recycle","native"),("native","recycle","p5"),
                             ("recycle","native","p5"),("p5","native","recycle")]):
        for label in ((0,80) if i in (0,3,4) else (80,0)):
            for arm in arms:
                yield f"path{label}",i,arm,"path",10,512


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
    return dict(metrics=stats, cpu_s=usage['cpu_s'], peak_child_kib=usage['peak_child_kib'])


def preflight():
    require(watch.PILOT == DRIVER, 'monitor mismatch')
    require(Path('/sys/module/agnocast/srcversion').read_text().strip() == DRIVER,
            'Expected Pilot 5 module '+DRIVER)
    verify()


def run(root):
    require(root.parent == Path('.') and not root.exists(), root)
    with (Path('../../p5').resolve().parent.parent/'qualification.lock').open('a') as lock:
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
