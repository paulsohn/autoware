# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise the indexed dilemma-zone tool against actual planning configuration."""
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

os.environ['MPLBACKEND'] = 'Agg'
os.environ.setdefault('MPLCONFIGDIR', os.environ.get('TEST_TMPDIR', '/tmp'))
from ament_index_python.packages import get_package_share_directory  # noqa: E402
from PIL import Image  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

SOURCE = Path(sys.argv.pop(1)).resolve()
spec = importlib.util.spec_from_file_location('dilemma_zone_plotter', SOURCE)
plotter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plotter)
PACKAGE = 'autoware_behavior_velocity_traffic_light_module'


def command():
    share = Path(get_package_share_directory(PACKAGE))
    return str(share.parents[1] / 'lib' / PACKAGE / 'dilemma_zone_plotter.py')


def environment(work):
    env = dict(os.environ)
    env['LD_LIBRARY_PATH'] = os.pathsep.join(str(Path(p).resolve())
        for p in env.get('LD_LIBRARY_PATH', '').split(os.pathsep) if p)
    env['MPLCONFIGDIR'] = str(Path(work) / 'matplotlib')
    return env


class DilemmaZonePlotter(unittest.TestCase):
    def test_installed_command_help(self):
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run([command(), '--help'], cwd=work, env=environment(work),
                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('--vel', result.stdout)

    def test_installed_command_uses_indexed_parameters(self):
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run([command(), '--vel', '10'], cwd=work, env=environment(work),
                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn('Traceback', result.stderr)

    def test_plotted_distances_regions_and_cursor(self):
        params = plotter.get_params_from_yaml()
        yellow, acceleration, response_delay = params
        self.assertGreater(yellow, 0)
        self.assertLess(acceleration, 0)
        self.assertGreaterEqual(response_delay, 0)
        try:
            plotter.plot(10.0, params)
            figure = plt.gcf()
            axes = figure.axes[0]
            velocity = np.linspace(0, 10, 100)
            np.testing.assert_allclose(axes.lines[0].get_xdata(), yellow * velocity)
            np.testing.assert_allclose(axes.lines[0].get_ydata(), velocity)
            np.testing.assert_allclose(axes.lines[1].get_xdata(),
                response_delay * velocity - velocity**2 / (2 * acceleration))
            self.assertGreaterEqual(len(axes.collections), 4)
            callbacks = [reference() for reference in
                figure.canvas.callbacks.callbacks['motion_notify_event'].values()]
            callback = next(function for function in callbacks
                if getattr(function, '__name__', '') == 'on_mouse_move')
            callback(SimpleNamespace(inaxes=axes, xdata=3.0, ydata=2.0))
            np.testing.assert_allclose(axes.lines[2].get_ydata(), [2.0, 2.0])
            np.testing.assert_allclose(axes.lines[3].get_xdata(), [3.0, 3.0])
            image = io.BytesIO()
            figure.savefig(image, format='png')
            image.seek(0)
            with Image.open(image) as rendered:
                self.assertGreater(rendered.width, 100)
                self.assertTrue(any(hi > lo for lo, hi in rendered.convert('RGB').getextrema()))
        finally:
            plt.close('all')


if __name__ == '__main__':
    unittest.main()
