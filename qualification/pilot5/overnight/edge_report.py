"""Revalidate and compare matched launches. Keep the raw run immutable."""
import csv
import json
import statistics as stats
import sys
from pathlib import Path

from edge_trials import cases, payload

root = Path(sys.argv[1])
log = (root/'console').read_text()
output = csv.writer(sys.stdout)
output.writerow('case label metric pairs native50_us pilot50_us ratio50 delta50_us native95_us pilot95_us ratio95 delta95_us shared_frames'.split())
for case in cases:
    attempts = []
    for i in range(6):
        folder = root/f'{i}-{case}'
        if not (folder/'attempt.json').exists():
            continue
        data = json.loads((folder/'attempt.json').read_text())
        if case.startswith('image') and 'view' not in data:
            # The first run classified micro-view as Path after the workload
            # had passed its own per-frame storage and payload verification.
            error = f"/{folder.name} view ('micro-view-{case[6:]}', '0')"
            if error in log:
                data['view'] = payload(folder/'view', 'p5', case, 'view')
        attempts.append(data)
    for label in (['p5','view'] if case.startswith('image') else ['p5']):
        paired = [(x['native'],x[label]) for x in attempts if 'native' in x and label in x]
        if not paired:
            continue
        for key in paired[0][0]['metrics']:
            values = []
            for a,b in paired:
                row = []
                for index in (1,2):
                    x,y = a['metrics'][key][index],b['metrics'][key][index]
                    row.extend([x,y,y/x,y-x])
                values.append(row)
            unit_key = key.removesuffix('_ns')
            output.writerow([case,label,unit_key,len(paired),*[round(stats.median(col),4)
                             for col in zip(*values)],sum(b['shared'] for a,b in paired) if not case.startswith('road') else ''])
