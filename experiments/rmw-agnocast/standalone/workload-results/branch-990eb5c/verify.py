"""Cross-check the saved outputs without the build tree."""
from csv import DictReader
from statistics import median


def read(name):
    with open(name + '.csv') as f:
        return list(DictReader(f))


frames, runs, stages, edges = map(read, ['frames','runs','stages','edges'])
assert (len(frames),len(runs),len(stages),len(edges)) == (5040,84,1440,5760)
for run in runs:
    sample = [r for r in frames if all(r[k]==run[k] for k in ('hz','arm','round'))]
    assert [int(r['seq']) for r in sample] == list(range(60))
    for key in ('tap','sink'):
        vals = sorted(int(r[key+'_ns']) for r in sample[10:])
        for p,value in [('50',median(vals)),('95',vals[46]*.45+vals[47]*.55)]:
            assert abs(value/1000-float(run[key+p+'_us'])) < .00001
for row in stages:
    parts = sum(float(row['sum_'+k]) for k in ('to_tx','signal_to_rx','receive','dispatch','work'))
    assert abs(parts-float(row['sink']))<.005
    assert abs(float(row['source_prep'])+float(row['sink'])-float(row['prep_to_sink']))<.003
    if row['arm']!='native':
        for edge in ('in','mid','out','tapedge'):
            parts = sum(float(row[edge+'_'+k]) for k in ('to_take','take','after_take'))
            assert abs(parts-float(row[edge+'_dispatch']))<.005
assert all((r['arm']=='native')==(r['same_thread']=='1') for r in edges)
print('Verified frames, launch percentiles, stage sums and thread identities.')
