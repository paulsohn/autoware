# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image

with tempfile.TemporaryDirectory(prefix='plot runtime ') as directory:
    output = Path(directory) / 'plot.png'
    environment = dict(os.environ)
    environment['PYTHONHOME'] = sys.base_prefix
    environment['PYTHONPATH'] = os.pathsep.join(str(Path(path).absolute()) for path in sys.path)
    environment['PYTHONNOUSERSITE'] = '1'
    environment['MPLCONFIGDIR'] = str(Path(directory) / 'matplotlib')
    subprocess.run([str(Path(sys.argv[1]).resolve()), str(output)], env=environment,
                   check=True, timeout=30)
    with Image.open(output) as image:
        image.load()
        assert image.width > 100 and image.height > 100
        assert any(low != high for low, high in image.convert('RGB').getextrema())
