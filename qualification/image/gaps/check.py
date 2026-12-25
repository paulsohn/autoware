"""Report run-level sensitivity, including a post-hoc warmup check."""
from statistics import median,quantiles
import csv,sys
from pathlib import Path
data=list(csv.DictReader((Path(sys.argv[1])/'frames.csv').open()))
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow('arm metric first_frame median_delta_us positive_runs gap20_med gap200_med gap130_p95'.split())
for label in ['native','C','diag']:
    for metric in (['dispatch','prewait','posttake'] if label=='diag' else ['delivery','total']):
        for first in (10,12):
            def values(gap,trial=None):
                return [float(r[metric]) for r in data if int(r['frame'])>=first and int(r['gap'])==gap
                        and r['label']==label and (trial is None or int(r['trial'])==trial)]
            diffs=[median(values(200,i))-median(values(20,i)) for i in range(6)]
            out.writerow([label,metric,first,round(median(diffs),3),sum(x>0 for x in diffs),
                          round(median(values(20)),3),round(median(values(200)),3),
                          round(quantiles(values(130),n=100,method='inclusive')[94],3)])
