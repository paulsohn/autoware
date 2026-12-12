"""Move an identical periodic timer between a sibling and a different physical core."""
import os
from pathlib import Path
import subprocess
import sys
import time


def cpu_path(cpu):
    return Path(f'/sys/devices/system/cpu/cpu{cpu}')


def c3_time(cpu):
    state = cpu_path(cpu) / 'cpuidle/state3'
    if (state / 'name').read_text().strip() != 'C3':
        raise RuntimeError(f'Expected C3 at {state}')
    return int((state / 'time').read_text())


prefix = sys.argv[1]
reader, sibling, timer = map(int, sys.argv[2:5])
siblings = (cpu_path(reader) / 'topology/thread_siblings_list').read_text().strip()
if str(sibling) not in siblings.split(',') or reader == sibling or timer == reader:
    raise ValueError(f'Check reader and timer topology: {siblings}')
if timer not in os.sched_getaffinity(0):
    raise ValueError('Timer CPU outside allowed set')
# Spawn the guarded container before constraining just this timer process.
with subprocess.Popen(sys.argv[5:]) as launch:
    os.sched_setaffinity(0, {timer})
    start = time.monotonic_ns()
    cpu_start = time.process_time_ns()
    initial = [c3_time(cpu) for cpu in (reader, sibling)]
    ticks = 0
    while launch.poll() is None:
        time.sleep(.0005)
        ticks += 1
    if launch.returncode:
        raise SystemExit(launch.returncode)
    wall = time.monotonic_ns() - start
    cpu_ns = time.process_time_ns() - cpu_start
    fractions = [(c3_time(cpu) - prev) * 1000 / wall
                 for cpu, prev in zip((reader, sibling), initial)]
    with open(prefix + '.idle', 'x') as stream:
        print(timer, ticks, wall / 1e9, cpu_ns / 1e9, *fractions, file=stream)
