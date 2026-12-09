# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Load the declared GNU unwinder before importing native extension modules."""
import ctypes
from pathlib import Path

from python.runfiles import runfiles


def preload_gnu_unwinder():
    resolver = runfiles.CreateOrRaise()
    path = resolver.Rlocation('python_ml/lib/libgcc_s.so.1')
    if not path:
        raise FileNotFoundError('The declared GNU unwinder is missing from runfiles')
    return ctypes.CDLL(str(Path(path).resolve(strict=True)), mode=ctypes.RTLD_GLOBAL)
