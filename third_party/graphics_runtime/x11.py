# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Minimal declared-library X11 window and event plumbing for native GUI gates."""
import ctypes as C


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
    def __init__(self, library_path):
        self.lib = C.CDLL(library_path)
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
