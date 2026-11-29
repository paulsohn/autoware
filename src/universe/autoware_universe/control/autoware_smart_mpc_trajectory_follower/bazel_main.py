# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Select the declared native runtime before importing the original ROS node."""
from python_ml_runtime import preload_gnu_unwinder

_unwinder = preload_gnu_unwinder()

from pympc_trajectory_follower import main  # noqa: E402

if __name__ == '__main__':
    main()
