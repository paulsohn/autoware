"""Extract individual guest and host outcomes, rejecting skipped child failures."""
from collections import Counter
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])

def read(tag):
    raw = (root / f"deployment-{tag}.log").read_text()
    text = re.sub(r"\x1b(?:c|\[[0-9;?]*[A-Za-z])", "", raw).replace("Booting from ROM..", "")
    if tag != "host":
        assert "END 0" in text, tag
    return text.splitlines()

for driver in ("stockvm", "deploy-vm"):
    print(driver)
    probe = read(driver + "-query")
    rows = [line for line in probe if line.startswith("errno=")]
    assert rows == ["errno=5 calls=1 result=1", "errno=4 calls=2 result=0",
                    "errno=25 calls=1 result=0", "errno=22 calls=1 result=0", "errno=0 calls=1 result=0"]
    assert sum("Driver lacks deferred" in line for line in probe) == 1
    print(*rows, sep="\n")
    crash = read(driver + "-crash")
    for role in ("reader", "writer"):
        outcomes = [line for line in crash if line.startswith("PASS " + role)]
        assert outcomes == [f"PASS {role} crash {i}" for i in range(1, 11)]
        print(role, "replacements", len(outcomes))
    for key, total in (("reader_death_bytes=", 10), ("remaining=", 40)):
        counts = Counter(line for line in crash if line.startswith(key))
        assert sum(counts.values()) == total
        for label, count in sorted(counts.items()):
            print(label, "count", count)
        if driver == "deploy-vm":
            assert counts == {key + ("0" if total == 40 else "3552"): total}

for scenario, counts in (("check", {"RESULT": 5}), ("stress", {"RESULT": 7}),
                         ("all", {"CONTRACT": 25, "RECOVERY": 4})):
    print(scenario)
    lines = read("deploy-vm-" + scenario)
    for key, count in counts.items():
        rows = [line for line in lines if line.startswith(key + " ")]
        assert len(rows) == count and all(line.endswith(" 0") for line in rows), rows
        print(*rows, sep="\n")
    if scenario == "stress":
        assert "PASS quick 50" in lines
        print("PASS quick 50")

print("host")
host = read("host")
for expected in ("100% tests passed, 0 tests failed out of 25", "recovered=50",
                 "single shutdowns=50 subscriptions=250", "multi shutdowns=50 subscriptions=250",
                 "events shutdowns=50 subscriptions=250"):
    assert expected in host, expected
    print(expected)
