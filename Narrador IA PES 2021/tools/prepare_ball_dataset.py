from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import cv2


def is_live(frame) -> bool:
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    grass = cv2.inRange(hsv, (30, 45, 35), (85, 255, 255))
    return cv2.countNonZero(grass) / grass.size > 0.30


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("artifacts/step-04"))
    parser.add_argument("--output", type=Path, default=Path("datasets/pes-ball"))
    parser.add_argument("--per-sequence", type=int, default=18)
    args = parser.parse_args()

    sequences = [
        "passe-curto-2t-*", "bola-enfiada-*", "cruzamento-lateral-*",
        "chute-f8b-*", "jogada-gol-f8-*", "assistencia-f8-*",
    ]
    folders = []
    for pattern in sequences:
        matches = sorted(args.source.glob(pattern))
        if matches:
            folders.append(matches[-1])

    images = args.output / "images" / "to-label"
    labels = args.output / "labels" / "to-label"
    images.mkdir(parents=True, exist_ok=True)
    labels.mkdir(parents=True, exist_ok=True)
    manifest = []

    for folder in folders:
        candidates = []
        for path in sorted(folder.glob("frame-*.jpg")):
            frame = cv2.imread(str(path))
            if frame is not None and is_live(frame):
                candidates.append(path)
        if not candidates:
            continue
        count = min(args.per_sequence, len(candidates))
        indexes = sorted({round(i * (len(candidates) - 1) / max(1, count - 1)) for i in range(count)})
        for index in indexes:
            source = candidates[index]
            name = f"{folder.name}__{source.name}"
            target = images / name
            shutil.copy2(source, target)
            (labels / f"{target.stem}.txt").touch()
            manifest.append({"image": str(target), "source": str(source), "status": "to_label"})

    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (args.output / "dataset.yaml").write_text(
        "path: .\ntrain: images/train\nval: images/val\nnames:\n  0: ball\n",
        encoding="utf-8",
    )
    print(json.dumps({"sequences": len(folders), "images_to_label": len(manifest)}, indent=2))


if __name__ == "__main__":
    main()
