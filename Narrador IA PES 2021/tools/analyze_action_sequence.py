from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np


def center(contour):
    x, y, w, h = cv2.boundingRect(contour)
    return (x + w / 2.0, y + h / 2.0), (x, y, w, h)


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def is_live_play(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    grass = cv2.inRange(hsv, (30, 45, 35), (85, 255, 255))
    return cv2.countNonZero(grass) / grass.size > 0.22


def detect_cursor(frame, previous_cursor=None):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    # Triangulo ciano usado pelo controle do Brasil neste patch.
    mask = cv2.inRange(hsv, (78, 120, 120), (105, 255, 255))
    candidates = []
    for contour in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        area = cv2.contourArea(contour)
        point, box = center(contour)
        x, y, w, h = box
        if .5 <= area <= 18 and 1 <= w <= 8 and 1 <= h <= 8 and 45 < y < frame.shape[0] - 48:
            x1, x2 = max(0, x - 14), min(frame.shape[1], x + w + 14)
            y1, y2 = max(0, y - 14), min(frame.shape[0], y + h + 14)
            around = hsv[y1:y2, x1:x2]
            grass = cv2.inRange(around, (30, 35, 25), (85, 255, 255))
            grass_ratio = cv2.countNonZero(grass) / grass.size
            if grass_ratio < .45:
                continue
            # O triangulo tem apenas poucos pixels nesta captura em meia resolucao.
            continuity = 0 if previous_cursor is None else max(0, 100 - distance(point, previous_cursor))
            candidates.append((continuity + grass_ratio * 35 + y * .04 + area - abs(w - h), point, box))
    return max(candidates, default=(None, None, None), key=lambda item: item[0])[1:]


def ball_candidates(frame, previous_gray, cursor):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    white = cv2.inRange(hsv, (0, 0, 175), (180, 95, 255))
    if previous_gray is None or previous_gray.shape != gray.shape:
        motion = np.zeros_like(gray)
    else:
        delta = cv2.absdiff(gray, previous_gray)
        motion = cv2.threshold(delta, 18, 255, cv2.THRESH_BINARY)[1]
        motion = cv2.dilate(motion, np.ones((3, 3), np.uint8))
    mask = cv2.bitwise_and(white, motion)
    found = []
    for contour in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        area = cv2.contourArea(contour)
        point, box = center(contour)
        x, y, w, h = box
        if not (1 <= area <= 90 and 1 <= w <= 18 and 1 <= h <= 18):
            continue
        if y < 45 or y > frame.shape[0] - 48:
            continue
        circularity = min(w, h) / max(w, h)
        proximity = 0.0 if cursor is None else max(0.0, 180.0 - distance(point, cursor))
        score = circularity * 40 + proximity - abs(area - 12) * 0.5
        found.append((score, point, box))
    return sorted(found, reverse=True, key=lambda item: item[0])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--fps", type=float, default=8.0)
    args = parser.parse_args()

    files = sorted(args.folder.glob("frame-*.jpg"))
    if not files:
        raise SystemExit("Nenhum quadro encontrado.")
    results = []
    previous_gray = None
    last_ball = None
    last_cursor = None
    preview_dir = args.folder / "tracking-preview"
    preview_dir.mkdir(exist_ok=True)

    for index, file in enumerate(files):
        frame = cv2.imread(str(file))
        frame = cv2.resize(frame, (640, 360), interpolation=cv2.INTER_AREA)
        live = is_live_play(frame)
        if not live:
            results.append({
                "frame": index, "seconds": round(index / args.fps, 3),
                "live": False, "cursor": None, "ball": None, "ball_candidates": 0,
            })
            previous_gray = None
            last_ball = None
            last_cursor = None
            continue
        cursor, cursor_box = detect_cursor(frame, last_cursor)
        if cursor is not None:
            last_cursor = cursor
        candidates = ball_candidates(frame, previous_gray, cursor)
        ball = None
        ball_box = None
        if candidates:
            # Mantem continuidade quando ja existe uma trilha; caso contrario usa
            # proximidade do jogador controlado como ponto inicial.
            if last_ball is not None:
                viable = [c for c in candidates if distance(c[1], last_ball) < 90]
                chosen = max(viable or candidates[:8], key=lambda c: c[0] - distance(c[1], last_ball) * 1.4)
            else:
                chosen = candidates[0]
            if chosen[0] > 15:
                ball, ball_box = chosen[1], chosen[2]
                last_ball = ball

        result = {
            "frame": index,
            "seconds": round(index / args.fps, 3),
            "live": True,
            "cursor": None if cursor is None else [round(cursor[0], 1), round(cursor[1], 1)],
            "ball": None if ball is None else [round(ball[0], 1), round(ball[1], 1)],
            "ball_candidates": len(candidates),
        }
        results.append(result)
        if index % 8 == 0:
            annotated = frame.copy()
            if cursor_box:
                x, y, w, h = cursor_box
                cv2.rectangle(annotated, (x - 3, y - 3), (x + w + 3, y + h + 3), (255, 0, 0), 2)
                cv2.putText(annotated, "CURSOR", (x, max(15, y - 7)), cv2.FONT_HERSHEY_SIMPLEX, .4, (255, 0, 0), 1)
            if ball_box:
                x, y, w, h = ball_box
                cv2.circle(annotated, (round(ball[0]), round(ball[1])), max(6, w), (0, 0, 255), 2)
                cv2.putText(annotated, "BOLA?", (x, max(15, y - 7)), cv2.FONT_HERSHEY_SIMPLEX, .4, (0, 0, 255), 1)
            cv2.imwrite(str(preview_dir / file.name), annotated)
        previous_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    summary = {
        "frames": len(results),
        "live_frames": sum(r["live"] for r in results),
        "cursor_detected": sum(r["cursor"] is not None for r in results),
        "ball_detected": sum(r["ball"] is not None for r in results),
        "tracking": results,
    }
    (args.folder / "tracking.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "tracking"}, indent=2))


if __name__ == "__main__":
    main()
