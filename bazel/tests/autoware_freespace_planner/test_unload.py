# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Parking components must coexist and unload without corrupting SDK globals."""
import _ctypes
import ctypes
from pathlib import Path
import subprocess
import sys
import unittest


if '--child' in sys.argv:
    libraries = [ctypes.CDLL(path, mode=ctypes.RTLD_GLOBAL) for path in sys.argv[2:]]
    for library in reversed(libraries):
        _ctypes.dlclose(library._handle)
else:
    LIBRARIES = [str(Path(path).resolve()) for path in sys.argv[1:]]
    sys.argv[1:] = []

    class UnloadTest(unittest.TestCase):
        def test_parking_components(self):
            for libraries in [LIBRARIES[:1], LIBRARIES[1:], LIBRARIES, list(reversed(LIBRARIES))]:
                with self.subTest(libraries=libraries):
                    result = subprocess.run([sys.executable, __file__, '--child', *libraries],
                                            capture_output=True, text=True, timeout=20)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    if __name__ == '__main__':
        unittest.main()
