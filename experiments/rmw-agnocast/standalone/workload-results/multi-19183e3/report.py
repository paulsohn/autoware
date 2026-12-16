"""Check the archived summaries and compare fixed windows after warm-up."""
from pathlib import Path
import re
from statistics import median

def check(path):
    text = path.read_text()
    build, layout, frames, period = text.splitlines()[0].split()
    frames = int(frames)
    assert not re.search(r'ERROR|FATAL|runtime error|guard stop|^oom\w* [1-9]', text, re.M)
    assert frames % 256 == 0
    expected=0 if build=='control' else frames//64
    for i in range(4):
        assert text.count(f'writer {i} sent {frames} recovered {expected//4}\n') == 1
        assert text.count(f'fast {i} received {frames} latest {frames} retained 1\n') == 1
    slow = re.findall(r'^slow (\d+) received (\d+) latest (\d+) retained (\d+)$', text, re.M)
    assert sorted(int(i) for i,*_ in slow)==list(range(4))
    assert all(int(last)==frames and frames//8<=int(n)<=frames and 1<=int(first)<=8
               for _,n,last,first in slow)
    samples = [tuple(map(int,row)) for row in re.findall(
        r'^memory (\d+) (\d+)\nanon (\d+) shmem (\d+) slab (\d+)',text,re.M)]
    peak = int(re.search(r'^(\d+)\nlow 0\nhigh 0\nmax 0\noom 0\noom_kill 0', text,re.M)[1])
    host = int(re.search(r'Minimum host MemAvailable: (\d+) MiB',text)[1])
    print(path.stem, frames*4, sum(int(n) for _,n,*_ in slow), expected,
          samples[-1][0],round(peak/2**20,2),host)
    if len(samples)>130:
        print('seconds,median cgroup MiB,anon MiB,shmem MiB,slab MiB')
        for start in range(30,samples[-1][0]-58,60):
            window=[row for row in samples if start<=row[0]<start+60]
            print(f'{start}-{start+59}',*[round(median(col)/2**20,2)
                                       for col in list(zip(*window))[1:]])
print('run fast slow failures last_second peak_MiB min_host_MiB')
for name in ['release-shared','release-separate','ub-shared','ub-separate','control','pressure']:
    path=Path(__file__).parent/(name+'.txt')
    if path.exists():
        check(path)
    else:
        check(path.with_suffix('.log'))
