from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any, BinaryIO, Callable
from urllib.parse import urlparse


SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    """Grava JSON sem deixar um arquivo parcial após queda ou desligamento."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output:
            json.dump(data, output, indent=2, ensure_ascii=False)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def stream_sha256(
    source: Path | BinaryIO,
    *,
    chunk_size: int = 1024 * 1024,
    on_chunk: Callable[[int], None] | None = None,
) -> str:
    """Calcula SHA-256 em blocos para não carregar instaladores inteiros na memória."""
    digest = hashlib.sha256()
    close_source = False
    if isinstance(source, Path):
        stream = source.open("rb")
        close_source = True
    else:
        stream = source
    try:
        while chunk := stream.read(chunk_size):
            digest.update(chunk)
            if on_chunk:
                on_chunk(len(chunk))
    finally:
        if close_source:
            stream.close()
    return digest.hexdigest()


def version_tuple(value: str) -> tuple[int, ...]:
    """Converte versões numéricas como 7.2.8 em tuplas comparáveis."""
    parts = value.strip().split(".")
    if not parts or any(not part.isdigit() for part in parts):
        return (0,)
    return tuple(int(part) for part in parts)


def validate_update_manifest(manifest: object) -> dict[str, Any]:
    """Valida os campos usados pelo atualizador antes de tocar no disco."""
    if not isinstance(manifest, dict):
        raise ValueError("O manifesto de atualização não é um objeto JSON.")
    result = dict(manifest)
    version = str(result.get("version", "")).strip()
    url = str(result.get("url", "")).strip()
    sha256 = str(result.get("sha256", "")).strip().lower()
    if version_tuple(version) == (0,):
        raise ValueError("A versão informada no manifesto é inválida.")
    parsed = urlparse(url)
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise ValueError("O instalador precisa usar um endereço HTTPS válido.")
    if not SHA256_PATTERN.fullmatch(sha256):
        raise ValueError("O SHA-256 informado no manifesto é inválido.")
    result["version"] = version
    result["url"] = url
    result["sha256"] = sha256
    result["mandatory"] = bool(result.get("mandatory", False))
    result["notes"] = str(result.get("notes", "Nova versão disponível."))
    return result


def load_library_catalog(path: Path) -> list[dict[str, Any]]:
    """Carrega somente entradas de catálogo com os campos mínimos seguros."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(payload, list):
        return []
    games: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for item in payload:
        if not isinstance(item, dict):
            continue
        game_id = str(item.get("id", "")).strip()
        name = str(item.get("name", "")).strip()
        cover = str(item.get("cover", "")).strip()
        if not game_id or not name or not cover or game_id in seen_ids:
            continue
        seen_ids.add(game_id)
        games.append(
            {
                "id": game_id,
                "name": name,
                "cover": cover,
                "platform": str(item.get("platform", "PC")).strip() or "PC",
                "locked": bool(item.get("locked", True)),
                "path": "",
                "steam_app_id": (
                    int(item["steam_app_id"])
                    if str(item.get("steam_app_id", "")).isdigit()
                    else None
                ),
            }
        )
    return games
