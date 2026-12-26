from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("images", nargs="+", type=Path)
    parser.add_argument("--model-dir", type=Path, default=Path("models/yolov4-tiny"))
    parser.add_argument("--output", type=Path, default=Path("artifacts/step-06/yolo-test"))
    args = parser.parse_args()

    net = cv2.dnn.readNet(
        str(args.model_dir / "yolov4-tiny.weights"),
        str(args.model_dir / "yolov4-tiny.cfg"),
        "darknet",
    )
    names = (args.model_dir / "coco.names").read_text(encoding="utf-8").splitlines()
    layers = net.getUnconnectedOutLayersNames()
    args.output.mkdir(parents=True, exist_ok=True)
    report = []

    for path in args.images:
        image = cv2.imread(str(path))
        if image is None:
            raise SystemExit(f"Imagem invalida: {path}")
        h, w = image.shape[:2]
        blob = cv2.dnn.blobFromImage(image, 1 / 255.0, (416, 416), swapRB=True, crop=False)
        net.setInput(blob)
        detections = []
        for output in net.forward(layers):
            for row in output:
                scores = row[5:]
                class_id = int(np.argmax(scores))
                confidence = float(row[4] * scores[class_id])
                if confidence < .035 or class_id not in (0, 32):
                    continue
                cx, cy, bw, bh = row[:4] * np.array([w, h, w, h])
                x, y = int(cx - bw / 2), int(cy - bh / 2)
                detections.append({
                    "class": names[class_id], "confidence": round(confidence, 4),
                    "box": [x, y, int(bw), int(bh)], "center": [round(float(cx), 1), round(float(cy), 1)],
                })
        detections.sort(key=lambda d: d["confidence"], reverse=True)
        annotated = image.copy()
        for item in detections:
            x, y, bw, bh = item["box"]
            color = (0, 0, 255) if item["class"] == "sports ball" else (255, 160, 0)
            cv2.rectangle(annotated, (x, y), (x + bw, y + bh), color, 2)
            cv2.putText(annotated, f'{item["class"]} {item["confidence"]:.2f}',
                        (max(0, x), max(15, y - 5)), cv2.FONT_HERSHEY_SIMPLEX, .45, color, 1)
        out = args.output / f"{path.parent.name}-{path.name}"
        cv2.imwrite(str(out), annotated)
        report.append({"image": str(path), "output": str(out), "detections": detections})

    (args.output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps([{
        "image": Path(r["image"]).name,
        "balls": [d for d in r["detections"] if d["class"] == "sports ball"],
        "people": sum(d["class"] == "person" for d in r["detections"]),
    } for r in report], indent=2))


if __name__ == "__main__":
    main()
