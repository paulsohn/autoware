"""Replay relative addresses before varying any part of the Image layout."""
from pathlib import Path
import struct
import subprocess


def read(path):
    live, events = {}, []
    for op, addr, size, align in struct.iter_unpack('QQQQ', path.read_bytes()):
        if op == 1:
            assert size and align == 16 and addr not in live
            live[addr] = len(events)
            events.append((live[addr], size, addr))
        else:
            assert op == 0
            events.append((live.pop(addr), 0, addr))
    # Native exits with the four history samples still allocated. Verify the exact count.
    arm, kind, size = path.stem.split("-")
    assert len(live) == (4*(3 if kind == "image" else 2+int(size)) if arm=="native" else 0)
    return events


def replay(events, changes):
    raw = []
    allocations = []
    for key, size, addr in events:
        if changes.get(key) == 0:
            continue
        raw.append(f'{key} {changes.get(key, size) if size else 0}\n')
        if size:
            allocations.append(key)
    output = subprocess.check_output(['reuse-build/debug/replay'], input=''.join(raw).encode())
    found = list(map(int, output.split()))
    assert len(found) == len(allocations)
    if not changes:
        assert len({events[k][2]-a for k, a in zip(allocations,found)}) == 1
    return dict(zip(allocations,found))


def pages(payloads, size):
    seen = set()
    for addr in payloads:
        seen.update(range(addr//4096, (addr+size-1)//4096+1))
    return len(seen)


def variants(events, payload):
    yield 'actual', {}
    start = next(i for i, size, _ in events if size == 152)
    by_size = {size: [k for k,n,_ in events[start:] if n == size]
               for size in (152,21,64,24,payload)}
    assert all(len(keys)==74 for keys in by_size.values())
    for name, merged in [('primitives',[21]), ('strings',[64]), ('payload_list',[24]),
                         ('both_metadata',[21,64]), ('all_three',[21,64,24])]:
        # Model tail storage in the frame, including alignment for non-byte fields.
        changes = {k:0 for n in merged for k in by_size[n]}
        extra = sum((n+7)//8*8 for n in merged)
        changes.update({k:152+extra for k in by_size[152]})
        yield name, changes
    # Diagnostic upper bound. Includes alignment and TLSF header on this machine.
    block = (payload+40+31)//32*32
    unit = 1 << (block.bit_length()-1-6)
    rounded = (block+unit-1)//unit*unit
    yield 'round_payload_block', {k:rounded-40 for k in by_size[payload]}


if __name__ == '__main__':
    paths = sorted(Path('alloc-all').glob('*.bin'))
    assert len(paths)==12
    for path in paths:
        arm, kind, count = path.stem.split('-')
        size = int(count)
        events = read(path)
        actual = replay(events,{})
        if kind=='path':
            strings = sum(n==81 for _,n,_ in events)
            assert strings == 74*size
            print(path.stem, len(actual), strings//74, 'string allocations/frame')
            continue
        observed = [int(line.split()[1]) for line in path.with_suffix('.addr').read_text().splitlines()]
        keys = [k for k,n,_ in events if n == size]
        assert len(keys)==74 and observed==[events[k][2] for k in keys]
        archived, = Path('quiet25').glob(f'allocation_probe-0-{arm}-*-{size}')
        previous = [int(l.split()[5]) for l in (archived/'raw1').read_text().splitlines()]
        assert [a-observed[0] for a in observed]==[a-previous[0] for a in previous]
        print(path.stem, len(actual), pages(observed,size), 'actual pages')
        if arm=='C':
            for name, edits in variants(events,size):
                predicted = replay(events, edits)
                start = events[0][2]-predicted[0]
                print(' ', name, pages([start+predicted[k] for k in keys],size))
