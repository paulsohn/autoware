"""Use the qualified Pilot 5 payload runner and its original validation."""
import csv
import os
from pathlib import Path
import sys

arm0, phase = sys.argv[1:]
assert arm0 in ('default', 'shm', 'pilot') and phase in ('smoke','measure')
assert ('ZENOH_CONFIG_OVERRIDE' in os.environ) == (arm0 == 'shm')
# Keep the original workload, flags and checks. Only instrument the two
# Zenoh endpoint processes during the separate evidence pass.
source = Path('/probe/measure.py').read_text()
source = source.replace("time.sleep(.08)", "time.sleep(.16)")
mark = '    child_env = env.copy()'
assert source.count(mark) == 1
source = source.replace(mark, mark + '''
    if mode == 'smoke' and arm == 'zenoh':
        child_env['LD_PRELOAD'] = '/out/install/zenoh_shm_trace/lib/libtrace.so'
    previous_tx = loopback()
''')
mark = '        print(name, frames, "verified", flush=True)'
assert source.count(mark) == 1
source = source.replace(mark, mark + '''
        with open('/logs/loopback.csv', 'a') as report:
            csv.writer(report).writerow([name, loopback()-previous_tx])
''')
def loopback():
    return int(Path('/sys/class/net/lo/statistics/tx_bytes').read_text())

sys.argv[1] = 'route' if arm0 == 'pilot' else 'zenoh'
exec(compile(source, '/probe/measure.py', 'exec'))
