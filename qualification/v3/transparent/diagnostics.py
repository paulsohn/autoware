"""Report the crossover and the separate variable-size run."""
import csv
from pathlib import Path
from statistics import median
import sys

root=Path(sys.argv[1])
out=csv.writer(sys.stdout,lineterminator="\n")
if root.name.startswith(("variation-smoke-","flat-smoke-")):
    out.writerow(["arm","frame","points","sender_capacity","receiver_capacity","same_root"])
    for arm in (("base","reserve") if root.name.startswith("flat-") else ("base","route","reserve")):
        folder=root/f"0-{arm}"
        assert (folder/"passed").exists()
        lines=(folder/"trajectory-128-50.identity").read_text().splitlines()
        assert len(lines)==12
        for line in lines:
            out.writerow([arm,*line.split()])
else:
    assert root.name.startswith("unmodified-measure-")
    out.writerow(["round","arm","hz","shared","publish50","delivery50","delivery95","total50","total95"])
    for r in (1,2):
        for arm in ("base","route","native","fresh","candidate","client"):
            folder=root/f"{r}-{arm}"
            assert (folder/"passed").exists()
            for hz in (10,50):
                with (folder/f"path-512-{hz}.csv").open() as f:
                    rows=list(csv.DictReader(f))
                same=sum(int(row["same"]) for row in rows)
                assert len(rows)==60 and same==(0 if arm in ("base","fresh") else 60)
                values=[]
                for metric in ("publish","delivery","total"):
                    xs=sorted(int(row[metric])/1000 for row in rows[10:])
                    values.append(round(median(xs),4))
                    if metric!="publish":values.append(xs[47])
                out.writerow([r,arm,hz,same,*values])
assert (root/"status").read_text().strip()=="passed"
