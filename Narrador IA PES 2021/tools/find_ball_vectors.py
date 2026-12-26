import argparse
import gzip
import json
import struct
from pathlib import Path

import numpy as np


def regions(path):
    with gzip.open(path, "rb") as stream:
        magic, version, pid, timestamp = struct.unpack("<iiiq", stream.read(20))
        if magic != 0x5045534D:
            raise ValueError(f"Snapshot inválido: {path}")
        while True:
            address, length = struct.unpack("<Qi", stream.read(12))
            if address == 0xFFFFFFFFFFFFFFFF:
                return
            yield address, stream.read(length)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("snapshots", nargs=4, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--regions", type=Path)
    args = parser.parse_args()

    streams = [iter(regions(path)) for path in args.snapshots]
    current = [next(stream, None) for stream in streams]
    candidates = []
    compared_regions = 0
    allowed_regions = None
    if args.regions:
        region_rows = json.loads(args.regions.read_text(encoding="utf-8-sig"))
        allowed_regions = {int(row["Base"], 16) for row in region_rows}

    while all(item is not None for item in current):
        addresses = [item[0] for item in current]
        target = max(addresses)
        for index in range(4):
            while current[index] is not None and current[index][0] < target:
                current[index] = next(streams[index], None)
        if not all(item is not None for item in current):
            break
        if len({item[0] for item in current}) != 1:
            continue

        address = current[0][0]
        length = min(len(item[1]) for item in current)
        if allowed_regions is not None and address not in allowed_regions:
            current = [next(stream, None) for stream in streams]
            continue
        arrays = [np.frombuffer(item[1][: length - length % 4], dtype="<f4") for item in current]
        count = min(array.size for array in arrays) - 2
        if count > 0:
            xyz = [np.stack((array[:count], array[1 : count + 1], array[2 : count + 2]), axis=1) for array in arrays]
            plausible = np.ones(count, dtype=bool)
            for value in xyz:
                plausible &= np.isfinite(value).all(axis=1)
                plausible &= np.abs(value[:, 0]) <= 120
                plausible &= (value[:, 1] >= -0.5) & (value[:, 1] <= 5.0)
                plausible &= np.abs(value[:, 2]) <= 120
            plausible_indexes = np.flatnonzero(plausible)
            if plausible_indexes.size:
                selected = [value[plausible_indexes].astype(np.float64) for value in xyz]
                move_ab_selected = np.linalg.norm(selected[1] - selected[0], axis=1)
                move_bc_selected = np.linalg.norm(selected[2] - selected[1], axis=1)
                pause_cd_selected = np.linalg.norm(selected[3] - selected[2], axis=1)
                accepted = (move_ab_selected >= 0.25) & (move_bc_selected >= 0.25) & (pause_cd_selected <= 0.0001)
                accepted_positions = np.flatnonzero(accepted)
            else:
                accepted_positions = np.empty(0, dtype=np.int64)
            for position in accepted_positions:
                index = int(plausible_indexes[position])
                candidates.append(
                    {
                        "address": f"0x{address + int(index) * 4:X}",
                        "A": xyz[0][index].astype(float).round(6).tolist(),
                        "B": xyz[1][index].astype(float).round(6).tolist(),
                        "C": xyz[2][index].astype(float).round(6).tolist(),
                        "moveAB": round(float(move_ab_selected[position]), 6),
                        "moveBC": round(float(move_bc_selected[position]), 6),
                    }
                )
        compared_regions += 1
        current = [next(stream, None) for stream in streams]

    # Prefer vectors whose middle component stays close to ground level.
    candidates.sort(key=lambda item: (max(abs(item[state][1]) for state in "ABC"), -item["moveAB"] - item["moveBC"]))
    report = {
        "compared_regions": compared_regions,
        "candidate_count": len(candidates),
        "candidates": candidates[:5000],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"BALL_VECTOR_SCAN_OK regions={compared_regions} candidates={len(candidates)} output={args.output}")
    for item in candidates[:20]:
        print(item)


if __name__ == "__main__":
    main()
