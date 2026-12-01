# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Check exact metadata/color/alpha and bounded RGB-to-gray sample comparison."""
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from compare_png import equivalent, read_image, SIGNATURE


def png(path, color, depth, raw, width=1, height=1, gamma=None, level=6):
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    data = SIGNATURE + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, depth, color, 0, 0, 0))
    if gamma is not None:
        data += chunk(b'gAMA', struct.pack('>I', gamma))
    path.write_bytes(data + chunk(b'IDAT', zlib.compress(raw, level)) + chunk(b'IEND', b''))


class Compare(unittest.TestCase):
    def test_filters(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / 'filter.png'
            for raw in (b'\0\x0a\x14\0\x1e\x28', b'\1\x0a\x0a\1\x1e\x0a',
                        b'\2\x0a\x14\2\x14\x14', b'\3\x0a\x0f\3\x19\x0f',
                        b'\4\x0a\x0a\4\x14\x0a'):
                png(p, 0, 8, raw, width=2, height=2)
                self.assertEqual(read_image(p)[2], (10, 20, 30, 40))

    def test_rounding_bounds_color_alpha_and_metadata(self):
        with tempfile.TemporaryDirectory() as root:
            source, current, reference = [Path(root) / name for name in ('source', 'current', 'reference')]
            png(source, 2, 8, b'\0\x10\x20\x30')
            for depth in (8, 16):
                def row(gray, alpha):
                    return b'\0' + (bytes((gray, alpha)) if depth == 8 else struct.pack('>HH', gray, alpha))
                png(reference, 4, depth, row(30, 40))
                png(current, 4, depth, row(31, 40))
                self.assertTrue(equivalent(source, current, reference))
                png(current, 4, depth, row(32, 40))
                self.assertFalse(equivalent(source, current, reference))
                png(current, 4, depth, row(30, 41))
                self.assertFalse(equivalent(source, current, reference))
                png(current, 4, depth, row(30, 40), gamma=100000)
                self.assertFalse(equivalent(source, current, reference))
            png(reference, 2, 8, b'\0\x10\x20\x30')
            png(current, 2, 8, b'\0\x11\x20\x30')
            self.assertFalse(equivalent(source, current, reference))
            png(current, 2, 8, b'\0\x10\x20\x30', level=0)
            self.assertTrue(equivalent(source, current, reference))
            png(source, 0, 8, b'\0\x1e')
            png(reference, 0, 8, b'\0\x1e')
            png(current, 0, 8, b'\0\x1f')
            self.assertFalse(equivalent(source, current, reference))


if __name__ == '__main__':
    unittest.main()
