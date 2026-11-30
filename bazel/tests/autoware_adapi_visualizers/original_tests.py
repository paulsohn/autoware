# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
import os
from pathlib import Path

import pytest


if __name__ == '__main__':
    roots = [p for p in Path(os.environ['TEST_SRCDIR']).glob('autoware_adapi_visualizers*')
             if (p / 'test/test_pep257.py').is_file()]
    if len(roots) != 1:
        raise RuntimeError('Expected one declared original visualizer test repository')
    os.chdir(roots[0])
    raise SystemExit(pytest.main(['-q', 'test/test_pep257.py', 'test/test_copyright.py']))
