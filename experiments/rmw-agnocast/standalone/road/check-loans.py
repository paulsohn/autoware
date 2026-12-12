"""Check the separate operator-new probe against the replay index and writable pools."""
import json
from pathlib import Path
import re
import sys

groups = json.loads(Path("build/road/index.json").read_text())["groups"]
pattern = re.compile(r"allocations loan=(\d) large=(\d) calls=(\d+) bytes=(\d+) ns=(\d+) range=(\w+)-(\w+)")


def check(directory, shared):
    count = len(json.loads((directory/"source-times.json").read_text()))
    sizes = [row[2] for group in groups[:count] for row in group]
    assert count and min(sizes) >= 65536
    for process in ("source", "cluster"):
        pools = [tuple(int(n, 16) for n in line.split("-"))
                 for line in (directory/(process+".pools")).read_text().splitlines()]
        rows = pattern.findall((directory/(process+".log")).read_text())
        assert len(rows) == 4
        total = sum(int(row[2]) for row in rows)
        inside = 0
        for loan, large, calls, size, ns, lo, hi in rows:
            if loan == "0":
                continue
            inside += int(calls)
            if int(calls):
                assert any(a <= int(lo, 16) < int(hi, 16) <= b for a, b in pools)
            if shared and process == "source" and large == "1":
                assert (int(calls), int(size)) == (len(sizes), sum(sizes))
                print("Large source requests", calls, "bytes", size, "malloc ns", ns)
        assert (inside > 0) == shared
        print(directory, process, "in-loan calls", inside, "total", total)


check(Path(sys.argv[1]), True)
check(Path(sys.argv[2]), False)
