# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Send numbered String messages across each direction of a local Cyclone gateway."""
import os
import re
import signal
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryFile

import std_msgs


@contextmanager
def running(command, env, output):
    process = subprocess.Popen(command, env=env, stdout=output, stderr=subprocess.STDOUT)
    try:
        yield
    finally:
        if process.poll() is None:
            process.send_signal(signal.SIGINT)
        try:
            status = process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise
        if status:
            raise RuntimeError(f"{command[0]} exited with {status}")


def check_route(direction, domain, gateway, talker, listener, hook, prefix):
    source = "/gateway_test/input"
    destination = "/gateway_test/output"
    # Supply the deployment-selected interface without importing the test runner's venv into the gateway.
    message_paths = os.pathsep.join(str(Path(part).parent) for part in std_msgs.__path__)
    env = dict(os.environ, AMENT_PREFIX_PATH=str(prefix), LD_LIBRARY_PATH=str(prefix / "lib"),
               ROS_DOMAIN_ID=str(domain), PYTHONPATH=message_paths)
    env.pop("LD_PRELOAD", None)
    env.pop("RMW_AGNOCAST_GATEWAY_CONFIG", None)
    network = dict(env, RMW_IMPLEMENTATION="rmw_cyclonedds_cpp")
    native = dict(env, RMW_IMPLEMENTATION="rmw_agnocast", LD_PRELOAD=str(hook))
    writer, reader = (native, network) if direction == "export" else (network, native)
    route = [gateway, direction, "std_msgs/msg/String", source, destination,
             "--network-rmw", "rmw_cyclonedds_cpp", "--heaphook", hook]
    with TemporaryFile(mode="w+") as log:
        try:
            with running(route, network, log), running(
                [talker, "--ros-args", "-r", f"bazel_smoke:={source}"], writer, log
            ):
                result = subprocess.run(
                    [listener, "--ros-args", "-r", f"bazel_smoke:={destination}"],
                    env=reader, capture_output=True, text=True, timeout=25, check=True,
                )
                values = re.findall(r"Received: 'hello from bazel (\d+)'", result.stderr + result.stdout)
                sequences = list(map(int, values))
                if len(sequences) != 5 or sequences != sorted(set(sequences)):
                    raise RuntimeError(f"{direction} received {sequences}")
        finally:
            log.seek(0)
            output = log.read()
            print(output, flush=True)
        for role, endpoint in (("source", writer), ("destination", reader)):
            if f"ready role={role} rmw={endpoint['RMW_IMPLEMENTATION']}" not in output:
                raise RuntimeError(f"{direction} missing {role} readiness")
        if "exceeded its shutdown timeout" in output or re.search(r"gateway child \d+ exited", output):
            raise RuntimeError(f"{direction} worker shutdown failed")


if __name__ == "__main__":
    prefix = Path(os.environ["TEST_SRCDIR"]) / "_main"
    gateway = prefix / "lib/rmw_agnocast_gateway/topic_gateway"
    talker, listener, hook = [prefix / arg for arg in sys.argv[1:]]
    for direction, domain in (("export", 78), ("import", 79)):
        check_route(direction, domain, gateway, talker, listener, hook, prefix)
