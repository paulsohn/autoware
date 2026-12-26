"""Summarize diagnostics separately from latency measurements."""
from collections import Counter
import csv
from pathlib import Path
import re
from results import save

rows=[]
for variant, sub in [('default','0-default'), ('8MiB','initial/0-shm'),
                     ('128MiB','0-shm'), ('128MiB-init','eager/0-shm')]:
    folder=Path(sub)
    if not folder.exists():
        continue
    for case, network in csv.reader((folder/'loopback.csv').open()):
        log=(folder/(case+'.log')).read_text()
        fields=re.findall(r'PROOF (receive|publish) (\d+) ([01]) (\d+) 173/payload_0/',log)
        assert len(fields)==24
        rows.append(dict(config=variant,case=case,bytes=int(fields[0][1]),
                         published=sum(int(x[2]) for x in fields if x[0]=='publish'),
                         received=sum(int(x[2]) for x in fields if x[0]=='receive'),
                         messages=12,creation_errors=log.count('Error creating lazy ShmProvider'),
                         loopback_bytes=network))
save('startup-proof.csv', rows)

rows=[]
for arm in ['default','shm']:
    folder=Path('road/smoke')/arm/'1-road-coarse/zenoh/road'
    counts=Counter()
    for file in folder.glob('*.log'):
        text=file.read_text(errors='replace')
        for direction, size, flag, length, key in re.findall(
                r'PROOF (publish|receive) (\d+) ([01]) (\d+) (173/\S+?)/sensor_msgs::msg::dds_::PointCloud2_',text):
            assert int(length)==int(size)*int(flag)
            counts[direction,key,int(flag)] += 1
    for topic in ('raw/left','raw/right','raw/top','sync/left','sync/right','sync/top','output','perception/cloud'):
        def count(role, flag):
            return counts[role,'173/'+topic,flag]
        for role in ('publish','receive'):
            assert count(role,0)+count(role,1)==20,(arm,topic,role,counts)
        assert count('publish',1)==0
        if arm=='default':
            assert count('receive',1)==0
        rows.append(dict(arm=arm,topic=topic,messages=20,shm_out=count('publish',1),
                         shm_in=count('receive',1)))
save('cloud-proof.csv', rows)
