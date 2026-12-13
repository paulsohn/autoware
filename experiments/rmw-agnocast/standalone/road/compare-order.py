"""Explain projection differences between two validated road replays without ROS."""
import argparse
import itertools
import json
from pathlib import Path
import zlib

import numpy as np


def load(run):
    """Remove the per-launch time offset so scans align by original timestamp."""
    data = json.loads((run / "result.json").read_text())
    shift = int((run / "shift").read_text())
    return data["grid"], {int(t) - shift: row for t, row in data["frames"].items()}


def crop(stream, scan):
    """Reconstruct one sensor block using the crop fixture's base-link bounds."""
    _, offset, size, _ = scan
    stream.seek(offset)
    buf = stream.read(size)
    x, y, z = np.ndarray((size // 16, 3), "<f4", buf, strides=(16, 4)).T
    keep = (x > -40) & (x < 65) & (abs(y) < 30) & (z > -2) & (z < 5)
    return np.frombuffer(buf, "V16")[keep].tobytes()


def project(parts, crc, scale):
    """Identify the sensor order by CRC and reproduce drive.py's first point per cell."""
    matches = []
    for order in itertools.permutations(range(3)):
        payload = b"".join(parts[i] for i in order)
        if zlib.crc32(payload) == crc:
            matches.append((order, payload))
    if len(matches) != 1:
        raise ValueError(f"expected one sensor order for CRC {crc}, got {len(matches)}")
    order, payload = matches[0]
    xyz = np.ndarray((len(payload) // 16, 3), "<f4", payload, strides=(16, 4))
    points = xyz[(xyz[:, 2] > .35) & (xyz[:, 2] < 3.) & (abs(xyz[:, 0]) < 30)]
    cells = np.floor(points * scale).astype(np.int32)
    keys, idx = np.unique(cells @ np.array([65536, 256, 1], np.int32), return_index=True)
    return order, keys, points[idx]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("other", type=Path)
    parser.add_argument("--data", type=Path, default=Path("build/road"))
    args = parser.parse_args()
    grid, ref = load(args.reference)
    other_grid, other = load(args.other)
    if grid != other_grid or ref.keys() != other.keys():
        parser.error("select complete runs with the same grid and timestamps")
    groups = json.loads((args.data / "index.json").read_text())["groups"][:len(ref)]
    if {g[2][3] for g in groups} != ref.keys():
        parser.error("recording does not match the replay timestamps")
    scale = {"fine": 4, "coarse": 2}[grid]
    print("Zero-based frames. Sensors 0=left 1=right 2=top.")
    with (args.data / "clouds.bin").open("rb") as stream:
        for i, group in enumerate(groups):
            t = group[2][3]
            a, b = ref[t], other[t]
            if a[2] != b[2]:
                parts = [crop(stream, scan) for scan in group]
                before, keys, p = project(parts, a[2], scale)
                after, other_keys, q = project(parts, b[2], scale)
                if not np.array_equal(keys, other_keys):
                    raise ValueError(f"frame {i} has different occupied cells")
                changed = np.count_nonzero(np.any(p != q, axis=1))
                distance = np.linalg.norm(p - q, axis=1).max(initial=0)
                print(f"{i} order {before} -> {after}, {changed}/{len(p)} points changed, "
                      f"max displacement {distance:.3f} m")
            if a[4] != b[4] or a[6] != b[6]:
                print(f"{i} detections {a[4]} -> {b[4]}, tracks {a[6]} -> {b[6]}")


if __name__ == "__main__":
    main()
