# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Reproduce the tiny committed ONNX fixture using the protobuf wire format."""
from pathlib import Path
import struct
import sys


def varint(value):
    result = bytearray()
    while value > 127:
        result.append((value & 127) | 128)
        value >>= 7
    result.append(value)
    return bytes(result)


def integer(field, value):
    return varint(field * 8) + varint(value)


def message(field, value):
    if isinstance(value, str):
        value = value.encode()
    return varint(field * 8 + 2) + varint(len(value)) + value


def tensor_info(name, dimensions):
    shape = b"".join(message(1, integer(1, size)) for size in dimensions)
    tensor_type = integer(1, 1) + message(2, shape)
    return message(1, name) + message(2, message(1, tensor_type))


weight = (integer(1, 2) + integer(1, 2) + integer(2, 1) + message(8, "W")
          + message(9, struct.pack("<4f", 1, 2, 3, 4)))
node = (message(1, "X") + message(1, "W") + message(2, "Y")
        + message(3, "matmul") + message(4, "MatMul"))
graph = (message(1, node) + message(2, "sdk_provider_gate") + message(5, weight)
         + message(11, tensor_info("X", [1, 2])) + message(12, tensor_info("Y", [1, 2])))
model = (integer(1, 9) + message(2, "autoware-bazel-sdk-test")
         + message(7, graph) + message(8, integer(2, 17)))
output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("matmul.onnx")
output.write_bytes(model)
