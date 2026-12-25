"""Paired comparison for the 56-launch follow-up. All latency units are microseconds."""
import csv
import json
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
records = [json.loads(line) for line in (root/'results.jsonl').read_text().splitlines()]
if len(records) != 56 or not (root/'COMPLETE').is_file():
    raise SystemExit('Incomplete run')
groups = {}
for r in records:
    name = 'image'+str(r['hz']) if r['kind']=='image' else r['probe']
    block = groups.setdefault(name, {}).setdefault(r['arm'], {})
    assert r['trial'] not in block
    block[r['trial']] = r
assert set(groups) == {'image10','image50','path0','path9','path80'}
out = csv.writer(sys.stdout,lineterminator='\n')
out.writerow('case arm reference metric value baseline ratio min_ratio max_ratio delta faster'.split())
for name, arms in groups.items():
    expected = ['native','p5'] + (['C','packed'] if name.startswith('image') else [])
    assert set(arms) == set(expected)
    for arm in expected[1:]:
        for ref in expected[:expected.index(arm)]:
            for metric in [*arms[arm][0]['metrics'],'cpu_s','peak_child_kib']:
                for idx in ([None] if metric in ('cpu_s','peak_child_kib') else [1,2]):
                    def values(a):
                        data = [arms[a][i] for i in range(4)]
                        if idx is None:
                            return [r[metric] for r in data]
                        assert all(r['metrics'][metric][0]==(50 if 'steady' in metric else 24) for r in data)
                        return [r['metrics'][metric][idx] for r in data]
                    a, b = values(arm), values(ref)
                    ratios = [x/y for x,y in zip(a,b)]
                    delta = median(x-y for x,y in zip(a,b))
                    m = metric if idx is None else metric+('50' if idx==1 else '95')
                    out.writerow([name,arm,ref,m,*(round(v,4) for v in
                        [median(a),median(b),median(ratios),min(ratios),max(ratios),delta]),
                        sum(r<1 for r in ratios)])

