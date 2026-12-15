"""Compare only the two complete, reversed road blocks."""
import csv
from statistics import median

with open('road.csv') as stream:
    rows = {row['run']: row for row in csv.DictReader(stream)}

keys = ['view50','view95','copy50','copy95','total50','total95','cpu_s','peak_mib']
with open('road_pairs.csv','w') as stream:
    writer = csv.writer(stream,lineterminator='\n')
    writer.writerow(['grid','reference','trial',*keys])
    for grid in ('coarse','fine'):
        for ref in ('cpp-base','native-native'):
            stack, name = ref.split('-')
            pairs = []
            for trial in (2,3):
                a = rows[f'cpp-{grid}-candidate{trial}']
                b = rows[f'{stack}-{grid}-{name}{trial}']
                for row in (a,b):
                    assert row['frames']=='285' and row['signature_changes']=='0', row
                delta = [float(a[k]) - float(b[k]) for k in keys]
                writer.writerow([grid,ref,trial,*[round(v,4) for v in delta]])
                pairs.append(delta)
            print(grid,ref,'candidate minus reference',*[round(median(x),4) for x in zip(*pairs)])
