#!/usr/bin/env python3
"""Summarize completed KVM controls without treating an intentional failure as a pass."""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def summarize(path):
    console = (path / "console").read_text()
    identity = (path / "inputs.sha256").read_text().splitlines()
    module, = (row.split()[0] for row in identity if row.endswith("live/agnocast.ko"))
    print(f"{path} module={module[:12]}")
    if not (path / "status").exists() or (path / "status").read_text().strip() != "passed":
        for line in console.splitlines():
            if "creating reader" in line or "AGNOCAST_ADD_SUBSCRIBER_CMD failed" in line:
                print(line)
        raise ValueError("guest did not finish successfully")

    runtime = path / "logs/runtime.json"
    if runtime.exists():
        status = json.loads(runtime.read_text())
        results = list(ET.parse(path / "logs/tests.xml").iter("testcase"))
        if not results or any(t.get("status") != "run" or t.find("failure") is not None
                              or t.find("skipped") is not None or t.find("error") is not None
                              for t in results):
            raise ValueError("incomplete or failed RMW tests")
        print(f"RMW {status['status']}, {len(results)} passed")
    reports = sorted((path / "logs/tests/test_results/agnocastlib").glob("*.gtest.xml"))
    if reports:
        cases = [test for report in reports for test in ET.parse(report).iter("testcase")]
        passed = [test for test in cases if test.get("result") == "completed"
                  and test.get("status") == "run" and test.find("failure") is None
                  and test.find("error") is None]
        skipped = [test for test in cases if test.find("skipped") is not None]
        print(f"{len(reports)} executables, {len(passed)} passed, {len(skipped)} skipped")
        if len(reports) != 21 or len(passed) + len(skipped) != len(cases):
            raise ValueError("incomplete or failed tests")
    if "creating reader" in console:
        if "creating reader 16000," not in console:
            raise ValueError("reader churn ended early")
        print("16000 registrations completed")
    if "samples=" in console:
        for mode in ("fixed", "released", "held"):
            rows = re.findall(rf"^{mode} samples=(\d+) buffers=(\d+) shared_kib=(\d+)$",
                              console, re.MULTILINE)
            if [int(row[0]) for row in rows] != [32, 64, 96, 128]:
                raise ValueError(f"incomplete {mode} series")
            growth = int(rows[-1][2]) - int(rows[0][2])
            print(f"{mode} unique={rows[-1][1]} final={rows[-1][2]} KiB "
                  f"growth_32_to_128={growth:+d} KiB")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Pass one or more VM output directories")
    failed = False
    for arg in sys.argv[1:]:
        try:
            summarize(Path(arg))
        except (OSError, ValueError, ET.ParseError) as exc:
            print(f"{arg}: {exc}", file=sys.stderr)
            failed = True
    sys.exit(int(failed))
