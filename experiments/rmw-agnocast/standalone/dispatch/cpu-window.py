"""Observe five graph processes in a private PID namespace, outside the callbacks."""
from pathlib import Path
import subprocess
import sys
import time

directory, = [Path(a.split(':=', 1)[1]) for a in sys.argv if a.startswith('fixture_directory:=')]
roles = {'static_transform_publisher': 'tf', 'component_container': 'crop',
         'native_crop_container': 'crop', 'concatenate_and_time_sync_node': 'sync',
         'sync_standalone_cie': 'sync'}
tracked = {}
names = {}
rows = []
launch = subprocess.Popen(['ros2', 'launch', *sys.argv[1:]])
while launch.poll() is None:
    if len(tracked) < 5:
        for p in Path('/proc').glob('[0-9]*'):
            if p in tracked:
                continue
            try:
                name = (p / 'exe').readlink().name
                if name == 'sync_fixture':
                    role = 'source' if b'PIPELINE_SOURCE=1' in (p / 'environ').read_bytes().split(b'\0') else 'sink'
                else:
                    role = roles.get(name)
                if role and int((p / 'stat').read_text().rsplit(')', 1)[1].split()[1]) == launch.pid:
                    tracked[p] = role
            except OSError:
                continue
    for p, role in tracked.items():
        try:
            stamp = time.time_ns()
            # Linux dynamic process clock includes threads that have already exited.
            total = time.clock_gettime_ns((~int(p.name) << 3) | 2)
            tasks = []
            for t in (p / 'task').iterdir():
                try:
                    runtime = int((t / 'schedstat').read_text().split()[0])
                    if t not in names:
                        names[t] = (t / 'comm').read_text().strip()
                    tasks.append((t.name, names[t], runtime))
                except OSError:
                    continue
            rows.append((role, stamp, total, tasks))
        except OSError:
            continue
    time.sleep(.1)
assert launch.returncode == 0
stamps = list(map(int, (directory / 'stamps').read_text().split()))
assert len(stamps) == 104, len(stamps)
assert sorted(tracked.values()) == ['crop', 'sink', 'source', 'sync', 'tf'], tracked
for p, role in tracked.items():
    data = [(s, v, t) for r, s, v, t in rows if r == role]
    def nearest(target):
        s, v, t = min(data, key=lambda x: abs(x[0] - target))
        assert abs(s - target) < 100000000, (role, target, s)
        return s, v, {tid: (name, cpu) for tid, name, cpu in t}
    start, first, before = nearest(stamps[4])
    end, last, after = nearest(stamps[100])
    print('process_cpu', role, first, last-first, data[-1][1]-last, end-start, sep=',')
    for tid, (name, cpu) in after.items():
        if tid in before:
            old = before[tid][1]
            print('task_cpu', role, tid, 'main' if tid == p.name else name, old, cpu-old, sep=',')
print('observer_cpu', time.process_time_ns(), sep=',')
