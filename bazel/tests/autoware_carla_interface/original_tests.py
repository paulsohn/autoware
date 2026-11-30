# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
import sys

import carla
import pytest

if __name__ == "__main__":
    # Require the real native provider before original importorskip guards run.
    assert carla.Client("127.0.0.1", 2000).get_client_version().startswith("0.9.15")
    raise SystemExit(pytest.main(["-q", *sys.argv[1:]]))
