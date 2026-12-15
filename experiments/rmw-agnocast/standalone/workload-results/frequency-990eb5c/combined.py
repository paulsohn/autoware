"""Same hardware, original clock policy, pinned pairs from two sessions."""
import csv
from pathlib import Path
from statistics import median

old=Path(__file__).resolve().parent.parent/'placement-990eb5c'
if not (old/'pairs.csv').is_file():
    old=Path.home()/'workspace/autoware-rmw-transport/experiments/rmw-agnocast/standalone/workload-results/placement-990eb5c'
def read(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))

data=[row for row in read(old/'pairs.csv') if row['block'] in ('pin1','pin2')]
data.extend(row for row in read(Path('pairs.csv')) if row['block'].startswith('pinAuto'))
assert len(data)==4
with open('pinned.csv','w') as stream:
    writer=csv.writer(stream,lineterminator='\n')
    writer.writerow(['metric','pin1','pin2','pinAuto1','pinAuto2','median'])
    for name in ('voluntary','delivery50','delivery95','computation95','send_tracker95','total50','total95','cpu_s','main_ms','compute_ms','residual_main_ms'):
        values=[float(r[name]) for r in data]
        writer.writerow([name,*values,round(median(values),6)])
