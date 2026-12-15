"""Check both crop endpoints before computing equal-weight launch summaries."""
import csv
from pathlib import Path
import re
from statistics import median, quantiles
import sys

root=Path(sys.argv[1])
rounds=int(sys.argv[2]) if len(sys.argv)>2 else 6
arms="native cpp cpu view loan cyclone zenoh".split()
records=[]
frames=[]
for hz in [10,50]:
    for r in range(1,rounds+1):
        for a in arms:
            key=f"{a}-branched-{hz}-{r}"
            assert (root/(key+".ok")).exists(), key
            log=(root/(key+".log")).read_text()
            rate=float(re.findall(r"source_rate_hz=([0-9.]+)",log)[0])
            assert abs(rate/hz-1)<0.05 and "ru_utime=0.0, ru_stime=0.0" in log, key
            if a=="loan":
                assert log.count("published_loans=60")==3
            memory=int(re.search(r"Minimum host MemAvailable: (\d+)",log)[1])
            with (root/(key+"-resources.csv")).open() as f:
                usage=list(csv.DictReader(f))
            assert len(usage)==1 and usage[0]["verified_frames"]=="60"
            row=usage[0]
            data=[hz,r,a,rate,memory,float(row["child_user_s"])+float(row["child_system_s"]),
                  int(row["largest_child_maxrss_kib"])/1024]
            endpoints=[]
            for suffix in ["-tap",""]:
                with (root/(key+suffix+".csv")).open() as f:
                    samples=[(int(i),int(ns)) for i,ns in csv.reader(f)]
                assert [i for i,ns in samples]==list(range(60)) and min(ns for _,ns in samples)>0
                endpoints.append([ns for _,ns in samples])
                values=[ns/1000 for _,ns in samples[10:]]
                data.extend([median(values),quantiles(values,n=100,method='inclusive')[94]])
            records.append(data)
            frames.extend([hz,r,a,i,x,y] for i,(x,y) in enumerate(zip(*endpoints)))
with open('frames.csv','w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow("hz round arm seq tap_ns sink_ns".split())
    w.writerows(frames)
with open('runs.csv','w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow("hz round arm actual_hz available_mib cpu_s largest_child_mib tap50_us tap95_us sink50_us sink95_us".split())
    w.writerows([[round(x,6) if isinstance(x,float) else x for x in row] for row in records])
print(len(records), "runs",len(frames),"frames",min(row[4] for row in records),"MiB minimum")
for hz in [10,50]:
    v={a:[row[5:] for row in records if row[0]==hz and row[2]==a] for a in arms}
    m={a:list(map(median,zip(*vs))) for a,vs in v.items()}
    for a in arms:
        print(hz,a,*[round(x,2) for x in m[a]])
    for a,b in [('cpu','cpp'),('view','cpu'),('loan','view'),('loan','cpu'),('loan','native'),('cpp','native')]:
        delta=[[x-y for x,y in zip(i,j)] for i,j in zip(v[a],v[b])]
        print(hz,a,b,*(f"{median(col):+.2f}({sum(i<0 for i in col)})" for col in zip(*delta)))
    for a in ["cpp","cpu","loan"]:
        for ctrl in ["cyclone","zenoh"]:
            print(hz,a,ctrl,*[round(100*(c-r)/(c-n),1) for n,r,c in zip(m["native"][2:],m[a][2:],m[ctrl][2:])])
