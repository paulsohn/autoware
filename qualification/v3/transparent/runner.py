"""Generate fresh runners from the verified two-process benchmark."""
from pathlib import Path
import sys

build=Path(__file__).resolve().parents[3]/"build"
dest=build/"ownership-run"
dest.mkdir(exist_ok=True)
s=(build/"path-run/run").read_text()
s=s.replace("paths-","ownership-").replace("copy-probe","ownership-probe").replace("path-reuse","transparent")
s=s.replace('reuse) lib=', 'route|reserve) lib=').replace('block 0 base reuse native','block 0 base route reserve native')
s=s.replace('sha256sum "$here"/{run,measure.py}', 'sha256sum "$here"/{run,measure.py} "$prefix"/autoware*msgs/lib/*.so')
s=s[:s.index('  block 1 ')] + '''  block 1 base route native reserve
  block 2 route reserve base native
  block 3 reserve native route base
  block 4 native base reserve route;;
''' + s[s.index(' *) exit 2;;'):]
(dest/'run').write_text(s)
s=(build/"path-run/measure.py").read_text()
s=s.replace('if arm == "direct":\n    env["AGNOCAST_RMW_POLL_TOPIC"] = "/payload_0"', '''env["LOAN_PROBE"] = arm
if mode=="smoke":
    env["AUDIT"]="1"''')
s=s.replace('    if extra == "View":', '''    if extra == "Fault":
        child_env["ADVERSARIAL"]="1"
    if extra == "View":''')
s=s.replace('        with open(f"/logs/{name}.csv"', '''        if mode=="smoke":
            addresses = [[list(map(int,line.split())) for line in (Path(tmp)/f"bench_{j}.ids").read_text().splitlines()] for j in (0,1)]
            assert all(len(rows)==frames for rows in addresses)
            with open(f"/logs/{name}.identity","x") as evidence:
                for i,(src,dst) in enumerate(zip(*addresses)):
                    assert len(src)==len(dst) and len(src)>=3
                    expected = native or arm=="route" or (arm=="reserve" and kind=="trajectory" and i>0)
                    if extra=="Fault": expected = arm=="route" and i%8 in (0,5,7)
                    shared = sum(a==b for a,b in zip(src,dst))
                    print(i,int(src[0]==dst[0]),shared,len(src),int(expected),file=evidence,flush=True)
                    assert (src[0]==dst[0])==expected, (arm,name,i,src[:4],dst[:4])
                    if expected: assert src==dst
                    elif extra!="Fault" or i%8 not in (3,6): assert shared==0,(arm,name,i,shared)
        with open(f"/logs/{name}.csv"''')
s=s[:s.index('for label in')] + '''if mode=="smoke" and not native:
    run("path",64,50,"Fault")
run("path",512,50)
run("path",512,10)
run("path",512,50,"Short")
for kind in ("trajectory","lane"):
    for size in (128,512):
        run(kind,size,50)
'''
(dest/'measure.py').write_text(s)
