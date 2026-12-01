# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Compare legacy PNG++ vectors across libpng encoding/gray-rounding changes."""
from pathlib import Path
import struct
import sys
import zlib

SIGNATURE = b'\x89PNG\r\n\x1a\n'
CHANNELS = {0: 1, 2: 3, 4: 2, 6: 4}


def chunks(path):
    data = Path(path).read_bytes()
    if not data.startswith(SIGNATURE):
        raise ValueError('Not a PNG: ' + str(path))
    offset, result = 8, []
    while offset < len(data):
        size, kind = struct.unpack_from('>I4s', data, offset)
        end = offset + 8 + size
        payload = data[offset + 8:end]
        crc, = struct.unpack_from('>I', data, end)
        if zlib.crc32(kind + payload) != crc:
            raise ValueError('PNG CRC mismatch: ' + str(path))
        result.append((kind, payload))
        offset = end + 4
    if not result or result[0][0] != b'IHDR' or result[-1][0] != b'IEND':
        raise ValueError('Incomplete PNG: ' + str(path))
    return result


def paeth(left, up, corner):
    predictor = left + up - corner
    return min((left, up, corner), key=lambda value: abs(predictor - value))


def read_image(path):
    parts = chunks(path)
    width, height, depth, color, compression, filtering, interlaced = struct.unpack('>IIBBBBB', parts[0][1])
    if depth not in (8, 16) or color not in CHANNELS or compression or filtering or interlaced not in (0, 1):
        raise ValueError('Unsupported output vector format')
    channels = CHANNELS[color]
    bpp = channels * (depth // 8)
    raw = zlib.decompress(b''.join(payload for kind, payload in parts if kind == b'IDAT'))
    pixels = bytearray(width * height * bpp)
    passes = [(0, 0, 1, 1)] if not interlaced else [
        (0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
        (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
    offset = 0
    for x0, y0, dx, dy in passes:
        columns = len(range(x0, width, dx))
        if not columns:
            continue
        previous = bytearray(columns * bpp)
        for y in range(y0, height, dy):
            filter_type = raw[offset]
            offset += 1
            row = bytearray(raw[offset:offset + columns * bpp])
            offset += len(row)
            if len(row) != len(previous) or filter_type > 4:
                raise ValueError('Invalid PNG scanline')
            for i in range(len(row)):
                left, up, corner = row[i - bpp] if i >= bpp else 0, previous[i], previous[i - bpp] if i >= bpp else 0
                predictor = (0, left, up, (left + up) // 2, paeth(left, up, corner))[filter_type]
                row[i] = (row[i] + predictor) & 255
            for column, x in enumerate(range(x0, width, dx)):
                start = (y * width + x) * bpp
                pixels[start:start + bpp] = row[column * bpp:(column + 1) * bpp]
            previous = row
    if offset != len(raw):
        raise ValueError('Unexpected decompressed PNG bytes')
    samples = tuple(pixels) if depth == 8 else struct.unpack('>' + 'H' * (len(pixels) // 2), pixels)
    metadata = [(kind, payload) for kind, payload in parts if kind != b'IDAT']
    return metadata, color, samples


def equivalent(source, actual, expected):
    source_color = struct.unpack('>IIBBBBB', chunks(source)[0][1])[3]
    metadata, color, values = read_image(actual)
    reference_metadata, reference_color, reference = read_image(expected)
    if metadata != reference_metadata or color != reference_color or len(values) != len(reference):
        return False
    # libpng changed RGB-to-gray rounding; permit one output LSB only in that channel.
    gray_conversion = source_color in (2, 3, 6) and color in (0, 4)
    return all(abs(a - b) <= (1 if gray_conversion and i % CHANNELS[color] == 0 else 0)
               for i, (a, b) in enumerate(zip(values, reference)))


if __name__ == '__main__':
    if not equivalent(*sys.argv[1:]):
        print('PNG vector differs beyond encoding/gray-rounding compatibility: ' + sys.argv[2], file=sys.stderr)
        sys.exit(1)
