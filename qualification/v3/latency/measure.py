"""Separate application preparation, publish, transport and callback dispatch."""
import csv
import os
import resource
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time

arm, mode = sys.argv[1:]
detail = arm in ("client", "cpp", "alternate")
native = arm in ("native", "client")
traced = not native and arm not in ("base", "route")
env = dict(os.environ, LD_PRELOAD="/libagnocast_heaphook.so",
           RMW_IMPLEMENTATION="rmw_cyclonedds_cpp" if native else "rmw_agnocast",
           AGNOCAST_NO_DISCOVERY_AGENT="1", AGNOCAST_BRIDGE_MODE="off",
           ROS_DISABLE_LOANED_MESSAGES="1" if native else "0")
if native:
    env["ENABLE_AGNOCAST"] = "1"
else:
    sp.run(["install/rmw_agnocast/lib/rmw_agnocast/check_runtime", "--require-deferred-history"],
           env=env, check=True)
for key, value in {
    "alternate": ("PROBE_ALTERNATE", "1"),
    "worker": ("PROBE_WORKER", "1"),
    "direct": ("AGNOCAST_RMW_POLL_TOPIC", "/payload_0"),
    "single": ("SINGLE", "1"),
    "stage": ("PROBE_STAGE", "1"),
    "skip": ("PROBE_SKIP_SCOPE", "1"),
}.items():
    if arm == key:
        env[value[0]] = value[1]
frames = 12 if mode == "smoke" else 60
if frames == 12:
    env["SHORT"] = "1"


def run(kind, size, hz=50):
    name = f"{kind}-{size}"
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    exe = "/ws/install/v3_payload/bin/" + ("native_" if native else "ros_") + kind
    with tempfile.TemporaryDirectory() as tmp, open("/logs/"+name+".log", "x") as log:
        children = []
        try:
            for stage in (1, 0):
                args = [exe, str(stage), "1", str(size), str(hz), env["RMW_IMPLEMENTATION"]]
                children.append(sp.Popen(args, env=env, cwd=tmp, stdout=log, stderr=log))
            deadline = time.monotonic()+30
            for p in children:
                if p.wait(max(0, deadline-time.monotonic())):
                    raise RuntimeError(name)
        finally:
            for p in children:
                if p.poll() is None:
                    p.kill()
                p.wait()
        data = [[list(map(int, line.split())) for line in (Path(tmp)/f"bench_{j}").read_text().splitlines()]
                for j in (0, 1)]
        if any(len(rows) != frames for rows in data):
            raise ValueError(name)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        with open("/logs/cpu.csv", "a") as f:
            csv.writer(f).writerow([name, after.ru_utime-before.ru_utime, after.ru_stime-before.ru_stime])

        def trace(side):
            rows = [list(map(int, line.split())) for line in
                    (Path(tmp)/f"{side}.trace").read_text().splitlines()]
            if side == "alloc":
                return rows
            assert len(rows) == frames, (side, name, len(rows))
            return rows

        txs = trace("tx") if traced else [()] * frames
        rxs = trace("rx") if traced else [()] * frames
        if detail:
            sends, receives = trace("send"), trace("receive")
            if traced:
                allocation, dispatch = trace("alloc"), trace("dispatch")
        with open(f"/logs/{name}.csv", "x") as f:
            writer = csv.writer(f)
            fields = "start borrowed publish done sent admitted arrival shared inline"
            if traced:
                fields += " entry root initialized inserted poll admit signal notified owner waited take taken executor route"
            if detail:
                fields += " policy sending published epoll receiving mapped"
                if traced:
                    fields += " allocating storage control wait_set search selected execute before after owned"
            writer.writerow(fields.split())
            for i, ((tx, rx), a, b) in enumerate(zip(zip(*data), txs, rxs)):
                start, pub = tx[1:3]
                borrowed, done = tx[9:11]
                sent, admitted = rx[11:13]
                end = rx[0]
                same = tx[4] == rx[3]
                inline = tx[4] <= tx[6] < tx[4] + tx[13]
                expected = kind == "scalar" or (arm not in ("base", "stage") and (arm != "skip" or inline))
                policy = 1
                if arm == "alternate":
                    policy = (0,1,2, 1,2,0, 2,0,1, 2,1,0, 1,0,2, 0,2,1)[i % 18]
                    expected = policy == 1 or (policy == 2 and inline)
                assert same == expected and same == (tx[6] == rx[5]), (name, tx, rx)
                assert start <= borrowed <= pub <= done and pub <= end
                if not native:
                    assert pub <= sent <= admitted <= end, (tx, rx)
                if traced:
                    assert start <= a[0] <= a[2] <= a[3] <= borrowed
                    assert b[8] == rx[7] and b[4] > 0, (rx, b)
                    assert sent <= b[1] <= admitted <= b[5] <= b[6] <= b[7] <= end, (rx, b)
                    assert admitted <= b[2] <= b[3]
                more = []
                if detail:
                    _, sending, published = sends[i]
                    wake, receiving, mapped = receives[i]
                    if traced:
                        wake = b[0]
                    assert pub <= sending <= published <= done
                    assert sending <= wake <= receiving <= mapped <= end, (i, wake, receiving, mapped, end)
                    more = [policy, sending, published, wake, receiving, mapped]
                    if traced:
                        # A private string moved into a shared root needs a second loan on publish.
                        roots = [row for row in allocation if start <= row[0] <= sending]
                        assert len(roots) == 1 + (policy == 2 and not inline)
                        alloc, storage, control = roots[0]
                        assert start <= alloc <= storage <= control <= sending
                        assert (pub if policy == 0 else start) <= alloc
                        if policy != 0:
                            assert control <= borrowed
                        if len(roots) == 2:
                            assert pub <= roots[1][0] <= roots[1][2] <= sending
                        assert mapped <= b[1]
                        timeline = [b[5], *dispatch[i][:5], b[6], b[7], *dispatch[i][5:], end]
                        assert timeline == sorted(timeline), (i, timeline)
                        more.extend([*roots[0], *dispatch[i]])
                writer.writerow([start, borrowed, pub, done, sent, admitted, end,
                                 int(same), int(inline), *a, *b, *more])
        print(name, frames, "verified", flush=True)


run("imu", 9)
if arm in ("base", "route", "native", "trace", "stage", "skip", "alternate"):
    for length in (0, 15, 16, 80, 4096):
        run("imu", length)
if arm not in ("stage", "skip", "alternate"):
    run("scalar", 8)
    run("path", 512)
