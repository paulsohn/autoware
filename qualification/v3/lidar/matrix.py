"""Balanced placement and ownership comparisons against one frozen graph."""
import csv
import hashlib
import json
import os
from pathlib import Path
from functools import lru_cache
import re
import subprocess
import sys
import time

sys.path.insert(0, str(Path("road").resolve()))
from graph import ARMS, ORDERS, guard, require

HERE = Path(__file__).resolve().parent
NATIVE = {"native", "coupled"}
WARMUP = 10
GROUPS = 120
LAYOUTS = ("separate", "process", "all")


def stack(arm):
    return arm if arm in NATIVE else "p5"


def layouts(k, layout):
    order = ORDERS[k]
    # Rotate the position of copy and loan controls independently of the six stacks.
    if layout == "separate":
        modes = ["cpu", "sync", "both", "loan"]
        offset = k % len(modes)
        controls = [("p5", m) for m in modes[offset:]+modes[:offset]]
        for i, arm in enumerate(order):
            if i < len(controls) and k % 2:
                yield controls[i]
            yield arm, "view" if arm == "p5" else "plain"
            if i < len(controls) and not k % 2:
                yield controls[i]
    else:
        for arm in order:
            if arm in NATIVE:
                yield arm, "plain"
            else:
                modes = ["view" if arm == "p5" else "plain", "ipc"]
                for m in (modes if k % 2 == 0 else reversed(modes)):
                    yield arm, m


def plan(phase):
    for k in range({"measure": 6, "smoke": 1, "trace": 2, "single": 3}[phase]):
        for layout in (LAYOUTS if k % 2 == 0 else reversed(LAYOUTS)):
            for arm, mode in layouts(k, layout):
                if phase == "trace" and (layout != "separate" or arm == "cyclone"):
                    continue
                if phase == "single":
                    if layout != "separate" or arm not in ("p5", "zenoh_shm", "zenoh") or mode not in ("plain", "view"):
                        continue
                    mode = "single"
                yield k, layout, arm, mode


def rows(folder, name):
    with (folder / (name+".csv")).open() as f:
        return [[int(i) for i in r] for r in csv.reader(f)]


@lru_cache(maxsize=128)
def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(folder, layout, arm, mode, n):
    log = "\n".join(p.read_text() for p in folder.glob("*.log"))
    native = arm in NATIVE
    usage = json.loads((folder/"usage.json").read_text())
    for p, sha in usage["hashes"].items():
        if p.startswith("/ws/"):
            actual = Path("road")/stack(arm)/"ws"/p[4:]
        elif p.startswith("/trial/"):
            actual = Path(stack(arm))/"install"/p[7:]
        else:
            continue
        require(sha256(actual.resolve()) == sha, p)
    for role, libs in usage["processes"].items():
        names = {Path(p).name for p in libs}
        rmw = "agnocast" if arm == "p5" else ("zenoh_cpp" if arm.startswith("zenoh") else "cyclonedds_cpp")
        require({f"librmw_{rmw}.so", "librclcpp.so", "librcl.so", "runner"} <= names, (role, names))
        if arm == "p5":
            require(not {"librmw_cyclonedds_cpp.so", "librmw_zenoh_cpp.so"} & names, names)
        if native or arm == "p5":
            require({"libagnocast.so", "libagnocast_heaphook.so"} <= names, (role, names))
        if native:
            require(("libagnocast_client.so" in names) == (arm == "native"), names)
        if role in ("crop", "process", "all"):
            require("libuniverse_crop.so" in names, names)
        if role in ("sync", "process", "all"):
            require("libuniverse_sync.so" in names, names)

    def sums(pattern, length=2):
        matches = re.findall(pattern, log)
        return tuple(sum(int(row[i]) for row in matches) for i in range(length))

    total = n*5//2
    inproc = mode == "ipc"
    local = inproc and layout == "all"
    crop = sums(r"crop_input views=(\d+) copies=(\d+)")
    sync = sums(r"sync_input views=(\d+) copies=(\d+)")
    sink = sums(r"sink_input views=(\d+) cpu=(\d+)")
    routes = sums(r"routes raw=(\d+) crop=(\d+) out=(\d+) loan=(\d+) ipc=(\d+) minor=(\d+) major=(\d+) rss=(\d+)", 8)
    views = arm == "p5" and mode in ("view", "loan", "fill", "single", "ipc")
    if not native:
        expected = (total, 0) if (views or mode == "both") and not local else (0, total)
        require(crop == expected, ("crop", crop, expected))
    else:
        require(len(re.findall(r"native_route /.* writers=1 readers=1", log)) == 7,
                "missing native endpoints")
    expected = (total, 0) if native or ((views or mode in ("sync", "both")) and not inproc) else (0, total)
    require(sync == expected, ("sync", sync, expected))
    expected = (n, 0) if native or (views and not local) else (0, n)
    require(sink == expected, ("sink", sink, expected))
    expected = (0 if native or local else total, 0 if native or inproc else total,
                0 if native or local else n, n if mode in ("loan", "fill") else 0, int(inproc))
    require(routes[:5] == expected, ("rcl publications", routes, expected))
    require(log.count("routes raw=") == len(usage["processes"]), "missing role")
    require(f"verified {n} synchronized clouds and metadata" in log, "payload audit")
    source, received = rows(folder, "source"), rows(folder, "sink")
    require(len(source) == len(received) == n, "delivery count")
    require([r[0] for r in source] == [r[0] for r in received], "sink group mismatch")
    require(all(0 < a <= b for _, a, b in received), "invalid arrival time")
    require(abs((source[-1][0]-source[0][0])/(n-1)/1e8-1) < .02, "source rate")
    matched = 0
    if mode in ("loan", "fill"):
        a, b = [(folder/f).read_text().splitlines() for f in ("published", "received")]
        require(len(a) == len(b) == n, "loan identity count")
        matched = sum(x == y for x,y in zip(a,b))
    audit = sums(r"sync_view_audit loans=(\d+) released=(\d+)")
    if (folder.parent.parent.name in ("smoke", "trace")) and sync[0]:
        require(audit[0] == total, audit)
    usage.pop("samples")
    return dict(crop=crop, sync=sync, sink=sink, routes=routes, transferred=matched,
                sync_audit=audit, **{k: usage[k] for k in ("loopback_bytes","cpu_s","peak_child_kib")})


