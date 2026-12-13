# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Preload the allocator into the final interpreter of a rules_python test."""

import os
import sys


if __name__ == "__main__":
    env = os.environ.copy()
    env["LD_PRELOAD"] = env.pop("AGNOCAST_TEST_HEAPHOOK")
    os.execve(sys.executable, [sys.executable, *sys.argv[1:]], env)
