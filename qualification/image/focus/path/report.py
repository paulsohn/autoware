import json,sys,statistics as st
from pathlib import Path
p=Path(sys.argv[1])
assert (p/'COMPLETE').exists()
runs=[json.loads(s) for s in (p/'results.jsonl').read_text().splitlines()]
print('probe,hz,arm,ref,metric,trials,median_us,p95_us,median_ratio,p95_ratio,median_wins,p95_wins,cpu_ratio')
for case in sorted(set((r['probe'],r['hz']) for r in runs)):
    d={}
    for row in runs:
        if (row['probe'],row['hz'])==case and not row['arm'].startswith('trace'):
            d.setdefault(row['arm'],{})[row['trial']]=row
    for arm in sorted(d):
        for ref in ('native','p5'):
            if arm in ('native', ref) or ref not in d:continue
            trials=sorted(d[ref])
            assert trials==sorted(d[arm])
            for metric in ('prep','delivery','total'):
                def get(a,k):
                    return [d[a][t]['metrics']['steady_'+metric][k] for t in trials]
                def pairs(k):
                    return [x/y for x,y in zip(get(arm,k),get(ref,k))]
                def mid(v):return round(st.median(v),3)
                print(*case,arm,ref,metric,len(trials),*(mid(get(arm,k)) for k in (1,2)),*(mid(pairs(k)) for k in (1,2)),*(sum(x<1 for x in pairs(k)) for k in (1,2)),mid([d[arm][t]['cpu_s']/d[ref][t]['cpu_s'] for t in trials]),sep=',')
