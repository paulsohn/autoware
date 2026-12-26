"""Keep at most one publication outstanding. The pipe carries only acknowledgments."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import time

arm = os.environ['ARM']
env = dict(os.environ, LD_PRELOAD='/ws/install/agnocastlib/lib/libagnocast_heaphook.so')
children = {}
loaded = {}
receive, send = os.pipe()
try:
    for role, fd in [('reader', send), ('writer', receive)]:
        children[role] = subprocess.Popen(['install/nested_probe/lib/nested_probe/nested',
                                           role, str(fd)], env=env, pass_fds=(fd,))
        os.close(fd)
    required = {'libagnocast.so', 'libagnocast_heaphook.so', 'librclcpp.so'}
    if arm == 'p5':
        required.add('librmw_agnocast.so')
    else:
        required.add('librmw_cyclonedds_cpp.so')
    if arm == 'native':
        required.add('libagnocast_client.so')
    deadline = time.monotonic() + 90
    while True:
        for role, proc in children.items():
            if proc.poll() not in (None, 0):
                raise RuntimeError((role, proc.returncode))
            if role not in loaded and proc.returncode is None:
                path = Path(f'/proc/{proc.pid}/maps')
                files = [line.split()[-1] for line in path.read_text().splitlines() if '/' in line]
                libs = {Path(f).name: f for f in files if f.endswith('.so')}
                if required <= libs.keys():
                    assert ('libagnocast_client.so' in libs) == (arm == 'native')
                    assert ('librmw_agnocast.so' in libs) == (arm == 'p5')
                    loaded[role] = {libs[n]: hashlib.sha256(Path(libs[n]).read_bytes()).hexdigest()
                                    for n in sorted(required)}
        if all(proc.returncode == 0 for proc in children.values()):
            break
        if time.monotonic() > deadline:
            raise TimeoutError(arm)
        time.sleep(0.02)
    assert len(loaded) == 2 and loaded['writer'] == loaded['reader']
    Path('loaded.json').write_text(json.dumps(loaded['writer'], indent=2) + '\n')
    print(arm, 'checked', sum(1 for _ in open('reader.trace')))
finally:
    for proc in children.values():
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
