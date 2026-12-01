"""Validate sequencing and accounting across the four paired runs per condition."""
import ast
import csv
import json
from pathlib import Path
import re
import sys

root, label = Path(sys.argv[1]), sys.argv[2]
table = csv.writer(sys.stdout, lineterminator="\n")
table.writerow("trial fault arm local network first_bag second_bag full partial would_block replaced largest_attempt_us largest_send_ms source_cpu_s".split())
for trial in range(1,5):
    for fault in ("recorder","destination"):
        for arm in ("queued","hybrid"):
            case = root / f"{label}-{trial}-{arm}-{fault}"
            data = json.loads((case/"verified.json").read_text())
            local = set(map(int,data["samples"]["local"]))
            network = set(map(int,data["samples"]["network"]))
            assert local == set(range(200)),case
            bags = data["bags"]
            assert set(bags["second"]) == set(range(160,200)),case
            assert set(range(60)).issubset(bags["first"]),case
            assert not set(bags["first"]).difference(range(140)),case
            log = (case/"bridge").read_text()
            src = re.search(r"stats role=source samples=(\d+) bytes=\d+ cpu_s=([\d.]+)",log)
            dst = int(re.search(r"cpp destination samples=(\d+)",log)[1])
            replaced = int(re.search(r"export overwritten=(\d+)",log)[1])
            sends = ast.literal_eval(re.search(r"^socket_writes_ns (.*)$",log,re.M)[1])
            assert dst == len(network) == len(sends) == int(src[1]),case
            assert len(sends) + replaced == 200,case
            counts = [""]*3
            attempt = ""
            if arm == "hybrid":
                fast = re.search(r"fast_send (\d+) (\d+) (\d+) max_attempt_ns (\d+)",log)
                counts = list(map(int,fast.groups()[:3]))
                assert 0 < sum(counts) <= 200
                attempt = round(int(fast[4])/1000,2)
            table.writerow([trial,fault,arm,len(local),len(network),len(bags["first"]),len(bags["second"]),
                            *counts,replaced,attempt,round(max(n for _,n in sends)/1e6,3),src[2]])
