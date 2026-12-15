"""Pair adjacent control and candidate launches without pooling individual samples."""
from pathlib import Path
from statistics import median
import sys

for width in (1,128):
    rows=[]
    for filename in sys.argv[1:]:
        for line in Path(filename).read_text().splitlines():
            fields=line.split()
            if line.startswith('arm '):
                arm=fields[1]
            elif line.startswith(f'width {width} '):
                rows.append((arm,float(fields[5]),float(fields[7])))
    assert rows and len(rows)%2 == 0
    print('width',width,'pairs',len(rows)//2)
    for i,label in enumerate(('median','p95'),1):
        a,b=[],[]
        for j in range(0,len(rows),2):
            first,second=sorted(rows[j:j+2])
            assert first[0]=='graph-review' and second[0]=='select-wait'
            a.append(first[i])
            b.append(second[i])
        ratios=[right/left for left,right in zip(a,b)]
        print(label,'baseline',median(a),'candidate',median(b),'paired ratio',round(median(ratios),3),
              'increases',sum(v>1 for v in ratios))
