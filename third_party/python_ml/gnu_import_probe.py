# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise ROS-first native plotting and a caught C++ exception with fresh caches."""
import argparse
import io
import json
import os
from pathlib import Path
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--value', required=True, type=int)
args = parser.parse_args()
with tempfile.TemporaryDirectory() as directory:
    cache = Path(directory) / 'matplotlib'
    cache.mkdir()
    os.environ['MPLCONFIGDIR'] = str(cache)
    os.environ['MPLBACKEND'] = 'Agg'
    assert not list(cache.iterdir())
    import rclpy
    from matplotlib import ft2font
    import matplotlib.pyplot as plt

    caught = False
    try:
        ft2font.FT2Font(io.BytesIO(b'not a font'))
    except RuntimeError:
        caught = True
    assert caught, 'The real native font error was not raised'
    figure, axes = plt.subplots()
    axes.plot([0, 1, 2], [2, 0, 1])
    axes.set_title('ROS-first GNU plotting')
    image = io.BytesIO()
    figure.savefig(image, format='png')
    plt.close(figure)
    assert image.getvalue().startswith(b'\x89PNG\r\n\x1a\n')
    print(json.dumps({'value': args.value, 'main': __name__, 'file': Path(__file__).name,
                      'native_exception': caught, 'png_bytes': len(image.getvalue())}))
