from __future__ import annotations

import argparse
import io
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps


LAUNCHER_DIR = Path(__file__).resolve().parents[1]
CATALOG_PATH = LAUNCHER_DIR / "library_catalog.json"
COVERS_DIR = LAUNCHER_DIR / "assets" / "covers"
COVER_SIZE = (190, 251)
STEAM_CDN_URLS = (
    "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{app_id}/"
    "library_600x900.jpg",
    "https://cdn.akamai.steamstatic.com/steam/apps/{app_id}/library_600x900.jpg",
    "https://cdn.cloudflare.steamstatic.com/steam/apps/{app_id}/library_600x900.jpg",
    "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{app_id}/"
    "library_600x900_2x.jpg",
    "https://cdn.akamai.steamstatic.com/steam/apps/{app_id}/header.jpg",
)

# Estes cinco jogos possuem integração própria no launcher e completam os
# 95 itens do catálogo, formando uma biblioteca com exatamente 100 jogos.
INTEGRATED_GAMES = (
    {
        "name": "NARUTO SHIPPUDEN: Ultimate Ninja STORM 4",
        "cover": "assets/covers/naruto-shippuden-storm-4.png",
        "steam_app_id": 349040,
    },
    {
        "name": "Mortal Kombat 1",
        "cover": "assets/covers/mortal-kombat-1.png",
        "steam_app_id": 1971870,
    },
    {
        "name": "eFootball PES 2021",
        "cover": "assets/covers/efootball-pes-2021.png",
        "steam_app_id": 1259970,
    },
    {
        "name": "Marvel's Spider-Man: Miles Morales",
        "cover": "assets/covers/marvels-spider-man-miles-morales.png",
        "steam_app_id": 1817190,
    },
    {
        "name": "DRAGON BALL: Sparking! ZERO",
        "cover": "assets/covers/dragon-ball-sparking-zero.png",
        "steam_app_id": 1790600,
        "keep_local_original": True,
    },
)


def catalog_games() -> list[dict]:
    payload = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("library_catalog.json precisa conter uma lista.")
    return [*INTEGRATED_GAMES, *payload]


def destination_for(game: dict) -> Path:
    relative = Path(str(game["cover"]))
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"Caminho de capa inseguro: {relative}")
    destination = (LAUNCHER_DIR / relative).resolve()
    if destination.parent != COVERS_DIR.resolve():
        raise ValueError(f"A capa precisa ficar em assets/covers: {relative}")
    return destination


def fetch_cover(app_id: int) -> tuple[bytes, str]:
    errors: list[str] = []
    for template in STEAM_CDN_URLS:
        url = template.format(app_id=app_id)
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "Liga-Dus-Cria-Cover-Sync/1.0"},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                content = response.read()
            if content:
                return content, url
        except (OSError, urllib.error.URLError, urllib.error.HTTPError) as error:
            errors.append(f"{url}: {error}")
    raise RuntimeError(" | ".join(errors))


def normalize_cover(content: bytes, destination: Path) -> None:
    with Image.open(io.BytesIO(content)) as image:
        normalized = ImageOps.fit(
            image.convert("RGB"),
            COVER_SIZE,
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )
        temporary = destination.with_suffix(destination.suffix + ".part")
        normalized.save(temporary, format="PNG", optimize=True)
        os.replace(temporary, destination)


def prune_unused(expected: set[Path]) -> int:
    removed = 0
    for path in COVERS_DIR.glob("*.png"):
        if path.resolve() not in expected:
            path.unlink()
            removed += 1
    return removed


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Baixa e normaliza somente as capas usadas pela biblioteca."
    )
    parser.add_argument("--force", action="store_true", help="Baixa novamente capas existentes.")
    parser.add_argument("--prune", action="store_true", help="Remove capas sem entrada no catálogo.")
    args = parser.parse_args()

    games = catalog_games()
    if len(games) != 100:
        raise ValueError(f"A biblioteca precisa ter 100 jogos; foram encontrados {len(games)}.")

    COVERS_DIR.mkdir(parents=True, exist_ok=True)
    expected: set[Path] = set()
    downloaded = 0
    preserved = 0
    failures: list[str] = []

    for index, game in enumerate(games, start=1):
        destination = destination_for(game)
        resolved = destination.resolve()
        if resolved in expected:
            raise ValueError(f"Capa repetida no catálogo: {destination.name}")
        expected.add(resolved)

        if game.get("keep_local_original"):
            if not destination.is_file():
                failures.append(f"{game['name']}: capa original local não encontrada")
            else:
                preserved += 1
            continue
        if destination.is_file() and not args.force:
            preserved += 1
            continue
        try:
            content, source_url = fetch_cover(int(game["steam_app_id"]))
            normalize_cover(content, destination)
            downloaded += 1
            print(f"[{index:03}/100] {game['name']} <- {source_url}")
        except (OSError, RuntimeError, ValueError) as error:
            failures.append(f"{game['name']}: {error}")

    removed = prune_unused(expected) if args.prune else 0
    print(
        f"Concluído: {downloaded} baixadas, {preserved} preservadas, "
        f"{removed} removidas, {len(failures)} falhas."
    )
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
