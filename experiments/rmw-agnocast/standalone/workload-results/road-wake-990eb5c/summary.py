"""Match screen results by launch, using stable threads spanning the replay."""
from analyze import threads, subscriptions, runs, write
from collections import defaultdict
from pathlib import Path
import csv

by_tid = {(tag,tid):row for tag,pid,tid,*row in threads}
rows = []
for tag,*_ in runs:
    groups = defaultdict(list)
    for t,pid,tid,name,topic,cpu,delay,vol,invol in threads:
        if t!=tag: continue
        if name == 'replay_cluster' and pid == tid: groups['cluster'].append(cpu)
        if name == 'python3' and pid == tid: groups['python'].append(cpu)
        if topic: groups['workers'].append(cpu)
    assert len(groups['cluster']) == 1
    details = [s for s in subscriptions if s[0]==tag and s[5]=='/input']
    if details:
        (t,pid,worker,exe,node,topic,wa,ws,ea,es,busy),=details
        assert int(ws)+int(es)==285
        thread=by_tid[t,pid]
        worker_row=by_tid[t,worker]
        rows.append([tag,wa,ws,ea,es,busy,*thread[2:],*worker_row[2:],round(sum(groups['workers']),3),max(groups['python'])])
    else:
        thread,=[r for (t,tid),r in by_tid.items() if t==tag and r[0]=='replay_cluster' and r[2]==groups['cluster'][0]]
        rows.append([tag,*['']*5,*thread[2:],*['']*5,max(groups['python'])])
write('cluster','tag worker_attempts worker_samples executor_attempts executor_samples busy main_ms delay_ms voluntary involuntary worker_ms worker_delay_ms worker_vol worker_invol known_workers_ms python_main_ms',rows)