def run(root, job, n):
    k, layout, arm, mode = job
    dest = root/f"{k}-{layout}"/f"{arm}-{mode}"
    dest.parent.mkdir(exist_ok=True)
    report = dest/"result.json"
    if report.exists():
        return True
    require(not Path("STOP").exists(), "requested stop")
    if dest.exists():
        dest.rename(dest.with_name(dest.name+"-failed-"+str(time.time_ns())))
    before = guard()
    print(time.strftime("%FT%T"), dest, flush=True)
    proc = subprocess.run(["bash", HERE/"container", stack(arm), dest, layout, arm, mode, str(n), root.name])
    require(abs(guard()-before)<.2, "suspend")
    try:
        require(proc.returncode==0, "launch failed")
        data = validate(dest, layout, arm, mode, n)
    except Exception as e:
        print("FAILED", dest, e, flush=True)
        return False
    report.write_text(json.dumps(data))
    return True


def main():
    phase = sys.argv[1]
    root = Path(phase)
    root.mkdir(exist_ok=True)
    jobs = list(plan(phase))
    n = {"smoke": 12, "trace": 60}.get(phase, GROUPS)
    if len(sys.argv)>2:
        jobs = [j for j in jobs if re.search(sys.argv[2], "-".join(j[1:]))]
        require(jobs, "empty selection")
    else:
        (root/"plan.json").write_text(json.dumps(dict(jobs=jobs, groups=n, warmup=WARMUP)))
    for _ in range(1 if phase=="smoke" else 3):
        failed = []
        for job in jobs:
            if not run(root, job, n):
                failed.append(job)
                if phase == "smoke" or len(failed) > 6:
                    raise RuntimeError(failed)
        if not failed:
            break
    require(not failed, failed)
    for k, layout, arm, mode in jobs:
        if arm != "zenoh_shm":
            continue
        def traffic(a):
            path = root/f"{k}-{layout}"/f"{a}-{mode}"/"result.json"
            return json.loads(path.read_text())["loopback_bytes"]
        if layout == "all":
            # Both Zenoh endpoints use a local session. There is no remote payload.
            require(max(traffic(arm),traffic("zenoh")) < n*100_000, (k,layout,mode))
        else:
            require(0 < traffic(arm) < traffic("zenoh")*.30, (k, layout, mode))
    print(phase, "validated", len(jobs), flush=True)


if __name__ == "__main__":
    main()
