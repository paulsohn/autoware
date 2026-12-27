"""Recompute stage timings from accepted launches. All durations are in ms."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import re
import contextlib
from statistics import median, quantiles
import sys

from matrix import WARMUP, rows, validate, plan

out = Path("report")
out.mkdir(exist_ok=True)
partial = "--partial" in sys.argv
latency, resources, failures, diagnostics, tails = [], [], [], [], []
witnesses = []


def load(p):
    return json.loads(p.read_text())


def save(name, data):
    if data:
        with (out/f"{name}.csv").open("w") as f:
            writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
            writer.writeheader()
            for row in data:
                writer.writerow({k: round(v, 5) if isinstance(v, float) else v for k,v in row.items()})


def summarize(key, stage, items, start=WARMUP):
    early, steady = [], []
    for i,v in items:
        (early if i < start else steady).append(v / 1e6)
    values = early + steady
    assert min(values)>=0
    def pct(q, x):
        return quantiles(x, n=100, method="inclusive")[q-1]
    worst = sorted(range(len(values)), key=values.__getitem__)[-6:]
    latency.append(dict(key, stage=stage, n=len(values), first=values[0],
                        early_n=len(early), early50=median(early), early95=pct(95,early),
                        worst6_early=sum(i<len(early) for i in worst),
                        all50=median(values), all95=pct(95,values), all99=pct(99,values),
                        maximum=max(values), steady50=median(steady), steady95=pct(95,steady),
                        steady99=pct(99,steady), steady_max=max(steady)))


def road_launch(folder, key):
    p = folder/"road"
    report = load(folder/"result.json")
    road = load(p/"result.json")
    received = {t:(a,b,c) for t,a,b,c in rows(p,"edge-received")}
    samples = defaultdict(list)
    for t,start,prepared,sent in rows(p,"edge-sent"):
        readable, private, republished = received[t]
        cloud, _, _, cluster, _, tracker, _ = road["frames"][str(t)]
        for stage, duration in dict(prepare=prepared-start, publish=sent-prepared,
                readable=readable-prepared, private=private-prepared, materialize=private-readable,
                relay_to_cloud=cloud-private, cloud=cloud-start, cluster=cluster-start,
                tracker=tracker-start, cloud_to_cluster=cluster-cloud, relay_publish=republished-private).items():
            samples[stage].append(duration)
    assert len(samples["cloud"]) == len(received) == 120
    for i in sorted(range(120), key=samples["cloud"].__getitem__, reverse=True)[:6]:
        tails.append(dict(key, group=i, **{name: samples[name][i]/1e6 for name in (
            "prepare", "readable", "materialize", "relay_to_cloud", "cloud")}))
    for stage, values in samples.items():
        summarize(key, stage, enumerate(values))
    log = folder.with_suffix(".log").read_text()
    stats = re.findall(r'node_stats (\S+) (\d+) (\d+) (\d+) (\d+)',log)
    graph = (p/"graph.log").read_text()
    def shared(label):
        found = re.findall(label+r'_input views=(\d+)', graph)
        return sum(map(int,found)) if found else ""
    def downstream(label, text):
        if key["layout"] not in ("typed", "typed_cpu"):
            return ""
        count, = re.findall(label + r"_input views=(\d+)", text)
        return int(count)
    resources.append(dict(key, cpu_s=report["cpu_s"], peak_child_kib=report["peak_child_kib"],
         loopback_bytes=report["loopback_bytes"], crop_views=shared("crop"), sync_views=shared("sync"),
         sink_views=120 if key["arm"] in ("p5","native","coupled") else 0, transferred="",
         minor=sum(int(r[1]) for r in stats), major=sum(int(r[2]) for r in stats),
         graph_cpu_s=road["cpu_us"]/1e6, peak_mib=road["peak_bytes"]/2**20,
         projection_views=downstream("projection", log),
         cluster_views=downstream("cluster", (p/"cluster.log").read_text())))


def diagnostic(key, folder, source, sink):
    log = "\n".join(p.read_text() for p in folder.glob("*.log"))
    stages = defaultdict(dict)
    for tag,t,v in re.findall(r"lidar_stage,(\w+),(\d+),(\d+)",log):
        stages[tag][int(t)] = int(v)
    samples = load(folder/"usage.json")["samples"]
    for i in range(0,len(source),2):
        t, _, top, sent = source[i]
        ready, private = sink[i][1:]
        frame = dict(key, group=i, top=top/1e6, publish=sent/1e6, readable=ready/1e6,
                     private=private/1e6)
        for tag in ("crop_taken","crop_publish","sync_taken","sync_in","out_start","out_return","sink_taken"):
            stamps = [t+j*10**6 for j in range(3)] if tag.startswith(("crop","sync")) else [t]
            vals = [stages[tag][stamp] for stamp in stamps if stamp in stages[tag]]
            frame[tag]=(max(vals)-t)/1e6 if len(vals)==len(stamps) else ""
        for role in ("crop","sync","sink","source"):
            before = [s[role][0] for tick,s in samples if tick<t]
            after = [s[role][0] for tick,s in samples if t<tick<t+90_000_000]
            frame[role+"_minor"] = after[-1]-before[-1] if before and after else ""
        diagnostics.append(frame)


def jobs(phase):
    if phase == "compare":
        return [(k,"separate","p5",m) for k in range(4) for m in ("view","fill")]
    if phase in ("hook","repeat"):
        return [(k,"all",a,"ipc") for k in range(3) for a in
                (("zenoh",) if phase=="hook" else ("zenoh","p5"))]
    return list(plan(phase))


def synthetic(phase):
    for k,layout,arm,mode in jobs(phase):
        dest=Path(phase)/f"{k}-{layout}"/f"{arm}-{mode}"
        if partial and not (dest/"result.json").is_file():
            continue
        source, sink = rows(dest,"source"), rows(dest,"sink")
        r=load(dest/"result.json")
        assert r==json.loads(json.dumps(validate(dest,layout,arm,mode,60 if phase=="trace" else 120)))
        key=dict(test=phase,layout=layout,arm=arm,mode=mode,round=k)
        send = r["routes"]
        full = partial_count = ""
        if mode in ("loan","fill"):
            a,b=[(dest/name).read_text().splitlines() for name in ("published","received")]
            full,partial_count=[sum(x==y for x,y in zip(a[i::2],b[i::2])) for i in (0,1)]
        witnesses.append(dict(key, raw=send[0], cropped=send[1], output=send[2], loans=send[3],
              ipc=send[4], transfers_full=full, transfers_partial=partial_count, sync_audited=r["sync_audit"][0],
              released_at_worker_exit=r["sync_audit"][1]))
        if phase=="trace":
            diagnostic(key,dest,source,sink)
            continue
        for parity,name in enumerate(("full","partial")):
            for stage, data in dict(prepare=[r[1] for r in source], publish=[r[3] for r in source],
                                    readable=[r[1] for r in sink], private=[r[2] for r in sink],
                                    after_last_input=[r[1]-s[2] for r,s in zip(sink,source)]).items():
                if parity and stage=="after_last_input":
                    continue
                summarize(key, name+"_"+stage, [(i,data[i]) for i in range(parity,len(data),2)])
        resources.append(dict(key,cpu_s=r["cpu_s"], peak_child_kib=r["peak_child_kib"],
            loopback_bytes=r["loopback_bytes"], crop_views=r["crop"][0] if arm not in ("native","coupled") else "",
            sync_views=r["sync"][0], sink_views=r["sink"][0],
            transferred=r["transferred"] if mode in ("loan","fill") else "", minor=r["routes"][5],
            major=r["routes"][6], graph_cpu_s="", peak_mib="", projection_views="", cluster_views=""))


def aggregate(records):
    blocks = defaultdict(list)
    for record in records:
        cols = tuple((k,v) for k,v in record.items() if isinstance(v,str) and v)
        blocks[cols].append(record)
    result=[]
    for cols, group in blocks.items():
        row=dict(cols, launches=len(group))
        for col in group[0]:
            if col not in row and col != "round":
                row[col]=median(r[col] for r in group) if group[0][col]!="" else ""
        result.append(row)
    return result


for layout, root, n in (("original","road/results",72),("process","composed/off",36),
                        ("process_ipc","composed/on",24), ("typed","projection/typed",36),
                        ("typed_cpu","projection/copy",6)):
    paths=sorted(Path(root).glob("*/*/result.json"))
    if not partial:
        candidates = [f for f in Path(root).glob("*/*") if f.is_dir() and "-failed-" not in f.name]
        assert len(candidates)==n, (layout,len(candidates))
        for f in candidates:
            if f.name != "cyclone":
                assert (f/"result.json").exists(), f
        for f in paths:
            if f.parent.name=="zenoh_shm":
                assert 0 < load(f)["loopback_bytes"] < .30*load(f.parent.parent/"zenoh"/"result.json")["loopback_bytes"]
    for p in paths:
        folder=p.parent
        k,case=folder.parent.name.split("-",1)
        if layout in ("typed","typed_cpu"):
            witness = "views=120 cpu=0" if folder.name=="p5" and layout=="typed" else "views=0 cpu=120"
            assert "projection_input "+witness in folder.with_suffix(".log").read_text()
            assert "cluster_input "+witness in (folder/"road/cluster.log").read_text()
        road_launch(folder, dict(test=case,layout=layout,arm=folder.name,mode="road",round=int(k)))
    for folder in sorted(Path(root).glob("*/*")):
        if folder.is_dir() and not (folder/"result.json").exists():
            def stamps(name):
                p=folder/"road"/(name+".csv")
                return [r.split(",")[0] for r in p.read_text().splitlines()] if p.exists() else []
            sent,received=stamps("edge-sent"),stamps("edge-received")
            log = folder.with_suffix(".log").read_text()
            errors = [x for x in log.splitlines() if "AssertionError" in x or "RuntimeError" in x]
            graph = folder/"road/graph.log"
            counts = re.findall(r"crop_input views=(\d+) copies=(\d+)",graph.read_text()) if graph.exists() else []
            failures.append(dict(folder=str(folder),reason=errors[-1] if errors else "check log",
                                 crop_count=sum(int(a)+int(b) for a,b in counts) if counts else "", sent=len(sent), received=len(received),
                                 missing=" ".join(str(i) for i,t in enumerate(sent) if t not in received)))
for phase in ("measure","single","trace","hook","repeat"):
    for f in Path(phase).glob("*/*-failed-*"):
        if f.is_dir():
            reason = "unverified SHM" if (f/"unverified.json").exists() else "check log"
            failures.append(dict(folder=str(f),reason=reason,crop_count="",sent="",received="",missing=""))
    synthetic(phase)
if not partial or Path("reserve/compare").is_dir():
    with contextlib.chdir("reserve"):
        synthetic("compare")
startup=[]
for path in sorted([*Path("startup").glob("*/*/cyclone"), *Path("udp").glob("*/*/cyclone")]):
    if partial and not (path / "usage.json").is_file():
        continue
    layout,delay=path.parts[1].split("-")
    log=(path/"road"/"graph.log").read_text()
    received=len(rows(path/"road","edge-received"))
    counts=re.findall(r"crop_input views=0 copies=(\d+)",log)
    startup.append(dict(socket="8MiB" if path.parts[0]=="udp" else "default",ipc=layout,delay=delay,run=path.parent.name[0],crop=sum(map(int,counts)),
                        received=received,udp_errors=load(path/"usage.json")["udp_errors"],accepted=int((path/"result.json").exists())))
save("startup",startup)
save("routes",witnesses)
save("road_tails", tails)
save("timing", latency)
save("summary", aggregate(latency))
save("resources", resources)
save("cost", aggregate(resources))
save("trace", diagnostics)
save("retries", failures)
print("Launches",len(resources),"diagnostic groups",len(diagnostics),"rejected attempts",len(failures))
