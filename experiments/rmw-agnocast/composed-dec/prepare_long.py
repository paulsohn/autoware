from pathlib import Path
f=Path(__file__).resolve().parent
d=f.parent/'dec18'
def write(name,s):
    (f/name).write_text(s)
def read(name):
    return (d/name).read_text().replace('generic/dec18','generic/compose18').replace('$g/dec18','$g/compose18')

helper=(f/'compose_launch.py').read_text()
s=read('road.launch.py')
write('road.launch.py',helper+'\n'+s[:s.index('    env = dict')]+'    return LaunchDescription(pipeline(native_args,config,True))\n')
s=Path('src/universe_sync_benchmark/launch/three_lidar.launch.py').read_text()
s=s[:s.index('    container_env =')]+s[s.index('    sink_env ='):]
s=s.replace('tf, container, synchronizer, *regions','tf, *pipeline(native_args,share/"config",False), *regions')
write('sustained.launch.py',helper+'\n'+s)
for name in ('adopt.py','drive.py','run.sh','road-env.sh'):
    write('long.sh' if name=='run.sh' else name,read(name))
s=read('road.sh').replace('compose18/run.sh','compose18/long.sh').replace('compose18/road-runtime.sh','compose18/runtime.sh')
write('road.sh',s)
s=Path('experiments/rmw-agnocast/sustained.py').read_text()
s=s.replace('/ws/src/universe_sync_benchmark/launch/three_lidar.launch.py','/ws/build/early/generic/compose18/sustained.launch.py')
s=s.replace('Path(__file__).with_name("route-perception.py")','Path("experiments/rmw-agnocast/route-perception.py")')
write('sustained.py',s)
s=read('sustained.sh').replace('experiments/rmw-agnocast/sustained.py','build/early/generic/compose18/sustained.py')
s=s.replace('if [[ $1 == zenoh ]]','source build/standalone/release-cie/install/local_setup.bash\nif [[ $1 == zenoh ]]')
write('sustained.sh',s)
# Require all host processes to map both the expected RMW and their component.
guard=(f/'guard.py').read_text().replace('    seen = set()', '    seen = set()\n    hosts = set()')
guard=guard.replace('                seen.update(mapped)','''                seen.update(mapped)
                if any("/install/graph_host/bin/host" in line for line in lines) and ("libuniverse_crop.so" in mapped or "libuniverse_sync.so" in mapped):
                    hosts.add(path.parent.name)''')
guard=guard.replace('    target.write_text(','''    if key.startswith(("fine","coarse","sustained")):
        check(len(hosts)==(4 if os.environ["BENCH_LAYOUT"]=="sep" else 1),f"host maps {hosts}")
        check({"libuniverse_sync.so","libuniverse_crop.so"} <= seen, "missing plugins")
    target.write_text(''')
write('long-guard.py',guard)
write('long-runtime.sh',(f/'runtime.sh').read_text().replace('/guard.py','/long-guard.py'))
write('road.sh',(f/'road.sh').read_text().replace('compose18/runtime.sh','compose18/long-runtime.sh'))
write('sustained.launch.py',(f/'sustained.launch.py').read_text().replace('SYNC_READY_FILE=ready','SYNC_READY_FILE=os.path.join(directory,"first-output")'))
