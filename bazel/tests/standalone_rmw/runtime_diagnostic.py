# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Verify the installed diagnostic against the selected host driver."""
import os
from pathlib import Path
import subprocess
import sys

prefix = Path(os.environ["TEST_SRCDIR"]) / "_main"
script, hook = (prefix / path for path in sys.argv[1:])
binary = prefix / "lib/rmw_agnocast/check_runtime"
driver = Path("/sys/module/agnocast/version").read_text().strip()
if driver != "2.4.1+rmw.2":
    raise SystemExit(f"Pilot 4 requires agnocast 2.4.1+rmw.2, found {driver}")
env = dict(os.environ, LD_LIBRARY_PATH=str(prefix / "lib"), AGNOCAST_HOOK=str(hook))
subprocess.run([sys.executable, script, binary, "ready"], env=env, check=True)
