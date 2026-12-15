"""Check synchronized outputs and the recorded road graph against the native reference."""
import csv
import json
from pathlib import Path
import re
from statistics import median, quantiles


def stats(data):
    if not data:
        return ['', '']
    return [round(median(data)/1e6, 4), round(quantiles(data,n=100,method='inclusive')[94]/1e6,4)]


def write(name, header, rows):
    with open(name+'.csv', 'w') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(header.split())
        out.writerows(rows)


def synchronize():
    rows = []
    for p in sorted(Path('sync').glob('*.log')):
        arm, case, trial = p.stem.split('-')
        log = p.read_text()
        if not p.with_suffix('.ok').exists():
            print('Incomplete:', p)
            continue
        cpu = re.search(r'graph_cpu ([\d.]+) ([\d.]+)', log)
        ok = re.search(r'verified (\d+) synchronized clouds and metadata',log)
        slow = re.search(r'extended expected=(\d+) clouds=(\d+) metadata=(\d+) paired=(\d+)',log)
        assert cpu and (ok or slow), p
        counts = list(map(int,slow.groups())) if slow else [int(ok[1])]*4
        samples = re.findall(r'\bsample,(\d+),(\w+),(\d+)', log)
        assert len(samples) == len({tuple(r[:2]) for r in samples}) == counts[-1], p
        full = [int(v) for _,k,v in samples if k == 'full']
        branches = re.findall(r'\bbranch,(\d+),(\w+),([01]),(\d+),(-?\d+)', log)
        sides = []
        for side in '01':
            selected = [int(v) for _,_,j,_,v in branches if j == side and int(v)>=0]
            sides.extend([len(selected),*stats(selected)])
        if case == 'saturation':
            assert sides[0] == sides[3] == 32, p
            for key in ['competitor','second']:
                assert int(re.search(key+r'_cpu_ns=(\d+)',log)[1]) >= 850000000, p
        audit = re.search(r'sync_input views=(\d+) copies=(\d+)',log)
        assert audit and int(audit[2]) == 0 and int(audit[1]) > 0, p
        rows.append([arm,case,trial,*audit.groups(),*counts,len(full),*stats(full),
                     round(sum(map(float,cpu.groups())),4),*sides])
    write('sync','arm case trial views copies expected clouds metadata paired full p50_ms p95_ms cpu_s near near_p50 near_p95 far far_p50 far_p95',rows)


def read(path):
    with path.open() as stream:
        rows = [list(map(int, row)) for row in csv.reader(stream)]
    result = {stamp: times for stamp,*times in rows}
    assert len(result) == len(rows)
    return result


def road():
    rows = []
    signatures = {}
    prior=Path('road').resolve().parents[1]/'qualify-990eb5c/road'
    for grid in ('coarse','fine'):
        orig=prior/f'native-{grid}-native1'
        offset=int((orig/'shift').read_text())
        data=json.loads((orig/'result.json').read_text())
        signatures[grid]={int(k)-offset:(v[1],v[4],v[6]) for k,v in data['frames'].items()}
    for marker in sorted(Path('road').glob('*.ok'), key=lambda p: (not p.name.startswith('native'), p.name)):
        path = marker.with_suffix('')
        grid = path.name.split('-')[1]
        sent = read(path / 'edge-sent.csv')
        rx = read(path / 'edge-received.csv')
        data = json.loads((path / 'result.json').read_text())
        frames = {int(k): v for k,v in data['frames'].items()}
        check = marker.with_suffix('.check').read_text()
        assert 'CPU seconds' in check and 'MCAP 285 ' in check, path
        assert sent.keys() == rx.keys() == frames.keys() and len(sent)==285, path
        shift = int((path/'shift').read_text())
        sig = {k-shift:(v[1],v[4],v[6]) for k,v in frames.items()}
        reference = signatures[grid]
        changes = sum(reference.get(k)!=v for k,v in sig.items())
        times = []
        for latency in ([rx[k][0]-sent[k][1] for k in sent],
                        [rx[k][1]-sent[k][1] for k in sent],
                        [frames[k][5]-sent[k][1] for k in sent],
                        [frames[k][5]-sent[k][0] for k in sent]):
            assert min(latency)>0
            times.extend(stats(latency))
        rows.append([path.name,len(sent),changes,round(data['cpu_us']/1e6,3),
                     round(data['peak_bytes']/2**20),*times])
    write('road','run frames signature_changes cpu_s peak_mib view50 view95 copy50 copy95 tracker50 tracker95 total50 total95',rows)


if __name__ == '__main__':
    synchronize()
    road()
