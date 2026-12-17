"""Drive independent writer and reader processes with explicit publication barriers."""
import os
from pathlib import Path
import select
import subprocess

if not __debug__:
    raise RuntimeError("This test requires Python assertions")

work = Path("/work")
exe = work / "mapping/install/mapping_audit/bin/mapping_check"


def reply(child):
    if not select.select([child.stdout], [], [], 5)[0]:
        raise TimeoutError(child.args)
    return child.stdout.readline().strip()


def step(child, number):
    print(number, file=child.stdin, flush=True)
    return reply(child)


def run(arm, mode, reader="transport"):
    prefix = work / ("candidate" if arm == "installed" else "mapping/" + arm)
    lib = prefix / "install/agnocastlib/lib"
    env = dict(os.environ, LD_PRELOAD="/hook/libagnocast_heaphook.so",
               LD_LIBRARY_PATH=f"{lib}:" + os.environ["LD_LIBRARY_PATH"])
    binary = exe
    if reader != "transport":
        binary = exe.with_name("rmw_mapping_check")
        env["RMW_IMPLEMENTATION"] = "rmw_agnocast"
        if reader == "direct":
            env["AGNOCAST_RMW_POLL_TOPIC"] = "/map_b"
    children = []

    def start(*args):
        child = subprocess.Popen([binary, *args], env=env, stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, text=True)
        children.append(child)
        assert reply(child) == "ready"
        return child

    print("RUN", reader, arm, mode, flush=True)
    try:
        path = lib / "libagnocast.so"
        writer = "writer" if reader == "transport" else path
        a = start(writer, "/map_a")
        if mode != "mixed":
            b = start(writer, "/map_b")
        r = start(path, mode if reader == "transport" else "reader")
        assert step(a, 1) == "sent" and step(r, 1) == "ok"
        if mode == "mixed":
            # Attach another writer after the first pool is mapped.
            b = start(writer, "/map_a")
            assert step(a, 5) == "sent" and step(b, 6) == "sent"
            assert step(r, 5) == "error"
            for peer in (a, b, r):
                print(0, file=peer.stdin, flush=True)
                assert peer.wait(timeout=5) == 0
            print("PASS", reader, arm, mode, "batch released", flush=True)
            return
        if reader != "transport" and mode == "zero":
            assert step(r, -1) == "armed"
        assert step(b, 2) == "sent"
        if arm == "installed" and mode != "normal":
            assert r.stdin.write("2\n") == 2
            r.stdin.flush()
            assert r.wait(timeout=5) == 1
            print("baseline exited 1", flush=True)
            return
        status = [step(r, 2), step(r, 3)]
        assert step(a, 4) == "sent"
        status.append(step(r, 4))
        expected = ["ok"] * 3
        if mode == "zero":
            expected = ["error", "error", "ok" if arm == "isolate" else "error"]
        assert status == expected, status
        # Check publisher cleanup while all subscriptions are still registered.
        for peer in (a, b, r):
            print(0, file=peer.stdin, flush=True)
            assert peer.wait(timeout=5) == 0
        print("PASS", reader, arm, mode, *status, flush=True)
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.stdin.close()
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.terminate()
                    child.wait(timeout=3)


for arm in ("installed", "stop", "isolate"):
    for mode in ("normal", "one", "zero"):
        run(arm, mode)
    if arm != "installed":
        run(arm, "mixed")
    for reader in ("direct", "background"):
        for mode in ("normal", "zero"):
            run(arm, mode, reader)
