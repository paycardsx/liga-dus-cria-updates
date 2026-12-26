from __future__ import annotations

import argparse
import ctypes
import json
import os
from pathlib import Path

import cv2


WINDOW = "Marcar bola do PES"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=Path("datasets/pes-ball"))
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--reset-ball-labels", action="store_true")
    parser.add_argument("--repair-header-offset", action="store_true")
    parser.add_argument("--adjust-y", type=float)
    parser.add_argument("--weights", type=Path)
    parser.add_argument("--reset-from-index", type=int)
    args = parser.parse_args()

    manifest_path = args.dataset / "manifest.json"
    project_root = args.dataset.parents[1]
    # PowerShell may save JSON with a UTF-8 BOM. utf-8-sig accepts both forms.
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if args.reset_from_index is not None:
        reset = 0
        for index, item in enumerate(manifest):
            if index < args.reset_from_index or item.get("status") == "to_label":
                continue
            image_path = Path(item["image"])
            label_path = args.dataset / "labels" / "to-label" / f"{image_path.stem}.txt"
            label_path.unlink(missing_ok=True)
            item["status"] = "to_label"
            item.pop("ball_center", None)
            reset += 1
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"RESET_FROM index={args.reset_from_index} imagens={reset}")
        return

    if args.adjust_y is not None:
        adjusted = 0
        for item in manifest:
            if item.get("status") != "labeled_ball" or "ball_center" not in item:
                continue
            path = project_root / Path(item["image"])
            image = cv2.imread(str(path))
            if image is None:
                continue
            h, w = image.shape[:2]
            center_x, center_y = item["ball_center"]
            center_y = max(0.0, min(h - 0.1, center_y + args.adjust_y))
            item["ball_center"] = [round(center_x, 1), round(center_y, 1)]
            box = max(8, round(min(w, h) * .018))
            label = f"0 {center_x / w:.6f} {center_y / h:.6f} {box / w:.6f} {box / h:.6f}\n"
            label_path = args.dataset / "labels" / "to-label" / f"{path.stem}.txt"
            label_path.write_text(label, encoding="utf-8")
            adjusted += 1
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"ADJUSTED marcacoes={adjusted} y={args.adjust_y}")
        return

    if args.repair_header_offset:
        repaired = 0
        for item in manifest:
            if item.get("status") != "labeled_ball" or "ball_center" not in item:
                continue
            path = project_root / Path(item["image"])
            image = cv2.imread(str(path))
            if image is None:
                continue
            h, w = image.shape[:2]
            scale = min(960 / w, 540 / h)
            center_x, center_y = item["ball_center"]
            center_y = min(h - 0.1, center_y + 52 / scale)
            item["ball_center"] = [round(center_x, 1), round(center_y, 1)]
            box = max(8, round(min(w, h) * .018))
            label = f"0 {center_x / w:.6f} {center_y / h:.6f} {box / w:.6f} {box / h:.6f}\n"
            label_path = args.dataset / "labels" / "to-label" / f"{path.stem}.txt"
            label_path.parent.mkdir(parents=True, exist_ok=True)
            label_path.write_text(label, encoding="utf-8")
            repaired += 1
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"REPAIRED marcacoes_com_bola={repaired}")
        return

    if args.reset_ball_labels:
        reset = 0
        for item in manifest:
            if item.get("status") != "labeled_ball":
                continue
            path = project_root / Path(item["image"])
            label_path = args.dataset / "labels" / "to-label" / f"{path.stem}.txt"
            label_path.unlink(missing_ok=True)
            item["status"] = "to_label"
            item.pop("ball_center", None)
            reset += 1
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"RESET marcacoes_com_bola={reset}")
        return

    pending = [item for item in manifest if item.get("status") == "to_label"][: args.limit]
    if not pending:
        print("Nenhuma imagem pendente.")
        return

    # Without DPI awareness, Windows display scaling (for example 150%) makes
    # OpenCV report mouse positions in a different coordinate system.
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    model = None
    if args.weights:
        os.environ.setdefault("YOLO_CONFIG_DIR", str(args.dataset.parents[1] / ".ultralytics"))
        from ultralytics import YOLO
        model = YOLO(str(args.weights.resolve()))

    cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
    state = {"click": None}

    def mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            state["click"] = (x, y)

    cv2.setMouseCallback(WINDOW, mouse)
    completed = 0
    for order, item in enumerate(pending, start=1):
        path = project_root / Path(item["image"])
        image = cv2.imread(str(path))
        if image is None:
            item["status"] = "invalid"
            continue
        h, w = image.shape[:2]
        scale = min(960 / w, 540 / h)
        shown = cv2.resize(image, (round(w * scale), round(h * scale)))
        state["click"] = None
        if model is not None:
            result = model.predict(image, imgsz=960, conf=.001, classes=[32], device="cpu", verbose=False)[0]
            suggestions = []
            for box in result.boxes:
                x1, y1, x2, y2 = map(float, box.xyxy[0].tolist())
                center_x, center_y = (x1 + x2) / 2, (y1 + y2) / 2
                width, height = x2 - x1, y2 - y1
                confidence = float(box.conf[0])
                if center_y > 35 and width < 60 and height < 60:
                    suggestions.append((confidence, center_x, center_y))
            if suggestions:
                _, suggestion_x, suggestion_y = max(suggestions)
                state["click"] = (round(suggestion_x * scale), round(suggestion_y * scale))
        while True:
            canvas = shown.copy()
            cv2.rectangle(canvas, (0, 0), (canvas.shape[1], 42), (18, 38, 61), -1)
            cv2.putText(canvas, f"{order}/{len(pending)} ENTER confirma | clique corrige | N sem bola | Q sair",
                        (12, 28), cv2.FONT_HERSHEY_SIMPLEX, .58, (255, 255, 255), 1, cv2.LINE_AA)
            if state["click"]:
                cv2.circle(canvas, state["click"], 11, (0, 0, 255), 2)
            cv2.imshow(WINDOW, canvas)
            key = cv2.waitKey(30) & 0xFF
            if key in (13, 10) and state["click"]:
                x, y = state["click"]
                original_x, original_y = x / scale, y / scale
                if not (0 <= original_x < w and 0 <= original_y < h):
                    state["click"] = None
                    continue
                box = max(8, round(min(w, h) * .018))
                label = f"0 {original_x / w:.6f} {original_y / h:.6f} {box / w:.6f} {box / h:.6f}\n"
                label_path = args.dataset / "labels" / "to-label" / f"{path.stem}.txt"
                label_path.write_text(label, encoding="utf-8")
                item["status"] = "labeled_ball"
                item["ball_center"] = [round(original_x, 1), round(original_y, 1)]
                completed += 1
                break
            if key in (8, 127):
                state["click"] = None
            if key in (ord("n"), ord("N")):
                item["status"] = "labeled_no_ball"
                completed += 1
                break
            if key in (ord("q"), ord("Q"), 27):
                manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
                cv2.destroyAllWindows()
                print(f"SALVO marcadas={completed}")
                return

    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    cv2.destroyAllWindows()
    print(f"CONCLUIDO marcadas={completed}")


if __name__ == "__main__":
    main()
