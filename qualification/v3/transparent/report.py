"""Require matching signatures, frame counts and storage identity before summarizing."""
import csv
from pathlib import Path
from statistics import median
import sys

smoke,root=map(Path,sys.argv[1:])
for campaign in (smoke,root):
    assert (campaign/"status").read_text().strip()=="passed"
for name in ("image","inputs"):
    assert (smoke/name).read_bytes()==(root/name).read_bytes()
arms=("base","route","reserve","native")
cases=("path-512-50","path-512-10","pathShort-512-50","trajectory-128-50",
       "trajectory-512-50","lane-128-50","lane-512-50")

def direct(arm,case,i):
    if "Fault" in case:
        return arm=="route" and i%8 in (0,5,7)
    return arm in ("native","route") or (arm=="reserve" and case.startswith("trajectory") and i>0)

for arm in arms:
    folder=smoke/f"0-{arm}"
    assert (folder/"passed").exists()
    if arm!="native":
        assert "unrelated_shared="+str(int(arm=="route")) in (folder/"pathFault-64-50.log").read_text()
    for case in cases+(("pathFault-64-50",) if arm!="native" else ()):
        lines=(folder/f"{case}.identity").read_text().splitlines()
        assert len(lines)==12
        for i,line in enumerate(lines):
            frame,root_shared,matching,total,expected=map(int,line.split())
            assert frame==i and expected==root_shared==direct(arm,case,i)
            n=int(case.split("-")[1])
            if "Fault" in case:
                n={3:0,6:0,7:1}.get(i%8,n)
            fields=3 if case.startswith("trajectory") else (5+n if case.startswith("lane") else 3+n)
            assert total==fields
            if expected:
                assert matching==total
            elif n:
                assert matching==0

data={}
for i in range(1,5):
    for arm in arms:
        folder=root/f"{i}-{arm}"
        assert (folder/"passed").exists()
        for case in cases:
            with (folder/f"{case}.csv").open() as f:
                rows=list(csv.DictReader(f))
            assert len(rows)==60
            assert all(int(r["same"])==direct(arm,case,j) for j,r in enumerate(rows))
            for metric in ("prepare","publish","admission","dispatch","delivery","total"):
                if arm=="native" and metric in ("publish","admission","dispatch"):
                    continue
                xs=sorted(int(row[metric])/1000 for row in rows[10:])
                assert xs[0]>=0
                for q,x in (("median",median(xs)),("p95",xs[47])):
                    data.setdefault((case,metric,q,arm),[]).append(x)

out=csv.writer(sys.stdout,lineterminator="\n")
out.writerow(["case","metric","stat","arm","us","vs_base","vs_native","wins","r1","r2","r3","r4"])
for (case,metric,q,arm),xs in sorted(data.items()):
    def ratio(ref):
        ys=data.get((case,metric,q,ref))
        return round(median(x/y for x,y in zip(xs,ys)),4) if ys else ""
    base=data[case,metric,q,"base"]
    out.writerow([case,metric,q,arm,round(median(xs),4),ratio("base"),ratio("native"),
                  sum(x<y for x,y in zip(xs,base)),*(round(x,4) for x in xs)])
