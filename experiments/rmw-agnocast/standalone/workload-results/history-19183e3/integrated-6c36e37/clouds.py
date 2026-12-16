"""For each changed CRC verify the stamp's three cropped inputs in every possible order."""
from pathlib import Path
import itertools
import json
import zlib
import numpy as np
import csv

g = Path.home()/"workspace/autoware-buffer-clean/build/early/generic"
out = Path(__file__).resolve().parent
paths = [p.parent for d in ("integrated-6c36e37","native-6c36e37")
         for p in sorted((g/d).glob("*-*-*/result.json")) if p.parent.with_suffix(".check").exists()]
if not __debug__ or len(paths) != 12:
    raise RuntimeError("Expected all twelve road runs and enabled Python assertions")
def samples(p):
    shift = int((p/"shift").read_text())
    return {int(t)-shift:v for t,v in json.loads((p/"result.json").read_text())["frames"].items()}

results = {p.name:samples(p) for p in paths}
keys = sorted(next(iter(results.values())))
assert len(keys) == 285 and all(sorted(v)==keys for v in results.values())
plan = (paths[0]/"plan").read_text().splitlines()
rows = []
with (g/"../../road/clouds.bin").open("rb") as f:
    for i,t in enumerate(keys):
        if len({r[t][2] for r in results.values()})==1:
            continue
        parts = {}
        layout = list(map(int,plan[i].split()))
        assert layout[0]==t
        for j,name in enumerate("LRT"):
            offset,size=layout[1+2*j:3+2*j]
            f.seek(offset)
            points=np.frombuffer(f.read(size),dtype="<f4").reshape(-1,4)
            xyz=points[:,:3]
            parts[name]=points[((xyz>[-40,-30,-2]) & (xyz<[65,30,5])).all(axis=1)].tobytes()
        orders={zlib.crc32(b"".join(parts[k] for k in perm)):"".join(perm)
                for perm in itertools.permutations(parts)}
        for run,r in results.items():
            rows.append([i,run,orders.get(r[t][2],"UNKNOWN"),r[t][1],r[t][4],r[t][6]])
assert all(row[2] != "UNKNOWN" for row in rows)
with (out/"orders.csv").open("w") as f:
    w=csv.writer(f,lineterminator="\n")
    w.writerow("frame run order width detections tracks".split())
    w.writerows(rows)
print(len(results),"runs",len(rows)//len(results),"frames with multiple CRCs",sum(r[2]=="UNKNOWN" for r in rows),"unexplained")
