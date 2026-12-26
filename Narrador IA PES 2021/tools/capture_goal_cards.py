from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

from PIL import ImageGrab


GOAL_EVENT_PREFIX = "NARRADOR_EVENT"
GOAL_JSON_MARKER = '"event":"goal"'


def capture_sequence(output_root: Path, seconds: float, interval: float) -> Path:
    folder = output_root / datetime.now().strftime("goal-%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=True)
    metadata: list[dict[str, object]] = []
    deadline = time.monotonic() + seconds
    index = 0

    while time.monotonic() < deadline:
        started = time.perf_counter()
        image = ImageGrab.grab(all_screens=True)
        width, height = image.size
        stamp = datetime.now().isoformat(timespec="milliseconds")
        full_name = f"frame-{index:03d}.jpg"
        image.save(folder / full_name, quality=88, optimize=True)

        # Duas regiões onde os cartões foram observados nos testes.
        top_card = image.crop((0, 0, int(width * 0.52), int(height * 0.34)))
        bottom_card = image.crop(
            (int(width * 0.12), int(height * 0.52), int(width * 0.88), int(height * 0.94))
        )
        top_card.save(folder / f"top-{index:03d}.jpg", quality=92)
        bottom_card.save(folder / f"bottom-{index:03d}.jpg", quality=92)
        metadata.append(
            {"frame": index, "timestamp": stamp, "width": width, "height": height}
        )
        index += 1
        remaining = interval - (time.perf_counter() - started)
        if remaining > 0:
            time.sleep(remaining)

    (folder / "capture.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return folder


def follow(log_path: Path, output: Path, seconds: float, interval: float) -> None:
    print(f"Aguardando próximo gol em: {log_path}", flush=True)
    with log_path.open("r", encoding="utf-8", errors="replace") as stream:
        stream.seek(0, 2)
        event_prefix_seen = False
        while True:
            line = stream.readline()
            if not line:
                time.sleep(0.05)
                continue
            if GOAL_EVENT_PREFIX in line:
                event_prefix_seen = True
            if GOAL_JSON_MARKER in line and (event_prefix_seen or GOAL_EVENT_PREFIX in line):
                folder = capture_sequence(output, seconds, interval)
                print(f"Cartões capturados em: {folder}", flush=True)
                event_prefix_seen = False
            elif line.strip() and GOAL_EVENT_PREFIX not in line and not line.lstrip().startswith("{"):
                event_prefix_seen = False


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seconds", type=float, default=35.0)
    parser.add_argument("--interval", type=float, default=0.5)
    args = parser.parse_args()
    follow(args.log, args.output, args.seconds, args.interval)


if __name__ == "__main__":
    main()
