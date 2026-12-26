from __future__ import annotations

import argparse
import ctypes
import json
import time
from datetime import datetime
from pathlib import Path

from PIL import ImageGrab


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seconds", type=float, default=30.0)
    parser.add_argument("--fps", type=float, default=8.0)
    parser.add_argument("--label", default="actions")
    parser.add_argument("--wait-f8", action="store_true")
    args = parser.parse_args()

    safe_label = "".join(c for c in args.label if c.isalnum() or c in "-_") or "actions"
    folder = args.output / datetime.now().strftime(f"{safe_label}-%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=True)
    interval = 1.0 / args.fps
    frames: list[dict[str, object]] = []
    index = 0

    if args.wait_f8:
        print("AGUARDANDO_F8", flush=True)
        key = 0x77
        while True:
            if ctypes.windll.user32.GetAsyncKeyState(key) & 0x8000:
                while ctypes.windll.user32.GetAsyncKeyState(key) & 0x8000:
                    time.sleep(0.02)
                break
            time.sleep(0.03)
    print(f"CALIBRACAO_INICIADA {folder}", flush=True)
    deadline = time.monotonic() + args.seconds
    while time.monotonic() < deadline:
        started = time.perf_counter()
        frame = ImageGrab.grab(all_screens=True)
        # Metade da resolucao preserva cursor e bola e reduz bastante o tamanho.
        reduced = frame.resize((frame.width // 2, frame.height // 2))
        name = f"frame-{index:04d}.jpg"
        reduced.save(folder / name, quality=80)
        frames.append({
            "frame": index,
            "seconds": round(index / args.fps, 3),
            "captured_at": datetime.now().isoformat(timespec="milliseconds"),
            "file": name,
        })
        index += 1
        remaining = interval - (time.perf_counter() - started)
        if remaining > 0:
            time.sleep(remaining)

    (folder / "capture.json").write_text(
        json.dumps({"fps": args.fps, "frames": frames}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"CALIBRACAO_CONCLUIDA {folder} frames={index}", flush=True)


if __name__ == "__main__":
    main()
