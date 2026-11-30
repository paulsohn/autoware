# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image

with tempfile.TemporaryDirectory() as directory:
    output = Path(directory) / 'plot.png'
    subprocess.run([str(Path(sys.argv[1]).resolve()), str(output)], check=True, timeout=30)
    with Image.open(output) as image:
        image.load()
        assert image.width > 100 and image.height > 100
        assert any(low != high for low, high in image.convert('RGB').getextrema())
