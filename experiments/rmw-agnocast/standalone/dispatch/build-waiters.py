"""Build the two-waiter probe with the same flags and libraries as poll_check."""
from pathlib import Path
import shlex
import subprocess

build = Path('/ws/build/standalone/poll-probe')
target = Path('CMakeFiles/poll_check.dir')
out = Path('/ws/build/dispatch/self')
flags = dict(line.split(' = ', 1) for line in (build / target / 'flags.make').read_text().splitlines()
             if ' = ' in line)
args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
assert '-O3' in args
link = shlex.split((build / target / 'link.txt').read_text())
source = Path(__file__).resolve().with_name('waiters.cpp')
obj = out / 'waiters.o'
subprocess.run([link[0], *args, '-c', source, '-o', obj], cwd=build, check=True)
link[link.index(str(target / 'poll_check.cpp.o'))] = str(obj)
link = [arg.replace(f'={target}/link.d', f'={out}/waiters.d') for arg in link]
link[link.index('-o') + 1] = str(out / 'waiters')
link.append('-Wl,--export-dynamic-symbol=ppoll,--export-dynamic-symbol=eventfd_write')
subprocess.run(link, cwd=build, check=True)
