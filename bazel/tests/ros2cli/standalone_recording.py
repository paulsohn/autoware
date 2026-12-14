# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Record an ordinary ROS publisher with the ROS CLI and verify persisted CDR."""
from contextlib import contextmanager
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import time

from rclpy.serialization import deserialize_message
from std_msgs.msg import String


@contextmanager
def running(command, log, env):
    with log.open("w") as output:
        process = subprocess.Popen(command, env=env, stdout=output, stderr=subprocess.STDOUT)
        try:
            yield process
        finally:
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
            try:
                status = process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                raise
            if status:
                raise RuntimeError(f"{command} exited with {status}: {log.read_text()}")


def samples(bag):
    for database in bag.glob("*.db3"):
        with sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True) as connection:
            if connection.execute("SELECT 1 FROM sqlite_master WHERE name='messages'").fetchone():
                return connection.execute(
                    "SELECT data FROM messages JOIN topics ON topics.id = messages.topic_id "
                    "WHERE topics.name='/bazel_smoke' ORDER BY messages.id"
                ).fetchall()
    return []


if __name__ == "__main__":
    cli, talker, runner = [Path(p).absolute() for p in sys.argv[1:]]
    logs = Path(os.environ["TEST_UNDECLARED_OUTPUTS_DIR"])
    bag = Path(os.environ["TEST_TMPDIR"]) / "recording"
    ros2 = [runner, "--python", cli]
    # Each child runner preloads the allocator into its own final executable.
    child_env = os.environ.copy()
    child_env.pop("LD_PRELOAD", None)
    with running([runner, talker], logs / "talker.log", child_env), running(
        [*ros2, "bag", "record", "-s", "sqlite3", "-o", bag, "--max-cache-size", "0",
         "--topics", "/bazel_smoke"], logs / "recorder.log", child_env
    ) as recorder:
        output = subprocess.check_output(
            [*ros2, "topic", "echo", "/bazel_smoke", "std_msgs/msg/String", "--once", "--no-daemon"],
            text=True, timeout=30, env=child_env,
        )
        if "hello from bazel" not in output:
            raise AssertionError(output)
        parameters = subprocess.check_output(
            [*ros2, "service", "call", "/bazel_smoke_talker/get_parameters",
             "rcl_interfaces/srv/GetParameters", "{names: [use_sim_time]}"],
            text=True, timeout=30, env=child_env,
        )
        if "bool_value=False" not in parameters or "type=1," not in parameters:
            raise AssertionError(parameters)
        deadline = time.monotonic() + 30
        while len(samples(bag)) < 3:
            if recorder.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError((logs / "recorder.log").read_text())
            time.sleep(0.2)
    if not (bag / "metadata.yaml").is_file():
        raise RuntimeError("Recorder did not finalize metadata")
    values = [deserialize_message(data, String).data for data, in samples(bag)]
    numbers = [int(value.removeprefix("hello from bazel ")) for value in values]
    if len(numbers) < 3 or numbers != sorted(set(numbers)):
        raise AssertionError(values)
    print(f"Read {len(numbers)} distinct, ordered String messages from the finalized bag")
