"""Fail closed on a mismatched kernel, runtime or application library."""
import errno
import fcntl
import hashlib
import os
from pathlib import Path
import sys
import time

arm = os.environ["BENCH_VARIANT"]
driver = {
    "base": ("34573590EB9B33A337CB03B", "3b2106d7bc492fae22ce97bca1572e4de7d1556b"),
    "candidate": ("497E2D4063FA0B7A9BA6D36", "aa3366d7fd99f0053651cb5c65865b0453ad5e2c"),
}
native = arm == "native"
src, build = driver["base" if native else arm]
here = Path(__file__).resolve().parent
root = here.parent


def check(ok, why):
    if not ok:
        raise RuntimeError(why)


def kernel():
    mod = Path("/sys/module/agnocast")
    actual = (mod/"srcversion").read_text().strip()
    check(actual == src, f"{arm} requires {src}, loaded {actual}")
    check((mod/"notes/.note.gnu.build-id").read_bytes()[16:].hex() == build, "driver build ID")
    with open("/dev/agnocast", "r+b", buffering=0) as dev:
        try:
            capable = fcntl.ioctl(dev, 0xa624) == 0
        except OSError as exc:
            if exc.errno not in (errno.EINVAL, errno.ENOTTY):
                raise
            capable = False
    check(capable == (arm == "candidate"), "unexpected deferred history capability")
    print("DRIVER",arm,src,build,"deferred",int(capable),flush=True)


def manifest():
    expected = {}
    scope_name = arm
    if native:
        road = os.environ["BENCH_TAG"].startswith(("fine", "coarse"))
        scope_name = "road" if road else "fixture"
    for line in (here/"manifest").read_text().splitlines():
        scope,digest,name = line.split()
        if scope not in ("common",scope_name):
            continue
        path = root/name
        check(hashlib.sha256(path.read_bytes()).hexdigest()==digest, f"hash mismatch {name}")
        expected[path.name] = path.stat().st_ino
    check(len(expected)==(4 if native else 5), "incomplete userspace manifest")
    return expected


def observe():
    expected = manifest()
    key = os.environ["BENCH_TAG"]
    target = here/(key+".mapped")
    stop = here/(key+".finished")
    required = set(expected)
    complete = set()
    seen = set()
    while True:
        if not native and not (here/(key+".ready")).exists():
            check(not stop.exists(), "runtime environment was never established")
            time.sleep(.04)
            continue
        for path in Path("/proc").glob("[0-9]*/maps"):
            try:
                lines = path.read_text().splitlines()
            except (OSError,ProcessLookupError):
                continue
            mapped = {}
            for line in lines:
                cols = line.split(maxsplit=5)
                if len(cols)!=6:
                    continue
                name=cols[-1].rsplit("/",1)[-1]
                if name in required or name in ("libuniverse_sync.so","libuniverse_crop.so"):
                    mapped.setdefault(name,set()).add(int(cols[4]))
            if native:
                if "libagnocast_heaphook.so" not in mapped or "libagnocast.so" not in mapped:
                    continue
                # Native launchers can use a package-installed copy of the hook.
                name = "libagnocast_heaphook.so"
                if mapped[name] != {expected[name]}:
                    original = root/"../../migration-guide/packaged-hook-check"/name
                    for line in lines:
                        if line.endswith("/"+name):
                            resolved = Path(line.split(maxsplit=5)[5])
                            check(resolved.read_bytes()==original.read_bytes(), "different installed hook")
                    mapped[name] = {expected[name]}
            elif "librmw_agnocast.so" not in mapped:
                continue
            for name,inodes in mapped.items():
                if name in required:
                    check(inodes=={expected[name]},f"{path} wrong {name} {inodes}")
            if required <= mapped.keys():
                complete.add(path.parent.name)
                seen.update(mapped)
        if stop.exists():
            break
        time.sleep(.20)
    check(len(complete)>=int(os.environ["BENCH_MIN_PROCS"]),f"{key} insufficient mapped processes {complete}")
    if key.startswith(("fine","coarse","nominal","double")):
        check({"libuniverse_sync.so","libuniverse_crop.so"} <= seen, "missing Universe plugins")
    target.write_text(f"{key} {arm} {src} {len(complete)} "+' '.join(sorted(seen))+"\n")


if sys.argv[1]=="observe":
    observe()
else:
    kernel()
    manifest()
