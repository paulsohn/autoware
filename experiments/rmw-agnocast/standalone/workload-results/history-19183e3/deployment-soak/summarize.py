"""Check per-cycle ownership, retention and worker counts from paired KVM logs."""
from pathlib import Path
import csv
import re
import sys

root = Path(sys.argv[1])
runs = [
    ("stockvm-late", 32, False),
    ("stockvm-stock", 64, False),
    ("stockvm-early", 100, False),
    ("deploy-vm-patched", 100, True),
    ("deploy-vm-patched-late", 100, True),
    ("deploy-vm-patched-early", 100, True),
    ("long-vm-long", 1000, True),
]
writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(("run", "cycle", "live_bytes", "live_blocks", "backed_bytes",
                 "free_backed_bytes", "rss_kib", "threads"))
for tag, cycles, patched in runs:
    log = (root / f"deployment-{tag}.log").read_text()
    samples = []
    rss = threads = ""
    for line in log.splitlines():
        if line.startswith("VmRSS:"):
            rss = int(line.split()[1])
        if line.startswith("Threads:"):
            threads = int(line.split()[1])
        if not re.match(r"sample \d+ cycle ", line):
            continue
        _, _, _, index, used, live, _, _, backed, free, _ = line.split()
        index = int(index)
        assert index == len(samples) + 1
        samples.append(int(used))
        if patched:
            assert int(used) == int(live) == 0, line
        else:
            assert int(live) == 529 * index, line
        if index % 10 == 0:
            assert rss and threads
        if index in (1, cycles) or index % 10 == 0:
            writer.writerow((tag, index, used, live, backed, free, rss, threads))
        rss = threads = ""
    assert len(samples) == cycles, tag
    complete = cycles >= 100
    warnings = log.count("Driver lacks deferred publisher history")
    assert warnings == (0 if patched else 1 + int(complete)), tag
    if complete:
        assert f"completed={cycles} samples={cycles * 128}" in log
        assert f"creation_attempts={int(patched)}" in log
        assert "END 0" in log
    else:
        assert f"failed cycle={cycles + 1}" in log and "No buffer space available" in log
        assert "END 3" in log
