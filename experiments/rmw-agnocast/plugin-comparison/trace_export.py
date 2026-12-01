"""Create a timing-only copy of the installed topic gateway for the LaserScan probe."""
from pathlib import Path
import shutil
import sys

installed, destination = map(Path, sys.argv[1:])
destination.mkdir(parents=True, exist_ok=True)
source = installed.read_text()
changes = [
    ("    pending = None\n", "    timings = []\n    stamp = struct.Struct('<iI')\n    pending = None\n"),
    ("        nonlocal pending, dropped, taken\n", "        nonlocal pending, dropped, taken\n        entered = time.monotonic_ns()\n"),
    ("            pending = data\n", "            pending = (data, entered)\n"),
    ("                transmit(data)\n", """                picked = time.monotonic_ns()
                data, entered = data
                transmit(data)
                sent = time.monotonic_ns()
                sec, ns = stamp.unpack_from(data, 4)
                timings.append((sec * 10**9 + ns, entered, picked, sent))
"""),
    ("                    pub.publish(data)\n", """                    received = time.monotonic_ns()
                    pub.publish(data)
                    published = time.monotonic_ns()
                    sec, ns = stamp.unpack_from(data, 4)
                    timings.append((sec * 10**9 + ns, received, published))
"""),
    ("        channel.close()\n        print", "        channel.close()\n        for row in timings:\n            print('trace', role, *row)\n        print"),
]
for old, new in changes:
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one instrumentation site for {old!r}")
    source = source.replace(old, new)
program = destination / "topic_gateway"
program.write_text(source)
program.chmod(0o755)
for module in ("gateway_config.py", "gateway_discovery.py"):
    shutil.copyfile(installed.parent / module, destination / module)
