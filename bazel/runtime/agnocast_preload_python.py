# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Preload the allocator into the final interpreter of a rules_python process."""

import os
import sys


if __name__ == "__main__":
    env = os.environ.copy()
    env["LD_PRELOAD"] = env.pop("AUTOWARE_AGNOCAST_HEAPHOOK")
    # Descendant rules_python launchers inherit LD_PRELOAD from this interpreter.
    # Remove our one-shot argument while preserving other interpreter options.
    key = "RULES_PYTHON_ADDITIONAL_INTERPRETER_ARGS"
    remaining = env.get(key, "").removeprefix("-m agnocast_preload_python").lstrip()
    if remaining:
        env[key] = remaining
    else:
        env.pop(key, None)
    os.execve(sys.executable, [sys.executable, *sys.argv[1:]], env)
