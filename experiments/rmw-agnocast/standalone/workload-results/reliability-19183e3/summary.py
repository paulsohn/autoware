"""Validate all delivery and ownership counts. Report cgroup snapshots in MiB."""
import re
from pathlib import Path

def run(name,expected):
    records=re.split(r'^rounds=(\d+)\n',(Path(name) if Path(name).exists() else Path(name).with_suffix(".txt")).read_text(),flags=re.M)
    assert list(map(int,records[1::2]))==expected
    for rounds,log in zip(expected,records[2::2]):
        sent,cancelled,received,moved,copied,empty,held=map(int,re.search(
            r'published=(\d+) cancelled=(\d+)\nreceived=(\d+) moved=(\d+) copied=(\d+) empty=(\d+) retained=(\d+)',log).groups())
        assert sent==received==20+4*rounds and cancelled==rounds
        assert moved+copied+empty==sent and empty==1 and held==4
        assert re.search(r'^max 0\noom 0\noom_kill 0',log,re.M)
        peak=int(re.search(r'^([0-9]+)\nlow ',log,re.M)[1])
        print(name,rounds,received,moved,copied,round(peak/2**20,2))
        samples=re.findall(r'memory (\d+) (\d+)\nanon (\d+) file (\d+) kernel (\d+) shmem (\d+) slab (\d+)',log)
        if samples:
            for row in [samples[2],samples[-2]]:
                print(row[0],*[round(int(value)/2**20,2) for value in row[1:]])

run('run.log',[6,120])
run('extended.log',[1200])
run('control.log',[1200,3600])
