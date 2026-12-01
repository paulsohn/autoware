# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Observe real ament lookup, software-owned model and argument forwarding."""
import json
import os
from pathlib import Path
import sys

from ament_index_python.packages import get_package_share_directory

generated = Path(os.environ['AUTOWARE_GENERATED_DIR'])
for name in ('rosbag/example.record', 'engines/example.engine'):
    output = generated / name
    output.parent.mkdir(exist_ok=True)
    output.write_text('synthetic storage fixture, not an actual bag or engine\n')

print(json.dumps({
    'resources': {kind: (Path(get_package_share_directory('autoware_demo_' + kind + suffix)) / 'value.txt').read_text()
                  for kind, suffix in [('map', '_asset'), ('calibration', '_asset'), ('ml', '_models')]},
    'arguments': sys.argv[1:],
    'prefixes': os.environ['AMENT_PREFIX_PATH'].split(':'),
    'libraries': os.environ['LD_LIBRARY_PATH'],
    'executable': sys.executable,
    'generated': str(generated),
}))
