# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise the indexed debug executable's HSV crop and q interaction on X11."""
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from ament_index_python.packages import get_package_prefix
from third_party.graphics_runtime.x11 import X11

X11_LIBRARY = str(Path(sys.argv.pop(1)).resolve())
RED_RESULT = re.compile(r'\[single_image_debug_inference\]: red\s+([0-9.]+)')


class DebugWindow(unittest.TestCase):
    def test_hsv_crop_and_quit(self):
        self.assertTrue(os.environ.get('DISPLAY'), 'This gate requires an authenticated X11 display')
        x11 = X11(X11_LIBRARY)
        try:
            with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryFile(mode='w+') as log:
                image = Path(directory) / 'red.ppm'
                image.write_bytes(b'P6\n640 480\n255\n' + bytes([255, 0, 0]) * (640 * 480))
                executable = Path(get_package_prefix('autoware_traffic_light_classifier')) / 'lib/autoware_traffic_light_classifier/single_image_debug_inference'
                process = subprocess.Popen([str(executable), '--ros-args', '-p', f'image_path:={image}', '-p', 'classifier_type:=0', '-p', 'red_min_h:=0', '-p', 'red_max_h:=5'], stdout=log, stderr=subprocess.STDOUT)

                def output():
                    return os.pread(log.fileno(), os.fstat(log.fileno()).st_size, 0).decode(errors='replace')

                try:
                    deadline = time.monotonic() + 25
                    window = None
                    while time.monotonic() < deadline and not window:
                        self.assertIsNone(process.poll(), output())
                        window = x11.find(x11.root, 'inference image')
                        time.sleep(0.1)
                    self.assertTrue(window, 'Debug window was not shown: ' + output())
                    width, height = x11.size(window)
                    x11.lib.XSetInputFocus(x11.display, window, 1, 0)
                    x11.send(window, 4, width // 3, height // 3, 1)
                    time.sleep(0.1)
                    x11.send(window, 5, 2 * width // 3, 2 * height // 3, 1, state=256)
                    deadline = time.monotonic() + 10
                    while time.monotonic() < deadline and not RED_RESULT.search(output()):
                        self.assertIsNone(process.poll(), output())
                        time.sleep(0.1)
                    match = RED_RESULT.search(output())
                    self.assertIsNotNone(match, output())
                    self.assertGreater(float(match.group(1)), 0.0)
                    self.assertLessEqual(float(match.group(1)), 1.0)
                    keycode = x11.lib.XKeysymToKeycode(x11.display, ord('q'))
                    x11.send(window, 2, width // 2, height // 2, keycode)
                    x11.send(window, 3, width // 2, height // 2, keycode)
                    self.assertEqual(process.wait(timeout=10), 0, output())
                finally:
                    if process.poll() is None:
                        process.send_signal(signal.SIGINT)
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait()
        finally:
            x11.close()


if __name__ == '__main__':
    unittest.main()
