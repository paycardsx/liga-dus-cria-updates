import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--zoom", action="store_true")
    args = parser.parse_args()

    project = Path(args.project)
    manifest = json.loads(
        (project / "datasets/pes-ball/manifest.json").read_text(encoding="utf-8-sig")
    )
    labeled = [row for row in manifest if row.get("status") == "labeled_ball"]

    tile_w, tile_h, label_h = (240, 240, 30) if args.zoom else (384, 216, 30)
    cols = 4
    rows = max(1, (len(labeled) + cols - 1) // cols)
    sheet = np.full((rows * (tile_h + label_h), cols * tile_w, 3), 28, np.uint8)

    for index, row in enumerate(labeled):
        image = cv2.imread(str(project / Path(row["image"])))
        if image is None:
            continue
        original_h, original_w = image.shape[:2]
        center_x, center_y = row["ball_center"]
        if args.zoom:
            radius = 48
            x1 = max(0, round(center_x) - radius)
            y1 = max(0, round(center_y) - radius)
            x2 = min(original_w, round(center_x) + radius)
            y2 = min(original_h, round(center_y) + radius)
            crop = image[y1:y2, x1:x2]
            preview = cv2.resize(crop, (tile_w, tile_h), interpolation=cv2.INTER_NEAREST)
            x = round((center_x - x1) * tile_w / max(1, x2 - x1))
            y = round((center_y - y1) * tile_h / max(1, y2 - y1))
            cv2.circle(preview, (x, y), 15, (0, 0, 255), 3)
        else:
            preview = cv2.resize(image, (tile_w, tile_h))
            x = round(center_x * tile_w / original_w)
            y = round(center_y * tile_h / original_h)
            cv2.circle(preview, (x, y), 11, (0, 0, 255), 3)
            cv2.line(preview, (x - 15, y), (x + 15, y), (0, 255, 255), 1)
            cv2.line(preview, (x, y - 15), (x, y + 15), (0, 255, 255), 1)
        row_index, col_index = divmod(index, cols)
        left = col_index * tile_w
        top = row_index * (tile_h + label_h)
        sheet[top : top + tile_h, left : left + tile_w] = preview
        name = Path(row["image"]).stem[-32:]
        cv2.putText(
            sheet,
            f"{index + 1:02d} {name}",
            (left + 5, top + tile_h + 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (240, 240, 240),
            1,
            cv2.LINE_AA,
        )

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output), sheet)
    print(output)


if __name__ == "__main__":
    main()
