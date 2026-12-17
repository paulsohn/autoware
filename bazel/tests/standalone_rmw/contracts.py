# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run the upstream serial CTest scenarios with Bazel's declared native inputs."""
import os
from pathlib import Path
import subprocess
import sys

SCENARIOS = {
    "api": ["graph_api"],
    "buffer": ["buffer_roundtrip", "buffer_c_typesupport", "buffer_loan_ipc", "buffer_loan_disabled"],
    "buffer_ipc": ["buffer_ipc", "buffer_pressure"],
    "deadline": ["deadline"],
    "dispatcher": ["dispatcher"],
    "retirement": ["retirement", "retirement_direct"],
    "poll": ["poll_default", "poll_events"],
    "qos_contract": ["topics", "history", "best_available", "lease"],
    "reader_failure": ["background_error", "background_bad_alloc", "direct_error", "direct_bad_alloc", "direct_wait_error", "direct_wait_bad_alloc"],
    "rosout": ["rosout"],
    "service": ["concurrent_clients"],
    "topic": ["topic_copy", "topic_loan", "topic_handoff", "topic_batch", "topic_domain", "topic_long"],
}

if __name__ == "__main__":
    prefix = Path(os.environ["TEST_SRCDIR"]) / "_main"
    hook, plugin, runner, *probes = [(prefix / p).resolve(strict=True) for p in sys.argv[1:]]
    env = dict(os.environ, AGNOCAST_HOOK=str(hook), AMENT_PREFIX_PATH=str(prefix),
               LD_LIBRARY_PATH=str(prefix / "lib"), ROS_DOMAIN_ID="73")
    for probe in probes:
        for case in SCENARIOS[probe.name.removesuffix("_check")]:
            print(case, flush=True)
            subprocess.run([sys.executable, runner, probe, case, plugin.parent],
                           check=True, timeout=50, env=env)
