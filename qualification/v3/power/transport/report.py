"""Keep exact sums as well as typical stage durations for the alternating Path experiment."""
import csv
import sys
from pathlib import Path
from statistics import mean, median

root = Path(sys.argv[1])
series = sys.argv[2] if len(sys.argv) == 3 else "transport"
assert series in ("transport", "light")
smoke, run = (root/(series+"-"+s) for s in ("smoke", "measure"))
for folder in (smoke, run):
    assert (folder/"status").read_text().strip() == "passed"
for item in ("inputs", "image"):
    assert (smoke/item).read_bytes() == (run/item).read_bytes()

# The five consecutive segments between publish and arrival partition delivery.
# IPC call duration overlaps the wake interval. Keep it separate.
spans = dict(prep="start publish", delivery="publish arrived", publish_call="publish done",
             to_source="publish sent", to_admission="sent admitted", dispatch="admitted arrived",
             before_ipc="publish sending", wake="sending wake", setup="wake receiving",
             receive="receiving mapped", after_map="mapped arrived", ipc="sending published",
             to_queue="mapped admitted", queue_take="admitted take",
             resume="admitted returned", select="returned take", take="take taken",
             handler="taken arrived")
partition = ("before_ipc", "wake", "setup", "receive", "after_map")
if series == "light":
    spans["to_receive"] = "sending receiving"
    partition = ("before_ipc", "to_receive", "receive", "after_map")
out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["round", "arm", "gap", "frames", "workers", "jitter_max", "delivery_p95",
              *spans, *(k+"_mean" for k in spans)])
for i in range(1, 13):
    folder = run/str(i)
    assert (folder/"passed").exists()
    for name in ("client", "cie", "events"):
        for trace in (False, True):
            arm = name + ("-trace" if trace else "")
            with (folder/(arm+".csv")).open() as f:
                rows = [{k: int(v) if k != "owner" and v else v for k,v in r.items()}
                        for r in csv.DictReader(f)]
            assert len(rows) == 60
            for j in range(8, 56):
                r = rows[j]
                r["jitter"] = abs(r["start"] - rows[j-1]["start"] - r["gap"]*1000000)
            for gap in (5, 35):
                group = [r for r in rows[8:56] if r["gap"] == gap]
                assert len(group) == 24
                counts = ""
                if trace and name != "client" and series == "transport":
                    counts = sum(r["owner"] == "worker" for r in group)
                durations = {}
                for key, span in spans.items():
                    a, b = span.split()
                    values = [r[b]-r[a] for r in group if r.get(a) and r.get(b)]
                    if values:
                        assert len(values) == 24 and min(values) >= 0, (arm, key, values)
                        durations[key] = values
                if name != "client":
                    for j in range(24):
                        ros = sum(durations[k][j] for k in ("to_source", "to_admission", "dispatch"))
                        assert ros == durations["delivery"][j]
                if trace:
                    for j in range(24):
                        total = sum(durations[k][j] for k in partition)
                        assert total == durations["delivery"][j]
                        if name != "client" and series == "transport":
                            assert sum(durations[k][j] for k in ("to_queue", "queue_take", "take", "handler")) == durations["after_map"][j]
                out.writerow([i, arm, gap, 24, counts, max(r["jitter"] for r in group)/1000,
                              sorted(durations["delivery"])[22]/1000,
                              *(f"{stat(durations[k])/1000:.4f}" if k in durations else ""
                                for stat in (median, mean) for k in spans)])
