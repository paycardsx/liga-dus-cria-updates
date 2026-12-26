import argparse
import json
import shutil
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, type=Path)
    args = parser.parse_args()
    project = args.project.resolve()
    source_root = project / "datasets/pes-ball"
    output = project / "datasets/pes-ball-yolo"
    manifest = json.loads((source_root / "manifest.json").read_text(encoding="utf-8-sig"))
    accepted = [row for row in manifest if row.get("status") in {"labeled_ball", "labeled_no_ball"}]

    # Deterministic 80/20 split, interleaved so both captured sequences are represented.
    for index, row in enumerate(accepted):
        split = "val" if index % 5 == 4 else "train"
        image_source = project / Path(row["image"])
        image_target = output / "images" / split / image_source.name
        label_target = output / "labels" / split / f"{image_source.stem}.txt"
        image_target.parent.mkdir(parents=True, exist_ok=True)
        label_target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(image_source, image_target)
        if row["status"] == "labeled_ball":
            label_source = source_root / "labels/to-label" / f"{image_source.stem}.txt"
            shutil.copy2(label_source, label_target)
        else:
            label_target.write_text("", encoding="utf-8")

    yaml = (
        f"path: {output.as_posix()}\n"
        "train: images/train\n"
        "val: images/val\n"
        "names:\n  0: ball\n"
    )
    (output / "dataset.yaml").write_text(yaml, encoding="utf-8")
    train_count = len(list((output / "images/train").glob("*.jpg")))
    val_count = len(list((output / "images/val").glob("*.jpg")))
    print(f"BUILT total={len(accepted)} train={train_count} val={val_count} path={output}")


if __name__ == "__main__":
    main()
