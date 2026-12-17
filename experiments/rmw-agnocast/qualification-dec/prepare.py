"""Generate the four-stack replay from the provisioned laptop's pinned fixtures."""
from pathlib import Path
import shutil,hashlib
root=Path('../autoware-buffer-clean/build/early/generic')
dest=root/'dec18'
dest.mkdir()
for name in ['crop','sync','paths','logs']:
    (dest/name).mkdir()
for directory in [dest,*dest.iterdir()]:
    directory.chmod(0o775)
src=Path('build/composition/candidate/install')
shutil.copytree(src,dest/'install',symlinks=True)
def read(file,native=False):
    folder='native-6c36e37' if native else 'integrated-6c36e37'
    return (root/folder/file).read_text().replace(folder,'dec18')
for name in ('adopt.py','road.launch.py','run_detail.py','road-env.sh','paths.sh','road.sh','view.sh','sync.sh','run.sh','drive.py','road-runtime.sh','view-runtime.sh','runtime.sh'):
    s=read(name,name in ['run.sh','drive.py','road.sh'])
    if name=='paths.sh':
        s=s.replace('if [[ $arm != native ]]','if [[ $arm == candidate ]]')
    if name=='view.sh':
        s=s.replace('if [[ $1 == native ]];then runtime','if [[ $1 != cpp ]];then runtime')
    if name=='sync.sh':
        pressure=Path('../autoware-buffer-clean/experiments/rmw-agnocast/standalone/bench-pressure.sh').read_text()
        s=s.replace(' *) exit 1;;',pressure[pressure.index('  extended)'):pressure.index('  *) echo')].replace('$condition','$2').replace('${condition#','${2#')+' *) exit 1;;')
    (dest/name).write_text(s)
s=read('env.sh').replace('common=$root/rcl-cache/standalone/install','common=$root/dec18/install').replace('prefix=$root/life-19183e3/testinstall','prefix=$common')
(dest/'env.sh').write_text(s)
s=read('guard.py',True)
s=s[:s.index('driver =')]+'''native = arm == "native"
network = arm in ("cyclone","zenoh")
src, build = "D4B462B6C139F3CCA296C16", "95b198aac1e5125f4cdf473bc057c3e23b1fede5"
'''+s[s.index('here ='):]
s=s.replace('capable == (arm == "candidate")','capable').replace('    expected = {}','''    if network:
        lib=Path("/opt/ros/lyrical/lib")/("librmw_cyclonedds_cpp.so" if arm=="cyclone" else "librmw_zenoh_cpp.so")
        return {lib.name:lib.stat().st_ino}
    expected = {}''').replace('if not native and not','if arm=="candidate" and not').replace('            if native:', '''            if network:
                if not required <= mapped.keys(): continue
            elif native:''').replace('if key.startswith(("fine","coarse","nominal","double")):', 'if key.startswith(("fine","coarse","nominal","double")):')
(dest/'guard.py').write_text(s)
manifest=read('manifest',True).replace('common ','fixtureonly ')
manifest=manifest.replace('fixtureonly cede','common cede')
manifest=manifest.replace('fixtureonly ','nativeonly ')
s=s.replace('("common",scope_name)', '("common",scope_name,"nativeonly" if native else "candidate")')
(dest/'guard.py').write_text(s)
for name,lib in [('rcl','rcl'),('rclcpp','rclcpp'),('agnocastlib','agnocast'),('rmw_agnocast','rmw_agnocast')]:
    file=dest/'install'/name/'lib'/('lib'+lib+'.so')
    manifest+='candidate '+hashlib.sha256(file.read_bytes()).hexdigest()+' '+str(file.relative_to(root))+'\n'
(dest/'manifest').write_text(manifest)
s=Path('../autoware-buffer-clean/experiments/rmw-agnocast/run-sustained.sh').read_text().replace('source build/standalone/poll-install/local_setup.bash','source build/early/generic/dec18/road-env.sh')
(dest/'sustained.sh').write_text(s)
# Match the native launcher's package lookup to the pinned heap hook.
for name in ['road-runtime.sh','view-runtime.sh']:
    path=dest/name
    mount=next(line for line in read('road-runtime.sh',True).splitlines() if 'packaged-hook-check' in line)
    path.write_text(path.read_text().replace('environment=(-e',mount+'\nenvironment=(-e'))
path=dest/'paths.sh'
path.write_text(path.read_text().replace('    source build/early/generic/dec18/env.sh','    probe=/ws/build/early/generic/dec18/path\n    source build/early/generic/dec18/env.sh').replace('experiments/rmw-agnocast/path-case.py','build/early/generic/dec18/path-case.py'))
source=Path('../autoware-buffer-clean/experiments/rmw-agnocast/path-case.py').read_text()
source=source.replace('shared = mode not in ("cyclone", "zenoh")','shared = mode == "native-cie"\n            if mode=="standalone-cie" and any(x==y for x,y in zip(a[1:],b[1:])): raise ValueError(f"unexpected staged identity {seq}: {a} {b}")')
(dest/'path-case.py').write_text(source)
path=dest/'sustained.sh'
s=path.read_text()
s=s.replace('source build/agnocast-lyrical','if [[ $1 != standalone ]]; then\nsource build/agnocast-lyrical').replace('export SYNC_SUSTAINED','fi\nexport SYNC_SUSTAINED')
s=s.replace('    export SYNC_CIE_EXECUTABLE=/ws/build/universe-pipeline/obj/universe_sync_benchmark/sync_standalone_cie','')
path.write_text(s)
path=dest/'sync.sh'
s=path.read_text().replace('bash "$f/road-runtime.sh"', '''runtime=road-runtime.sh
if [[ $1 == cpp && ${SYNC_STALL_NEAR:-0} == 1 ]];then runtime=view-runtime.sh;fi
bash "$f/$runtime"''')
path.write_text(s)
# The pilot's pressure library attaches the callback only for explicit policies.
s=path.read_text().replace('export SYNC_NEAR_CIE_EXECUTABLE=', '''if [[ $1 == cpp ]]; then
  case $2 in
    slow|busy|depth-*) export BENCH_NEAR_DEPTH=${BENCH_NEAR_DEPTH:-5} BENCH_NEAR_POLICY=keep;;
  esac
fi
export SYNC_NEAR_CIE_EXECUTABLE=''')
path.write_text(s)
path=dest/'road.sh'
path.write_text(path.read_text().replace('if [[ $2 == *cpu ]]','if [[ $1 == *-cpu* ]]'))
