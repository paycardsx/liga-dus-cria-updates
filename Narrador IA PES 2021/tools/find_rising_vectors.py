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
    parser.add_argument("ground", type=Path)
    parser.add_argument("air", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    streams = [iter(regions(args.ground)), iter(regions(args.air))]
    current = [next(stream, None) for stream in streams]
    found = []
    while all(item is not None for item in current):
        target = max(item[0] for item in current)
        for index in range(2):
            while current[index] is not None and current[index][0] < target:
                current[index] = next(streams[index], None)
        if not all(item is not None for item in current):
            break
        if current[0][0] != current[1][0]:
            continue
        base = current[0][0]
        length = min(len(item[1]) for item in current)
        arrays = [np.frombuffer(item[1][: length - length % 4], dtype="<f4") for item in current]
        count = min(array.size for array in arrays) - 2
        if count > 0:
            vectors = [np.stack((array[:count], array[1:count+1], array[2:count+2]), axis=1) for array in arrays]
            ground, air = vectors
            mask = np.isfinite(ground).all(axis=1) & np.isfinite(air).all(axis=1)
            mask &= (np.abs(ground[:, 0]) <= 120) & (np.abs(ground[:, 2]) <= 120)
            mask &= (np.abs(air[:, 0]) <= 120) & (np.abs(air[:, 2]) <= 120)
            mask &= (ground[:, 1] >= -0.25) & (ground[:, 1] <= 0.35)
            mask &= (air[:, 1] >= 0.5) & (air[:, 1] <= 25)
            indexes = np.flatnonzero(mask)
            if indexes.size:
                distances = np.linalg.norm(air[indexes].astype(np.float64) - ground[indexes].astype(np.float64), axis=1)
                for position in np.flatnonzero((distances >= 0.25) & (distances <= 180)):
                    index = int(indexes[position])
                    found.append({
                        "address": f"0x{base + index * 4:X}",
                        "ground": ground[index].astype(float).round(6).tolist(),
                        "air": air[index].astype(float).round(6).tolist(),
                        "rise": round(float(air[index, 1] - ground[index, 1]), 6),
                        "distance": round(float(distances[position]), 6),
                    })
        current = [next(stream, None) for stream in streams]
    found.sort(key=lambda item: (-item["rise"], item["distance"]))
    report = {"candidate_count": len(found), "candidates": found[:20000]}
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"RISING_SCAN_OK candidates={len(found)} output={args.output}")
    for item in found[:30]:
        print(item)


if __name__ == "__main__":
    main()
