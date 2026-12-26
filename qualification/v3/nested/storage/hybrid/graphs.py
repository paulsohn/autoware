"""Replay three matched Pilot 5 configurations on the frozen Universe fixture."""
import csv
import fcntl
import hashlib
import itertools
import json
import os
from pathlib import Path
import shutil
from statistics import median, quantiles
import subprocess
import sys

repo = Path.cwd()
ref = repo / 'build/crop-loop/original'
out = repo / 'build/storage27'
pinned = '--pinned' in sys.argv
dest = out / ('pinned' if pinned else 'graphs')
arms = ['base', 'selective', 'hybrid']
cases = ['micro-path-50-512', 'micro-trajectory-50-128', 'micro-view-50-4194304',
         'cloud-cie-50-loan', 'crop-branched-50']
packages = ['nav_msgs', 'autoware_planning_msgs', 'autoware_perception_msgs', 'sensor_msgs', 'std_msgs']
lock = (repo / 'build/campaign.lock').open('a')
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)


def adapt(path, before, after):
    src = path.read_text()
    assert src.count(before) == 1, before
    path.write_text(src.replace(before, after))


def stage():
    subprocess.run(['sha256sum', '--quiet', '-c', 'inputs'], cwd=ref, check=True)
    dest.mkdir()
    shutil.copy(ref / 'graph.py', dest)
    # The old graph harness assumed a pre-routing Path build. These payload
    # probes retain storage on C++ publisher loans, including Trajectory.
    adapt(dest / 'graph.py', "if arm in ('coupled', 'p5') and 'image' not in case:",
          "if arm in ('coupled', 'p5') and 'view' not in case:")
    adapt(dest / 'graph.py', "expected = '1' if 'scalar' in case else '0'", "expected = '1'")
    for arm in arms:
        root = dest / arm
        root.mkdir()
        for name in ['image', 'container', 'rootfs', 'road-prefix']:
            shutil.copy(ref / name, root)
        for name in ['bench', 'scripts', 'p5/ws/install']:
            shutil.copytree(ref / name, root / name, symlinks=True)
        install = root / 'p5/ws/install'
        adapt(root / 'bench/sweep.py', 'install/payload_matrix/bin', 'install/v3_payload/bin')
        if pinned:
            # Match the existing Path power probe. Only the child processes
            # inherit these masks. The laptop's CPU policies do not change.
            sweep = root / 'bench/sweep.py'
            adapt(sweep, '                proc=subprocess.Popen',
                  '                os.sched_setaffinity(0, {4 + stage})\n'
                  '                proc=subprocess.Popen')
            adapt(sweep, '                processes.append(proc)',
                  '                processes.append(proc)\n'
                  '                assert os.sched_getaffinity(proc.pid) == {4 + stage}\n'
                  '                os.sched_setaffinity(0, {2})')
            adapt(sweep, '        samples=[]', """        with open('/logs/stages.csv', 'x') as trace:
            for tx, rx in zip(*rows):
                pub, sent, admitted, arrived = tx[2], rx[9], rx[10], rx[0]
                assert pub <= sent <= admitted <= arrived and rx[8] == 5
                assert tx[4] == rx[3] and tx[6] == rx[5]
                csv.writer(trace).writerow([sent-pub, admitted-sent, arrived-admitted])
        samples=[]""")
        if arm != 'base':
            for name in ['agnocast_transport/lib/libagnocast.so', 'rmw_agnocast/lib/librmw_agnocast.so']:
                target = install / name
                target.unlink()
                shutil.copy(out / 'install' / name, target)
            visitors = out / ('selective' if arm == 'selective' else 'install')
            for name in packages:
                lib = f'lib{name}__rosidl_storage_cpp.so'
                shutil.copy(visitors / name / 'lib' / lib, install / 'rmw_agnocast/lib' / lib)
        # Observe loaded companions as well as the transport and RMW.
        adapt(root / 'bench/measure.py', "'/libagnocast',", "'__rosidl_storage_cpp.so', '/libagnocast',")
        adapt(root / 'bench/measure.py', 'if path.parent.name in seen:',
              "if path.parent.name in seen and '/v3_payload/' not in os.readlink(path.parent / 'exe'):")
        adapt(root / 'bench/measure.py', 'and "/libuniverse_crop.so" not in maps:',
              'and "/libuniverse_crop.so" not in maps and "/libprobe.so" not in maps:')
        subprocess.run(['bash', 'container', 'p5', 'loader', 'loader', '6'], cwd=root, check=True)
    manifests = {}
    for arm in arms:
        install = dest / arm / 'p5/ws/install'
        manifests[arm] = {str(p.relative_to(install)): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in install.rglob('*.so') if p.is_file()}
    for name in manifests['base']:
        if name not in ('rmw_agnocast/lib/librmw_agnocast.so', 'agnocast_transport/lib/libagnocast.so'):
            assert len({m[name] for m in manifests.values()}) == 1, name
    differences = {name for name, sha in manifests['hybrid'].items()
                   if manifests['selective'].get(name) != sha}
    assert differences == {f'rmw_agnocast/lib/lib{pkg}__rosidl_storage_cpp.so' for pkg in packages}
    (dest / 'hashes.json').write_text(json.dumps(manifests, indent=2))


