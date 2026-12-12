"""Build and run the private wait implementation without loading the heaphook."""
from pathlib import Path
import os
import shlex
import subprocess
import sys

mode = sys.argv[1]
build = Path('/ws/build/float-copy-adoption/experiment/build/rmw_agnocast')
out = Path('/ws/build/dispatch/pending/owned')
target = build / 'CMakeFiles/rmw_agnocast.dir'
flags = dict(line.split(' = ', 1) for line in (target / 'flags.make').read_text().splitlines()
             if ' = ' in line)
args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
assert '-O3' in args
extra = {
    'fault': ['-DINJECT', '-Wl,--wrap=_Znwm'],
    'address': ['-fsanitize=address', '-fno-omit-frame-pointer'],
    'thread': ['-fsanitize=thread', '-no-pie', '-fno-omit-frame-pointer'],
}[mode]
exe = out / ('wait-' + mode)
ros = '/opt/ros/lyrical/lib'
cmd = [shlex.split((target / 'link.txt').read_text())[0], *args, *extra, '-ffunction-sections',
       '-fdata-sections', '-Wl,--gc-sections', '-I', out, out / 'context.cpp',
       Path(__file__).resolve().with_name('wait-safety.cpp'), '-L' + ros,
       '-lrcutils', '-pthread', '-o', exe]
if mode != "fault":
    # The Lyrical image ships GCC sanitizer runtimes only.
    cmd[0] = "g++"
    cmd = [a for a in cmd if not str(a).startswith("--gcc-install-dir=")]
subprocess.run(cmd, cwd=build, check=True)
# Retry only TSan startup address collisions, with host ASLR left enabled.
for attempt in range(16):
    result = subprocess.run(['timeout', '45', exe], capture_output=True, text=True,
                            env=dict(os.environ, LD_LIBRARY_PATH=ros, TSAN_OPTIONS='halt_on_error=1'))
    print(result.stdout, end='')
    print(result.stderr, end='', file=sys.stderr)
    if mode == 'thread' and result.returncode == 66 and not result.stdout and result.stderr.startswith(
            'FATAL: ThreadSanitizer: encountered an incompatible memory layout'):
        continue
    result.check_returncode()
    break
else:
    sys.exit('TSan failed to start')
