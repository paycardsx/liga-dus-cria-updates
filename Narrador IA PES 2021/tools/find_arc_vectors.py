import argparse
import gzip
import json
import struct
from pathlib import Path

import numpy as np


def regions(path):
    with gzip.open(path, "rb") as stream:
        magic, _, _, _ = struct.unpack("<iiiq", stream.read(20))
        if magic != 0x5045534D:
            raise ValueError("Snapshot inválido")
        while True:
            address, length = struct.unpack("<Qi", stream.read(12))
            if address == 0xFFFFFFFFFFFFFFFF:
                return
            yield address, stream.read(length)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ground_before", type=Path)
    parser.add_argument("air", type=Path)
    parser.add_argument("ground_after", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    streams = [iter(regions(path)) for path in (args.ground_before, args.air, args.ground_after)]
    current = [next(stream, None) for stream in streams]
    found = []
    while all(item is not None for item in current):
        target = max(item[0] for item in current)
        for index in range(3):
            while current[index] is not None and current[index][0] < target:
                current[index] = next(streams[index], None)
        if not all(item is not None for item in current):
            break
        if len({item[0] for item in current}) != 1:
            continue
        base = current[0][0]
        length = min(len(item[1]) for item in current)
        arrays = [np.frombuffer(item[1][:length-length%4], dtype="<f4") for item in current]
        count = min(array.size for array in arrays) - 2
        if count > 0:
            vectors = [np.stack((array[:count], array[1:count+1], array[2:count+2]), axis=1) for array in arrays]
            before, air, after = vectors
            mask = np.isfinite(before).all(axis=1) & np.isfinite(air).all(axis=1) & np.isfinite(after).all(axis=1)
            for value in vectors:
                mask &= (np.abs(value[:, 0]) <= 70) & (np.abs(value[:, 2]) <= 110)
            mask &= (before[:, 1] >= -0.2) & (before[:, 1] <= 0.35)
            mask &= (air[:, 1] >= 0.5) & (air[:, 1] <= 12)
            mask &= (after[:, 1] >= -0.2) & (after[:, 1] <= 0.35)
            indexes = np.flatnonzero(mask)
            for index in indexes:
                rise = float(air[index, 1] - max(before[index, 1], after[index, 1]))
                horizontal_before = float(np.linalg.norm((air[index, [0, 2]] - before[index, [0, 2]]).astype(np.float64)))
                horizontal_after = float(np.linalg.norm((after[index, [0, 2]] - air[index, [0, 2]]).astype(np.float64)))
                if horizontal_before > 150 or horizontal_after > 150:
                    continue
                found.append({
                    "address": f"0x{base + int(index)*4:X}",
                    "groundBefore": before[index].astype(float).round(6).tolist(),
                    "air": air[index].astype(float).round(6).tolist(),
                    "groundAfter": after[index].astype(float).round(6).tolist(),
                    "rise": round(rise, 6),
                    "horizontalBefore": round(horizontal_before, 6),
                    "horizontalAfter": round(horizontal_after, 6),
                })
        current = [next(stream, None) for stream in streams]
    found.sort(key=lambda item: (abs(item["rise"] - 2.5), item["horizontalBefore"] + item["horizontalAfter"]))
    report = {"candidate_count": len(found), "candidates": found[:50000]}
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"ARC_SCAN_OK candidates={len(found)} output={args.output}")
    for item in found[:40]: print(item)


if __name__ == "__main__":
    main()
