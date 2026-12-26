"""Convert validated program output to labelled per-process records."""
from pathlib import Path
import csv
import os
import statistics
import sys

folder = Path(os.environ['OUT'])
kind = sys.argv[1]
raw = list(csv.reader((folder/(kind+'.csv')).open()))
mem = 'reader_cpu_us reader_minor reader_peak_kib reader_start_kib reader_end_kib writer_cpu_us writer_minor writer_peak_kib'
if kind == 'layout':
    cols = 'message count packed size_bytes copied_bytes string_bytes build50 build95 view50 view95 traverse50 traverse95 unpack50 unpack95 cdr50 cdr95 total50 total95 '+mem
    assert len(raw) == 28
elif kind == 'iox-adapter':
    cols = 'bytes take50 take95 '+mem.split(' writer')[0]
    assert len(raw) == 12
else:
    cols = 'bytes cold prep50 prep95 ready50 ready95 copy50 copy95 total50 total95 '+mem+' alignment'
    assert len(raw) == (24 if kind=='zen' else 12)
cols = cols.split()
groups = {}
with open(kind+'.csv','w') as f:
    out = csv.writer(f,lineterminator='\n')
    out.writerow(['mode','round']+cols)
    for i,row in enumerate(raw):
        assert len(row)==len(cols), row
        mode = kind
        if kind=='layout':
            mode = row[0]+('-pack' if row[2]=='1' else '-direct')+('-empty' if row[1]=='0' else '')
            key=mode
        else:
            if kind=='zen':
                mode = 'zen-tcp' if i%2==(i//4)%2 else 'zen-shm'
            key=mode+('-image' if row[0]=='4194304' else '-cloud')
        group=groups.setdefault(key,[])
        out.writerow([mode,len(group)+1]+row)
        group.append(dict(zip(cols,row)))
for key,group in sorted(groups.items()):
    if key.endswith('-empty'):
        assert len(group)==1
        continue
    assert len(group)==6
    def stat(field):
        return statistics.median([float(row[field]) for row in group])
    def pair(name):
        return f"{stat(name+'50'):.2f}/{stat(name+'95'):.2f}"
    if kind=='layout':
        print('|',key,'|',int(stat('size_bytes')),'|',int(stat('copied_bytes')),'|',
              ' | '.join(pair(v) for v in ['build','view','traverse','unpack','cdr']),'|')
    elif kind=='iox-adapter':
        print('|',key,'|',pair('take'),'|',stat('reader_minor'),'|')
    else:
        print('|',key,'|',' | '.join(pair(v) for v in ['prep','ready','copy','total']),
              f"| {stat('writer_minor'):.0f} | {stat('reader_peak_kib')/1024:.1f} |")
