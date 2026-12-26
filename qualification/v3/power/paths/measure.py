"""Pinned publisher and receiver experiments, changing only one endpoint per pair."""
import csv
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time

phase, number = sys.argv[1:]
round_id = int(number)-1
frames = 12 if phase == "smoke" else 60
os.sched_setaffinity(0, {2})
networks = dict(agno="rmw_agnocast", cyclone="rmw_cyclonedds_cpp", zenoh="rmw_zenoh_cpp")


def launch(net, executor, variant):
    tag = f"{net}-{executor}-{variant}"
    print(tag, flush=True)
    fallback = variant.startswith("fallback-")
    if fallback:
        variant = variant.removeprefix("fallback-")
    native = variant == "native"
    timed = variant in ("timing", "wait")
    cost = variant.startswith("cost")
    rmw = networks["cyclone" if native else net]
    env = dict(os.environ, RMW_IMPLEMENTATION=rmw, VARY="1", ROS_DISABLE_LOANED_MESSAGES="1")
    if frames == 12:
        env["SHORT"] = "1"
    if round_id % 4 in (1, 2):
        env["INVERT"] = "1"
    if net == "agno":
        env["LD_PRELOAD"] = "/libagnocast_heaphook.so"
        if native:
            env.update(ENABLE_AGNOCAST="1", AGNOCAST_NO_DISCOVERY_AGENT="1", AGNOCAST_BRIDGE_MODE="off")
        else:
            env["ROS_DISABLE_LOANED_MESSAGES"] = "0"
    exe = "/native" if native else "/ws/install/v3_payload/bin/ros_path"
    if fallback:
        exe = "/fallback"
    with tempfile.TemporaryDirectory() as tmp, open("/logs/"+tag+".log", "x") as log:
        children = []
        try:
            for stage, cpu in ((1,5),(0,4)):
                config = env.copy()
                libs = {"rcl": "ws/install", "rclcpp": "ws/install"}
                if stage and executor == "events":
                    config["EVENTS"] = "1"
                if stage and timed:
                    libs["rcl"] = "dispatch-timing"
                    libs["rclcpp"] = "dispatch-timing" if variant == "timing" else "path-wait"
                if stage and variant == "wait-clean":
                    libs["rclcpp"] = "path-wait-clean"
                if net == "agno" and not native:
                    libs["rmw_agnocast"] = "path-"+variant if not stage and (cost or variant == "layout") else "adopted-wake"
                config["LD_LIBRARY_PATH"] = ":".join(f"/{v}/{k}/lib" for k,v in libs.items()) + ":" + env["LD_LIBRARY_PATH"]
                os.sched_setaffinity(0, {cpu})
                child = sp.Popen([exe, str(stage), "1", "512", "50", rmw], env=config, cwd=tmp, stdout=log, stderr=log)
                children.append((child, libs))
                os.sched_setaffinity(0, {2})
            end = time.monotonic()+25
            while not (Path(tmp)/"ready1").exists():
                if time.monotonic() >= end or children[0][0].poll() is not None:
                    raise RuntimeError(tag)
                time.sleep(.005)
            for child, libs in children:
                mapped = Path(f"/proc/{child.pid}/maps").read_text()
                for pkg, prefix in libs.items():
                    assert f"/{prefix}/{pkg}/lib/lib{pkg}.so" in mapped, (tag,pkg,prefix)
                if net == "agno":
                    assert "/ws/install/agnocast_transport/lib/libagnocast.so" in mapped
                    assert "/libagnocast_heaphook.so" in mapped
                if native:
                    assert "libagnocast_client.so" in mapped and "librmw_agnocast.so" not in mapped
            for child,_ in children:
                if child.wait(timeout=max(0, end-time.monotonic())):
                    raise RuntimeError(tag)
        finally:
            for child,_ in children:
                if child.poll() is None:
                    child.kill()
                child.wait()

        def read(filename):
            lines = (Path(tmp)/filename).read_text().splitlines()
            assert len(lines) == frames, (tag, filename, len(lines))
            return [list(map(int, line.split())) for line in lines]

        with open(f"/logs/{tag}.csv", "x") as out:
            w = csv.writer(out)
            extra = []
            keys = "gap start publish done arrived sent admitted"
            if cost:
                keys += " entry checking checked"
                extra = [read("validation.trace")]
            if timed:
                keys += " wake filtered enter take taken waited search execute"
                extra = [read("take.trace"),read("execute.trace")]
            w.writerow(keys.split())
            for i,(tx,rx,*probes) in enumerate(zip(read("bench_0"),read("bench_1"),*extra)):
                assert tx[8] == 4 and rx[8] == 5
                assert tx[1] <= tx[2] <= tx[10] and tx[2] <= rx[0]
                sent = admitted = 0
                if net == "agno":
                    assert tx[4] and rx[3] and tx[6] and rx[5]
                    shared = not fallback or i % 4 == 3
                    assert (tx[4] == rx[3]) == (tx[6] == rx[5]) == shared, (tag, i)
                    if not native:
                        sent, admitted = rx[11:13]
                        assert tx[2] <= sent <= admitted <= rx[0]
                if timed:
                    (wake,filtered,enter,take,taken),(waited,search,execute) = probes
                    assert tx[2] <= execute <= enter <= take <= taken <= rx[0]
                    if executor == "cie":
                        assert max(admitted,tx[2]) <= wake <= filtered <= waited <= search <= execute
                    else:
                        assert not (wake or waited or search)
                if cost:
                    entry,checking,checked = probes[0]
                    assert tx[2] <= entry <= checking <= checked <= sent
                short = (i%4 in (1,2)) != ("INVERT" in env)
                assert tx[14] == (5 if short else 35)
                w.writerow([tx[14], tx[1], tx[2], tx[10], rx[0], sent, admitted,
                            *(v for probe in probes for v in probe)])


if phase == "smoke":
    for variant in ("fallback-base", "fallback-layout"):
        launch("agno", "cie", variant)

groups = [(n, e, ("timing", "wait")) for n in networks for e in ("cie","events")]
groups.extend([("agno", "cie", pair) for pair in (("cost","cost-layout"), ("base","layout"), ("native",), ("clean","wait-clean"))])
offset = round_id % len(groups)
for net, executor, pair in groups[offset:]+groups[:offset]:
    for variant in (reversed(pair) if round_id % 2 else pair):
        launch(net, executor, variant)
