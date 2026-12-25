from collections import Counter
from pathlib import Path
import struct
from replay import read, replay, pages

root = Path('alloc-control')
assert (root/'status').read_text().strip() == 'passed'
for size in (4190208,4194240,4194304,4194368,6220800):
    path = root/f'packed-image-{size}.bin'
    events = read(path)
    replay(events,{})
    data = [p for _,n,p in events if n==size]
    assert len(data)==74 and data==[int(row.split()[1]) for row in path.with_suffix('.addr').read_text().splitlines()]
    print(path.stem, 'payload pages', pages(data,size))
for arm in ('p5','native'):
    for length in (0,9,80):
        path = root/f'{arm}-path-{length}.bin'
        markers = []
        counts = Counter()
        for op, address, n, align in struct.iter_unpack('QQQQ',path.read_bytes()):
            if op == 3:
                markers.append((address,n))
            elif op == 1 and n in (81,49152):
                frame, phase = markers[-1]
                counts[frame,phase,n] += 1
        assert markers == [(i,k) for i in range(74) for k in (1,2,3)]
        signatures = set(tuple(counts[i,phase,n] for phase in (1,2,3) for n in (49152,81)) for i in range(74))
        assert len(signatures)==1
        signature, = signatures
        assert sum(signature[::2])==1 and sum(signature[1::2])==(512 if length==80 else 0)
        print(path.stem, 'pose array and label allocations before/during/after publish',signature)
