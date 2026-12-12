"""Verify the RMW actually mapped by the three-LiDAR graph."""
from pathlib import Path
import sys
import time

expected = Path(sys.argv[1])
for _ in range(80):
    found = []
    for path in Path('/proc').glob('[0-9]*/maps'):
        try:
            for line in path.read_text().splitlines():
                if line.endswith('/librmw_agnocast.so'):
                    assert Path(line.split()[-1]).samefile(expected), line
                    exe = (path.parent / 'exe').resolve(strict=True)
                    found.append(exe.name)
                    break
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
    if len(found) >= 5 and found.count('sync_fixture') >= 2 and 'sync_standalone_cie' in found:
        print('mapped', expected, sorted(found), flush=True)
        break
    time.sleep(.1)
else:
    raise RuntimeError(f'incomplete RMW mapping check: {found}')
