"""Run a matched Path writer/reader pair and verify its loan addresses."""
import csv
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

probe, hook, mode, prefix = sys.argv[1:]
env = dict(os.environ, LD_PRELOAD=hook)
env.pop("AGNOCAST_FIXED_PROBE", None)
env.pop("AGNOCAST_RMW_DIRECT_WAIT", None)
env.pop("AGNOCAST_RMW_PROBE_NATIVE_ONLY", None)
env.pop("AGNOCAST_RMW_HANDOFF_FILE", None)
env.pop("AGNOCAST_RMW_DIRECT_TRACE", None)
with tempfile.TemporaryDirectory() as directory:
    reader_env = env.copy()
    if prefix_trace := os.environ.get("PATH_TRACE_PREFIX"):
        hooks = Path("build/standalone/path-hooks").resolve()
        reader_env.update(
            LD_PRELOAD=hook + ":" + str(hooks/"path-timing.so"),
            LD_LIBRARY_PATH=str(hooks) + ":" + env["LD_LIBRARY_PATH"],
            PATH_TIMING_FILE=prefix_trace + ".stages",
            PATH_LOAN_TIMES=prefix_trace + ".loans",
            PATH_WAIT_TIMES=prefix_trace + ".waits",
            PATH_POLL_COUNTS=prefix_trace + ".polls",
        )
        if os.environ.get("PATH_PUBLISH_TIMING") == "1":
            env.update(LD_PRELOAD=hook + ":" + str(hooks/"path-publish-timing.so"),
                       PATH_PUBLISH_TIMES=prefix_trace + ".publish")
    native_trace = mode == "native-traced"
    direct_trace = mode == "direct-stages"
    writer_mode = "native" if mode in ("native", "native-traced") else "rmw"
    if mode in ("native-cie", "cyclone", "zenoh"):
        writer_mode = mode
    if native_trace or direct_trace:
        library = Path("build/rmw-agnocast/path-trace-lib").resolve()
        if not (library / "libagnocast.so").is_file():
            raise FileNotFoundError(library / "libagnocast.so")
        reader_env["LD_LIBRARY_PATH"] = str(library) + ":" + env["LD_LIBRARY_PATH"]
    single = mode in ("single", "single-traced")
    if mode in ("rendezvous", "single-traced") or direct_trace:
        reader_env["AGNOCAST_RMW_DIRECT_TRACE"] = str(Path(directory) / "rendezvous")
    if mode == "fixed":
        reader_env["AGNOCAST_FIXED_PROBE"] = "1"
        mode = "direct"
    if mode == "helper-free":
        reader_env["AGNOCAST_RMW_PROBE_NATIVE_ONLY"] = "1"
        mode = "direct"
    if mode in ("direct", "rendezvous") or direct_trace or single:
        reader_env["AGNOCAST_RMW_DIRECT_WAIT"] = "1"
        mode = "rmw-traced" if direct_trace else "rmw"
    if single:
        mode = "single"
    if mode == "traced":
        reader_env["AGNOCAST_RMW_HANDOFF_FILE"] = str(Path(directory) / "handoff")
        mode = "rmw"
    # Spawn with inherited affinity so executor workers start on the requested CPU.
    def spawn(role, child_mode, child_env):
        cpu = os.environ.get(f"PATH_BENCH_{role.upper()}_CPU")
        original = os.sched_getaffinity(0)
        try:
            if cpu and cpu != "free":
                if int(cpu) not in original:
                    raise ValueError(f"CPU {cpu} outside allowed set {original}")
                os.sched_setaffinity(0, {int(cpu)})
            return subprocess.Popen([probe, child_mode, role], cwd=directory, env=child_env)
        finally:
            if cpu and cpu != "free":
                os.sched_setaffinity(0, original)

    if wakeup := os.environ.get("PATH_BENCH_WAKEUP"):
        reader_env["LD_PRELOAD"] = wakeup + ":" + reader_env["LD_PRELOAD"]
    if stack := os.environ.get("PATH_BENCH_STACK"):
        for role, child in (("reader", reader_env), ("writer", env)):
            child["LD_PRELOAD"] = stack + "/hooks.so:" + child["LD_PRELOAD"]
            child["PATH_STACK_LOG"] = str(Path(prefix + "." + role).resolve())
    reader = spawn("reader", mode, reader_env)
    try:
        subject = env.get("BUFFER_BENCHMARK_SUBJECT")
        private_rmw = env.get("PATH_BENCH_EXPECT_RMW")
        if mode == "standalone-cie" and (subject or private_rmw):
            libs = ["rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so",
                    "rclcpp/lib/librclcpp.so"]
            if private_rmw:
                subject = "/"
                libs = [private_rmw]
            expected = {}
            for lib in libs:
                st = (Path("/ws") / subject / lib).stat()
                expected[Path(lib).name] = (os.major(st.st_dev), os.minor(st.st_dev), st.st_ino)
            for _ in range(200):
                mapped = {}
                for line in Path(f"/proc/{reader.pid}/maps").read_text().splitlines():
                    fields = line.split(maxsplit=5)
                    if len(fields) == 6 and (name := Path(fields[5]).name) in expected:
                        major, minor = fields[3].split(":")
                        identity = (int(major, 16), int(minor, 16), int(fields[4]))
                        if identity != expected[name]:
                            raise RuntimeError(f"Unexpected benchmark library: {line}")
                        mapped[name] = identity
                if mapped == expected:
                    print("Verified benchmark libraries:", ", ".join(sorted(mapped)), flush=True)
                    break
                time.sleep(.01)
            else:
                raise RuntimeError(f"Incomplete benchmark library mappings: {mapped}")
        with spawn("writer", writer_mode, env) as writer:
            try:
                if writer.wait(timeout=30):
                    raise RuntimeError(f"writer failed with status {writer.returncode}")
            except BaseException:
                writer.kill()
                raise
        if reader.wait(timeout=5):
            raise RuntimeError("reader failed")
    finally:
        if reader.poll() is None:
            reader.kill()
            reader.wait()

    def records(role):
        lines = (Path(directory) / role).read_text().splitlines()
        return [list(map(int, line.split())) for line in lines]

    tx, rx = records("writer"), records("reader")
    if prefix_trace or stack:
        with open(prefix + ".clocks", "x") as f:
            csv.writer(f, lineterminator="\n").writerows((a[0], b[0], a[1]) for a,b in zip(tx,rx))
    if wakeup or os.environ.get("PATH_TIMING_FILE"):
        with open(prefix + ".endpoints", "x") as f:
            csv.writer(f, lineterminator="\n").writerows((a[0], b[0]) for a, b in zip(tx, rx))
    if len(tx) != 60 or len(rx) != 60:
        raise ValueError("expected 60 delivered frames")
    if hz := env.get("PATH_BENCH_HZ"):
        actual = (len(tx) - 1) * 1e9 / (tx[-1][0] - tx[0][0])
        if abs(actual / int(hz) - 1) > 0.05:
            raise ValueError(f"observed {actual:.2f} Hz for requested {hz} Hz")
        with open(prefix + ".rate", "x") as f:
            print(actual, file=f)
    with open(prefix + ".csv", "x") as f:
        out = csv.writer(f, lineterminator="\n")
        for seq, (a, b) in enumerate(zip(tx, rx)):
            shared = mode not in ("cyclone", "zenoh")
            if (len(a) != 4 or len(b) != 4 or not all(a[1:] + b[1:])
                    or (shared and a[1:] != b[1:]) or b[0] <= a[0]):
                raise ValueError(f"bad loan addresses or timestamps at frame {seq}")
            out.writerow((seq, b[0] - a[0]))

    if native_trace or direct_trace:
        core_rows = records("native-stages")
        if len(core_rows) != len(tx) or len({r[0] for r in core_rows}) != len(core_rows):
            raise ValueError("missing or duplicate native acquisition")
        with open(prefix + "-core.csv", "x") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(("frame", "entry_id", "publish", "wake", "acquired", "callback"))
            for seq, ((entry, address, wake, acquired), a, b) in enumerate(zip(core_rows, tx, rx)):
                if address != a[1] or not a[0] <= wake <= acquired <= b[0]:
                    raise ValueError(f"inconsistent native stages at frame {seq}")
                out.writerow((seq, entry, a[0], wake, acquired, b[0]))

    if "AGNOCAST_RMW_DIRECT_TRACE" in reader_env:
        rows = records("rendezvous")
        if len(rows) != len(tx) or len({row[0] for row in rows}) != len(rows):
            raise ValueError("missing or duplicate direct trace entries")
        with open(prefix + "-stages.csv", "x") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(("frame", "entry_id", "publish", "wake", "interrupted", "acquired",
                          "drained", "helper_return", "synchronized", "ready", "callback"))
            for seq, (a, b, row) in enumerate(zip(tx, rx, rows)):
                if len(row) != 16:
                    raise ValueError(f"frame {seq} did not follow a blocking native wake")
                entry, addr, acquired, _, _, _, _, ready, take, taken, _, wake, interrupted, drained, helper, sync = row
                chain = [a[0], wake, interrupted, acquired, drained, sync, ready, take, taken, b[0]]
                if addr != a[1] or chain != sorted(chain) or not 0 < helper <= sync:
                    raise ValueError(f"inconsistent direct wait at frame {seq}")
                if direct_trace:
                    core_entry, core_address, core_wake, core_loan = core_rows[seq]
                    if (entry, addr) != (core_entry, core_address) or not interrupted <= core_wake <= core_loan <= acquired:
                        raise ValueError(f"direct and native stages disagree at frame {seq}")
                out.writerow((seq, entry, *chain[:5], helper, sync, ready, b[0]))

    if "AGNOCAST_RMW_HANDOFF_FILE" in reader_env:
        rows = records("handoff")
        if len(rows) != len(tx) or len({row[0] for row in rows}) != len(rows):
            raise ValueError("missing or duplicate native entries")
        with open(prefix + "-handoff.csv", "x") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(("frame", "entry_id", "publish_ns", "native_ns", "signal_ns",
                          "signalled_ns", "wait_start_ns", "dds_return_ns", "ready_ns",
                          "take_enter_ns", "taken_ns", "callback_ns", "blocking"))
            for seq, (a, b, row) in enumerate(zip(tx, rx, rows)):
                entry, addr, native, signal, signalled, start, returned, ready, take, taken, blocking = row
                chain = [a[0], native, signal, signalled, ready, take, taken, b[0]]
                if addr != a[1] or chain != sorted(chain) or not 0 < start <= returned <= ready:
                    raise ValueError(f"inconsistent handoff at frame {seq}")
                out.writerow((seq, entry, *chain[:4], start, returned, *chain[4:], blocking))

usage = resource.getrusage(resource.RUSAGE_CHILDREN)
with open(prefix + "-resources.csv", "x") as f:
    out = csv.writer(f, lineterminator="\n")
    out.writerow(("verified_frames", "child_user_s", "child_system_s", "largest_child_maxrss_kib"))
    out.writerow((60, usage.ru_utime, usage.ru_stime, usage.ru_maxrss))
