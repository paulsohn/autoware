"""Summarize verified host launches and compare frame signatures across arms."""
import csv
import json
from pathlib import Path
import re
import sys
import numpy as np

out = Path(__file__).resolve().parent
sys.path.insert(0, str(out.parent.parent / "final-19183e3/scripts"))
from road import summarize


def save(name, fields, rows):
    with (out / name).open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(fields.split())
        writer.writerows(rows)


def stats(values):
    return np.round(np.percentile(values, [50, 95]), 4)


def host():
    rows = []
    for folder in ("paths", "crop"):
        for resource in sorted(Path(folder).glob("*-resources.csv")):
            name = resource.name.removesuffix("-resources.csv")
            if folder == "paths":
                arm, rate, trial = name.split("-")
                log = resource.with_name(name + ".log").read_text()
                if arm != "native":
                    assert "Verified benchmark libraries: librmw_agnocast.so" in log
            else:
                _, _, rate, tag = name.split("-")
                arm, trial = tag[:-1], tag[-1]
                log = resource.with_name(tag + ".log").read_text()
                rate = re.search(r"source_rate_hz=([\d.]+)", log)[1]
            assert "Minimum host MemAvailable" in log
            frames, user, kernel, rss = list(csv.reader(resource.read_text().splitlines()))[1]
            data = list(csv.reader(resource.with_name(name + ".csv").read_text().splitlines()))
            assert int(frames) == 60 and [int(v[0]) for v in data] == list(range(60))
            if folder == "paths" and int(trial) >= 7:
                folder_name = "pinned"
            else:
                folder_name = folder
            rows.append([folder_name, arm, trial, rate, frames, *stats([int(v[1])/1000 for v in data[10:]]),
                         round(float(user)+float(kernel), 4), round(int(rss)/1024, 2)])
    assert len(rows) == 38
    save("host.csv", "case arm trial hz frames p50_us p95_us cpu_s max_child_mib", rows)
    rows = []
    for path in sorted(Path("sync").glob("*.log")):
        tag, case = path.stem.split("-")
        log = path.read_text()
        cpu = re.search(r"graph_cpu ([\d.]+) ([\d.]+)", log)
        views = re.search(r"sync_input views=(\d+) copies=(\d+)", log)
        assert "verified 24 synchronized clouds and metadata, 12 complete and 12 timed out" in log
        samples = re.findall(r"\bsample,(\d+),(\w+),(\d+)", log)
        assert len(samples) == len({tuple(v[:2]) for v in samples}) == 24
        full = [int(v)/1e6 for _, kind, v in samples if kind == "full"]
        assert len(full) == 12
        rows.append([case, tag[:-1], tag[-1], *views.groups(), *stats(full),
                     round(sum(map(float, cpu.groups())), 4)])
    assert len(rows) == 12
    save("sync.csv", "case arm trial views copies p50_ms p95_ms cpu_s", rows)


def timing():
    rows = []
    for file in sorted(Path(".").glob("*/edge-sent.csv")):
        sent = np.loadtxt(file, delimiter=",", dtype=np.int64)
        stamp, start, before, end = sent.T
        gaps = np.diff(before)
        rows.append([file.parent.name, len(stamp), int(file.parent.with_suffix(".check").exists()),
                     *np.round(np.array([max(start-stamp), max(before-start), max(end-before), min(gaps)])/1e6, 4)])
    save("source.csv", "run sent checked max_late_ms max_prep_ms max_publish_ms min_gap_ms", rows)


def road():
    ref = {}
    rows = []
    for path in sorted(Path(".").glob("*.check")):
        d = path.with_suffix("")
        stack, grid, tag = d.name.split("-")
        maps = path.with_suffix(".maps").read_text()
        so = "native" if stack == "native" else "e"
        for suffix in (".so", "-crop.so"):
            inode = Path("../broad-629a9d6/universe", so+suffix).stat().st_ino
            assert f"{inode} " in maps, d
        if stack == "cpp":
            prefix = "life-19183e3/testinstall" if tag.startswith("candidate") else "rcl-cache/standalone/install"
            for part in ("rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"):
                assert prefix + "/" + part in maps
        result = summarize(d)
        assert result["checked"] and result["received"] == result["tracked"] == 285
        shift = int((d/"shift").read_text())
        frames = json.loads((d/"result.json").read_text())["frames"]
        sig = {int(t)-shift:(v[1], v[4], v[6]) for t,v in frames.items()}
        baseline = ref.setdefault(grid, sig)
        result["different"] = sum(baseline.get(t) != v for t,v in sig.items())
        rows.append(result)
    assert len(rows) == 12
    save("road.csv", " ".join(rows[0]), [r.values() for r in rows])


for job in sys.argv[1:]:
    globals()[job]()
