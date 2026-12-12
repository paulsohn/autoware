"""Build wait probes with the same flags and libraries as poll_check."""
from pathlib import Path
import shlex
import sys
import subprocess

build = Path('/ws/build/standalone/poll-probe')
target = Path('CMakeFiles/poll_check.dir')
scale = '--scale' in sys.argv
lifetime = '--lifetime' in sys.argv or '--owned-lifetime' in sys.argv
selective = lifetime or scale or '--selective' in sys.argv
out = Path('/ws/build/dispatch') / ('pending' if selective else 'self')
flags = dict(line.split(' = ', 1) for line in (build / target / 'flags.make').read_text().splitlines()
             if ' = ' in line)
args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
assert '-O3' in args
link = shlex.split((build / target / 'link.txt').read_text())
source = Path(__file__).resolve().with_name('selective-waiters.cpp' if selective else 'waiters.cpp')
if scale:
    source = source.with_name('selective-scale.cpp')
name = 'scale' if scale else 'waiters'
if lifetime:
    source = source.with_name('batch-lifetime.cpp')
    arm = 'owned' if '--owned-lifetime' in sys.argv else 'batch'
    args.extend(['-I', str(out / arm), f'-DPROBE_ARM="{arm}"'])
    name = arm + '-lifetime'
obj = out / (name + '.o')
subprocess.run([link[0], *args, '-c', source, '-o', obj], cwd=build, check=True)
link[link.index(str(target / 'poll_check.cpp.o'))] = str(obj)
link = [arg.replace(f'={target}/link.d', f'={out}/{name}.d') for arg in link]
link[link.index('-o') + 1] = str(out / name)
if selective and not (scale or lifetime):
    link.append('-Wl,--export-dynamic-symbol=pthread_cond_wait')
elif not (scale or lifetime):
    link.append('-Wl,--export-dynamic-symbol=ppoll,--export-dynamic-symbol=eventfd_write')
subprocess.run(link, cwd=build, check=True)
