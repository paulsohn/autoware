"""Check that the review completed both arms and every planned workload."""
import csv
from pathlib import Path


def table(name):
    with Path(name + '.csv').open() as stream:
        return list(csv.DictReader(stream))


rows = {row['tag']: row for row in table('paths')}
assert len(rows) == 36
for arm in ('base', 'fixed'):
    for executor in ('ste', 'mte', 'legacy', 'events', 'cie', 'ecie'):
        for load in ('10', '50', 'pressure'):
            row = rows[f'{arm}-{executor}-{load}']
            assert int(row['frames']) == 60
            assert abs(float(row['hz']) / (10 if load == '10' else 50) - 1) < .05
with open('images.csv','w') as f:
    out = csv.writer(f, lineterminator='\n')
    out.writerow(['arm','stream','mode','frames','same_address'])
    for arm in ('base','fixed'):
        samples = table(arm+'-images')
        assert len(samples)==960
        for stream in ('fixed','variable'):
            for mode in ('loan','copy'):
                group = [s for s in samples if s['stream']==stream and s['mode']==mode]
                assert len(group)==240
                transferred = sum(int(s['transfer']) for s in group)
                assert transferred == (0 if mode=='copy' else 236 if stream=='fixed' else 120)
                out.writerow([arm,stream,mode,len(group),transferred])
assert len(table('crop')) == 8
assert len(table('sync')) == 6
assert len(table('road')) == 6
assert all(int(row['signature_changes']) == 0 for row in table('road'))

repeats = {row['tag']:row for row in table('repeats')}
assert len(repeats) == 24
from statistics import median
for case in ('cie-10','cie-50','legacy-50'):
    for arm in ('base','fixed'):
        group = [repeats[f'{arm}-{case}-{i}'] for i in range(1,5)]
        for x in group:
            assert int(x['frames'])==60 and abs(float(x['hz'])/int(case.split('-')[1])-1)<.05
        print(arm,case,*(round(median(float(x[k]) for x in group),3) for k in ('p50_us','p95_us','cpu_s')))

road = {r['run']:r for r in table('road')}
for trial in ('2','3'):
    a,b = [road[f'cpp-coarse-{arm}{trial}'] for arm in ('base','fixed')]
    print('Coarse fixed minus base, pair',trial)
    for key in ('view50','view95','copy50','copy95','tracker50','tracker95','total50','total95','cpu_s'):
        print(key,round(float(b[key])-float(a[key]),4))
