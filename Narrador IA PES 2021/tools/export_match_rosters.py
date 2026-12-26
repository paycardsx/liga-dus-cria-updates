from __future__ import annotations

import argparse
import json
import struct
import zlib
from pathlib import Path


def read_bin(path: Path) -> bytes:
    data = path.read_bytes()
    if data[3:8] != b"WESYS":
        return data
    packed = struct.unpack_from("<I", data, 8)[0]
    return zlib.decompress(data[16 : 16 + packed])


def player_name(record: bytes) -> str:
    return record[129:179].split(b"\0", 1)[0].decode("utf-8", "replace")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--home", required=True, type=int)
    parser.add_argument("--away", required=True, type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    players_raw = read_bin(args.database / "Player.bin")
    assignments = read_bin(args.database / "PlayerAssignment.bin")
    players = {
        struct.unpack_from("<I", players_raw, offset + 8)[0]: players_raw[offset : offset + 312]
        for offset in range(0, len(players_raw), 312)
    }

    result: dict[str, object] = {"home_team_id": args.home, "away_team_id": args.away}
    for label, team_id in (("home_players", args.home), ("away_players", args.away)):
        roster = []
        for offset in range(0, len(assignments), 16):
            player_id, assigned_team = struct.unpack_from("<II", assignments, offset + 4)
            if assigned_team == team_id and player_id in players:
                roster.append({"player_id": player_id, "name": player_name(players[player_id])})
        result[label] = roster

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Escalações exportadas: {len(result['home_players'])} + {len(result['away_players'])}")


if __name__ == "__main__":
    main()
