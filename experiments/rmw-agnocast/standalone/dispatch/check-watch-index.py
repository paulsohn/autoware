"""Run the graph index probe in the private Lyrical container."""
from pathlib import Path
import shlex
import sys
import subprocess

build = Path('/ws/build/float-copy-adoption/experiment/build/rmw_agnocast')
target = build / 'CMakeFiles/rmw_agnocast.dir'
flags = dict(line.split(' = ', 1) for line in (target / 'flags.make').read_text().splitlines()
             if ' = ' in line)
args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
assert '-O3' in args
compiler = shlex.split((target / 'link.txt').read_text())[0]
source = Path(__file__).resolve().with_name('watch-index.cpp')
arm = sys.argv[1] if len(sys.argv) > 1 else 'watch'
assert arm in ('watch', 'bounded')
out = Path('/ws/build/dispatch/pending') / arm
subprocess.run([compiler, *args, '-I', out, '-ffunction-sections', '-fdata-sections',
                '-Wl,--gc-sections', source, '-o', out / 'watch-index'], cwd=build, check=True)
subprocess.run([out / 'watch-index'], check=True)

# Exercise the same notification sequence against both private shared objects.
subprocess.run([compiler, *args, '-I', out, source.with_name('watch-review.cpp'),
                '-L', out, '-lrmw_agnocast', '-Wl,--allow-shlib-undefined',
                '-pthread', '-o', out.parent / 'watch-review'], cwd=build, check=True)

if '--recovery' in sys.argv:
    subprocess.run([compiler, *args, '-I', out, '-ffunction-sections', '-fdata-sections',
                    '-Wl,--gc-sections,--wrap=pread', source.with_name('watch-recovery.cpp'),
                    '-o', out / 'watch-recovery'], cwd=build, check=True)
    sys.exit(subprocess.run([out / 'watch-recovery']).returncode)
