from pathlib import Path
import sys,re
import numpy as np
root=Path(sys.argv[1])
for mode in ['plain','trace']:
 rows=[]
 for n in range(int(sys.argv[2])):
    pairs=[]
    for pair in ['AA','AB','BA','BB']:
        txt=(root/f'{mode}-{n}-{pair}.log').read_text()
        end=np.array([int(v) for v in re.findall(r'sample,\d+,(\d+)',txt)][20:])/1000
        assert len(end)==100
        data=[end]
        if mode=='trace':
            marks=np.array([(int(v),int(t)) for i,v,t in re.findall(r'mark,(\d+),(\d+),(\d+),',txt) if int(i)>20])/1000
            assert len(marks)==100
            data.extend([marks[:,0],end-marks[:,0],marks[:,1]])
            assert (end>=marks[:,0]).all()
        pairs.append(np.percentile(data,[50,95],axis=1))
    rows.append(pairs)
 d=np.array(rows)
 print(mode,'rounds',len(rows),'columns total, before rcl, from rcl to sink, publish duration (overlaps sink)')
 for i,p in enumerate(['AA','AB','BA','BB']):print(p,np.median(d[:,i],axis=0).round(2))
 for i,j in [(2,0),(3,1),(1,0),(3,2)]:
    a,b=d[:,i],d[:,j]
    print(['AA','AB','BA','BB'][i],'vs',['AA','AB','BA','BB'][j],'median and p95 ratios',np.median(a/b,axis=0).round(3),'count over target',np.sum(a>1.05*b,axis=0))
