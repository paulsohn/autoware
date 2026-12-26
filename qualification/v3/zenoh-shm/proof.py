"""Count each delivery using the Zenoh payload at both RMW boundaries."""
import csv
from pathlib import Path

assert Path('0-pilot/passed').exists()
rows = []
for arm in ('default', 'shm'):
    folder = Path('0-' + arm)
    assert (folder/'passed').exists()
    cases = list(csv.reader((folder/'loopback.csv').open()))
    assert len(cases) == 14
    for case, loopback in cases:
        lines = (folder/(case+'.log')).read_text().splitlines()
        assert not any('Error creating' in line for line in lines)
        trace = {'publish': [], 'receive': []}
        sizes = set()
        for line in lines:
            if not line.startswith('PROOF ') or '/payload_0/' not in line:
                continue
            _, role, size, backed, length, key = line.split(maxsplit=5)
            assert (backed == '0' and length == '0') or (backed == '1' and length == size)
            sizes.add(int(size))
            trace[role].append(backed)
        assert len(sizes)==1
        size=sizes.pop()
        for role, storage in trace.items():
            expect = arm == 'shm' and size >= 512 and (role=='receive' or not case.startswith('image'))
            assert len(storage)==12 and storage[-6:]==['1' if expect else '0']*6, (case,role,storage)
            if not expect:
                assert '1' not in storage
        rows.append([arm,case,size,''.join(trace['publish']),''.join(trace['receive']),int(loopback)])
with open('proof.csv','w') as out:
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['arm','case','bytes','publish_shm','receive_shm','loopback_bytes'])
    w.writerows(rows)
