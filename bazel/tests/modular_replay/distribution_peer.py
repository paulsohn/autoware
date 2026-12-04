# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run the complete functional replay against the extracted software entrypoint."""
import json
import os
from pathlib import Path
import sys
import unittest

from python.runfiles import runfiles

if not os.environ.get('MODULAR_REPLAY_BUNDLE_LAUNCHER'):
    raise RuntimeError('Set MODULAR_REPLAY_BUNDLE_LAUNCHER to the deployed run_modular')
resources = runfiles.Create()
sys.argv = [sys.argv[0], 'unused', resources.Rlocation('_main/bazel/runtime/replay_cli'),
            resources.Rlocation('official_sensor_replay/metadata.yaml', source_repo=''),
            'unused', 'modular', resources.Rlocation('_main/bazel/tests/modular_replay/scenario.yaml')]

from bazel.tests.modular_replay.test_replay import SensorReplay  # noqa: E402,F401

program = unittest.main(exit=False)
result = program.result
Path(os.environ['TEST_UNDECLARED_OUTPUTS_DIR'], 'replay-result.json').write_text(json.dumps({
    'tests': result.testsRun, 'errors': len(result.errors), 'failures': len(result.failures),
    'skipped': len(result.skipped), 'successful': result.wasSuccessful(),
}) + '\n')
sys.exit(not result.wasSuccessful() or bool(result.skipped))
