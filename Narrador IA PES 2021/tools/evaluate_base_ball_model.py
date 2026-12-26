import argparse
import json
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--weights", required=True, type=Path)
    args = parser.parse_args()
    project = args.project.resolve()
    config = project / ".ultralytics"
    config.mkdir(parents=True, exist_ok=True)
    os.environ["YOLO_CONFIG_DIR"] = str(config)

    from ultralytics import YOLO

    rows = json.loads((project / "datasets/pes-ball/manifest.json").read_text(encoding="utf-8-sig"))
    rows = [row for row in rows if row.get("status") == "labeled_ball"]
    paths = [str(project / Path(row["image"])) for row in rows]
    model = YOLO(str(args.weights.resolve()))
    results = model.predict(paths, imgsz=960, conf=0.001, classes=[32], device="cpu", verbose=False)
    report = []
    for row, result in zip(rows, results):
        truth_x, truth_y = row["ball_center"]
        candidates = []
        for box in result.boxes:
            x1, y1, x2, y2 = map(float, box.xyxy[0].tolist())
            center_x, center_y = (x1 + x2) / 2, (y1 + y2) / 2
            distance = ((center_x - truth_x) ** 2 + (center_y - truth_y) ** 2) ** 0.5
            candidates.append({"confidence": float(box.conf[0]), "distance": distance})
        candidates.sort(key=lambda item: item["distance"])
        report.append({"image": row["image"], "nearest": candidates[:3]})
    output = project / "artifacts/step-06/base-yolov8-evaluation.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    close = sum(bool(item["nearest"] and item["nearest"][0]["distance"] <= 20) for item in report)
    any_detection = sum(bool(item["nearest"]) for item in report)
    print(f"EVALUATED images={len(report)} detections={any_detection} within_20px={close} report={output}")


if __name__ == "__main__":
    main()
