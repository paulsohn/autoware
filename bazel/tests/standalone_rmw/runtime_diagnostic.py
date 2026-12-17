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
expected = os.environ.get("AGNOCAST_EXPECTED_RUNTIME", "ready")
env = dict(os.environ, LD_LIBRARY_PATH=str(prefix / "lib"), AGNOCAST_HOOK=str(hook))
subprocess.run([sys.executable, script, binary, expected], env=env, check=True)
