"""Run the previously published fixture with current ownership and loader checks."""
from pathlib import Path
import json
import hashlib
q=Path(__file__).resolve().parent
src=q.parent/'standalone/workload-results/final-19183e3/scripts/sweep.py'
base=Path('/work/dec')
pins=json.loads((base/'frozen.json').read_text())
for path,digest in pins.items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path

def loaded(pid,arm,rmw):
    maps=Path(f'/proc/{pid}/maps').read_text()
    files=[f for f in pins if f.endswith(('librcl.so','librclcpp.so'))]
    if arm=='cpp':files=[f for f in pins if f.endswith('.so')]
    if arm=='native':files+=['/work/native/install/agnocastlib/lib/libagnocast.so','/hook/libagnocast_heaphook.so']
    if arm!='native':files.append('/lib'+rmw+'.so')
    return all(f in maps for f in files)

s=src.read_text().replace('base = Path(__file__).resolve().parent','').replace('/ws/build/migration-guide/packaged-hook-check','/hook')
s=s.replace("exe=base/'obj/payload_matrix/native_image'","exe=base/'install/payload_matrix/bin/native_image'")
s=s[:s.index("                    if arm=='cpp' and p not in mapped:")]+"""                    if p not in mapped and loaded(p.pid,arm,env['RMW_IMPLEMENTATION']):
                        mapped.add(p)
"""+s[s.index('                    if p.poll()'):]
s=s.replace("            if arm=='cpp':\n                assert len(mapped)==hops+1","            assert len(mapped)==hops+1,label")
s=s.replace("if shared and kind not in ('image','view'):", """if arm=='cpp' and kind in ('path','imu'):
                    assert tx[4]!=rx[3],(label,i)
                elif shared and kind not in ('image','view'):""")
exec(compile(s,str(src),'exec'))
