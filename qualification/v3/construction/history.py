"""Rescore original frame files with the current single-hop percentile rule."""
import csv
from pathlib import Path
from statistics import median
import sys

old, new = map(Path, sys.argv[1:])
out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["case","campaign","arm","rounds","metric","median_us","p95_us","matching_addresses"])
for kind,size,hz in (("scalar",8,10),("scalar",8,50),("path",512,50),("image",4194304,10)):
    case=f"{kind}-{size}-{hz}"
    for campaign,arms,rounds,folder in (
        ("stage9",["p4","p5","native"],6,old/"stage9/run-20261224-014726"),
        ("paired",["p5","native","view"],6,old/"paired-road/run-20261224-091423"),
        ("v3",["rmw","native","view"],6,new/"benchmark-20261226-013656"),
        ("v3-repeat",["base","native","baseview"],8,new/"matrix-benchmark-20261226-023053")):
        for arm in arms:
            if (kind!="image" and "view" in arm) or (kind=="scalar" and campaign=="paired"):
                continue
            samples=[]
            same=0
            for i in range(rounds):
                if campaign.startswith("v3"):
                    path=folder/f"{i+1}-{arm}"/"data"/f"{case}.csv"
                else:
                    prefix="micro-" if campaign=="stage9" else ""
                    path,=(folder/f"{i}-{prefix}{kind}-{hz}-{size}"/arm/"sweep").glob("*.csv")
                with path.open() as f:
                    rows=list(csv.DictReader(f))
                assert [int(r["frame"]) for r in rows]==list(range(60))
                same+=sum(int(r["same_storage"]) for r in rows)
                samples.append(rows[10:])
            for metric in ("delivery_ns","total_ns"):
                xs=[sorted(int(r[metric])/1000 for r in run) for run in samples]
                out.writerow([case,campaign,arm,rounds,metric,round(median(map(median,xs)),3),
                              round(median(run[47] for run in xs),3),same])
