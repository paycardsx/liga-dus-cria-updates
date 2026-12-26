import argparse
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--name", default="pes-ball-v2")
    args = parser.parse_args()
    project = args.project.resolve()
    config_dir = project / ".ultralytics"
    config_dir.mkdir(parents=True, exist_ok=True)
    os.environ["YOLO_CONFIG_DIR"] = str(config_dir)

    from ultralytics import YOLO

    local_weights = project.parent / "yolov8n.pt"
    model = YOLO(str(local_weights if local_weights.exists() else "yolov8n.pt"))
    model.train(
        data=str(project / "datasets/pes-ball-yolo/dataset.yaml"),
        epochs=args.epochs,
        imgsz=640,
        batch=4,
        device="cpu",
        workers=0,
        patience=25,
        project=str(project / "artifacts/step-06/training"),
        name=args.name,
        exist_ok=True,
        seed=2021,
        deterministic=True,
        plots=True,
        verbose=True,
    )


if __name__ == "__main__":
    main()
