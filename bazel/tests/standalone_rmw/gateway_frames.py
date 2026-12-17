# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run the upstream gateway frame contract with the product Cyclone runtime."""
import os
from pathlib import Path
import subprocess
import sys

prefix = Path(os.environ["TEST_SRCDIR"]) / "_main"
script, worker = (prefix / path for path in sys.argv[1:])
env = dict(os.environ, GATEWAY_CPP_WORKER=str(worker), AMENT_PREFIX_PATH=str(prefix),
           LD_LIBRARY_PATH=str(prefix / "lib"), RMW_IMPLEMENTATION="rmw_cyclonedds_cpp",
           ROS_AUTOMATIC_DISCOVERY_RANGE="OFF", LD_PRELOAD="")
subprocess.run([sys.executable, script], env=env, check=True)
