"""Localize delays on the slowest end-to-end frames within each replay."""
import csv
import json
import math
from pathlib import Path
from graphs import read, stats

with open('road_stages.csv','w') as stream:
    out = csv.writer(stream,lineterminator='\n')
    stages = ['prepare','to_view','to_cloud_from_view','cloud_to_cluster','cluster_to_tracker']
    out.writerow(['run','tail_n',*[k+s for k in stages for s in ('50','95')],*['slow_mean_'+k for k in stages]])
    for marker in sorted(Path('road').glob('*[23].ok')):
        p = marker.with_suffix('')
        sent,rx = (read(p / f'edge-{name}.csv') for name in ('sent','received'))
        data = json.loads((p/'result.json').read_text())
        samples = []
        for key,v in data['frames'].items():
            k = int(key)
            t = [*sent[k][:2],rx[k][0],v[0],v[3],v[5]]
            samples.append([y-x for x,y in zip(t,t[1:])])
        assert len(samples)==285 and min(map(min,samples)) >= 0
        slow = sorted(samples,key=sum,reverse=True)[:math.ceil(len(samples)*.05)]
        out.writerow([p.name,len(slow),*[x for col in zip(*samples) for x in stats(col)],
                      *[round(sum(col)/len(col)/1e6,3) for col in zip(*slow)]])
