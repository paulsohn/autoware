# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise the indexed debug executable's HSV crop and q interaction on X11."""
import ctypes as C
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

X11_LIBRARY = str(Path(sys.argv.pop(1)).resolve())
RED_RESULT = re.compile(r'\[single_image_debug_inference\]: red\s+([0-9.]+)')


class InputEvent(C.Structure):
    _fields_ = [
        ('type', C.c_int), ('serial', C.c_ulong), ('send_event', C.c_int),
        ('display', C.c_void_p), ('window', C.c_ulong), ('root', C.c_ulong),
        ('subwindow', C.c_ulong), ('time', C.c_ulong), ('x', C.c_int),
        ('y', C.c_int), ('x_root', C.c_int), ('y_root', C.c_int),
        ('state', C.c_uint), ('detail', C.c_uint), ('same_screen', C.c_int),
    ]


class Event(C.Union):
    _fields_ = [('input', InputEvent), ('pad', C.c_long * 24)]


class X11:
    def __init__(self):
        self.lib = C.CDLL(X11_LIBRARY)
        api = {
            'XOpenDisplay': (C.c_void_p, [C.c_char_p]),
            'XDefaultRootWindow': (C.c_ulong, [C.c_void_p]),
            'XCloseDisplay': (C.c_int, [C.c_void_p]),
            'XQueryTree': (C.c_int, [C.c_void_p, C.c_ulong, C.POINTER(C.c_ulong), C.POINTER(C.c_ulong), C.POINTER(C.POINTER(C.c_ulong)), C.POINTER(C.c_uint)]),
            'XFetchName': (C.c_int, [C.c_void_p, C.c_ulong, C.POINTER(C.c_void_p)]),
            'XFree': (C.c_int, [C.c_void_p]),
            'XGetGeometry': (C.c_int, [C.c_void_p, C.c_ulong, C.POINTER(C.c_ulong), C.POINTER(C.c_int), C.POINTER(C.c_int), C.POINTER(C.c_uint), C.POINTER(C.c_uint), C.POINTER(C.c_uint), C.POINTER(C.c_uint)]),
            'XTranslateCoordinates': (C.c_int, [C.c_void_p, C.c_ulong, C.c_ulong, C.c_int, C.c_int, C.POINTER(C.c_int), C.POINTER(C.c_int), C.POINTER(C.c_ulong)]),
            'XSendEvent': (C.c_int, [C.c_void_p, C.c_ulong, C.c_int, C.c_long, C.POINTER(Event)]),
            'XFlush': (C.c_int, [C.c_void_p]),
            'XKeysymToKeycode': (C.c_uint, [C.c_void_p, C.c_ulong]),
            'XSetInputFocus': (C.c_int, [C.c_void_p, C.c_ulong, C.c_int, C.c_ulong]),
        }
        for name, (result, args) in api.items():
            function = getattr(self.lib, name)
            function.restype, function.argtypes = result, args
        self.display = self.lib.XOpenDisplay(None)
        if not self.display:
            raise RuntimeError('Cannot open authenticated X11 DISPLAY')
        self.root = self.lib.XDefaultRootWindow(self.display)

    def children(self, window):
        root, parent, count = C.c_ulong(), C.c_ulong(), C.c_uint()
        children = C.POINTER(C.c_ulong)()
        if not self.lib.XQueryTree(self.display, window, C.byref(root), C.byref(parent), C.byref(children), C.byref(count)):
            return []
        try:
            return list(children[:count.value])
        finally:
            if children:
                self.lib.XFree(children)

    def find(self, window, name):
        title = C.c_void_p()
        if self.lib.XFetchName(self.display, window, C.byref(title)) and title.value:
            try:
                if C.string_at(title.value).decode(errors='replace') == name:
                    return window
            finally:
                self.lib.XFree(title)
        for child in self.children(window):
            match = self.find(child, name)
            if match:
                return match
        return None

    def size(self, window):
        root, x, y = C.c_ulong(), C.c_int(), C.c_int()
        width, height, border, depth = C.c_uint(), C.c_uint(), C.c_uint(), C.c_uint()
        if not self.lib.XGetGeometry(self.display, window, C.byref(root), C.byref(x), C.byref(y), C.byref(width), C.byref(height), C.byref(border), C.byref(depth)):
            raise RuntimeError('Cannot obtain debug window dimensions')
        return width.value, height.value

    def send(self, window, event_type, x, y, detail, state=0):
        # Route through the deepest mapped child at the image point, as real X input does.
        while True:
            tx, ty, child = C.c_int(), C.c_int(), C.c_ulong()
            self.lib.XTranslateCoordinates(self.display, window, window, x, y, C.byref(tx), C.byref(ty), C.byref(child))
            if not child.value:
                break
            self.lib.XTranslateCoordinates(self.display, window, child.value, x, y, C.byref(tx), C.byref(ty), C.byref(C.c_ulong()))
            window, x, y = child.value, tx.value, ty.value
        rx, ry, child = C.c_int(), C.c_int(), C.c_ulong()
        self.lib.XTranslateCoordinates(self.display, window, self.root, x, y, C.byref(rx), C.byref(ry), C.byref(child))
        event = Event()
        event.input = InputEvent(event_type, 0, 1, self.display, window, self.root, 0, 0, x, y, rx.value, ry.value, state, detail, 1)
        mask = {2: 1, 3: 2, 4: 4, 5: 8}[event_type]
        if not self.lib.XSendEvent(self.display, window, True, mask, C.byref(event)):
            raise RuntimeError('XSendEvent failed')
        self.lib.XFlush(self.display)

    def close(self):
        self.lib.XCloseDisplay(self.display)


class DebugWindow(unittest.TestCase):
    def test_hsv_crop_and_quit(self):
        self.assertTrue(os.environ.get('DISPLAY'), 'This gate requires an authenticated X11 display')
        x11 = X11()
        try:
            with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryFile(mode='w+') as log:
                image = Path(directory) / 'red.ppm'
                image.write_bytes(b'P6\n640 480\n255\n' + bytes([255, 0, 0]) * (640 * 480))
                executable = Path(get_package_prefix('autoware_traffic_light_classifier')) / 'lib/autoware_traffic_light_classifier/single_image_debug_inference'
                process = subprocess.Popen([str(executable), '--ros-args', '-p', f'image_path:={image}', '-p', 'classifier_type:=0', '-p', 'red_min_h:=0', '-p', 'red_max_h:=5'], stdout=log, stderr=subprocess.STDOUT)

                def output():
                    log.seek(0)
                    return log.read()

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
