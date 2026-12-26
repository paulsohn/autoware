#!/usr/bin/env python3
"""Repeat the short-string and small-message controls in adjacent opposite-order pairs."""
from pathlib import Path
import os
import shutil
import subprocess

here = Path(__file__).resolve().parent
build = here.parents[2] / "build"
runner = build / "routing-controls"
runner.mkdir()
shutil.copy2(here / "inside", runner)
run = (here / "run").read_text().replace('$here/../../../build', '$here/..')
run = run.replace('routing-$mode-', 'routing-controls-$mode-')
run = run.replace('arms=(base route native previous cyclone zenoh)', 'arms=(base route)')
run = run[:run.index('  # Rotate')] + """  for i in {1..12};do
    if (( i % 2 ));then block "$i" base route
    else block "$i" route base
    fi
  done;;
""" + run[run.index(' *) exit 2;;\nesac'):]
(runner / 'run').write_text(run)
measure = (here / "measure.py").read_text()
measure = measure[:measure.index('run("path",512,50)')] + """run("scalar", 8, 50)
run("imu", 0, 50)
run("path", 512, 50, "Short")
"""
(runner / 'measure.py').write_text(measure)
env = os.environ.copy()
for mode in ("smoke", "measure"):
    log = runner / (mode + ".log")
    with log.open("x") as output:
        subprocess.run(["bash", runner / "run", mode], env=env, stdout=output, check=True)
    directory = log.read_text().splitlines()[0]
    print(directory, flush=True)
    env["SMOKE"] = directory
