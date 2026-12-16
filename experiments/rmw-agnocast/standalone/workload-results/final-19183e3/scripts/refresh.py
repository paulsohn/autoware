"""Generate stand-alone summary tables from the per-launch CSVs."""
import csv
from collections import Counter
from statistics import median
from pathlib import Path
from analyze import read,write,grouped
from contextlib import redirect_stdout

arms=['native','cpp','cyclone','zenoh']
def pair(rows,a,b,unit=1):
    if not rows: return '—'
    return ' / '.join(f'{median(float(x[k]) for x in rows)/unit:.2f}' for k in (a,b))

def report():
    payload=read('payload.csv')
    good=[r for r in payload if r['status']=='pass']
    fields='kind size hops hz stat native cpp cyclone zenoh ratio extra retained_cyclone_pct retained_zenoh_pct'
    views=[dict(r,kind='image') if r['kind']=='view' else r for r in good if r['kind']=='view' or (r['kind']=='image' and r['stack']!='cpp')]
    write('image-view-comparison.csv',fields,grouped(views,['kind','size','hops','hz'],'stack',['delivery50','delivery95','total50','total95','cpu_s']))
    print('## Small messages with CIE on all stacks\n')
    print('Publish to last callback, p50 / p95 in µs. Three hops use two intermediate processes.\n')
    print('| Message | Hops | Hz | Native | RMW | Cyclone DDS | Zenoh |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for case in sorted(set((x['kind'],int(x['size']),int(x['hops']),int(x['hz'])) for x in good)):
        k,size,hops,hz=case
        if k in ('image','view'):continue
        label={'scalar':'Int64','imu':'Imu','twist':'Twist','path':f'Path ({size} poses)'}[k]
        group=[x for x in good if (x['kind'],int(x['size']),int(x['hops']),int(x['hz']))==case]
        values=[pair([x for x in group if x['stack']==a],'delivery50','delivery95') for a in arms]
        print('|',label,'|',hops,'|',hz,'|',' | '.join(values),'|')
    print('\n## Image payloads\n')
    print('Publish to callback, p50 / p95 in µs. Both RMW readers use a loan-enabled publisher.\n')
    print('| Bytes | Hz | Native | RMW CPU | RMW view | Cyclone DDS | Zenoh |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for n in sorted({int(x['size']) for x in good if x['kind']=='image'}):
        group=[x for x in good if x['kind'] in ('image','view') and int(x['size'])==n]
        values=[pair([x for x in group if (x['kind']=='view' and a=='view') or (x['stack']==a and x['kind']=='image')],'delivery50','delivery95') for a in ('native','cpp','view','cyclone','zenoh')]
        print('|',n,'|',group[0]['hz'],'|',' | '.join(values),'|')
    print('\n## Matched CPU and ownership controls\n')
    print('Final crop sink, p50 / p95 in µs. Loan means shared views and publisher loans.\n')
    print('| Shape | Hz | CPU | View | Loan |')
    print('|---|---:|---:|---:|---:|')
    for case in ('straight','branched'):
        for hz in ('10','50'):
            values=[pair([r for r in read('small.csv') if (r['case'],r['hz'],r['stack'])==(case,hz,a)],'p50_us','p95_us') for a in ('cpu','view','loan')]
            print('|',case,'|',hz,'|',' | '.join(values),'|')
if __name__=='__main__':
    with open('detail.md','w') as f,redirect_stdout(f):
        report()
    print(Counter((x['stack'],x['status']) for x in read('payload.csv')))