if '--stage' in sys.argv:
    stage()
sys.path.insert(0, str(dest))
import graph

orders = list(itertools.permutations(arms))
rows = []
for i, order in enumerate(orders):
    grid = 'fine' if i in (0, 3, 4) else 'coarse'
    for case in (cases[:2] if pinned else cases + ['road-' + grid]):
        for arm in order:
            os.chdir(dest / arm)
            with (dest / 'memory').open('a') as memory:
                memory.write(next(x for x in Path('/proc/meminfo').read_text().splitlines()
                                  if x.startswith('MemAvailable:')) + '\n')
            if not graph.launch(Path('measure'), i, case, 'p5', 60):
                raise RuntimeError((arm, case))
            folder = Path(f'measure/{i}-{case}/p5')
            stats = graph.metrics(folder, 'p5', case, 60)
            usage = json.loads((folder / 'usage.json').read_text())
            visitors = {Path(p).name for p in usage['hashes'] if '__rosidl_storage_cpp' in p}
            if case.startswith('cloud'):
                assert '/ws/install/composition_probe/lib/libprobe.so' in usage['hashes']
            if arm == 'base' or case.startswith(('micro-view', 'cloud', 'crop')):
                assert not visitors
            elif case.startswith(('micro-path', 'micro-trajectory')):
                pkg = 'nav_msgs' if 'path' in case else 'autoware_planning_msgs'
                assert f'lib{pkg}__rosidl_storage_cpp.so' in visitors, (arm, case, visitors)
            if pinned:
                with (folder / 'stages.csv').open() as f:
                    stage_rows = [tuple(map(int, r)) for r in csv.reader(f)]
                assert len(stage_rows) == 60
                for metric, values in zip(('to_source', 'to_admission', 'to_callback'),
                                          zip(*stage_rows[10:]), strict=True):
                    stats['metrics'][metric] = [50, median(values) / 1000,
                                                quantiles(values, n=100, method='inclusive')[94] / 1000]
            for metric, (n, mid, tail) in stats['metrics'].items():
                rows.append(dict(block=i, case=case, arm=arm, metric=metric, n=n,
                                 p50_us=round(mid, 3), p95_us=round(tail, 3),
                                 cpu_s=round(stats['cpu_s'], 4)))
    print('Completed block', i, flush=True)
with (Path(__file__).resolve().parent / (dest.name + '.csv')).open('w') as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
for case, metric in sorted({(r['case'], r['metric']) for r in rows}):
    print(case, metric, *(f"{arm} " + '/'.join(str(round(median(
        r[key] for r in rows if (r['case'], r['metric'], r['arm']) == (case, metric, arm)), 2))
        for key in ('p50_us', 'p95_us')) for arm in arms))
