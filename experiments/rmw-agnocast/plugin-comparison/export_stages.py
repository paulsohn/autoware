"""Join clocks on each scan's monotonic header stamp and report trial medians in us."""
import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
series = sys.argv[2] if len(sys.argv) > 2 else "stage"
label = sys.argv[3] if len(sys.argv) > 3 else series
arms = {"destination-stage": ("python", "cpp"), "stage": ("control", "trace"), "writer": ("ordinary", "loan"), "copy": ("original", "bulk"), "confirm": ("original", "bulk")}[series]
out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["size", "trial", "arm", "total_p50", "total_p95", "writer_to_callback",
              "thread_pickup", "pickup_to_receive", "publish_call", "receive_to_reader",
              "socket_send_call"])
sizes = (65536,) if series in ("confirm", "destination-stage") else (1080, 65536)
for count in sizes:
    for i in range(1, 4):
        for arm in arms:
            path = root / f"{label}-{arm}-{i}-gateway-export-{count}"
            samples = [row.split() for row in (path/"reader").read_text().splitlines()
                       if row.startswith("sample ")]
            assert [int(row[1]) for row in samples] == list(range(72)), path
            elapsed = [int(row[2]) for row in samples]
            timed = sorted(elapsed[12:])
            result = [count, i, arm, median(timed)/1000, timed[56]/1000]
            log = (path/"bridge").read_text()
            assert "export overwritten=0" in log and "destination demand=1" in log, path
            if arm != "control" and series != "confirm":
                stamps = {}
                for role in ("source", "destination"):
                    rows = [list(map(int, row.split()[2:])) for row in log.splitlines()
                            if row.startswith(f"trace {role} ")]
                    assert len(rows) == len({r[0] for r in rows}) == 72, path
                    stamps[role] = {r[0]: r[1:] for r in rows}
                assert stamps["source"].keys() == stamps["destination"].keys()
                stages = []
                for index, start in enumerate(sorted(stamps["source"])):
                    entered, picked, sent = stamps["source"][start]
                    received, published = stamps["destination"][start]
                    end = start + elapsed[index]
                    assert start <= entered <= picked <= received <= end and picked <= sent
                    assert received <= published
                    if index >= 12:
                        stages.append([entered-start, picked-entered, received-picked,
                                       published-received, end-received, sent-picked])
                result.extend(median(column)/1000 for column in zip(*stages))
            out.writerow(result + [""] * (11 - len(result)))
