"""Report non-polling wait sets observed at notification time."""
import csv
from pathlib import Path
import re
import sys

log = Path(sys.argv[1]).read_text()
assert 'mapped /ws/build/dispatch/pending/shapes/librmw_agnocast.so' in log
assert 'sync_input views=260 copies=0' in log and 'verified 104 synchronized clouds' in log
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['process', 'trigger', 'calls', 'sets', 'matches', 'groups', 'no_match',
                 'some_match', 'all_match', 'multiple_groups', 'peak_sets'])
rows = sorted(re.findall(r'^\[([^\]]+)\] wake_shape,([0-9,]+)', log, re.M))
assert rows and any(numbers.startswith('1,') for _, numbers in rows)
for process, numbers in rows:
    reader, calls, sets, matches, groups, none, some, full, multiple, peak = map(int, numbers.split(','))
    assert none + some + full == calls and sets >= matches >= groups >= 2 * multiple
    writer.writerow([process, 'reader' if reader else 'general', calls, sets, matches,
                     groups, none, some, full, multiple, peak])
