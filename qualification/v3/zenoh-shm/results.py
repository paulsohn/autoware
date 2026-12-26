"""Produce paired six-round payload statistics from validated blocks only."""
import csv
from pathlib import Path
from statistics import median, quantiles
import sys


def save(filename, rows):
    with open(filename,'w') as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def read(path):
    return list(csv.reader(path.open()))


def summarize(blocks, rounds, arms):
    pairs = []
    for case, arm in sorted({(case, arm) for _, case, arm in blocks}):
        controls = ['default'] if arm=='shm' else ['default','shm']
        if arm == 'default':
            continue
        reference = case.replace('imageView','image')
        for control in controls:
            a = [blocks[r, case, arm] for r in rounds]
            b = [blocks[r, reference, control] for r in rounds]
            for name in a[0]:
                x = [values[name] for values in a]
                y = [values[name] for values in b]
                ratios = [i/j for i,j in zip(x,y) if j]
                pairs.append(dict(case=case, arm=arm, control=control, metric=name,
                                  value=round(median(x),4), baseline=round(median(y),4),
                                  paired_ratio=round(median(ratios),4) if ratios else '',
                                  lower=sum(i<j for i,j in zip(x,y)), pairs=len(x)))
    return pairs


def payload():
    proof = list(csv.DictReader(Path('proof.csv').open()))
    sizes = {r['case']:int(r['bytes']) for r in proof}
    assert len(sizes) == 14
    blocks = {}
    rows = []
    rounds = range(1,7)
    arms = ['pilot','default','shm']
    for k in rounds:
        for arm in arms:
            folder = Path(f'{k}-{arm}')
            assert (folder/'passed').exists(), folder
            expected = set(sizes)
            if arm == 'pilot':
                expected.update(['imageView-4194304-10','imageView-4194304-50'])
            network = {name:int(n) for name,n in read(folder/'loopback.csv')}
            assert set(network) == expected
            cpu = read(folder/'cpu.csv')
            assert len(cpu)==len(expected) and {r[0] for r in cpu}==expected
            for case,u,s in cpu:
                with (folder/(case+'.csv')).open() as f:
                    data = list(csv.DictReader(f))
                assert len(data)==60
                stats = {}
                for metric in ['delivery','prepare','total']:
                    samples = [int(r[metric])/1000 for r in data[10:]]
                    assert min(samples)>=0
                    stats[metric+'50_us']=median(samples)
                    stats[metric+'95_us']=quantiles(samples,n=100,method='inclusive')[94]
                stats['cpu_s'] = float(u)+float(s)
                stats['loopback_bytes'] = network[case]
                text = (folder/(case+'.log')).read_text()
                assert 'PROOF ' not in text and 'Error creating' not in text
                if arm != 'pilot' and sizes[case]>=512:
                    frac=network[case]/(60*sizes[case])
                    assert (frac<.3 if arm=='shm' else frac>=1),(arm,case,frac)
                blocks[k,case,arm]=stats
                rows.append(dict(block=k,case=case,arm=arm,**stats))
    assert len(blocks)==264
    save('rounds.csv',rows)
    save('paired.csv',summarize(blocks,rounds,arms))
    print('Validated',len(blocks),'launches and',60*len(blocks),'messages')


if __name__ == '__main__':
    payload()
