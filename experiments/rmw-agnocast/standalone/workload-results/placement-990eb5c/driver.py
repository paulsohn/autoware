from pathlib import Path
g=Path('build/early/generic')
d=g/'road-wake-990eb5c'
x=g/'placement-990eb5c'
for name in ('road.sh','road-runtime.sh'):
    (x/name).write_text((d/name).read_text().replace(d.name,x.name))
s=(d/'drive.py').read_text().replace('    env = os.environ.copy()', '''    env = os.environ.copy()
    if name == 'cluster':
        env['LD_LIBRARY_PATH'] = '/ws/build/early/generic/placement-990eb5c/build/universe_detection_replay:' + env['LD_LIBRARY_PATH']
        env['BENCH_TRACE'] = str(out/'callback.csv')''')
s=s.replace('def cloud(msg):','''pubs_by_frame = {}
def cloud(msg):''').replace('    cluster.publish(projected)','''    sent_at = time.monotonic_ns()
    cluster.publish(projected)
    pubs_by_frame[key] = [sent_at,time.monotonic_ns(),len(idx)]''').replace('def clusters(msg):','''def clusters(msg):
    pubs_by_frame[stamp(msg)].append(time.monotonic_ns())''')
s=s.replace('    before = snapshot()', '''    assert '/placement-990eb5c/build/universe_detection_replay/libcluster.so' in (cluster_proc/'maps').read_text()
    main = procs['cluster'].pid
    if os.environ['BENCH_MODE'] == 'pin':
        for t in (cluster_proc/'task').iterdir():
            os.sched_setaffinity(int(t.name),{4 if int(t.name)==main else 5})
        os.sched_setaffinity(0,{6})
    affinities = {t.name:sorted(os.sched_getaffinity(int(t.name))) for t in (cluster_proc/'task').iterdir()}
    affinities['adapter']=sorted(os.sched_getaffinity(0))
    (out/'placement.json').write_text(json.dumps(affinities))
    before = snapshot()''').replace('    peak = int(','''    (out/'publisher.json').write_text(json.dumps(pubs_by_frame))
    peak = int(''')
(x/'drive.py').write_text(s)
