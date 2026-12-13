# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise ordinary rclcpp nodes including their default services and rosout."""
import os
from pathlib import Path
import re
import signal
import subprocess
import sys

if __name__ == "__main__":
    prefix = Path(os.environ["TEST_SRCDIR"]) / "_main"
    talker, listener, hook = [(prefix / path).resolve(strict=True) for path in sys.argv[1:]]
    env = dict(os.environ, AMENT_PREFIX_PATH=str(prefix), LD_LIBRARY_PATH=str(prefix / "lib"),
               ROS_DOMAIN_ID="74", RMW_IMPLEMENTATION="rmw_agnocast")
    env.pop("LD_PRELOAD", None)
    missing = subprocess.run([talker], env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, timeout=10)
    if missing.returncode == 0 or "Agnocast heap hook is not initialized" not in missing.stdout:
        raise RuntimeError(missing.stdout)
    env["LD_PRELOAD"] = str(hook)
    with subprocess.Popen([talker], env=env) as publisher:
        try:
            received = subprocess.run([listener], env=env, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True, timeout=20, check=True)
            sequences = [int(n) for n in re.findall(r"Received: 'hello from bazel (\d+)'", received.stdout)]
            if len(sequences) != 5 or sequences != sorted(set(sequences)):
                raise RuntimeError(received.stdout)
            maps = Path(f"/proc/{publisher.pid}/maps").read_text()
            if "librmw_agnocast.so" not in maps or "librmw_cyclonedds_cpp.so" in maps:
                raise RuntimeError("Unexpected middleware in the publisher process")
            publisher.send_signal(signal.SIGINT)
            if publisher.wait(timeout=10):
                raise RuntimeError("Publisher failed during shutdown")
        finally:
            if publisher.poll() is None:
                publisher.kill()
