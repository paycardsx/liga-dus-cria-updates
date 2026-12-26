from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

from PIL import ImageChops, ImageGrab, ImageStat


def difference(previous, current) -> float:
    if previous is None:
        return 255.0
    stat = ImageStat.Stat(ImageChops.difference(previous, current).convert("L"))
    return float(stat.mean[0])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--fps", type=float, default=5.0)
    parser.add_argument("--change-threshold", type=float, default=2.0)
    args = parser.parse_args()

    folder = args.output / datetime.now().strftime("corners-%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + args.seconds
    interval = 1.0 / args.fps
    previous_left = previous_right = None
    records: list[dict[str, object]] = []
    index = 0

    print(f"CAPTURA_INICIADA {folder}", flush=True)
    while time.monotonic() < deadline:
        started = time.perf_counter()
        screen = ImageGrab.grab(all_screens=True)
        width, height = screen.size
        # Áreas amplas na calibração inicial; depois serão estreitadas conforme
        # o posicionamento real do HUD usado pelo patch.
        left = screen.crop((0, int(height * 0.70), int(width * 0.46), height))
        right = screen.crop((int(width * 0.54), int(height * 0.70), width, height))
        left_change = difference(previous_left, left)
        right_change = difference(previous_right, right)

        saved = []
        if left_change >= args.change_threshold:
            name = f"left-{index:04d}.jpg"
            left.save(folder / name, quality=92)
            saved.append(name)
        if right_change >= args.change_threshold:
            name = f"right-{index:04d}.jpg"
            right.save(folder / name, quality=92)
            saved.append(name)
        if saved:
            records.append(
                {
                    "frame": index,
                    "timestamp": datetime.now().isoformat(timespec="milliseconds"),
                    "left_change": round(left_change, 3),
                    "right_change": round(right_change, 3),
                    "files": saved,
                }
            )
        previous_left, previous_right = left, right
        index += 1
        remaining = interval - (time.perf_counter() - started)
        if remaining > 0:
            time.sleep(remaining)

    (folder / "capture.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"CAPTURA_CONCLUIDA {folder} quadros_salvos={len(records)}", flush=True)


if __name__ == "__main__":
    main()
