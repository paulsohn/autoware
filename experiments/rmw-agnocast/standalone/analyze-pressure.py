"""Summarize the sequential bench-pressure.sh and bench-churn.sh batches."""
import csv
import math
import re
import sys
from pathlib import Path
from statistics import median

pressure, churn, output = map(Path, sys.argv[1:])
output.mkdir(parents=True, exist_ok=True)


def write(name, header, rows):
    with (output / name).open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header.split())
        writer.writerows(rows)


errors = []


def load_run(path, markers):
    if not path.is_file():
        errors.append(f"{path}: missing launch log")
        return None
    log = path.read_text()
    missing = [marker for marker in markers if marker not in log]
    if missing:
        errors.append(f"{path}: incomplete launch; missing {', '.join(missing)}")
        return None
    return log


frames, launches, summary, lifecycle = [], [], [], []
for mode, rounds in (("native", 4), ("standalone", 4), ("cyclone", 2), ("zenoh", 2)):
    for run in range(1, rounds + 1):
        path = pressure / f"{mode}-{run}.log"
        log = load_run(path, ["verified 32 synchronized clouds and metadata"])
        if log is None:
            continue
        keys = ("near_stall_start_ns", "second_stall_start_ns", "near_stall_end_ns",
                "second_stall_end_ns", "competitor_cpu_ns", "second_cpu_ns")
        counters = {key: int(match[1]) for key in keys if (match := re.search(rf"{key}=(\d+)", log))}
        missing = [key for key in keys if key not in counters]
        if missing:
            errors.append(f"{path}: missing counters: {', '.join(missing)}")
            continue

        start = max(counters["near_stall_start_ns"], counters["second_stall_start_ns"])
        end = min(counters["near_stall_end_ns"], counters["second_stall_end_ns"])
        ownership = re.search(r"sync_input views=(\d+) copies=(\d+)", log)
        cpu_time = re.search(r"graph_cpu ([\d.]+) ([\d.]+)", log)
        headroom = re.search(r"MemAvailable: (\d+) MiB", log)
        if not (ownership and cpu_time and headroom):
            errors.append(f"{path}: missing ownership, CPU or memory measurements")
            continue
        views, copies = map(int, ownership.groups())
        if end <= start or (views, copies) != ((80, 0) if mode in ("native", "standalone") else (0, 80)):
            errors.append(f"{path}: invalid stall interval or ownership counts")
            continue
        cpu = sum(map(float, cpu_time.groups()))
        memory = int(headroom[1])
        samples = re.findall(r"\bsample,(\d+),(\w+),(\d+)", log)
        branches = re.findall(r"\bbranch,(\d+),(\w+),([01]),(\d+),(\d+)", log)
        expected = list(range(32))
        if sorted(int(s) for s, _, _ in samples) != expected or any(
            sorted(int(s) for s, _, b, _, _ in branches if b == branch) != expected for branch in ("0", "1")
        ):
            errors.append(f"{path}: incomplete pressure frame sequences")
            continue
        by_key = {(s, k, b): (int(stamp), int(age)) for s, k, b, stamp, age in branches}
        run_frames = []
        for seq, kind, age in samples:
            near = by_key.get((seq, kind, "0"))
            far = by_key.get((seq, kind, "1"))
            if near is None or far is None or near[0] != far[0]:
                errors.append(f"{path}: unmatched branches for frame {seq}")
                break
            run_frames.append((mode, run, int(seq), kind, int(start <= near[0] <= end), int(age), near[1], far[1]))
        else:
            frames.extend(run_frames)
            launches.append((mode, run, round(cpu, 3), memory, end-start,
                             counters["competitor_cpu_ns"], counters["second_cpu_ns"], views, copies))
    for window in ("steady", "overlap"):
        selected = [f for f in frames if f[0] == mode and f[2] >= 4 and f[3] == "full"
                    and (window == "steady" or f[4])]
        if not selected:
            if any(row[0] == mode for row in launches):
                errors.append(f"{mode}: no complete pressure groups in {window} window")
            continue
        for idx, stage in enumerate(("sync", "near", "far"), 5):
            values = sorted(f[idx] / 1e6 for f in selected)
            summary.append((mode, window, stage, len(values), round(median(values), 3),
                            round(values[math.ceil(.95 * len(values))-1], 3)))
    if mode != "native":
        for run in (1, 2):
            path = churn / f"{mode}-{run}.log"
            log = load_run(path, ["single_first=0", "shutdown_ms="])
            if log is None:
                continue
            result = re.search(r"raw=(\d+)/(\d+) crop=(\d+) single_first=0 steady_ranges=(.*?) shutdown_ms=([\d.]+)", log)
            if not result or result[1] != result[2]:
                errors.append(f"{path}: invalid churn delivery summary")
                continue
            lifecycle.append((mode, run, result[1], result[3], result[4], result[5]))
write("pressure-frames.csv", "mode run seq kind overlap sync_ns near_ns far_ns", frames)
write("pressure-launches.csv", "mode run cpu_s min_host_mib overlap_ns timer1_cpu_ns timer2_cpu_ns views copies", launches)
write("pressure-summary.csv", "mode window stage frames median_ms p95_ms", summary)
write("component-churn.csv", "mode run raw crop steady_seq_ranges idle_shutdown_ms", lifecycle)
if errors:
    print("\n".join(errors), file=sys.stderr)
    sys.exit(1)
