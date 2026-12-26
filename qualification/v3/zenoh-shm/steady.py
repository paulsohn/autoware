"""Separate full-length instrumented Zenoh run. Discard these timings."""
import csv
from pathlib import Path

import sys
folder = Path(sys.argv[1] if len(sys.argv)>1 else 'audit-shm')
proof = {}
for row in csv.DictReader(Path('proof.csv').open()):
    proof[row['case']] = int(row['bytes'])
rows = []
for case, size in proof.items():
    trace = {'publish': [], 'receive': []}
    for line in (folder/(case+'.log')).read_text().splitlines():
        if line.startswith('PROOF ') and '/payload_0/' in line:
            _, role, n, backed, length, key = line.split(maxsplit=5)
            assert int(n) == size and int(length)==size*int(backed)
            trace[role].append(int(backed))
    for role, values in trace.items():
        expect = size >= 512 and (role == 'receive' or not case.startswith('image'))
        assert len(values)==60,(case,role,values)
        if not expect:
            assert not any(values)
        elif not all(values[10:]):
            print("Observed fallback",case,role,sum(values[10:]),"of 50 in SHM")
    rows.append([case,size,*[sum(trace[role][:10]) for role in trace],
                 *[sum(trace[role][10:]) for role in trace]])
assert len(rows)==14
with open(folder.name+'-steady.csv','w') as out:
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['case','bytes','initial_10_pub','initial_10_rx','next_50_pub','next_50_rx'])
    w.writerows(rows)
print('SHM-backed large samples after warmup:',sum(r[-1] for r in rows),'/ 500')
