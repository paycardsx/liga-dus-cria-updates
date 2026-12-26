from __future__ import annotations

import json
import configparser
import os
import shutil
import hashlib
import platform
import re
import queue
import base64
import ctypes
import stat
from ctypes import wintypes
import subprocess
import sys
import tempfile
import threading
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter import font as tkfont

from launcher_core import (
    atomic_write_json,
    load_library_catalog,
    validate_update_manifest,
    version_tuple,
)


APP_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
USER_DATA_DIR = Path.home() / "AppData" / "Local" / "Liga Dus Cria"
MUSIC_DIR = USER_DATA_DIR / "music"
TORRENT_DIR = USER_DATA_DIR / "torrents"
SAVE_CARDS_DIR = USER_DATA_DIR / "save-cards"


def detect_game_path() -> Path:
    """Procura o PES perto do launcher e nas pastas pessoais conhecidas."""
    starts = [Path.cwd(), Path(sys.executable).resolve().parent, Path(__file__).resolve().parent]
    candidates: list[Path] = []
    for start in starts:
        candidates.append(start / "PES2021.exe")
        candidates.extend(parent / "PES2021.exe" for parent in list(start.parents)[:4])
    candidates.append(Path.home() / "Documents" / "Jogos" / "eFootball PES 2021" / "PES2021.exe")
    candidates.append(Path.home() / "Documents" / "eFootball PES 2021" / "PES2021.exe")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return Path.cwd() / "PES2021.exe"


def detect_library_game(game_id: str) -> Path:
    """Localiza automaticamente jogos conhecidos, inclusive em uma pasta portátil LDC."""
    starts = [Path.cwd(), Path(sys.executable).resolve().parent,
              Path(__file__).resolve().parent]
    portable_roots: list[Path] = []
    for start in starts:
        portable_roots.extend([start, *list(start.parents)[:4]])

    relative_candidates = {
        "demo_mk1": [Path("LDC/Mortal Kombat 1/data/games/MK1.nsp"),
                     Path("Mortal Kombat 1/data/games/MK1.nsp")],
        "demo_pes2021": [Path("LDC/eFootball PES 2021/PES2021.exe"),
                         Path("Jogos/eFootball PES 2021/PES2021.exe"),
                         Path("eFootball PES 2021/PES2021.exe")],
        "demo_spiderman": [Path("LDC/Marvels SpiderMan Miles Morales/MilesMorales.exe"),
                           Path("Marvels SpiderMan Miles Morales/MilesMorales.exe")],
        "sparking_zero": [Path("LDC/DRAGON BALL - Sparking! ZERO/SparkingZERO.exe"),
                          Path("DRAGON BALL - Sparking! ZERO/SparkingZERO.exe")],
        "naruto4": [
            Path("LDC/NARUTO SHIPPUDEN Ultimate Ninja Storm 4/NSUNS4.exe"),
            Path("Jogos/NARUTO SHIPPUDEN Ultimate Ninja Storm 4/NSUNS4.exe"),
            Path("NARUTO SHIPPUDEN Ultimate Ninja Storm 4/NSUNS4.exe"),
        ],
    }
    fixed_candidates = {
        "demo_mk1": [Path(r"C:\Games\Mortal Kombat 1\data\games\MK1.nsp")],
        "demo_pes2021": [
            Path.home() / "Documents" / "Jogos" / "eFootball PES 2021" / "PES2021.exe",
            Path.home() / "Documents" / "eFootball PES 2021" / "PES2021.exe",
            Path(r"C:\Program Files (x86)\JOGOS PS4 OFICIAL\eFootball PES 2021\PES2021.exe")
        ],
        "demo_spiderman": [Path(r"C:\Program Files (x86)\JOGOS PS4 OFICIAL\Marvels SpiderMan Miles Morales\MilesMorales.exe")],
        "sparking_zero": [Path(r"C:\Games\DRAGON BALL - Sparking! ZERO\SparkingZERO.exe")],
        "naruto4": [
            Path.home() / "Documents" / "Jogos"
            / "NARUTO SHIPPUDEN Ultimate Ninja Storm 4" / "NSUNS4.exe",
            Path.home() / "Documents"
            / "NARUTO SHIPPUDEN Ultimate Ninja Storm 4" / "NSUNS4.exe",
        ],
    }
    candidates = list(fixed_candidates.get(game_id, []))
    candidates.extend(root / relative for root in portable_roots
                      for relative in relative_candidates.get(game_id, []))
    return next((candidate for candidate in candidates if candidate.is_file()), Path())


USER_DATA_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_PATH = USER_DATA_DIR / "launcher_config.json"
SESSION_PATH = USER_DATA_DIR / ".launcher_session.json"
LEGACY_CONFIG_PATH = APP_DIR / "launcher_config.json"
DEFAULT_GAME = detect_game_path()
DEMO_TOKEN = "200125"
CURRENT_VERSION = "7.3.19"
BRASIL_CLASSICO_BROKEN_SAVE_HASHES = {
    "47E1B241CC8438CAC4D6A1BF339EB9E9B9274336695D4FC53B895B57C33D510A",
}
CONTROLLER_PROFILE_VERSION = 6
UPDATE_MANIFEST_URL = "https://raw.githubusercontent.com/paycardsx/liga-dus-cria-updates/main/update.json"
PASSWORD_HASH = "9f9de1ba05d4b513e561590f7fa1afb90ccce612493c45cd576c9e1f089e48f5"


COLORS = {
    "bg": "#07090b",
    "panel": "#0c0f11",
    "card": "#111417",
    "input": "#0b0e10",
    "accent": "#ffc400",
    "accent_hover": "#ffda2e",
    "blue": "#ffc400",
    "line": "#393c3f",
    "text": "#f3f3f3",
    "muted": "#9da1a6",
    "success": "#4ade80",
    "danger": "#fb7185",
}

_SINGLE_INSTANCE_MUTEX = None


def acquire_single_instance() -> bool:
    """Permite somente uma instância e restaura a janela já existente."""
    global _SINGLE_INSTANCE_MUTEX
    if sys.platform != "win32":
        return True
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    handle = kernel32.CreateMutexW(None, False, "Local\\LigaDusCriaLauncher.SingleInstance")
    if not handle:
        return True
    if kernel32.GetLastError() != 183:
        _SINGLE_INSTANCE_MUTEX = handle
        return True

    user32 = ctypes.windll.user32
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def restore(hwnd: int, _lparam: int) -> bool:
        length = user32.GetWindowTextLengthW(hwnd)
        if length:
            title = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, title, length + 1)
            if title.value == "Liga Dus Cria":
                user32.ShowWindow(hwnd, 9)
                user32.SetForegroundWindow(hwnd)
                return False
        return True

    user32.EnumWindows(callback_type(restore), 0)
    kernel32.CloseHandle(handle)
    return False


def load_config() -> dict:
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    TORRENT_DIR.mkdir(parents=True, exist_ok=True)
    SAVE_CARDS_DIR.mkdir(parents=True, exist_ok=True)
    bundled_music = APP_DIR / "menu-music.wav"
    persistent_music = MUSIC_DIR / "menu-music.wav"
    if bundled_music.is_file() and not persistent_music.is_file():
        try:
            shutil.copy2(bundled_music, persistent_music)
        except OSError:
            persistent_music = bundled_music
    available_music = next((item for item in MUSIC_DIR.iterdir()
                            if item.is_file() and item.suffix.lower() in (".mp3", ".wav")),
                           persistent_music)
    default = {
        "game_name": "eFootball PES 2021",
        "game_path": str(DEFAULT_GAME),
        "token_duration_hours": 24,
        "music_path": str(available_music),
        "music_enabled": True,
        "music_volume": 50,
        "game_display_mode": "Tela cheia sem bordas",
        "controller_slots": 2,
        "controller_slots_manual": False,
        "pes_sider_enabled": True,
        "preferred_language": "Português (Brasil)",
        "graphics_profile": {
            "resolution": "1920 x 1080", "quality": "Alta", "vsync": True,
        },
        "torrent_download_dir": str(Path.home() / "Downloads" / "Liga Dus Cria"),
        "authorized_game_paths": {},
        "library_filter": "all",
        "minimize_while_playing": True,
    }
    if not CONFIG_PATH.exists() and LEGACY_CONFIG_PATH != CONFIG_PATH and LEGACY_CONFIG_PATH.is_file():
        try:
            legacy = json.loads(LEGACY_CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(legacy, dict):
                save_json(CONFIG_PATH, default | legacy)
        except (OSError, json.JSONDecodeError):
            pass
    if not CONFIG_PATH.exists():
        save_json(CONFIG_PATH, default)
        return default
    try:
        stored = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        result = default | stored
        try:
            stored_slots = int(result.get("controller_slots", 2))
            stored_profile_version = int(result.get("controller_profile_version", 0))
        except (TypeError, ValueError):
            stored_slots = 2
            stored_profile_version = 0
        if stored_profile_version < CONTROLLER_PROFILE_VERSION and stored_slots < 2:
            # Corrige instalações antigas que ficaram presas em um único perfil,
            # embora o mapeamento automático de P1 e P2 deva estar disponível.
            result["controller_slots"] = 2
            result["controller_slots_manual"] = False
            save_json(CONFIG_PATH, result)
        if not Path(result["game_path"]).is_file() and DEFAULT_GAME.is_file():
            result["game_path"] = str(DEFAULT_GAME)
            save_json(CONFIG_PATH, result)
        if not Path(result.get("music_path", "")).is_file() and available_music.is_file():
            result["music_path"] = str(available_music)
            result["music_enabled"] = True
            result["music_volume"] = 50
            save_json(CONFIG_PATH, result)
        return result
    except (OSError, json.JSONDecodeError):
        try:
            corrupt = CONFIG_PATH.with_name(
                f"{CONFIG_PATH.stem}.corrompido-{datetime.now():%Y%m%d-%H%M%S}.json"
            )
            if CONFIG_PATH.exists():
                shutil.copy2(CONFIG_PATH, corrupt)
            save_json(CONFIG_PATH, default)
        except OSError:
            pass
        return default


def save_json(path: Path, data: dict) -> None:
    atomic_write_json(path, data)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def decode_torrent_metadata(path: str) -> tuple[str, int, list[tuple[str, int]]]:
    """Lê metadados bencode localmente, sem iniciar ou baixar o torrent."""
    payload = Path(path).read_bytes()

    def decode(index: int):
        token = payload[index:index + 1]
        if token == b"i":
            end = payload.index(b"e", index)
            return int(payload[index + 1:end]), end + 1
        if token == b"l":
            result, index = [], index + 1
            while payload[index:index + 1] != b"e":
                value, index = decode(index)
                result.append(value)
            return result, index + 1
        if token == b"d":
            result, index = {}, index + 1
            while payload[index:index + 1] != b"e":
                key, index = decode(index)
                value, index = decode(index)
                result[key] = value
            return result, index + 1
        colon = payload.index(b":", index)
        length = int(payload[index:colon])
        start, end = colon + 1, colon + 1 + length
        return payload[start:end], end

    root, _ = decode(0)
    info = root[b"info"]
    text = lambda value: value.decode("utf-8", errors="replace")
    name = text(info.get(b"name.utf-8", info.get(b"name", b"Torrent")))
    files: list[tuple[str, int]] = []
    for item in info.get(b"files", []):
        parts = item.get(b"path.utf-8", item.get(b"path", []))
        files.append(("/".join(text(part) for part in parts), int(item.get(b"length", 0))))
    if not files:
        files.append((name, int(info.get(b"length", 0))))
    return name, sum(size for _, size in files), files


def format_bytes(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def load_photo(path: Path) -> tk.PhotoImage:
    """Carrega PNG mesmo quando a pasta está marcada como oculta/sistema."""
    encoded = base64.b64encode(path.read_bytes())
    return tk.PhotoImage(data=encoded)


class Launcher(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.config_data = load_config()
        self.game_process: subprocess.Popen | None = None
        self.sider_process: subprocess.Popen | None = None
        self.sider_started_by_launcher = False
        self.settings_process: subprocess.Popen | None = None
        self.controller_process: subprocess.Popen | None = None
        self.update_checked = False
        self.mandatory_update_check = False
        self.update_required = False
        self.pending_torrent_path = self._torrent_argument()
        self.music_playing = False
        self.selected_game_id = "naruto4"
        self.library_page = 0
        self.library_filter = str(self.config_data.get("library_filter", "all"))
        self.library_query = ""
        self.controller_scan_in_progress = False
        self.controller_counts = {"xinput": 0, "directinput": 0, "hid": 0}
        self.controller_scan_results: queue.SimpleQueue[dict[str, int]] = (
            queue.SimpleQueue()
        )
        self._background_tasks: set[threading.Thread] = set()
        self.game_pid: int | None = None
        self.game_executable_name = "PES2021.exe"
        self.game_window: int | None = None
        self.embed_attempts = 0
        self.active_save_card: dict | None = None
        self.selected_pes_patch = "legends"
        self.controller_recovery_attempted = False
        self.controller_recovery_blocked_by_elevation = False
        self.title("Liga Dus Cria")
        try:
            self.app_icon = load_photo(APP_DIR / "liga-dus-cria-logo.png")
            self.iconphoto(True, self.app_icon)
        except tk.TclError:
            self.app_icon = None
        self.geometry("1280x760")
        self.minsize(1220, 700)
        self.configure(bg=COLORS["bg"])
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.controller_monitor_job = self.after(1200, self._monitor_controllers)
        self._center_window()
        self.container = tk.Frame(self, bg=COLORS["bg"])
        self.container.pack(fill="both", expand=True)
        if self._session_is_valid():
            self.show_library()
            self.after(650, self._open_pending_torrent)
        else:
            self.show_login()

    @staticmethod
    def _torrent_argument() -> str | None:
        if len(sys.argv) < 2:
            return None
        candidate = sys.argv[1].strip().strip('"')
        if candidate.lower().startswith("magnet:") or candidate.lower().endswith(".torrent"):
            return candidate
        return None

    def _open_pending_torrent(self) -> None:
        selected = self.pending_torrent_path
        if not selected:
            return
        self.pending_torrent_path = None
        self.show_torrent_center(selected)

    def _center_window(self) -> None:
        self.update_idletasks()
        x = max((self.winfo_screenwidth() - 1280) // 2, 0)
        y = max((self.winfo_screenheight() - 760) // 2, 0)
        self.geometry(f"1280x760+{x}+{y}")

    def _clear(self) -> None:
        resize_job = getattr(self, "_layout_resize_job", None)
        if resize_job:
            try:
                self.after_cancel(resize_job)
            except (tk.TclError, ValueError):
                pass
            self._layout_resize_job = None
        for child in self.container.winfo_children():
            child.destroy()

    def _session_is_valid(self) -> bool:
        try:
            data = json.loads(SESSION_PATH.read_text(encoding="utf-8"))
            expires = datetime.fromisoformat(data["expires_at"])
            return expires > utc_now() and data.get("device") == self._device_id()
        except (OSError, KeyError, ValueError, json.JSONDecodeError):
            return False

    @staticmethod
    def _device_id() -> str:
        raw = f"{platform.node()}|{platform.system()}|{platform.machine()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _show_login_legacy(self) -> None:
        self._clear()
        shell = tk.Frame(self.container, bg=COLORS["bg"])
        shell.pack(fill="both", expand=True, padx=62, pady=48)

        brand = tk.Frame(shell, bg=COLORS["panel"], width=480,
                         highlightthickness=1, highlightbackground=COLORS["line"])
        brand.pack(side="left", fill="both", expand=True)
        brand.pack_propagate(False)
        if self.app_icon:
            tk.Label(brand, image=self.app_icon, bg=COLORS["panel"],
                     borderwidth=0).pack(anchor="w", padx=48, pady=(34, 0))
        tk.Label(brand, text="LIGA DUS CRIA", bg=COLORS["panel"], fg=COLORS["accent"],
                 font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=48, pady=(12, 0))
        tk.Label(brand, text="A resenha começa\naqui.", justify="left",
                 bg=COLORS["panel"], fg=COLORS["text"],
                 font=("Segoe UI", 34, "bold")).pack(anchor="w", padx=48, pady=(105, 15))
        tk.Label(brand, text="Seu futebol. Sua liga. Seu jogo.",
                 bg=COLORS["panel"], fg=COLORS["muted"],
                 font=("Segoe UI", 12)).pack(anchor="w", padx=48)
        tk.Frame(brand, bg=COLORS["accent"], height=4, width=64).pack(anchor="w", padx=48, pady=28)
        tk.Label(brand, text="TEMPORADA 2026  •  PC", bg=COLORS["panel"],
                 fg=COLORS["blue"], font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=48)

        login = tk.Frame(shell, bg=COLORS["card"], width=480,
                         highlightthickness=1, highlightbackground=COLORS["line"])
        login.pack(side="right", fill="both", expand=True)
        login.pack_propagate(False)
        tk.Label(login, text="Bem-vindo de volta", bg=COLORS["card"], fg=COLORS["text"],
                 font=("Segoe UI", 24, "bold")).pack(anchor="w", padx=52, pady=(70, 8))
        tk.Label(login, text="Entre para acessar sua biblioteca", bg=COLORS["card"],
                 fg=COLORS["muted"], font=("Segoe UI", 10)).pack(anchor="w", padx=50)

        tk.Label(login, text="SENHA", bg=COLORS["card"], fg=COLORS["muted"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=52, pady=(30, 7))
        self.password_entry = tk.Entry(login, bg=COLORS["input"], fg=COLORS["text"],
                                       insertbackground=COLORS["text"], relief="flat",
                                       show="●", font=("Segoe UI", 12))
        self.password_entry.pack(fill="x", padx=52, ipady=12)
        self.password_entry.insert(0, "")
        tk.Label(login, text="TOKEN DE ACESSO", bg=COLORS["card"], fg=COLORS["muted"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=52, pady=(18, 7))
        self.token_entry = tk.Entry(login, bg=COLORS["input"], fg=COLORS["text"],
                                    insertbackground=COLORS["text"], relief="flat",
                                    font=("Consolas", 13))
        self.token_entry.pack(fill="x", padx=52, pady=(0, 16), ipady=12)
        self.token_entry.bind("<Return>", lambda _event: self.activate_token())
        self.password_entry.focus_set()
        tk.Button(login, text="ENTRAR", command=self.activate_token, cursor="hand2",
                  bg=COLORS["accent"], fg="#06202e", activebackground=COLORS["accent_hover"],
                  relief="flat", font=("Segoe UI", 11, "bold")).pack(fill="x", padx=52, ipady=13)
        self.login_status = tk.Label(login, text="Acesso demonstrativo protegido",
                                     bg=COLORS["card"], fg=COLORS["muted"],
                                     font=("Segoe UI", 9))
        self.login_status.pack(anchor="w", padx=50, pady=15)

    def show_login(self) -> None:
        self._clear()
        width, height = 1280, 720
        x = max((self.winfo_screenwidth() - width) // 2, 0)
        y = max((self.winfo_screenheight() - height) // 2, 0)
        self.geometry(f"{width}x{height}+{x}+{y}")
        root = tk.Frame(self.container, bg="#080a0c")
        root.pack(fill="both", expand=True)

        hero = tk.Frame(root, bg="#0a0d10", width=720)
        hero.pack(side="left", fill="both", expand=True)
        hero.pack_propagate(False)
        self.login_logo = self.app_icon.subsample(5, 5) if self.app_icon else None
        if self.login_logo:
            tk.Label(hero, image=self.login_logo, bg="#0a0d10", borderwidth=0).pack(
                anchor="w", padx=80, pady=(62, 18))
        tk.Label(hero, text="ENTRE EM CAMPO", bg="#0a0d10", fg="#f3f3f3",
                 font=("Bahnschrift Condensed", 48, "bold")).pack(anchor="w", padx=80)
        tk.Label(hero, text="A resenha começa aqui.", bg="#0a0d10", fg="#ffc400",
                 font=("Segoe UI", 18)).pack(anchor="w", padx=82, pady=(4, 45))
        facts = tk.Frame(hero, bg="#0a0d10")
        facts.pack(anchor="w", padx=80)
        tk.Label(facts, text="▣  TEMPORADA\n    2026", justify="left", bg="#0a0d10",
                 fg="#e7e7e7", font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 55))
        tk.Label(facts, text="▰  PC\n    ONLINE", justify="left", bg="#0a0d10",
                 fg="#e7e7e7", font=("Segoe UI", 10, "bold")).pack(side="left")

        right = tk.Frame(root, bg="#111315", width=560)
        right.pack(side="right", fill="both")
        right.pack_propagate(False)
        card = tk.Frame(right, bg="#0d0f11", highlightthickness=2,
                        highlightbackground="#d8ab00")
        card.pack(fill="both", expand=True, padx=62, pady=72)
        tk.Label(card, text="ACESSAR A LIGA", bg="#0d0f11", fg="#f3f3f3",
                 font=("Bahnschrift Condensed", 27, "bold")).pack(anchor="w", padx=48, pady=(42, 6))
        tk.Frame(card, bg="#ffc400", height=3, width=74).pack(anchor="w", padx=48, pady=(0, 26))

        tk.Label(card, text="SENHA", bg="#0d0f11", fg="#8f9399",
                 font=("Bahnschrift Condensed", 10, "bold")).pack(anchor="w", padx=48)
        password_row = tk.Frame(card, bg="#151719", highlightthickness=1,
                                highlightbackground="#484b4f")
        password_row.pack(fill="x", padx=48, pady=(7, 20))
        tk.Label(password_row, text="▣", bg="#151719", fg="#94989d",
                 font=("Segoe UI", 14)).pack(side="left", padx=(14, 8))
        self.password_entry = tk.Entry(password_row, bg="#151719", fg="#eeeeee",
                                       insertbackground="#ffc400", relief="flat", show="●",
                                       font=("Segoe UI", 12), borderwidth=0)
        self.password_entry.pack(side="left", fill="x", expand=True, ipady=13)
        tk.Button(password_row, text="◉", command=lambda: self.password_entry.configure(
                  show="" if self.password_entry.cget("show") else "●"), cursor="hand2",
                  bg="#151719", fg="#ffc400", activebackground="#151719",
                  activeforeground="#ffd83d", relief="flat", borderwidth=0,
                  font=("Segoe UI", 13)).pack(side="right", padx=12)

        tk.Label(card, text="TOKEN DE ACESSO", bg="#0d0f11", fg="#8f9399",
                 font=("Bahnschrift Condensed", 10, "bold")).pack(anchor="w", padx=48)
        token_row = tk.Frame(card, bg="#151719", highlightthickness=1,
                             highlightbackground="#484b4f")
        token_row.pack(fill="x", padx=48, pady=(7, 22))
        tk.Label(token_row, text="◇", bg="#151719", fg="#94989d",
                 font=("Segoe UI", 16)).pack(side="left", padx=(14, 8))
        self.token_entry = tk.Entry(token_row, bg="#151719", fg="#eeeeee",
                                    insertbackground="#ffc400", relief="flat", show="●",
                                    font=("Segoe UI", 12), borderwidth=0)
        self.token_entry.pack(side="left", fill="x", expand=True, ipady=13, padx=(0, 12))
        self.password_entry.bind("<Return>", lambda _event: self.token_entry.focus_set())
        self.token_entry.bind("<Return>", lambda _event: self.activate_token())
        self.password_entry.focus_set()
        tk.Button(card, text="🎮   JOGAR AGORA     →", command=self.activate_token,
                  cursor="hand2", bg="#ffc400", fg="#090909",
                  activebackground="#ffdb3d", activeforeground="#090909",
                  relief="flat", borderwidth=0,
                  font=("Bahnschrift Condensed", 17, "bold"), pady=14).pack(
                      fill="x", padx=48)
        self.login_status = tk.Label(card, text="", bg="#0d0f11", fg=COLORS["muted"],
                                     font=("Segoe UI", 9))
        self.login_status.pack(pady=14)

    def activate_token(self) -> None:
        token = self.token_entry.get().strip().upper()
        password_hash = hashlib.sha256(self.password_entry.get().encode("utf-8")).hexdigest()
        if password_hash != PASSWORD_HASH or token != DEMO_TOKEN:
            self.login_status.configure(text="Senha ou token inválido.",
                                        fg=COLORS["danger"])
            return
        hours = int(self.config_data.get("token_duration_hours", 24))
        expires = utc_now() + timedelta(hours=max(hours, 1))
        save_json(SESSION_PATH, {
            "expires_at": expires.isoformat(),
            "device": self._device_id(),
        })
        self.show_library()
        self.after(650, self._open_pending_torrent)

    def _show_library_legacy(self) -> None:
        self._clear()
        outer = tk.Frame(self.container, bg=COLORS["bg"])
        outer.pack(fill="both", expand=True, padx=12, pady=12)

        sidebar = tk.Frame(outer, bg=COLORS["panel"], width=220,
                           highlightthickness=1, highlightbackground=COLORS["line"])
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        logo = tk.Frame(sidebar, bg=COLORS["panel"])
        logo.pack(fill="x", pady=(34, 42))
        if self.app_icon:
            self.sidebar_logo = self.app_icon.subsample(2, 2)
            tk.Label(logo, image=self.sidebar_logo, bg=COLORS["panel"],
                     borderwidth=0).pack()
        tk.Label(logo, text="LIGA DUS CRIA", bg=COLORS["panel"], fg=COLORS["accent"],
                 font=("Segoe UI", 10, "bold")).pack(pady=(12, 0))
        for label, active in (("⌂   Início", False), ("▣   Biblioteca", True),
                              ("♕   Campeonatos", False), ("⇩   Downloads", False)):
            bg = "#102b26" if active else COLORS["panel"]
            fg = COLORS["accent"] if active else COLORS["text"]
            item = tk.Label(sidebar, text=label, bg=bg, fg=fg, anchor="w",
                            font=("Segoe UI", 10, "bold" if active else "normal"),
                            padx=18, pady=13,
                            highlightthickness=1 if active else 0,
                            highlightbackground=COLORS["accent"])
            item.pack(fill="x", padx=12, pady=3)
        nav = tk.Frame(sidebar, bg=COLORS["card"], highlightthickness=1,
                       highlightbackground=COLORS["line"])
        nav.pack(side="bottom", fill="x", padx=12, pady=(0, 68))
        tk.Label(nav, text="ARMAZENAMENTO", bg=COLORS["card"], fg=COLORS["muted"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=14, pady=(14, 8))
        bar = tk.Frame(nav, bg=COLORS["line"], height=6)
        bar.pack(fill="x", padx=14)
        tk.Frame(bar, bg=COLORS["accent"], width=72, height=6).pack(side="left")
        tk.Label(nav, text="30 GB em uso", bg=COLORS["card"], fg=COLORS["text"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=14, pady=(9, 14))
        tk.Button(sidebar, text="Sair da conta", command=self.logout, cursor="hand2",
                  bg=COLORS["panel"], fg=COLORS["muted"], activebackground=COLORS["card"],
                  activeforeground=COLORS["text"], relief="flat",
                  font=("Segoe UI", 9)).pack(side="bottom", anchor="w", padx=20, pady=22)

        right = tk.Frame(outer, bg=COLORS["bg"], width=225)
        right.pack(side="right", fill="y", padx=(14, 0))
        right.pack_propagate(False)
        profile = tk.Frame(right, bg=COLORS["card"], highlightthickness=1,
                           highlightbackground=COLORS["line"])
        profile.pack(fill="x", pady=(8, 18))
        if self.app_icon:
            self.profile_logo = self.app_icon.subsample(3, 3)
            tk.Label(profile, image=self.profile_logo, bg=COLORS["card"],
                     borderwidth=0).pack(side="left", padx=12, pady=12)
        who = tk.Frame(profile, bg=COLORS["card"])
        who.pack(side="left")
        tk.Label(who, text="Jogador 01", bg=COLORS["card"], fg=COLORS["text"],
                 font=("Segoe UI", 10, "bold")).pack(anchor="w")
        tk.Label(who, text="●  Online", bg=COLORS["card"], fg=COLORS["accent"],
                 font=("Segoe UI", 8)).pack(anchor="w", pady=(3, 0))
        activity = tk.Frame(right, bg=COLORS["card"], highlightthickness=1,
                            highlightbackground=COLORS["line"])
        activity.pack(fill="x")
        tk.Label(activity, text="Atividade recente", bg=COLORS["card"], fg=COLORS["text"],
                 font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=16, pady=(18, 14))
        for title, sub in (("PES 2021", "Pronto para jogar"),
                           ("Liga Dus Cria", "Sessão iniciada"),
                           ("Configurações", "Acesso disponível")):
            row = tk.Frame(activity, bg=COLORS["card"])
            row.pack(fill="x", padx=16, pady=9)
            tk.Label(row, text="●", bg=COLORS["card"], fg=COLORS["accent"],
                     font=("Segoe UI", 11)).pack(side="left", padx=(0, 10))
            texts = tk.Frame(row, bg=COLORS["card"])
            texts.pack(side="left")
            tk.Label(texts, text=title, bg=COLORS["card"], fg=COLORS["text"],
                     font=("Segoe UI", 9, "bold")).pack(anchor="w")
            tk.Label(texts, text=sub, bg=COLORS["card"], fg=COLORS["muted"],
                     font=("Segoe UI", 7)).pack(anchor="w")
            tk.Frame(activity, bg=COLORS["line"], height=1).pack(fill="x", padx=16)
        tk.Label(activity, text="Tudo atualizado  ›", bg=COLORS["card"], fg=COLORS["accent"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=16, pady=18)

        promo = tk.Frame(right, bg="#0b211d", highlightthickness=1,
                         highlightbackground="#185c4a")
        promo.pack(fill="x", pady=18)
        tk.Label(promo, text="CAMPEONATOS", bg="#0b211d", fg=COLORS["accent"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=16, pady=(20, 8))
        tk.Label(promo, text="Em breve na\nLiga Dus Cria", justify="left", bg="#0b211d",
                 fg=COLORS["text"], font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=16)
        tk.Label(promo, text="Novos modos e desafios", bg="#0b211d", fg=COLORS["muted"],
                 font=("Segoe UI", 8)).pack(anchor="w", padx=16, pady=(10, 22))

        content = tk.Frame(outer, bg=COLORS["bg"])
        content.pack(side="left", fill="both", expand=True, padx=(30, 0), pady=(14, 0))
        header = tk.Frame(content, bg=COLORS["bg"])
        header.pack(fill="x")
        tk.Label(header, text="Minha biblioteca", bg=COLORS["bg"], fg=COLORS["text"],
                 font=("Segoe UI", 29, "bold")).pack(anchor="w")
        tools = tk.Frame(content, bg=COLORS["bg"])
        tools.pack(fill="x", pady=(18, 20))
        tk.Label(tools, text="⌕  Buscar jogos", bg=COLORS["input"], fg=COLORS["muted"],
                 anchor="w", font=("Segoe UI", 9), padx=14, pady=10,
                 highlightthickness=1, highlightbackground=COLORS["line"]).pack(side="left", fill="x", expand=True)
        for name, active in (("Todos", True), ("Futebol", False), ("Corrida", False)):
            tk.Label(tools, text=name, bg=COLORS["accent"] if active else COLORS["card"],
                     fg="#062218" if active else COLORS["text"], font=("Segoe UI", 9, "bold"),
                     padx=12, pady=9, highlightthickness=1,
                     highlightbackground=COLORS["line"]).pack(side="left", padx=(8, 0))

        hero = tk.Canvas(content, width=700, height=315, bg=COLORS["card"],
                         highlightthickness=1, highlightbackground=COLORS["accent"])
        hero.pack(fill="x")
        hero_path = APP_DIR / "liga-dus-cria-hero.png"
        try:
            self.hero_image = load_photo(hero_path)
            hero.create_image(0, 0, image=self.hero_image, anchor="nw")
        except tk.TclError:
            hero.create_rectangle(0, 0, 700, 315, fill=COLORS["card"], outline="")
        hero.create_text(38, 58, text="Futebol dos Cria\n2026", anchor="nw", fill=COLORS["text"],
                         font=("Segoe UI", 24, "bold"))
        hero.create_text(38, 139, text="Futebol   •   PC", anchor="nw", fill="#d3dae5",
                         font=("Segoe UI", 10))
        hero.create_text(38, 168, text="●  Instalado", anchor="nw", fill=COLORS["accent"],
                         font=("Segoe UI", 9, "bold"))
        self.play_status = tk.Label(hero, text=self._game_status(), bg="#07110f",
                                    fg=COLORS["success"] if self._game_exists() else COLORS["danger"],
                                    font=("Segoe UI", 8), padx=10, pady=5)
        hero.create_window(40, 210, window=self.play_status, anchor="nw")
        play = tk.Button(hero, text="▶   JOGAR AGORA", command=self.launch_game, cursor="hand2",
                  bg=COLORS["accent"], fg="#06202e", activebackground=COLORS["accent_hover"],
                  relief="flat", font=("Segoe UI", 11, "bold"), width=18)
        hero.create_window(40, 260, window=play, anchor="nw", height=42)
        settings = tk.Button(hero, text="⚙  Configurações", command=self.launch_settings, cursor="hand2",
                  bg=COLORS["input"], fg=COLORS["text"], activebackground="#26364f",
                  activeforeground=COLORS["text"], relief="flat",
                  font=("Segoe UI", 9, "bold"), width=16)
        hero.create_window(220, 260, window=settings, anchor="nw", height=42)

        tk.Label(content, text="Todos os jogos", bg=COLORS["bg"], fg=COLORS["text"],
                 font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(22, 12))
        shelf = tk.Frame(content, bg=COLORS["bg"])
        shelf.pack(fill="x")
        cover_path = APP_DIR / "assets" / "covers" / "efootball-pes-2021.png"
        game_card = tk.Frame(shelf, bg=COLORS["card"], highlightthickness=1,
                             highlightbackground=COLORS["line"], width=150, height=205)
        game_card.pack(side="left")
        game_card.pack_propagate(False)
        try:
            self.cover_thumb = load_photo(cover_path).subsample(2, 2)
            tk.Label(game_card, image=self.cover_thumb, bg=COLORS["card"], borderwidth=0).pack()
        except tk.TclError:
            pass
        tk.Label(game_card, text="PES 2021", bg=COLORS["card"], fg=COLORS["text"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=10, pady=(7, 2))
        tk.Label(game_card, text="●  Instalado", bg=COLORS["card"], fg=COLORS["accent"],
                 font=("Segoe UI", 8)).pack(anchor="w", padx=10)

    def _show_library_canvas_legacy(self) -> None:
        self._clear()
        self.geometry("1280x760")
        canvas = tk.Canvas(self.container, width=1280, height=760, bg="#080b0e",
                           highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        try:
            self.library_background = load_photo(APP_DIR / "library-background.png")
            canvas.create_image(0, 0, image=self.library_background, anchor="nw")
        except (tk.TclError, OSError):
            canvas.create_rectangle(0, 0, 1280, 760, fill="#080b0e", outline="")

        selected = self._selected_game()
        card_boxes = {
            "naruto4": (457, 228, 674, 598),
        }
        for box in card_boxes.values():
            canvas.create_rectangle(*box, outline="#25282b", width=3)
        canvas.create_rectangle(*card_boxes[self.selected_game_id], outline="#ffc400", width=3)

        canvas.create_rectangle(948, 414, 1278, 512, fill="#090c10", outline="")
        canvas.create_text(975, 439, text=selected["name"], anchor="nw", width=270,
                           fill="#f2f2f2", font=("Segoe UI", 19, "bold"))
        canvas.create_text(975, 488, text="INSTALADO   •   PC", anchor="nw",
                           fill="#ffc400", font=("Segoe UI", 10, "bold"))
        self.play_status = tk.Label(canvas, text=self._game_status(), bg="#090c10",
                                    fg="#ffc400" if self._game_exists() else COLORS["danger"],
                                    font=("Segoe UI", 9, "bold"))
        canvas.create_window(975, 520, window=self.play_status, anchor="nw", width=245, height=22)
        self.play_button = tk.Button(canvas, text="▶   JOGAR AGORA", command=self.launch_game,
                                     cursor="hand2", bg="#ffc400", fg="#090909",
                                     activebackground="#ffda2e", activeforeground="#090909",
                                     relief="flat", borderwidth=0,
                                     font=("Segoe UI", 12, "bold"))
        canvas.create_window(1005, 559, window=self.play_button, anchor="nw", width=205, height=43)
        if self.game_process and self.game_process.poll() is None:
            self._set_game_running_ui()

        self.library_search = tk.Entry(canvas, bg="#101215", fg="#eeeeee",
                                       insertbackground="#ffc400", relief="flat",
                                       borderwidth=0, font=("Segoe UI", 11))
        canvas.create_window(274, 168, window=self.library_search, anchor="nw",
                             width=395, height=29)

        def search_game(_event=None) -> None:
            query = self.library_search.get().strip().lower()
            if not query:
                return
            for game in self._games():
                if query in game["name"].lower():
                    self.select_game(game["id"])
                    return
            self.play_status.configure(text="Nenhum jogo encontrado", fg=COLORS["danger"])

        self.library_search.bind("<Return>", search_game)

        regions = (
            ("library", 12, 205, 180, 270),
            ("settings", 12, 276, 180, 326),
            ("updates", 12, 334, 180, 382),
            ("music", 12, 394, 180, 444),
            ("torrent", 12, 452, 180, 505),
            ("logout", 12, 680, 180, 748),
            ("all", 710, 158, 800, 207),
            ("installed", 800, 158, 918, 207),
            ("naruto4", 448, 218, 680, 606),
            ("game_settings", 960, 623, 1252, 715),
        )

        def region_at(x: int, y: int) -> str | None:
            return next((name for name, x1, y1, x2, y2 in regions
                         if x1 <= x <= x2 and y1 <= y <= y2), None)

        def library_click(event: tk.Event) -> None:
            region = region_at(event.x, event.y)
            if region == "library":
                self.show_library()
            elif region == "settings":
                self.launch_settings()
            elif region == "updates":
                self.show_update_center()
            elif region == "music":
                self.show_music_center()
            elif region == "torrent":
                self.show_torrent_center()
            elif region == "logout":
                self.logout()
            elif region == "naruto4":
                self.select_game("naruto4")
            elif region == "game_settings":
                self._launch_native_settings(self.selected_game_id)
            elif region in ("all", "installed"):
                self.play_status.configure(text=f"{len(self._games())} jogos instalados e disponíveis", fg="#ffc400")

        def library_motion(event: tk.Event) -> None:
            canvas.configure(cursor="hand2" if region_at(event.x, event.y) else "")

        canvas.bind("<Button-1>", library_click)
        canvas.bind("<Motion>", library_motion)
        if not self.update_checked:
            self.update_checked = True
            self.after(80, self._show_update_on_startup)
        self.after(250, self._play_menu_music)

    def _show_library_components_legacy(self) -> None:
        """Biblioteca construída com componentes reais; imagens apenas para logo e capas."""
        self._clear()
        self.geometry("1280x760")
        root = tk.Frame(self.container, bg="#080a0c")
        root.pack(fill="both", expand=True)

        sidebar = tk.Frame(root, bg="#0d1013", width=185,
                           highlightthickness=1, highlightbackground="#34373a")
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        self.library_logo = self.app_icon.subsample(9, 9) if self.app_icon else None
        if self.library_logo:
            tk.Label(sidebar, image=self.library_logo, bg="#0d1013", borderwidth=0).pack(pady=(22, 2))
        tk.Label(sidebar, text="LIGA DUS CRIA", bg="#0d1013", fg="#f2f2f2",
                 font=("Bahnschrift Condensed", 12, "bold")).pack(pady=(0, 28))
        menu = (("🎮   BIBLIOTECA", self.show_library, True),
                ("⚙   CONFIGURAÇÕES", self.launch_settings, False),
                ("↻   ATUALIZAÇÕES", self.show_update_center, False),
                ("♫   MÚSICA", self.show_music_center, False),
                ("⇩   TORRENT", self.show_torrent_center, False))
        for label, command, active in menu:
            tk.Button(sidebar, text=label, command=command, cursor="hand2", anchor="w",
                      bg="#ffc400" if active else "#0d1013",
                      fg="#090909" if active else "#eeeeee",
                      activebackground="#ffd83d", activeforeground="#090909",
                      relief="flat", borderwidth=0, padx=18, pady=14,
                      font=("Bahnschrift Condensed", 11, "bold")).pack(fill="x", pady=3)
        tk.Button(sidebar, text="⇥   SAIR DA CONTA", command=self.logout, cursor="hand2",
                  anchor="w", bg="#0d1013", fg="#eeeeee", activebackground="#222529",
                  activeforeground="#ffc400", relief="flat", borderwidth=0, padx=18,
                  pady=15, font=("Bahnschrift Condensed", 11, "bold")).pack(side="bottom", fill="x", pady=12)

        details = tk.Frame(root, bg="#101316", width=320,
                           highlightthickness=1, highlightbackground="#34373a")
        details.pack(side="right", fill="y")
        details.pack_propagate(False)
        selected = self._selected_game()
        try:
            self.details_cover = load_photo(APP_DIR / selected["cover"])
            tk.Label(details, image=self.details_cover, bg="#101316", borderwidth=0).pack(pady=(30, 18))
        except (tk.TclError, OSError):
            pass
        tk.Label(details, text=selected["name"], wraplength=265, justify="left",
                 bg="#101316", fg="#f2f2f2",
                 font=("Bahnschrift Condensed", 22, "bold")).pack(anchor="w", padx=28)
        tk.Label(details, text="INSTALADO   •   PC", bg="#101316", fg="#ffc400",
                 font=("Bahnschrift Condensed", 11, "bold")).pack(anchor="w", padx=28, pady=(10, 17))
        self.play_status = tk.Label(details, text=self._game_status(), bg="#101316",
                                    fg="#ffc400" if self._game_exists() else COLORS["danger"],
                                    font=("Segoe UI", 9))
        self.play_status.pack(anchor="w", padx=28, pady=(0, 12))
        self.play_button = tk.Button(details, text="▶   JOGAR AGORA     →", command=self.launch_game,
                                     cursor="hand2", bg="#ffc400", fg="#090909",
                                     activebackground="#ffda2e", activeforeground="#090909",
                                     relief="flat", borderwidth=0,
                                     font=("Bahnschrift Condensed", 15, "bold"), pady=13)
        self.play_button.pack(fill="x", padx=28)
        if self.game_process and self.game_process.poll() is None:
            self._set_game_running_ui()
        tk.Button(details, text="⚙   CONFIGURAÇÕES DO JOGO", command=lambda: self._launch_native_settings(self.selected_game_id),
                  cursor="hand2", bg="#15181b", fg="#eeeeee", activebackground="#24272b",
                  activeforeground="#ffc400", relief="flat", highlightthickness=1,
                  highlightbackground="#55585b", borderwidth=0,
                  font=("Bahnschrift Condensed", 11, "bold"), pady=13).pack(fill="x", padx=28, pady=18)

        main = tk.Frame(root, bg="#080a0c")
        main.pack(side="left", fill="both", expand=True, padx=38, pady=26)
        tk.Label(main, text="MINHA BIBLIOTECA", bg="#080a0c", fg="#f2f2f2",
                 font=("Bahnschrift Condensed", 34, "bold")).pack(anchor="w")
        tools_row = tk.Frame(main, bg="#080a0c")
        tools_row.pack(fill="x", pady=(16, 22))
        search_box = tk.Frame(tools_row, bg="#111417", highlightthickness=1,
                              highlightbackground="#55585b")
        search_box.pack(side="left", fill="x", expand=True)
        tk.Label(search_box, text="⌕", bg="#111417", fg="#eeeeee",
                 font=("Segoe UI", 19)).pack(side="left", padx=(14, 8))
        self.library_search = tk.Entry(search_box, bg="#111417", fg="#eeeeee",
                                       insertbackground="#ffc400", relief="flat",
                                       borderwidth=0, font=("Segoe UI", 11))
        self.library_search.pack(side="left", fill="x", expand=True, ipady=11, padx=(0, 12))

        def filter_games() -> None:
            query = self.library_search.get().strip().lower()
            if not query:
                self.play_status.configure(text="3 instalados • 3 demonstrações", fg="#ffc400")
                return
            for game in self._games():
                if query in game["name"].lower():
                    self.select_game(game["id"])
                    return
            self.play_status.configure(text="Nenhum jogo encontrado", fg=COLORS["danger"])

        tk.Button(tools_row, text="TODOS", command=filter_games, cursor="hand2",
                  bg="#ffc400", fg="#090909", activebackground="#ffda2e", relief="flat",
                  font=("Bahnschrift Condensed", 11, "bold"), padx=20, pady=11).pack(side="left", padx=(12, 5))
        tk.Button(tools_row, text="INSTALADOS", command=filter_games, cursor="hand2",
                  bg="#15181b", fg="#eeeeee", activebackground="#25282b", relief="flat",
                  font=("Bahnschrift Condensed", 11, "bold"), padx=15, pady=11).pack(side="left")
        self.library_search.bind("<Return>", lambda _event: filter_games())

        cards = tk.Frame(main, bg="#080a0c")
        cards.pack(fill="both", expand=True)
        self.library_covers = []
        self.library_card_frames = {}
        for game in self._games():
            active = game["id"] == self.selected_game_id
            card = tk.Frame(cards, bg="#14171a", width=205, height=350,
                            highlightthickness=3 if active else 1,
                            highlightbackground="#ffc400" if active else "#3f4245")
            card.pack(side="left", anchor="nw", padx=(0, 14))
            card.pack_propagate(False)
            try:
                cover = load_photo(APP_DIR / game["cover"])
                self.library_covers.append(cover)
                tk.Button(card, image=cover, command=lambda gid=game["id"]: self.select_game(gid),
                          cursor="hand2", bg="#14171a", activebackground="#14171a",
                          relief="flat", borderwidth=0, padx=0, pady=0).pack()
            except (tk.TclError, OSError):
                pass
            tk.Button(card, text=game["name"], command=lambda gid=game["id"]: self.select_game(gid),
                      cursor="hand2", anchor="w", wraplength=178, bg="#14171a", fg="#f1f1f1",
                      activebackground="#1e2124", activeforeground="#ffc400", relief="flat",
                      borderwidth=0, font=("Bahnschrift Condensed", 11, "bold"),
                      padx=10, pady=13).pack(fill="x")
        if not self.update_checked:
            self.update_checked = True
            self.after(80, self._show_update_on_startup)
        self.after(250, self._play_menu_music)

    def _show_library_scaled_legacy(self) -> None:
        """Biblioteca fiel à referência, construída somente com componentes reais."""
        self._clear()
        self.geometry("1280x760")
        root = tk.Frame(self.container, bg="#07090b", width=1280, height=760)
        root.pack(fill="both", expand=True)
        root.pack_propagate(False)
        self.responsive_image_sources = []
        self.responsive_aspect_image_sources = []

        # Fundo desenhado em tempo real, sem captura de tela.
        field = tk.Canvas(root, bg="#07090b", highlightthickness=0)
        field.place(x=185, y=0, width=760, height=760)
        for x in range(30, 760, 90):
            field.create_line(x, 0, x + 170, 760, fill="#0e1114", width=1)
        field.create_arc(430, 500, 730, 800, start=80, extent=180, outline="#121519", width=2)
        field.create_line(0, 610, 760, 610, fill="#111417", width=1)

        sidebar = tk.Frame(root, bg="#0c0f11", highlightthickness=1,
                           highlightbackground="#3a3d40")
        sidebar.place(x=0, y=0, width=185, height=760)
        self.library_logo = self.app_icon.subsample(12, 12) if self.app_icon else None
        if self.library_logo:
            logo_widget = tk.Label(sidebar, image=self.library_logo, bg="#0c0f11", borderwidth=0)
            logo_widget.place(x=38, y=12, width=109, height=109)
            self.responsive_aspect_image_sources.append((logo_widget, self.library_logo))
        tk.Label(sidebar, text="LIGA DUS CRIA", bg="#0c0f11", fg="#f1f1f1",
                 font=("Bahnschrift Condensed", 12, "bold")).place(x=28, y=125, width=130)
        # Controle flutuante sempre visível na biblioteca.
        player = tk.Frame(root, bg="#171a1d", highlightthickness=1,
                          highlightbackground="#ffc400")
        player.place(x=674, y=105, width=250, height=42)
        self.music_toggle_button = tk.Button(player, text="▶", command=self._toggle_menu_music,
                                             cursor="hand2", bg="#ffc400", fg="#090909",
                                             activebackground="#ffda2e", activeforeground="#090909",
                                             relief="flat", borderwidth=0,
                                             font=("Segoe UI", 10, "bold"))
        self.music_toggle_button.pack(side="left", fill="y", ipadx=7)
        music_name = Path(self.config_data.get("music_path", "")).stem or "Sem música"
        self.music_name_label = tk.Label(player, text=f"MÚSICA  •  {music_name}",
                                         bg="#171a1d", fg="#eeeeee", anchor="w",
                                         font=("Bahnschrift Condensed", 9, "bold"))
        self.music_name_label.pack(side="left", fill="both", expand=True, padx=8)

        def hover_button(button: tk.Button, normal: str, hover: str,
                         normal_fg: str = "#eeeeee", hover_fg: str = "#ffc400") -> None:
            button.bind("<Enter>", lambda _e: button.configure(bg=hover, fg=hover_fg))
            button.bind("<Leave>", lambda _e: button.configure(bg=normal, fg=normal_fg))

        menu_items = (("🎮   BIBLIOTECA", self.show_library, 210, True),
                      ("⚙   CONFIGURAÇÕES", self.launch_settings, 276, False),
                      ("↻   ATUALIZAÇÕES", self.show_update_center, 336, False),
                      ("♫   MÚSICA", self.show_music_center, 396, False),
                      ("⇩   TORRENT", self.show_torrent_center, 456, False))
        for label, command, y_pos, active in menu_items:
            normal = "#ffc400" if active else "#0c0f11"
            normal_fg = "#090909" if active else "#eeeeee"
            button = tk.Button(sidebar, text=label, command=command, cursor="hand2", anchor="w",
                               bg=normal, fg=normal_fg, activebackground="#ffda2e",
                               activeforeground="#090909", relief="flat", borderwidth=0,
                               padx=18, font=("Bahnschrift Condensed", 11, "bold"))
            button.place(x=12 if active else 0, y=y_pos, width=161 if active else 185, height=50)
            hover_button(button, normal, "#24272a" if not active else "#ffd83d",
                         normal_fg, "#ffc400" if not active else "#090909")
        logout = tk.Button(sidebar, text="⇥   SAIR DA CONTA", command=self.logout,
                           cursor="hand2", anchor="w", bg="#0c0f11", fg="#eeeeee",
                           activebackground="#24272a", activeforeground="#ffc400",
                           relief="flat", borderwidth=0, padx=18,
                           font=("Bahnschrift Condensed", 11, "bold"))
        logout.place(x=0, y=690, width=185, height=50)
        hover_button(logout, "#0c0f11", "#24272a")

        tk.Label(root, text="MINHA BIBLIOTECA", bg="#07090b", fg="#f3f3f3",
                 font=("Bahnschrift Condensed", 38, "bold"), anchor="w").place(
                     x=225, y=40, width=560, height=65)
        search_box = tk.Frame(root, bg="#0f1215", highlightthickness=1,
                              highlightbackground="#55585b")
        search_box.place(x=230, y=160, width=470, height=44)
        tk.Label(search_box, text="⌕", bg="#0f1215", fg="#eeeeee",
                 font=("Segoe UI", 19)).pack(side="left", padx=(14, 8))
        self.library_search = tk.Entry(search_box, bg="#0f1215", fg="#eeeeee",
                                       insertbackground="#ffc400", relief="flat",
                                       borderwidth=0, font=("Segoe UI", 11))
        self.library_search.pack(side="left", fill="both", expand=True, padx=(0, 10))

        def filter_games() -> None:
            query = self.library_search.get().strip().lower()
            if not query:
                self.play_status.configure(text="3 instalados • 3 demonstrações", fg="#ffc400")
                return
            for game in self._games():
                if query in game["name"].lower():
                    self.select_game(game["id"])
                    return
            self.play_status.configure(text="Nenhum jogo encontrado", fg=COLORS["danger"])

        all_button = tk.Button(root, text="TODOS", command=filter_games, cursor="hand2",
                               bg="#ffc400", fg="#090909", activebackground="#ffdc48",
                               activeforeground="#090909", relief="flat", borderwidth=0,
                               font=("Bahnschrift Condensed", 11, "bold"))
        all_button.place(x=714, y=160, width=90, height=44)
        installed_button = tk.Button(root, text="INSTALADOS", command=filter_games,
                                     cursor="hand2", bg="#111417", fg="#eeeeee",
                                     activebackground="#282b2e", activeforeground="#ffc400",
                                     relief="flat", borderwidth=0,
                                     font=("Bahnschrift Condensed", 11, "bold"))
        installed_button.place(x=812, y=160, width=112, height=44)
        hover_button(installed_button, "#111417", "#282b2e")
        self.library_search.bind("<Return>", lambda _e: filter_games())

        self.library_covers = []
        self.library_card_frames = {}
        games = self._games()
        page_count = max(1, (len(games) + 2) // 3)
        self.library_page = min(max(self.library_page, 0), page_count - 1)
        visible_games = games[self.library_page * 3:self.library_page * 3 + 3]
        card_x = (230, 460, 690)
        for index, game in enumerate(visible_games):
            active = game["id"] == self.selected_game_id
            card = tk.Frame(root, bg="#111417", highlightthickness=3 if active else 1,
                            highlightbackground="#ffc400" if active else "#4a4d50")
            self.library_card_frames[game["id"]] = card
            card.place(x=card_x[index], y=780, width=210, height=370)
            try:
                cover = load_photo(APP_DIR / game["cover"])
                self.library_covers.append(cover)
                image_button = tk.Button(card, image=cover,
                                         command=lambda gid=game["id"]: self.select_game(gid),
                                         cursor="hand2", bg="#111417", activebackground="#111417",
                                         relief="flat", borderwidth=0)
                image_button.place(x=7, y=8, width=190, height=251)
                self.responsive_image_sources.append((image_button, cover))
            except (tk.TclError, OSError):
                pass
            tk.Label(card, text=game.get("platform", "PC"), bg="#202326", fg="#f1f1f1",
                     font=("Bahnschrift Condensed", 9, "bold")).place(x=8, y=8, width=34, height=25)
            name_button = tk.Button(card, text=game["name"],
                                    command=lambda gid=game["id"]: self.select_game(gid),
                                    cursor="hand2", anchor="w", wraplength=180,
                                    bg="#111417", fg="#f1f1f1", activebackground="#202326",
                                    activeforeground="#ffc400", relief="flat", borderwidth=0,
                                    padx=10, font=("Bahnschrift Condensed", 11, "bold"))
            name_button.place(x=5, y=266, width=198, height=94)

            def enter_card(_event, widget=card):
                widget.configure(highlightbackground="#ffd83d", highlightthickness=3)
                widget.place_configure(y=round(218 * getattr(self, "_layout_sy", 1)))

            def leave_card(_event, widget=card, gid=game["id"]):
                selected_now = gid == self.selected_game_id
                widget.configure(highlightbackground="#ffc400" if selected_now else "#4a4d50",
                                 highlightthickness=3 if selected_now else 1)
                widget.place_configure(y=round((218 if selected_now else 225) *
                                               getattr(self, "_layout_sy", 1)))

            card.bind("<Enter>", enter_card)
            card.bind("<Leave>", leave_card)
            image_button.bind("<Enter>", enter_card)
            image_button.bind("<Leave>", leave_card)
            name_button.bind("<Enter>", enter_card)
            name_button.bind("<Leave>", leave_card)

            def slide(widget=card, step=0):
                if not widget.winfo_exists():
                    return
                progress = min(step / 12, 1)
                widget.place_configure(y=int(780 + (225 - 780) *
                                             (1 - (1 - progress) ** 3)))
                if step < 12:
                    self.after(18, lambda: slide(widget, step + 1))
            self.after(index * 90, slide)

        previous_page = tk.Button(root, text="←  ANTERIORES",
                                  command=lambda: self._change_library_page(-1),
                                  cursor="hand2", bg="#111417", fg="#eeeeee",
                                  activebackground="#282b2e", activeforeground="#ffc400",
                                  relief="flat", borderwidth=0,
                                  state="normal" if self.library_page else "disabled",
                                  font=("Bahnschrift Condensed", 10, "bold"))
        previous_page.place(x=230, y=620, width=145, height=38)
        tk.Label(root, text=f"PÁGINA {self.library_page + 1} DE {page_count}",
                 bg="#07090b", fg="#ffc400",
                 font=("Bahnschrift Condensed", 10, "bold")).place(
                     x=495, y=620, width=165, height=38)
        next_page = tk.Button(root, text="PRÓXIMOS  →",
                              command=lambda: self._change_library_page(1),
                              cursor="hand2", bg="#ffc400", fg="#090909",
                              activebackground="#ffda2e", activeforeground="#090909",
                              relief="flat", borderwidth=0,
                              state="normal" if self.library_page < page_count - 1 else "disabled",
                              font=("Bahnschrift Condensed", 10, "bold"))
        next_page.place(x=779, y=620, width=145, height=38)

        details = tk.Frame(root, bg="#0c0f11", highlightthickness=1,
                           highlightbackground="#484b4e")
        details.place(x=945, y=0, width=335, height=760)
        selected = self._selected_game()
        try:
            detail_name = selected["cover"].replace("-display.png", "-detail.png")
            self.details_cover = load_photo(APP_DIR / detail_name)
            self.details_cover_label = tk.Label(details, image=self.details_cover,
                                                bg="#0c0f11", borderwidth=0)
            self.details_cover_label.place(x=7, y=0, width=320, height=423)
            self.responsive_image_sources.append((self.details_cover_label, self.details_cover))
        except (tk.TclError, OSError):
            pass
        self.details_name_label = tk.Label(details, text=selected["name"].upper(),
                                           wraplength=285, justify="left", anchor="w",
                                           bg="#0c0f11", fg="#f3f3f3",
                                           font=("Bahnschrift Condensed", 23, "bold"))
        self.details_name_label.place(x=30, y=430, width=285, height=64)
        item_state = "INSTALADO" if self._game_exists() else "DEMONSTRAÇÃO"
        self.details_platform_label = tk.Label(
            details, text=f"{item_state}   •   {selected.get('platform', 'PC')}",
            bg="#0c0f11", fg="#ffc400", anchor="w",
            font=("Bahnschrift Condensed", 11, "bold"))
        self.details_platform_label.place(x=30, y=495, width=260, height=24)
        self.play_status = tk.Label(details, text=self._game_status(), bg="#0c0f11",
                                    fg="#eeeeee" if self._game_exists() else COLORS["danger"],
                                    anchor="w", font=("Segoe UI", 9))
        self.play_status.place(x=30, y=522, width=270, height=24)
        self.play_button = tk.Button(details, text=self._play_button_text(),
                                     command=self.launch_game, cursor="hand2", bg="#ffc400",
                                     fg="#090909", activebackground="#ffda2e",
                                     activeforeground="#090909", relief="flat", borderwidth=0,
                                     font=("Bahnschrift Condensed", 16, "bold"))
        self.play_button.place(x=22, y=557, width=291, height=70)
        if self.game_process and self.game_process.poll() is None:
            self._set_game_running_ui()
        settings_button = tk.Button(details, text="⚙   CONFIGURAÇÕES DO JOGO",
                                    command=lambda: self._launch_native_settings(self.selected_game_id),
                                    cursor="hand2", bg="#111417",
                                    fg="#eeeeee", activebackground="#26292c",
                                    activeforeground="#ffc400", relief="flat", borderwidth=0,
                                    highlightthickness=1, highlightbackground="#55585b",
                                    font=("Bahnschrift Condensed", 11, "bold"))
        settings_button.place(x=22, y=648, width=291, height=62)
        hover_button(settings_button, "#111417", "#26292c")

        if not self.update_checked:
            self.update_checked = True
            self.after(80, self._show_update_on_startup)
        self.after(250, self._play_menu_music)
        self.after(500, lambda: self._activate_responsive_layout(root))

    def _activate_responsive_layout(self, root: tk.Widget) -> None:
        """Escala a biblioteca para qualquer tamanho de janela, inclusive maximizada."""
        if not root.winfo_exists():
            return
        layout: list[tuple[tk.Widget, int, int, int, int]] = []
        font_specs: list[tuple[tk.Widget, dict]] = []

        def collect(parent: tk.Widget) -> None:
            for widget in parent.winfo_children():
                if widget.winfo_manager() == "place":
                    info = widget.place_info()
                    try:
                        layout.append((widget, int(float(info.get("x", 0))),
                                       int(float(info.get("y", 0))),
                                       int(float(info.get("width", widget.winfo_width()))),
                                       int(float(info.get("height", widget.winfo_height())))))
                    except (TypeError, ValueError):
                        pass
                try:
                    if "font" in widget.keys() and widget.cget("font"):
                        actual = tkfont.Font(root=self, font=widget.cget("font")).actual()
                        font_specs.append((widget, actual))
                except (tk.TclError, AttributeError):
                    pass
                collect(widget)

        collect(root)
        self._responsive_layout = layout
        self._responsive_font_specs = font_specs
        self._responsive_fonts = []
        self._responsive_scaled_images = []
        self._layout_resize_job = None

        def apply_layout() -> None:
            if not root.winfo_exists():
                return
            sx = max(root.winfo_width() / 1280, 0.65)
            sy = max(root.winfo_height() / 760, 0.65)
            self._layout_sx, self._layout_sy = sx, sy
            for widget, x, y, width, height in self._responsive_layout:
                if widget.winfo_exists():
                    widget.place_configure(x=round(x * sx), y=round(y * sy),
                                           width=max(1, round(width * sx)),
                                           height=max(1, round(height * sy)))
            scale = min(sx, sy)
            self._responsive_fonts = []
            for widget, spec in self._responsive_font_specs:
                if not widget.winfo_exists():
                    continue
                resized = tkfont.Font(root=self, family=spec["family"],
                                      size=max(7, round(abs(spec["size"]) * scale)),
                                      weight=spec["weight"], slant=spec["slant"],
                                      underline=spec["underline"], overstrike=spec["overstrike"])
                self._responsive_fonts.append(resized)
                widget.configure(font=resized)
            self._responsive_scaled_images = []
            zx, zy = max(1, round(sx * 20)), max(1, round(sy * 20))
            for widget, source in self.responsive_image_sources:
                if widget.winfo_exists():
                    scaled = source.zoom(zx, zy).subsample(20, 20)
                    self._responsive_scaled_images.append(scaled)
                    widget.configure(image=scaled)
            uniform_zoom = max(1, round(scale * 20))
            for widget, source in self.responsive_aspect_image_sources:
                if widget.winfo_exists():
                    scaled = source.zoom(uniform_zoom, uniform_zoom).subsample(20, 20)
                    self._responsive_scaled_images.append(scaled)
                    widget.configure(image=scaled)

        def schedule(_event=None) -> None:
            if self._layout_resize_job:
                self.after_cancel(self._layout_resize_job)
            self._layout_resize_job = self.after(100, apply_layout)

        root.bind("<Configure>", schedule)
        apply_layout()

    def show_library(self) -> None:
        """Biblioteca responsiva, pesquisável e baseada no estado real dos jogos."""
        self._clear()
        root = tk.Frame(self.container, bg=COLORS["bg"])
        root.pack(fill="both", expand=True)
        root.grid_rowconfigure(0, weight=1)
        root.grid_columnconfigure(1, weight=1)

        sidebar = tk.Frame(
            root,
            bg=COLORS["panel"],
            width=188,
            highlightthickness=1,
            highlightbackground=COLORS["line"],
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        self.library_logo = self.app_icon.subsample(12, 12) if self.app_icon else None
        if self.library_logo:
            tk.Label(
                sidebar, image=self.library_logo, bg=COLORS["panel"], borderwidth=0
            ).pack(pady=(14, 0))
        tk.Label(
            sidebar,
            text="LIGA DUS CRIA",
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=("Bahnschrift Condensed", 12, "bold"),
        ).pack(pady=(2, 26))

        menu_items = (
            ("🎮   BIBLIOTECA", self.show_library, True),
            ("⚙   CONFIGURAÇÕES", self.launch_settings, False),
            ("↻   ATUALIZAÇÕES", self.show_update_center, False),
            ("♫   MÚSICA", self.show_music_center, False),
            ("⇩   DOWNLOADS", self.show_torrent_center, False),
        )
        for label, command, active in menu_items:
            button = tk.Button(
                sidebar,
                text=label,
                command=command,
                cursor="hand2",
                anchor="w",
                bg=COLORS["accent"] if active else COLORS["panel"],
                fg="#090909" if active else COLORS["text"],
                activebackground=COLORS["accent_hover"],
                activeforeground="#090909",
                relief="flat",
                borderwidth=0,
                padx=18,
                pady=14,
                font=("Bahnschrift Condensed", 11, "bold"),
            )
            button.pack(fill="x", padx=10 if active else 0, pady=2)

        account_area = tk.Frame(sidebar, bg=COLORS["panel"])
        account_area.pack(side="bottom", fill="x", pady=10)
        self.music_toggle_button = tk.Button(
            account_area,
            text="▶  MÚSICA DO MENU",
            command=self._toggle_menu_music,
            cursor="hand2",
            anchor="w",
            bg=COLORS["card"],
            fg=COLORS["accent"],
            activebackground=COLORS["line"],
            activeforeground=COLORS["accent"],
            relief="flat",
            borderwidth=0,
            padx=18,
            pady=11,
            font=("Bahnschrift Condensed", 9, "bold"),
        )
        self.music_toggle_button.pack(fill="x", pady=(0, 3))
        tk.Button(
            account_area,
            text="⇥   SAIR DA CONTA",
            command=self.logout,
            cursor="hand2",
            anchor="w",
            bg=COLORS["panel"],
            fg=COLORS["text"],
            activebackground=COLORS["line"],
            activeforeground=COLORS["accent"],
            relief="flat",
            borderwidth=0,
            padx=18,
            pady=12,
            font=("Bahnschrift Condensed", 10, "bold"),
        ).pack(fill="x")

        main = tk.Frame(root, bg=COLORS["bg"])
        main.grid(row=0, column=1, sticky="nsew", padx=32, pady=26)
        main.grid_rowconfigure(2, weight=1)
        main.grid_columnconfigure(0, weight=1)
        tk.Label(
            main,
            text="MINHA BIBLIOTECA",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            anchor="w",
            font=("Bahnschrift Condensed", 34, "bold"),
        ).grid(row=0, column=0, sticky="ew")

        tools = tk.Frame(main, bg=COLORS["bg"])
        tools.grid(row=1, column=0, sticky="ew", pady=(14, 20))
        tools.grid_columnconfigure(0, weight=1)
        search_box = tk.Frame(
            tools,
            bg=COLORS["input"],
            highlightthickness=1,
            highlightbackground="#55585b",
        )
        search_box.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        tk.Label(
            search_box,
            text="⌕",
            bg=COLORS["input"],
            fg=COLORS["text"],
            font=("Segoe UI", 18),
        ).pack(side="left", padx=(14, 8))
        self.library_search_var = tk.StringVar(value=self.library_query)
        self.library_search = tk.Entry(
            search_box,
            textvariable=self.library_search_var,
            bg=COLORS["input"],
            fg=COLORS["text"],
            insertbackground=COLORS["accent"],
            relief="flat",
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        self.library_search.pack(side="left", fill="both", expand=True, padx=(0, 10), ipady=10)
        self.library_search_var.trace_add("write", self._on_library_search)

        self.library_all_button = tk.Button(
            tools,
            text="TODOS",
            command=lambda: self._set_library_filter("all"),
            cursor="hand2",
            relief="flat",
            borderwidth=0,
            font=("Bahnschrift Condensed", 10, "bold"),
            padx=18,
            pady=11,
        )
        self.library_all_button.grid(row=0, column=1, padx=(0, 6))
        self.library_installed_button = tk.Button(
            tools,
            text="INSTALADOS",
            command=lambda: self._set_library_filter("installed"),
            cursor="hand2",
            relief="flat",
            borderwidth=0,
            font=("Bahnschrift Condensed", 10, "bold"),
            padx=16,
            pady=11,
        )
        self.library_installed_button.grid(row=0, column=2)

        self.library_cards_frame = tk.Frame(main, bg=COLORS["bg"])
        self.library_cards_frame.grid(row=2, column=0, sticky="nsew")
        for column in range(3):
            self.library_cards_frame.grid_columnconfigure(column, weight=1, uniform="cards")
        self.library_cards_frame.grid_rowconfigure(0, weight=1)

        footer = tk.Frame(main, bg=COLORS["bg"])
        footer.grid(row=3, column=0, sticky="ew", pady=(14, 0))
        footer.grid_columnconfigure(1, weight=1)
        self.library_previous_button = tk.Button(
            footer,
            text="←  ANTERIORES",
            command=lambda: self._change_library_page(-1),
            cursor="hand2",
            bg=COLORS["card"],
            fg=COLORS["text"],
            activebackground=COLORS["line"],
            activeforeground=COLORS["accent"],
            disabledforeground="#55585b",
            relief="flat",
            borderwidth=0,
            font=("Bahnschrift Condensed", 9, "bold"),
            padx=14,
            pady=9,
        )
        self.library_previous_button.grid(row=0, column=0)
        self.library_page_label = tk.Label(
            footer,
            text="",
            bg=COLORS["bg"],
            fg=COLORS["accent"],
            font=("Bahnschrift Condensed", 9, "bold"),
        )
        self.library_page_label.grid(row=0, column=1)
        self.library_next_button = tk.Button(
            footer,
            text="PRÓXIMOS  →",
            command=lambda: self._change_library_page(1),
            cursor="hand2",
            bg=COLORS["accent"],
            fg="#090909",
            activebackground=COLORS["accent_hover"],
            activeforeground="#090909",
            disabledforeground="#55585b",
            relief="flat",
            borderwidth=0,
            font=("Bahnschrift Condensed", 9, "bold"),
            padx=14,
            pady=9,
        )
        self.library_next_button.grid(row=0, column=2)
        self.library_count_label = tk.Label(
            footer,
            text="",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=("Segoe UI", 8),
        )
        self.library_count_label.grid(row=1, column=0, columnspan=3, pady=(7, 0))

        details = tk.Frame(
            root,
            bg=COLORS["panel"],
            width=335,
            highlightthickness=1,
            highlightbackground=COLORS["line"],
        )
        details.grid(row=0, column=2, sticky="nsew")
        details.grid_propagate(False)
        self.details_cover_holder = tk.Frame(details, bg="#0a0c0e", width=320, height=423)
        self.details_cover_holder.pack(padx=7, pady=(0, 6))
        self.details_cover_holder.pack_propagate(False)
        self.details_cover_label = tk.Label(
            self.details_cover_holder,
            bg="#0a0c0e",
            fg=COLORS["muted"],
            wraplength=270,
            justify="center",
            borderwidth=0,
            font=("Bahnschrift Condensed", 16, "bold"),
        )
        self.details_cover_label.pack(fill="both", expand=True)
        self.details_name_label = tk.Label(
            details,
            text="",
            wraplength=285,
            justify="left",
            anchor="w",
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=("Bahnschrift Condensed", 21, "bold"),
        )
        self.details_name_label.pack(fill="x", padx=28, pady=(0, 5))
        self.details_platform_label = tk.Label(
            details,
            text="",
            bg=COLORS["panel"],
            fg=COLORS["accent"],
            anchor="w",
            font=("Bahnschrift Condensed", 10, "bold"),
        )
        self.details_platform_label.pack(fill="x", padx=28)
        self.play_status = tk.Label(
            details,
            text="",
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            anchor="w",
            font=("Segoe UI", 8),
        )
        self.play_status.pack(fill="x", padx=28, pady=(5, 10))
        self.play_button = tk.Button(
            details,
            text="",
            command=self.launch_game,
            cursor="hand2",
            bg=COLORS["accent"],
            fg="#090909",
            activebackground=COLORS["accent_hover"],
            activeforeground="#090909",
            relief="flat",
            borderwidth=0,
            font=("Bahnschrift Condensed", 14, "bold"),
            pady=12,
        )
        self.play_button.pack(fill="x", padx=22)
        self.open_location_button = tk.Button(
            details,
            text="📁   ABRIR LOCAL DO ARQUIVO",
            command=self.open_selected_game_location,
            cursor="arrow",
            state="disabled",
            bg=COLORS["card"],
            fg=COLORS["text"],
            disabledforeground=COLORS["muted"],
            activebackground=COLORS["line"],
            activeforeground=COLORS["accent"],
            relief="flat",
            borderwidth=0,
            font=("Bahnschrift Condensed", 10, "bold"),
            pady=10,
        )
        self.open_location_button.pack(fill="x", padx=22, pady=(9, 0))
        tk.Button(
            details,
            text="⚙   CONFIGURAÇÕES DO JOGO",
            command=lambda: self._launch_native_settings(self.selected_game_id),
            cursor="hand2",
            bg=COLORS["card"],
            fg=COLORS["text"],
            activebackground=COLORS["line"],
            activeforeground=COLORS["accent"],
            relief="flat",
            borderwidth=0,
            font=("Bahnschrift Condensed", 10, "bold"),
            pady=11,
        ).pack(fill="x", padx=22, pady=(8, 0))

        self.library_covers: list[tk.PhotoImage] = []
        self.library_card_frames: dict[str, tk.Frame] = {}
        self._refresh_library_filter_buttons()
        self._render_library_cards()
        if not self.update_checked:
            self.update_checked = True
            self.after(1200, lambda: self.check_for_updates(silent=True))
        self.after(250, self._play_menu_music)

    def _game_is_installed(self, game: dict) -> bool:
        path = str(game.get("path", "")).strip()
        return not game.get("locked", False) and bool(path) and Path(path).is_file()

    def open_selected_game_location(self) -> None:
        """Abre o Explorador com o executável do jogo selecionado em destaque."""
        game_path = Path(str(self._selected_game().get("path", "")).strip())
        if not game_path.is_file():
            messagebox.showwarning(
                "Jogo não localizado",
                "Localize a instalação do jogo antes de abrir a pasta.",
            )
            return
        try:
            subprocess.Popen(["explorer.exe", f"/select,{game_path}"])
        except OSError:
            try:
                os.startfile(game_path.parent)
            except OSError as error:
                messagebox.showerror(
                    "Não foi possível abrir a pasta",
                    f"O Explorador de Arquivos não pôde ser aberto.\n\n{error}",
                )

    def _filtered_library_games(self) -> list[dict]:
        games = self._games()
        if self.library_filter == "installed":
            games = [game for game in games if self._game_is_installed(game)]
        query = self.library_query.strip().casefold()
        if query:
            games = [game for game in games if query in game["name"].casefold()]
        return games

    def _on_library_search(self, *_args) -> None:
        self.library_query = self.library_search_var.get()
        self.library_page = 0
        self._render_library_cards()

    def _set_library_filter(self, mode: str) -> None:
        self.library_filter = "installed" if mode == "installed" else "all"
        self.config_data["library_filter"] = self.library_filter
        save_json(CONFIG_PATH, self.config_data)
        self.library_page = 0
        self._refresh_library_filter_buttons()
        self._render_library_cards()

    def _refresh_library_filter_buttons(self) -> None:
        active = {
            "bg": COLORS["accent"],
            "fg": "#090909",
            "activebackground": COLORS["accent_hover"],
            "activeforeground": "#090909",
        }
        inactive = {
            "bg": COLORS["card"],
            "fg": COLORS["text"],
            "activebackground": COLORS["line"],
            "activeforeground": COLORS["accent"],
        }
        self.library_all_button.configure(
            **(active if self.library_filter == "all" else inactive)
        )
        self.library_installed_button.configure(
            **(active if self.library_filter == "installed" else inactive)
        )

    def _load_game_cover(self, game: dict, *, detail: bool = False) -> tk.PhotoImage | None:
        candidates: list[str] = []
        if detail and game.get("detail_cover"):
            candidates.append(str(game["detail_cover"]))
        cover_name = str(game.get("cover", ""))
        if detail and cover_name.endswith("-display.png"):
            candidates.append(cover_name.replace("-display.png", "-detail.png"))
        if cover_name:
            candidates.append(cover_name)
        for name in dict.fromkeys(candidates):
            try:
                path = APP_DIR / name
                if path.is_file():
                    cover = load_photo(path)
                    if detail and cover.width() == 190 and cover.height() == 251:
                        # Uma única imagem por jogo: amplia para o painel lateral
                        # sem manter uma segunda cópia "-detail".
                        return cover.zoom(5, 5).subsample(3, 3)
                    return cover
            except (OSError, tk.TclError):
                continue
        return None

    def _render_library_cards(self) -> None:
        frame = getattr(self, "library_cards_frame", None)
        if not frame or not frame.winfo_exists():
            return
        for child in frame.winfo_children():
            child.destroy()
        self.library_covers = []
        self.library_card_frames = {}
        games = self._filtered_library_games()
        page_count = max(1, (len(games) + 2) // 3)
        self.library_page = min(max(self.library_page, 0), page_count - 1)
        visible = games[self.library_page * 3:self.library_page * 3 + 3]
        if games and self.selected_game_id not in {game["id"] for game in games}:
            self.selected_game_id = games[0]["id"]

        if not visible:
            message = (
                "Nenhum jogo instalado foi localizado."
                if self.library_filter == "installed" and not self.library_query
                else "Nenhum jogo corresponde à pesquisa."
            )
            tk.Label(
                frame,
                text=message,
                bg=COLORS["card"],
                fg=COLORS["muted"],
                font=("Segoe UI", 11),
                padx=30,
                pady=35,
            ).grid(row=0, column=0, columnspan=3, sticky="ew", pady=60)

        for column, game in enumerate(visible):
            selected = game["id"] == self.selected_game_id
            card = tk.Frame(
                frame,
                bg=COLORS["card"],
                highlightthickness=3 if selected else 1,
                highlightbackground=COLORS["accent"] if selected else COLORS["line"],
                width=205,
                height=360,
            )
            card.grid(row=0, column=column, sticky="n", padx=8)
            card.grid_propagate(False)
            self.library_card_frames[game["id"]] = card
            cover = self._load_game_cover(game)
            if cover:
                self.library_covers.append(cover)
                cover_widget = tk.Button(
                    card,
                    image=cover,
                    command=lambda game_id=game["id"]: self.select_game(game_id),
                    cursor="hand2",
                    bg=COLORS["card"],
                    activebackground=COLORS["card"],
                    relief="flat",
                    borderwidth=0,
                )
            else:
                cover_widget = tk.Button(
                    card,
                    text=f"CAPA INDISPONÍVEL\n\n{game['name'].upper()}",
                    command=lambda game_id=game["id"]: self.select_game(game_id),
                    cursor="hand2",
                    wraplength=165,
                    justify="center",
                    bg="#181b1f",
                    fg=COLORS["muted"],
                    activebackground=COLORS["line"],
                    activeforeground=COLORS["accent"],
                    relief="flat",
                    borderwidth=0,
                    font=("Bahnschrift Condensed", 12, "bold"),
                )
            cover_widget.pack(fill="both", expand=True, padx=7, pady=(7, 0))
            tk.Label(
                card,
                text=game.get("platform", "PC"),
                bg="#202326",
                fg=COLORS["text"],
                font=("Bahnschrift Condensed", 8, "bold"),
                padx=7,
                pady=3,
            ).place(x=8, y=8)
            tk.Button(
                card,
                text=game["name"],
                command=lambda game_id=game["id"]: self.select_game(game_id),
                cursor="hand2",
                anchor="w",
                wraplength=175,
                bg=COLORS["card"],
                fg=COLORS["text"],
                activebackground=COLORS["line"],
                activeforeground=COLORS["accent"],
                relief="flat",
                borderwidth=0,
                font=("Bahnschrift Condensed", 10, "bold"),
                padx=10,
                pady=8,
            ).pack(fill="x")
            state_text = (
                "● INSTALADO"
                if self._game_is_installed(game)
                else ("○ EM BREVE" if game.get("locked") else "○ NÃO LOCALIZADO")
            )
            tk.Label(
                card,
                text=state_text,
                bg=COLORS["card"],
                fg=COLORS["success"] if self._game_is_installed(game) else COLORS["muted"],
                anchor="w",
                font=("Segoe UI", 7, "bold"),
                padx=10,
                pady=5,
            ).pack(fill="x")

        installed_count = sum(self._game_is_installed(game) for game in self._games())
        available_count = len(self._games())
        self.library_count_label.configure(
            text=f"{installed_count} instalado{'s' if installed_count != 1 else ''}"
            f"  •  {available_count} item{'s' if available_count != 1 else ''} na biblioteca"
        )
        self.library_page_label.configure(
            text=f"PÁGINA {self.library_page + 1} DE {page_count}"
        )
        self.library_previous_button.configure(
            state="normal" if self.library_page > 0 else "disabled"
        )
        self.library_next_button.configure(
            state="normal" if self.library_page < page_count - 1 else "disabled"
        )
        self._update_library_details()

    def _update_library_details(self) -> None:
        if not hasattr(self, "details_name_label") or not self.details_name_label.winfo_exists():
            return
        selected = self._selected_game()
        detail_cover = self._load_game_cover(selected, detail=True)
        if detail_cover:
            self.details_cover = detail_cover
            self.details_cover_label.configure(image=detail_cover, text="")
        else:
            self.details_cover = None
            self.details_cover_label.configure(
                image="", text=f"CAPA INDISPONÍVEL\n\n{selected['name'].upper()}"
            )
        installed = self._game_is_installed(selected)
        state = "INSTALADO" if installed else (
            "EM BREVE" if selected.get("locked") else "NÃO LOCALIZADO"
        )
        self.details_name_label.configure(text=selected["name"].upper())
        self.details_platform_label.configure(
            text=f"{state}   •   {selected.get('platform', 'PC')}"
        )
        self.play_status.configure(
            text=self._game_status(),
            fg=COLORS["success"] if installed else (
                COLORS["muted"] if selected.get("locked") else COLORS["danger"]
            ),
        )
        self.open_location_button.configure(
            state="normal" if installed else "disabled",
            cursor="hand2" if installed else "arrow",
        )
        if self._game_still_running():
            self._set_game_running_ui()
        else:
            self.play_button.configure(
                text=self._play_button_text(),
                command=self.launch_game,
                state="disabled" if selected.get("locked") else "normal",
                bg=COLORS["accent"],
                fg="#090909",
                activebackground=COLORS["accent_hover"],
            )

    def show_music_center(self) -> None:
        win = tk.Toplevel(self)
        win.title("Música do menu — Liga Dus Cria")
        win.geometry("560x390")
        win.resizable(False, False)
        win.configure(bg=COLORS["bg"])
        win.transient(self)
        card = tk.Frame(win, bg=COLORS["card"], highlightthickness=1,
                        highlightbackground=COLORS["line"])
        card.pack(fill="both", expand=True, padx=26, pady=24)
        tk.Label(card, text="MÚSICA DO MENU", bg=COLORS["card"], fg=COLORS["text"],
                 font=("Segoe UI", 17, "bold")).pack(anchor="w", padx=24, pady=(22, 5))
        self.music_enabled_var = tk.BooleanVar(value=bool(self.config_data.get("music_enabled", True)))
        tk.Checkbutton(card, text="Tocar música enquanto navego na biblioteca",
                       variable=self.music_enabled_var, command=self._apply_music_settings,
                       bg=COLORS["card"], fg=COLORS["text"], selectcolor=COLORS["input"],
                       activebackground=COLORS["card"], activeforeground=COLORS["text"],
                       font=("Segoe UI", 10)).pack(anchor="w", padx=24, pady=(16, 10))
        tk.Label(card, text="VOLUME", bg=COLORS["card"], fg=COLORS["muted"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=26)
        self.music_volume_var = tk.IntVar(value=int(self.config_data.get("music_volume", 50)))
        tk.Scale(card, from_=0, to=100, orient="horizontal", variable=self.music_volume_var,
                 command=lambda _value: self._apply_music_settings(), bg=COLORS["card"],
                 fg=COLORS["text"], troughcolor=COLORS["input"], highlightthickness=0,
                 activebackground=COLORS["accent"]).pack(fill="x", padx=22)
        current = Path(self.config_data.get("music_path", ""))
        self.music_file_label = tk.Label(card,
                                         text=current.name if current.is_file() else "Nenhuma música compatível selecionada",
                                         bg=COLORS["card"], fg=COLORS["muted"], font=("Segoe UI", 9))
        self.music_file_label.pack(anchor="w", padx=26, pady=(10, 8))
        tk.Button(card, text="ESCOLHER MP3 OU WAV", command=self._choose_menu_music,
                  bg=COLORS["panel"], fg=COLORS["accent"], activebackground=COLORS["line"],
                  activeforeground=COLORS["accent"], relief="flat", cursor="hand2",
                  font=("Segoe UI", 9, "bold"), pady=10).pack(fill="x", padx=24)

        tk.Button(card, text="ABRIR PASTA DE MÚSICAS", command=self._open_music_folder,
                  bg=COLORS["card"], fg=COLORS["text"], activebackground=COLORS["line"],
                  activeforeground=COLORS["accent"], relief="flat", cursor="hand2",
                  font=("Bahnschrift Condensed", 9, "bold"), pady=8).pack(fill="x", padx=24, pady=6)

    def _choose_menu_music(self) -> None:
        selected = filedialog.askopenfilename(title="Escolha a música do menu",
                                              filetypes=[("Áudio compatível", "*.mp3 *.wav"),
                                                         ("Todos os arquivos", "*.*")])
        if not selected:
            return
        source = Path(selected)
        destination = MUSIC_DIR / source.name
        try:
            if source.resolve() != destination.resolve():
                shutil.copy2(source, destination)
        except OSError:
            destination = source
        self.config_data["music_path"] = str(destination)
        self.config_data["music_enabled"] = True
        save_json(CONFIG_PATH, self.config_data)
        self.music_file_label.configure(text=destination.name)
        self.music_enabled_var.set(True)
        self._stop_menu_music()
        self._play_menu_music()

    def _open_music_folder(self) -> None:
        MUSIC_DIR.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(MUSIC_DIR)
        except OSError as error:
            messagebox.showerror("Não foi possível abrir a pasta", str(error))

    def _toggle_menu_music(self) -> None:
        if self.music_playing:
            self._stop_menu_music()
        else:
            self.config_data["music_enabled"] = True
            save_json(CONFIG_PATH, self.config_data)
            self._play_menu_music()

    def _sync_menu_player(self) -> None:
        button = getattr(self, "music_toggle_button", None)
        if button and button.winfo_exists():
            button.configure(text="⏸" if self.music_playing else "▶")
        label = getattr(self, "music_name_label", None)
        if label and label.winfo_exists():
            name = Path(self.config_data.get("music_path", "")).stem or "Sem música"
            state = "TOCANDO" if self.music_playing else "PAUSADA"
            label.configure(text=f"{state}  •  {name}")

    def _mci(self, command: str) -> int:
        if sys.platform != "win32":
            return 1
        return int(ctypes.windll.winmm.mciSendStringW(command, None, 0, None))

    def _mci_text(self, command: str) -> str:
        if sys.platform != "win32":
            return ""
        result = ctypes.create_unicode_buffer(128)
        if ctypes.windll.winmm.mciSendStringW(command, result, 128, None) != 0:
            return ""
        return result.value.strip().lower()

    def _play_menu_music(self) -> None:
        if not self.config_data.get("music_enabled", True):
            return
        if self.music_playing and self._mci_text("status ldcmusic mode") == "playing":
            self._sync_menu_player()
            return
        self.music_playing = False
        music = Path(self.config_data.get("music_path", ""))
        if not music.is_file() or music.suffix.lower() not in (".mp3", ".wav"):
            self._sync_menu_player()
            return
        self._mci('close ldcmusic')
        media_type = "waveaudio" if music.suffix.lower() == ".wav" else "mpegvideo"
        if self._mci(f'open "{music}" type {media_type} alias ldcmusic') == 0:
            volume = max(0, min(100, int(self.config_data.get("music_volume", 50)))) * 10
            self._mci(f'setaudio ldcmusic volume to {volume}')
            if self._mci('play ldcmusic repeat') == 0:
                self.music_playing = True
        self._sync_menu_player()
        if not self.music_playing:
            self.after(1200, self._retry_menu_music)

    def _retry_menu_music(self) -> None:
        if (self.winfo_exists() and self.config_data.get("music_enabled", True)
                and not self.music_playing):
            self._play_menu_music()

    def _stop_menu_music(self) -> None:
        if sys.platform == "win32":
            self._mci('stop ldcmusic')
            self._mci('close ldcmusic')
        self.music_playing = False
        self._sync_menu_player()

    def _apply_music_settings(self) -> None:
        self.config_data["music_enabled"] = bool(self.music_enabled_var.get())
        self.config_data["music_volume"] = int(self.music_volume_var.get())
        save_json(CONFIG_PATH, self.config_data)
        if not self.config_data["music_enabled"]:
            self._stop_menu_music()
        else:
            if self.music_playing:
                self._mci(f'setaudio ldcmusic volume to {self.config_data["music_volume"] * 10}')
            else:
                self._play_menu_music()

    def show_torrent_center(self, selected: str | None = None) -> None:
        win = tk.Toplevel(self)
        win.title("Torrent — Liga Dus Cria")
        win.geometry("760x760")
        win.resizable(False, False)
        win.configure(bg=COLORS["bg"])
        win.transient(self)
        card = tk.Frame(win, bg=COLORS["card"], highlightthickness=1,
                        highlightbackground=COLORS["line"])
        card.pack(fill="both", expand=True, padx=26, pady=24)
        tk.Label(card, text="ABRIR TORRENT", bg=COLORS["card"], fg=COLORS["text"],
                 font=("Segoe UI", 17, "bold")).pack(anchor="w", padx=24, pady=(22, 5))
        tk.Label(card, text="Use somente para arquivos que você tem autorização para baixar.\nÉ necessário ter um cliente torrent instalado no Windows.",
                 bg=COLORS["card"], fg=COLORS["muted"], justify="left",
                 font=("Segoe UI", 9)).pack(anchor="w", padx=25, pady=(4, 12))
        tk.Label(card, text="COLAR LINK MAGNET OU .TORRENT", bg=COLORS["card"],
                 fg=COLORS["accent"], font=("Segoe UI", 9, "bold")).pack(
                     anchor="w", padx=25, pady=(0, 5))
        link_row = tk.Frame(card, bg=COLORS["card"])
        link_row.pack(fill="x", padx=24, pady=(0, 8))
        link_entry = tk.Entry(link_row, bg="#090c0f", fg="#eeeeee",
                              insertbackground="#ffc400", relief="flat",
                              font=("Segoe UI", 9))
        link_entry.pack(side="left", fill="x", expand=True, ipady=10, padx=(0, 8))
        link_entry.insert(0, "Cole um link magnet: ou URL direta .torrent")
        link_entry.bind("<FocusIn>", lambda _event: link_entry.delete(0, "end")
                        if link_entry.get().startswith("Cole um link") else None)
        link_status = tk.Label(card, text="", bg=COLORS["card"], fg=COLORS["muted"],
                               font=("Segoe UI", 8))
        tk.Button(link_row, text="CARREGAR LINK",
                  command=lambda: self._load_torrent_link(link_entry.get(), win, link_status),
                  bg="#ffc400", fg="#090909", activebackground="#ffda2e",
                  relief="flat", cursor="hand2", font=("Segoe UI", 9, "bold"),
                  padx=13).pack(side="right", fill="y")
        link_status.pack(anchor="w", padx=25, pady=(0, 8))
        destination = tk.StringVar(value=self.config_data.get(
            "torrent_download_dir", str(Path.home() / "Downloads" / "Liga Dus Cria")))
        folder_row = tk.Frame(card, bg="#090c0f")
        folder_row.pack(fill="x", padx=24, pady=(0, 8))
        tk.Label(folder_row, textvariable=destination, anchor="w", bg="#090c0f",
                 fg="#d7d9dc", font=("Segoe UI", 8)).pack(
                     side="left", fill="x", expand=True, padx=12, pady=9)
        tk.Button(folder_row, text="ESCOLHER PASTA",
                  command=lambda: self._choose_torrent_folder(destination),
                  bg="#24282c", fg="#ffc400", activebackground="#353a3f",
                  activeforeground="#ffc400", relief="flat", cursor="hand2",
                  font=("Segoe UI", 8, "bold"), padx=12).pack(side="right", fill="y")
        tk.Button(card, text="SELECIONAR ARQUIVO .TORRENT",
                  command=lambda: self._open_torrent_file(win),
                  bg=COLORS["accent"], fg="#03120d", activebackground=COLORS["accent_hover"],
                  relief="flat", cursor="hand2", font=("Segoe UI", 10, "bold"),
                  pady=12).pack(fill="x", padx=24)
        if selected:
            display_name = ("Link magnet recebido" if selected.lower().startswith("magnet:")
                            else Path(selected).name)
            preview_text = "A prévia não está disponível para links magnet."
            if not selected.lower().startswith("magnet:"):
                try:
                    torrent_name, total_size, files = decode_torrent_metadata(selected)
                    lines = [f"{name}  •  {format_bytes(size)}" for name, size in files[:12]]
                    remaining = len(files) - len(lines)
                    if remaining:
                        lines.append(f"… e mais {remaining} arquivo(s)")
                    display_name = f"{torrent_name}  •  {format_bytes(total_size)}"
                    preview_text = "\n".join(lines)
                except (OSError, ValueError, KeyError, IndexError):
                    preview_text = "Não foi possível ler a prévia deste arquivo torrent."
            tk.Label(card, text=f"PRONTO PARA BAIXAR\n{display_name}",
                     bg=COLORS["card"], fg=COLORS["accent"], justify="left",
                     font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=25, pady=(16, 2))
            preview = tk.Text(card, height=8, bg="#090c0f", fg="#d7d9dc",
                              insertbackground="#ffc400", relief="flat", borderwidth=0,
                              font=("Consolas", 8), padx=10, pady=8, wrap="word")
            preview.insert("1.0", preview_text)
            preview.configure(state="disabled")
            preview.pack(fill="both", expand=True, padx=24, pady=(8, 6))
            progress = ttk.Progressbar(card, mode="indeterminate")
            status = tk.Label(card, text="Aguardando início", bg=COLORS["card"],
                              fg=COLORS["muted"], font=("Segoe UI", 8))
            tk.Button(card, text="INICIAR DOWNLOAD RÁPIDO",
                      command=lambda value=selected: self._dispatch_torrent(
                          value, win, progress, status),
                      bg="#ffc400", fg="#090909", activebackground="#ffda2e",
                      relief="flat", cursor="hand2", font=("Segoe UI", 10, "bold"),
                      pady=10).pack(fill="x", padx=24, pady=(8, 0))
            progress.pack(fill="x", padx=24, pady=(10, 2))
            status.pack(anchor="w", padx=25)
        tk.Label(card, text="O download será feito pelo cliente torrent instalado no Windows.",
                 bg=COLORS["card"], fg=COLORS["muted"],
                 font=("Segoe UI", 8)).pack(anchor="w", padx=25, pady=14)

    def _dispatch_torrent(self, selected: str, window: tk.Toplevel | None = None,
                          progress: ttk.Progressbar | None = None,
                          status: tk.Label | None = None) -> None:
        if progress:
            progress.start(12)
        if status:
            status.configure(text="Abrindo cliente torrent…", fg=COLORS["accent"])

        def launch() -> None:
            try:
                destination = Path(self.config_data.get(
                    "torrent_download_dir", str(Path.home() / "Downloads" / "Liga Dus Cria")))
                destination.mkdir(parents=True, exist_ok=True)
                qbit_candidates = (
                    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) /
                    "qBittorrent" / "qbittorrent.exe",
                    Path(os.environ.get("LOCALAPPDATA", "")) /
                    "qBittorrent" / "qbittorrent.exe",
                )
                qbit = next((item for item in qbit_candidates if item.is_file()), None)
                if qbit:
                    subprocess.Popen([str(qbit), f"--save-path={destination}", selected])
                    final_message = f"Download enviado para: {destination}"
                else:
                    os.startfile(selected)
                    final_message = ("Cliente torrent aberto. Confirme nele a pasta: "
                                     f"{destination}")
                if progress:
                    progress.stop()
                if status:
                    status.configure(text=final_message,
                                     fg=COLORS["success"])
            except OSError:
                if progress:
                    progress.stop()
                messagebox.showwarning("Cliente torrent não encontrado",
                                       "Instale um cliente torrent confiável e tente novamente.")
        self.after(450, launch)

    def _choose_torrent_folder(self, destination: tk.StringVar) -> None:
        selected = filedialog.askdirectory(
            title="Escolha onde salvar os arquivos do torrent",
            initialdir=destination.get() if Path(destination.get()).exists() else str(Path.home()))
        if not selected:
            return
        destination.set(selected)
        self.config_data["torrent_download_dir"] = selected
        save_json(CONFIG_PATH, self.config_data)

    def _open_torrent_file(self, window: tk.Toplevel | None = None) -> None:
        selected = filedialog.askopenfilename(title="Selecione um torrent autorizado",
                                              filetypes=[("Arquivo torrent", "*.torrent")])
        if not selected:
            return
        if window and window.winfo_exists():
            window.destroy()
        self.show_torrent_center(selected)

    def _load_torrent_link(self, value: str, window: tk.Toplevel,
                           status: tk.Label) -> None:
        link = value.strip()
        if link.lower().startswith("magnet:"):
            window.destroy()
            self.show_torrent_center(link)
            return
        if not link.lower().startswith(("https://", "http://")):
            status.configure(text="Cole um link magnet: ou uma URL direta para .torrent.",
                             fg=COLORS["danger"])
            return
        status.configure(text="Carregando metadados do torrent…", fg=COLORS["accent"])

        def download() -> None:
            target: Path | None = None
            try:
                request = urllib.request.Request(link, headers={"User-Agent": "LigaDusCria/5.1"})
                with urllib.request.urlopen(request, timeout=25) as response:
                    data = response.read(20 * 1024 * 1024 + 1)
                if len(data) > 20 * 1024 * 1024 or not data.startswith(b"d"):
                    raise ValueError("O endereço não retornou um arquivo .torrent válido.")
                target = TORRENT_DIR / f"{hashlib.sha256(data).hexdigest()[:16]}.torrent"
                target.write_bytes(data)
                decode_torrent_metadata(str(target))
                self.after(0, lambda: self._show_loaded_torrent(window, target))
            except Exception as error:
                if target:
                    target.unlink(missing_ok=True)
                self.after(0, lambda message=str(error): status.configure(
                    text=f"Não foi possível carregar: {message}", fg=COLORS["danger"]))

        threading.Thread(target=download, daemon=True).start()

    def _show_loaded_torrent(self, window: tk.Toplevel, path: Path) -> None:
        if window.winfo_exists():
            window.destroy()
        self.show_torrent_center(str(path))

    def _show_update_center_legacy(self) -> None:
        existing = getattr(self, "update_window", None)
        if existing and existing.winfo_exists():
            existing.lift()
            return
        win = tk.Toplevel(self)
        self.update_window = win
        win.title("Atualizações — Liga Dus Cria")
        win.geometry("610x430")
        win.resizable(False, False)
        win.configure(bg=COLORS["bg"])
        win.transient(self)
        if self.app_icon:
            win.iconphoto(True, self.app_icon)
        card = tk.Frame(win, bg=COLORS["card"], highlightthickness=1,
                        highlightbackground=COLORS["line"])
        card.pack(fill="both", expand=True, padx=28, pady=26)
        tk.Label(card, text="ATUALIZAÇÕES", bg=COLORS["card"], fg=COLORS["text"],
                 font=("Segoe UI", 18, "bold")).pack(anchor="w", padx=26, pady=(24, 4))
        tk.Label(card, text=f"Versão instalada: {CURRENT_VERSION}", bg=COLORS["card"],
                 fg=COLORS["accent"], font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=27)
        self.update_status = tk.Label(card, text="Clique abaixo para procurar uma nova versão.",
                                      bg=COLORS["card"], fg=COLORS["muted"],
                                      wraplength=490, justify="left", font=("Segoe UI", 10))
        self.update_status.pack(anchor="w", padx=27, pady=(28, 18))
        self.download_label = tk.Label(card, text="", bg=COLORS["card"],
                                       fg=COLORS["muted"], font=("Segoe UI", 9))
        self.download_label.pack(anchor="w", padx=27, pady=(0, 8))
        self.download_progress = ttk.Progressbar(card, orient="horizontal", mode="determinate",
                                                 maximum=100, length=490)
        self.download_progress.pack(fill="x", padx=26)
        self.download_percent = tk.Label(card, text="", bg=COLORS["card"],
                                         fg="#ffc400", font=("Segoe UI", 9, "bold"))
        self.download_percent.pack(anchor="e", padx=27, pady=(5, 8))
        self.update_button = tk.Button(card, text="VERIFICAR ATUALIZAÇÕES",
                                       command=lambda: self.check_for_updates(silent=False),
                                       bg=COLORS["accent"], fg="#03120d",
                                       activebackground=COLORS["accent_hover"], relief="flat",
                                       cursor="hand2", font=("Segoe UI", 10, "bold"), pady=12)
        self.update_button.pack(fill="x", padx=26)
        tk.Label(card, text="Downloads são verificados antes da instalação.",
                 bg=COLORS["card"], fg=COLORS["muted"],
                 font=("Segoe UI", 8)).pack(anchor="w", padx=27, pady=14)

    def show_update_center(self) -> None:
        """Modal de atualização com a identidade visual preta e amarela do launcher."""
        existing = getattr(self, "update_window", None)
        if existing and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            return
        win = tk.Toplevel(self)
        self.update_window = win
        win.title("Atualizações — Liga Dus Cria")
        win.geometry("680x480")
        win.resizable(False, False)
        win.configure(bg="#07090b")
        win.transient(self)
        win.protocol("WM_DELETE_WINDOW", self._close_update_window)
        if self.app_icon:
            win.iconphoto(True, self.app_icon)

        shell = tk.Frame(win, bg="#0c0f11", highlightthickness=2,
                         highlightbackground="#ffc400")
        shell.pack(fill="both", expand=True, padx=22, pady=20)
        header = tk.Frame(shell, bg="#0c0f11", height=88)
        header.pack(fill="x", padx=30, pady=(18, 0))
        header.pack_propagate(False)
        if self.app_icon:
            self.update_logo = self.app_icon.subsample(18, 18)
            tk.Label(header, image=self.update_logo, bg="#0c0f11", borderwidth=0).pack(
                side="left", padx=(0, 16))
        heading = tk.Frame(header, bg="#0c0f11")
        heading.pack(side="left", fill="y")
        tk.Label(heading, text="ATUALIZAÇÕES", bg="#0c0f11", fg="#f3f3f3",
                 font=("Bahnschrift Condensed", 25, "bold")).pack(anchor="w", pady=(8, 0))
        tk.Label(heading, text="MANTENHA SUA LIGA SEMPRE ATUALIZADA", bg="#0c0f11",
                 fg="#ffc400", font=("Bahnschrift Condensed", 9, "bold")).pack(anchor="w")

        version = tk.Label(shell, text=f"  VERSÃO INSTALADA  {CURRENT_VERSION}  ",
                           bg="#1b1e21", fg="#ffc400",
                           font=("Bahnschrift Condensed", 10, "bold"), pady=8)
        version.pack(anchor="w", padx=32, pady=(2, 18))
        self.update_status = tk.Label(shell, text="Verificando se existe uma nova versão...",
                                      bg="#0c0f11", fg="#f0f0f0", wraplength=560,
                                      justify="left", anchor="w",
                                      font=("Bahnschrift Condensed", 12, "bold"))
        self.update_status.pack(fill="x", padx=32, pady=(0, 14))
        self.download_label = tk.Label(shell, text="", bg="#0c0f11", fg="#9da1a6",
                                       anchor="w", font=("Segoe UI", 9))
        self.download_label.pack(fill="x", padx=32, pady=(0, 7))

        self.update_progress_canvas = tk.Canvas(shell, height=18, bg="#171a1d",
                                                highlightthickness=1,
                                                highlightbackground="#484b4e")
        self.update_progress_canvas.pack(fill="x", padx=32)
        self.update_progress_fill = self.update_progress_canvas.create_rectangle(
            0, 0, 0, 18, fill="#ffc400", outline="")
        self.download_percent = tk.Label(shell, text="", bg="#0c0f11", fg="#ffc400",
                                         anchor="e", font=("Bahnschrift Condensed", 11, "bold"))
        self.download_percent.pack(fill="x", padx=33, pady=(6, 12))
        self.update_button = tk.Button(shell, text="VERIFICAR ATUALIZAÇÕES",
                                       command=lambda: self.check_for_updates(silent=False),
                                       cursor="hand2", bg="#ffc400", fg="#090909",
                                       activebackground="#ffda2e", activeforeground="#090909",
                                       relief="flat", borderwidth=0,
                                       font=("Bahnschrift Condensed", 14, "bold"), pady=13)
        self.update_button.pack(fill="x", padx=32)
        tk.Label(shell, text="✓ Integridade verificada por SHA-256 antes da instalação",
                 bg="#0c0f11", fg="#767b80",
                 font=("Segoe UI", 8)).pack(anchor="w", padx=33, pady=14)
        self._center_update_window(win)
        win.after(50, lambda: win.grab_set() if win.winfo_exists() else None)

    def _center_update_window(self, window: tk.Toplevel) -> None:
        """Centraliza o modal sobre o launcher em qualquer resolução ou escala."""
        self.update_idletasks()
        window.update_idletasks()
        width, height = 680, 480
        x = self.winfo_rootx() + max((self.winfo_width() - width) // 2, 0)
        y = self.winfo_rooty() + max((self.winfo_height() - height) // 2, 0)
        x = min(max(x, 0), max(window.winfo_screenwidth() - width, 0))
        y = min(max(y, 0), max(window.winfo_screenheight() - height, 0))
        window.geometry(f"{width}x{height}+{x}+{y}")

    def _close_update_window(self) -> None:
        window = getattr(self, "update_window", None)
        if not window or not window.winfo_exists():
            return
        if self.mandatory_update_check or self.update_required:
            window.bell()
            return
        try:
            window.grab_release()
        except tk.TclError:
            pass
        window.destroy()

    def _set_update_progress(self, percent: int) -> None:
        canvas = getattr(self, "update_progress_canvas", None)
        if not canvas or not canvas.winfo_exists():
            return
        canvas.update_idletasks()
        width = max(canvas.winfo_width() - 2, 1)
        canvas.coords(self.update_progress_fill, 0, 0, width * max(0, min(percent, 100)) / 100, 18)

    def _show_update_on_startup(self) -> None:
        self.mandatory_update_check = False
        self.check_for_updates(silent=True)

    @staticmethod
    def _version_tuple(value: str) -> tuple[int, ...]:
        return version_tuple(value)

    def check_for_updates(self, silent: bool = False) -> None:
        manifest_url = self.config_data.get("update_manifest_url") or UPDATE_MANIFEST_URL
        if not manifest_url:
            if not silent:
                status = getattr(self, "update_status", None)
                if status and status.winfo_exists():
                    status.configure(text="O canal de atualização ainda não foi conectado ao endereço de publicação.",
                                     fg=COLORS["danger"])
            return
        status = getattr(self, "update_status", None)
        if status and status.winfo_exists():
            status.configure(text="Procurando nova versão...", fg=COLORS["muted"])
        threading.Thread(target=self._fetch_update_manifest,
                         args=(manifest_url, silent), daemon=True).start()

    def _fetch_update_manifest(self, manifest_url: str, silent: bool) -> None:
        try:
            request = urllib.request.Request(manifest_url, headers={"User-Agent": "Liga-Dus-Cria-Updater"})
            with urllib.request.urlopen(request, timeout=15) as response:
                manifest = validate_update_manifest(
                    json.loads(response.read().decode("utf-8"))
                )
            self.after(0, lambda: self._handle_update_manifest(manifest, silent))
        except (OSError, ValueError, json.JSONDecodeError) as error:
            self.after(0, lambda e=str(error): self._update_failed(e, silent))

    def _handle_update_manifest_legacy(self, manifest: dict, silent: bool) -> None:
        new_version = str(manifest.get("version", "0"))
        if self._version_tuple(new_version) <= self._version_tuple(CURRENT_VERSION):
            status = getattr(self, "update_status", None)
            if status and status.winfo_exists():
                status.configure(text="Você já está usando a versão mais recente.", fg=COLORS["success"])
            elif not silent:
                messagebox.showinfo("Atualizações", "Você já está usando a versão mais recente.")
            return
        notes = str(manifest.get("notes", "Nova versão disponível."))
        if messagebox.askyesno("Atualização disponível",
                               f"A versão {new_version} está disponível.\n\n{notes}\n\nDeseja baixar e instalar agora?"):
            self._download_update(manifest)

    def _update_failed(self, error: str, silent: bool) -> None:
        self.mandatory_update_check = False
        if silent:
            return
        status = getattr(self, "update_status", None)
        if status and status.winfo_exists():
            message = "Não foi possível verificar agora. Confira a internet e tente novamente."
            status.configure(text=message,
                             fg=COLORS["danger"])
            button = getattr(self, "update_button", None)
            if button and button.winfo_exists():
                button.configure(
                    text="TENTAR NOVAMENTE", state="normal",
                    command=lambda: self.check_for_updates(silent=False))
        else:
            messagebox.showerror("Atualizações", error)

    def _download_update_legacy(self, manifest: dict) -> None:
        status = getattr(self, "update_status", None)
        if status and status.winfo_exists():
            status.configure(text="Baixando atualização...", fg=COLORS["accent"])
        progress = tk.Toplevel(self)
        self.download_window = progress
        progress.title("Baixando atualização")
        progress.geometry("520x230")
        progress.resizable(False, False)
        progress.configure(bg=COLORS["bg"])
        progress.transient(self)
        progress.grab_set()
        tk.Label(progress, text="BAIXANDO NOVA VERSÃO", bg=COLORS["bg"], fg=COLORS["text"],
                 font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=28, pady=(28, 5))
        self.download_label = tk.Label(progress, text="Preparando download...", bg=COLORS["bg"],
                                       fg=COLORS["muted"], font=("Segoe UI", 9))
        self.download_label.pack(anchor="w", padx=29, pady=(0, 18))
        self.download_progress = ttk.Progressbar(progress, orient="horizontal", mode="determinate",
                                                 maximum=100, length=460)
        self.download_progress.pack(padx=28, fill="x")
        self.download_percent = tk.Label(progress, text="0%", bg=COLORS["bg"], fg=COLORS["accent"],
                                         font=("Segoe UI", 10, "bold"))
        self.download_percent.pack(anchor="e", padx=29, pady=9)
        threading.Thread(target=self._download_update_worker, args=(manifest,), daemon=True).start()

    def _download_update_worker(self, manifest: dict) -> None:
        partial: Path | None = None
        try:
            manifest = validate_update_manifest(manifest)
            url = manifest["url"]
            expected = manifest["sha256"].lower()
            target_dir = USER_DATA_DIR / "updates"
            target_dir.mkdir(parents=True, exist_ok=True)
            target = target_dir / f"Liga-Dus-Cria-{manifest['version']}.exe"
            partial = target.with_suffix(".exe.part")
            partial.unlink(missing_ok=True)
            request = urllib.request.Request(url, headers={"User-Agent": "Liga-Dus-Cria-Updater"})
            digest = hashlib.sha256()
            with urllib.request.urlopen(request, timeout=60) as response, partial.open("wb") as output:
                total = int(response.headers.get("Content-Length", "0"))
                downloaded = 0
                while chunk := response.read(1024 * 1024):
                    output.write(chunk)
                    digest.update(chunk)
                    downloaded += len(chunk)
                    percent = int(downloaded * 100 / total) if total else 0
                    self.after(0, lambda p=percent, d=downloaded, t=total:
                               self._update_download_progress(p, d, t))
            actual = digest.hexdigest().lower()
            if actual != expected:
                partial.unlink(missing_ok=True)
                raise ValueError("O SHA-256 do arquivo baixado não confere.")
            os.replace(partial, target)
            self.after(0, lambda: self._install_downloaded_update(target))
        except (OSError, KeyError, ValueError) as error:
            if partial:
                partial.unlink(missing_ok=True)
            self.after(0, lambda e=str(error): self._update_failed(e, False))

    def _update_download_progress(self, percent: int, downloaded: int, total: int) -> None:
        if hasattr(self, "update_progress_canvas") and self.update_progress_canvas.winfo_exists():
            self._set_update_progress(percent)
            self.download_percent.configure(text=f"{percent}%" if total else "Baixando...")
            self.download_label.configure(
                text=f"{downloaded / 1048576:.1f} MB de {total / 1048576:.1f} MB" if total
                else f"{downloaded / 1048576:.1f} MB baixados")

    def _install_downloaded_update_legacy(self, installer: Path) -> None:
        window = getattr(self, "download_window", None)
        if window and window.winfo_exists():
            window.grab_release()
            window.destroy()
        if not messagebox.askyesno("Instalar atualização",
                                   "Download concluído e verificado. O launcher será fechado para atualizar. Continuar?"):
            return
        try:
            subprocess.Popen([str(installer), "/VERYSILENT", "/SUPPRESSMSGBOXES",
                              "/NORESTART", "/CLOSEAPPLICATIONS",
                              "/MERGETASKS=!prerequisites,!controllersupport"])
            self.on_close()
        except OSError as error:
            messagebox.showerror("Não foi possível atualizar", str(error))

    def _handle_update_manifest(self, manifest: dict, silent: bool) -> None:
        """Mantém descoberta, download e instalação dentro de uma única janela."""
        try:
            manifest = validate_update_manifest(manifest)
        except ValueError as error:
            self._update_failed(str(error), silent)
            return
        new_version = str(manifest.get("version", "0"))
        if self._version_tuple(new_version) <= self._version_tuple(CURRENT_VERSION):
            if silent and (
                not getattr(self, "update_window", None)
                or not self.update_window.winfo_exists()
            ):
                self.mandatory_update_check = False
                self.update_required = False
                return
            if not getattr(self, "update_window", None) or not self.update_window.winfo_exists():
                self.show_update_center()
            self.update_status.configure(text="Você já está usando a versão mais recente.",
                                         fg=COLORS["success"])
            self.update_button.configure(text="VERIFICAR NOVAMENTE", state="normal",
                                         command=lambda: self.check_for_updates(silent=False))
            if self.mandatory_update_check:
                self.mandatory_update_check = False
                self.update_required = False
                window = getattr(self, "update_window", None)
                if window and window.winfo_exists():
                    try:
                        window.grab_release()
                    except tk.TclError:
                        pass
                    window.destroy()
            return
        if not getattr(self, "update_window", None) or not self.update_window.winfo_exists():
            self.show_update_center()
        notes = str(manifest.get("notes", "Nova versão disponível."))
        minimum_version = str(manifest.get("minimum_version", "")).strip()
        mandatory = bool(manifest.get("mandatory", False))
        if minimum_version and (
            self._version_tuple(CURRENT_VERSION) < self._version_tuple(minimum_version)
        ):
            mandatory = True
        self.mandatory_update_check = False
        self.update_required = mandatory
        self.update_window.protocol("WM_DELETE_WINDOW", self._close_update_window)
        self.update_status.configure(
            text=(
                f"ATUALIZAÇÃO OBRIGATÓRIA {new_version}\n\n{notes}"
                if mandatory
                else f"NOVA VERSÃO {new_version} DISPONÍVEL\n\n{notes}"
            ),
            fg="#ffc400",
        )
        self.update_button.configure(
            text=f"BAIXAR ATUALIZAÇÃO {new_version}", state="normal",
            command=lambda: self._download_update(manifest), bg="#ffc400", fg="#090909")

    def _download_update(self, manifest: dict) -> None:
        if not getattr(self, "update_window", None) or not self.update_window.winfo_exists():
            self.show_update_center()
        self.update_status.configure(text="BAIXANDO NOVA VERSÃO", fg="#ffc400")
        self.download_label.configure(text="Preparando download...")
        self._set_update_progress(0)
        self.download_percent.configure(text="0%")
        self.update_button.configure(text="BAIXANDO...", state="disabled")
        threading.Thread(target=self._download_update_worker, args=(manifest,), daemon=True).start()

    def _install_downloaded_update(self, installer: Path) -> None:
        self.update_status.configure(text="DOWNLOAD CONCLUÍDO E VERIFICADO",
                                     fg=COLORS["success"])
        self.download_label.configure(text="A atualização está pronta para instalar.")
        self._set_update_progress(100)
        self.download_percent.configure(text="100%")
        self.update_button.configure(text="INSTALAR AGORA", state="normal",
                                     command=lambda: self._run_downloaded_update(installer),
                                     bg="#ffc400", fg="#090909")

    def _run_downloaded_update(self, installer: Path) -> None:
        if self._game_still_running():
            self.update_status.configure(
                text="Feche o jogo antes de instalar a atualização.",
                fg=COLORS["danger"],
            )
            self.update_button.configure(text="JOGO AINDA ABERTO", state="normal")
            return
        try:
            self.update_button.configure(text="ABRINDO INSTALADOR...", state="disabled")
            subprocess.Popen([str(installer), "/VERYSILENT", "/SUPPRESSMSGBOXES",
                              "/NORESTART", "/CLOSEAPPLICATIONS",
                              "/MERGETASKS=!prerequisites,!controllersupport"])
            self.on_close()
        except OSError as error:
            self.update_status.configure(text=f"Não foi possível atualizar: {error}",
                                         fg=COLORS["danger"])
            self.update_button.configure(text="TENTAR NOVAMENTE", state="normal")

    def _games(self) -> list[dict]:
        authorized = self.config_data.get("authorized_game_paths", {})
        detected_naruto = detect_library_game("naruto4")
        detected_mk1 = detect_library_game("demo_mk1")
        detected_pes = detect_library_game("demo_pes2021")
        detected_spiderman = detect_library_game("demo_spiderman")
        detected_sparking_zero = detect_library_game("sparking_zero")
        naruto_path = (str(detected_naruto) if detected_naruto.is_file() else
                       authorized.get("naruto4", ""))
        mk1_path = str(detected_mk1) if detected_mk1.is_file() else authorized.get("demo_mk1", "")
        pes_demo_path = (str(detected_pes) if detected_pes.is_file() else
                         authorized.get("demo_pes2021", ""))
        spiderman_path = (str(detected_spiderman) if detected_spiderman.is_file() else
                          authorized.get("demo_spiderman", ""))
        sparking_zero_path = (str(detected_sparking_zero) if detected_sparking_zero.is_file() else
                              authorized.get("sparking_zero", ""))
        mk1_emulator = ""
        mk1_arguments: list[str] = []
        if mk1_path:
            selected_mk1 = Path(mk1_path)
            # Migra automaticamente a seleção do launcher intermediário para o pacote legal.
            if selected_mk1.name.lower() == "launcher.exe":
                local_nsp = selected_mk1.parent / "data" / "games" / "MK1.nsp"
                if local_nsp.is_file():
                    selected_mk1 = local_nsp
                    mk1_path = str(local_nsp)
            if selected_mk1.suffix.lower() == ".nsp" and len(selected_mk1.parents) >= 3:
                game_root = selected_mk1.parents[2]
                ryujinx = game_root / "emu" / "Ryujinx.exe"
                data_root = game_root / "Data"
                if ryujinx.is_file():
                    mk1_emulator = str(ryujinx)
                    mk1_arguments = ["-r", str(data_root), str(selected_mk1)]
        showcase_games = load_library_catalog(APP_DIR / "library_catalog.json")
        return [
            {"id": "naruto4", "name": "Naruto Shippuden Storm 4",
             "path": naruto_path,
             "cover": "assets/covers/naruto-shippuden-storm-4.png",
             "settings": (str(Path(naruto_path).parent / "config.ini") if naruto_path else ""),
             "language": (str(Path(naruto_path).parent / "Language Selector.exe")
                          if naruto_path else "")},
            {"id": "demo_mk1", "name": "Mortal Kombat 1",
             "path": mk1_path, "cover": "assets/covers/mortal-kombat-1.png",
             "settings": mk1_emulator, "settings_args": (["-r", str(Path(mk1_path).parents[2] / "Data")]
                                                            if mk1_emulator and Path(mk1_path).suffix.lower() == ".nsp"
                                                            else []),
             "platform": "SWITCH", "demo": True,
             "emulator": mk1_emulator, "emulator_args": mk1_arguments},
            {"id": "demo_pes2021", "name": "eFootball PES 2021 — Demonstração",
             "path": pes_demo_path, "cover": "assets/covers/efootball-pes-2021.png",
             "settings": (str(Path(pes_demo_path).parent / "Settings.exe") if (pes_demo_path and (Path(pes_demo_path).parent / "Settings.exe").is_file())
                          else (
                              str(
                                  Path.home() / "Documents" / "Jogos"
                                  / "eFootball PES 2021" / "Settings.exe"
                              )
                              if (
                                  Path.home() / "Documents" / "Jogos"
                                  / "eFootball PES 2021" / "Settings.exe"
                              ).is_file()
                              else ""
                          )),
             "platform": "PC", "demo": True},
            {"id": "demo_spiderman", "name": "Marvel's Spider-Man: Miles Morales",
             "path": spiderman_path,
             "cover": "assets/covers/marvels-spider-man-miles-morales.png",
             "settings": "", "platform": "DEMO", "demo": True},
            {"id": "sparking_zero", "name": "DRAGON BALL: Sparking! ZERO",
             "path": sparking_zero_path,
             "cover": "assets/covers/dragon-ball-sparking-zero.png",
             "settings": "", "platform": "PC"},
        ] + showcase_games

    def _selected_game(self) -> dict:
        return next((game for game in self._games() if game["id"] == self.selected_game_id),
                    self._games()[0])

    def _selected_game_path(self) -> Path:
        return Path(str(self._selected_game().get("path", "")))

    def select_game(self, game_id: str) -> None:
        games = self._filtered_library_games()
        if not games:
            return
        selected_index = next((index for index, game in enumerate(games)
                               if game["id"] == game_id), 0)
        target_page = selected_index // 3
        self.library_page = target_page
        self.selected_game_id = game_id
        if hasattr(self, "library_cards_frame") and self.library_cards_frame.winfo_exists():
            self._refresh_library_selection()
        else:
            self.show_library()

    def _change_library_page(self, delta: int) -> None:
        games = self._filtered_library_games()
        if not games:
            return
        last_page = max(0, (len(games) - 1) // 3)
        new_page = min(max(self.library_page + delta, 0), last_page)
        if new_page == self.library_page:
            return
        self.library_page = new_page
        self.selected_game_id = games[new_page * 3]["id"]
        self._render_library_cards()

    def _refresh_library_selection(self) -> None:
        """Atualiza cartões e detalhes sem reconstruir a página inteira."""
        self._render_library_cards()

    def _game_path(self) -> Path:
        return Path(self.config_data["game_path"])

    def _game_exists(self) -> bool:
        return self._game_is_installed(self._selected_game())

    def _game_status(self) -> str:
        if self._selected_game().get("locked"):
            return "● Em breve na Liga Dus Cria"
        return "● Pronto para jogar" if self._game_exists() else "● Instalação não localizada"

    def _play_button_text(self) -> str:
        if self._selected_game().get("locked"):
            return "EM BREVE"
        if not self._game_exists():
            return "LOCALIZAR JOGO"
        return "▶   JOGAR AGORA"

    def _choose_authorized_game(self) -> Path | None:
        filetypes = [("Aplicativos do Windows", "*.exe")]
        if self.selected_game_id == "demo_mk1":
            filetypes = [("Jogo Nintendo Switch obtido legalmente", "*.nsp"),
                         ("Aplicativos do Windows", "*.exe")]
        selected = filedialog.askopenfilename(
            title=f"Localize sua instalação autorizada de {self._selected_game()['name']}",
            filetypes=filetypes,
        )
        if not selected:
            return None
        paths = dict(self.config_data.get("authorized_game_paths", {}))
        paths[self.selected_game_id] = selected
        self.config_data["authorized_game_paths"] = paths
        save_json(CONFIG_PATH, self.config_data)
        return Path(selected)

    def _short_path(self) -> str:
        value = str(self._game_path())
        return value if len(value) <= 72 else "…" + value[-71:]

    def choose_game(self) -> None:
        selected = filedialog.askopenfilename(
            title="Selecione o executável do jogo",
            filetypes=[("Aplicativos do Windows", "*.exe"), ("Todos os arquivos", "*.*")],
            initialdir=str(self._game_path().parent),
        )
        if not selected:
            return
        self.config_data["game_path"] = selected
        save_json(CONFIG_PATH, self.config_data)
        self.path_label.configure(text="Instalação protegida • caminho oculto")
        self.play_status.configure(text=self._game_status(),
                                   fg=COLORS["success"] if self._game_exists() else COLORS["danger"])

    def launch_game(self) -> None:
        """Mostra o Memory Card antes da validação dos controles e da abertura."""
        if self._selected_game().get("locked"):
            messagebox.showinfo(
                "Em breve",
                f"{self._selected_game()['name']} ainda nao esta disponivel no launcher.",
            )
            return
        game = self._selected_game_path()
        if not game.is_file():
            selected = self._choose_authorized_game()
            if not selected:
                return
            game = selected
            self._render_library_cards()
        if self._game_still_running():
            self.play_status.configure(text="● Jogo já está aberto", fg=COLORS["success"])
            return
        self._show_save_card_modal(game)

    def _launch_game_after_save_selection(self) -> None:
        if self._selected_game().get("locked"):
            messagebox.showinfo(
                "Em breve",
                f"{self._selected_game()['name']} ainda nao esta disponivel no launcher.",
            )
            return
        game = self._selected_game_path()
        if not game.is_file():
            selected = self._choose_authorized_game()
            if not selected:
                return
            game = selected
            self._render_library_cards()
        if self._game_still_running():
            self.play_status.configure(text="● Jogo já está aberto", fg=COLORS["success"])
            return
        self.controller_recovery_attempted = False
        self.controller_recovery_blocked_by_elevation = False
        directinput_controller = self._directinput_controller_count()
        raw_hid_controller = self._raw_hid_controller_count()
        xinput_controller = self._xinput_controller_count()
        physical_controller = self._physical_controller_count(
            directinput_controller,
            raw_hid_controller,
            xinput_controller,
        )
        if xinput_controller:
            expected = min(
                4,
                max(1, physical_controller, xinput_controller),
            )
            self.expected_xinput_controllers = expected
            self.play_status.configure(
                text=f"● Validando {expected} controle"
                f"{'s' if expected != 1 else ''}...",
                fg=COLORS["accent"],
            )
            self._wait_for_controller_bridge(game, 0)
            return
        if physical_controller:
            if self._start_controller_bridge():
                expected = min(4, max(1, physical_controller))
                self.expected_xinput_controllers = expected
                self.play_status.configure(
                    text=f"● Preparando {expected} controle"
                    f"{'s' if expected != 1 else ''}...",
                                           fg=COLORS["accent"])
                self._wait_for_controller_bridge(game, 0)
            return
        # A enumeração do Windows pode demorar após conectar por Bluetooth/USB.
        # Força o DS4Windows e os perfis P1/P2 antes de concluir que não há controle.
        if self._start_controller_bridge(silent=True):
            # Se o Bluetooth ainda estiver terminando de enumerar, aguarda ao
            # menos uma saída funcional. A contagem física será atualizada
            # durante a espera e aumentará para P2/P3/P4 quando necessário.
            expected = 1
            self.expected_xinput_controllers = expected
            self.play_status.configure(
                text="● Ativando controle Bluetooth/USB...",
                fg=COLORS["accent"],
            )
            self._wait_for_controller_bridge(game, 0)
            return
        self.play_status.configure(text="● Controle não respondeu", fg=COLORS["danger"])
        messagebox.showinfo(
            "Controle não funcional",
            "Não foi possível iniciar o suporte a controles.\n\n"
            "Reconecte por Bluetooth ou USB e tente novamente. O jogo não foi aberto.",
        )

    def _save_card_root(self) -> Path:
        safe_id = re.sub(r"[^a-zA-Z0-9_.-]+", "_", self.selected_game_id)
        return SAVE_CARDS_DIR / safe_id

    def _load_save_cards(self) -> dict:
        path = self._save_card_root() / "cards.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("cards"), list):
                return data
        except (OSError, json.JSONDecodeError):
            pass
        return {"active_id": "", "cards": []}

    def _write_save_cards(self, data: dict) -> None:
        self._save_card_root().mkdir(parents=True, exist_ok=True)
        save_json(self._save_card_root() / "cards.json", data)

    @staticmethod
    def _pes_patch_save_key(card: dict) -> str:
        patch = str(card.get("patch", "legends")).strip().casefold()
        aliases = {
            "lendas": "legends",
            "brasil_classico": "brasil-classico",
            "classico": "brasil-classico",
            "lendas-2026": "legends-2026",
            "legends_2026": "legends-2026",
        }
        patch = aliases.get(patch, patch)
        return (
            patch
            if patch in {"2026", "brasil-classico", "legends", "legends-2026"}
            else "legends"
        )

    def _save_card_directory(self, card: dict) -> Path:
        """Mantem cada save do PES dentro da pasta do patch correspondente."""
        card_id = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(card["id"]))
        if self.selected_game_id == "demo_pes2021":
            return (
                self._save_card_root()
                / "patches"
                / self._pes_patch_save_key(card)
                / card_id
            )
        return self._save_card_root() / card_id

    def _save_card_files(self, card: dict) -> Path:
        return self._save_card_directory(card) / "files"

    def _migrate_legacy_save_card_folder(self, card: dict) -> None:
        """Move o formato antigo <jogo>/<id> para <jogo>/patches/<patch>/<id>."""
        if self.selected_game_id != "demo_pes2021":
            return
        legacy = self._save_card_root() / str(card["id"])
        destination = self._save_card_directory(card)
        if legacy == destination or not legacy.exists():
            return
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            legacy.replace(destination)
            return
        # Uma migracao interrompida pode deixar as duas pastas. Une os arquivos
        # sem apagar a copia antiga; assim nenhum progresso do usuario se perde.
        self._copy_save_contents(legacy, destination)

    @staticmethod
    def _replace_known_broken_save(path: Path, fixed_save: Path) -> bool:
        if not path.is_file() or not fixed_save.is_file():
            return False
        try:
            current_hash = hashlib.sha256(path.read_bytes()).hexdigest().upper()
            if current_hash not in BRASIL_CLASSICO_BROKEN_SAVE_HASHES:
                return False
            temporary = path.with_name(f"{path.name}.ldc-fix")
            shutil.copy2(fixed_save, temporary)
            temporary.replace(path)
            return True
        except OSError:
            return False

    def _apply_brasil_classico_save_fix(self, card: dict, data: dict) -> None:
        """Corrige apenas a versão conhecida com IDs antigos de uniforme."""
        fixed_save = (
            USER_DATA_DIR / "patch-fixes" / "brasil-classico" / "EDIT00000000"
        )
        card_save = self._save_card_files(card) / "EDIT00000000"
        self._replace_known_broken_save(card_save, fixed_save)
        if str(data.get("active_id", "")) == str(card["id"]):
            save_path = self._detected_save_path()
            if save_path is not None:
                self._replace_known_broken_save(
                    save_path / "EDIT00000000", fixed_save
                )

    def _seed_legends_2026_save(
        self,
        card: dict,
        legends: dict,
        data: dict,
    ) -> bool:
        """Clona o save Lendas e troca somente o EDIT pelo mesclado 2026."""
        files = self._save_card_files(card)
        fixed_edit = (
            USER_DATA_DIR
            / "patch-fixes"
            / "lendas-selecoes-2026"
            / "EDIT00000000"
        )
        try:
            existing = [item for item in files.iterdir() if item.is_file()]
        except OSError:
            existing = []
        if len(existing) >= 100 and (files / "EDIT00000000").is_file():
            return True
        if not fixed_edit.is_file():
            return False

        source = self._save_card_files(legends)
        try:
            source_files = [item for item in source.iterdir() if item.is_file()]
        except OSError:
            source_files = []
        # Nunca use o save ativo do jogo como fonte: ele pode pertencer a outro
        # patch e sobrescrever o cartão Lendas durante uma migração. O cartão
        # combinado só é criado quando a cópia Lendas está realmente completa.
        if len(source_files) < 100:
            return False
        try:
            if files.exists():
                self._remove_save_tree(files)
            self._copy_save_contents(source, files)
            shutil.copy2(fixed_edit, files / "EDIT00000000")
            card["updated_at"] = datetime.now().isoformat(timespec="seconds")
            self._write_save_cards(data)
            return True
        except OSError:
            return False

    def _ensure_pes_patch_cards(self, data: dict) -> list[dict]:
        """Mantém três Memory Cards fixos, um para cada patch instalado do PES."""
        cards = data.setdefault("cards", [])
        active_id = str(data.get("active_id", ""))
        active = next(
            (item for item in cards if str(item.get("id", "")) == active_id),
            None,
        )
        changed = False

        patch_2026 = next(
            (
                item
                for item in cards
                if str(item.get("patch", "")).casefold() == "2026"
                or (
                    not item.get("patch")
                    and "2026" in str(item.get("nickname", "")).casefold()
                )
            ),
            None,
        )
        legends = next(
            (
                item
                for item in cards
                if str(item.get("patch", "")).casefold() in {"legends", "lendas"}
                or (
                    not item.get("patch")
                    and "lenda" in str(item.get("nickname", "")).casefold()
                )
            ),
            None,
        )
        brasil_classico = next(
            (
                item
                for item in cards
                if str(item.get("patch", "")).casefold()
                in {"brasil-classico", "brasil_classico", "classico"}
                or (
                    not item.get("patch")
                    and "brasil cl" in str(item.get("nickname", "")).casefold()
                )
            ),
            None,
        )
        legends_2026 = next(
            (
                item
                for item in cards
                if self._pes_patch_save_key(item) == "legends-2026"
            ),
            None,
        )

        # O save que já estava ativo pertence ao patch atual (Lendas).
        if legends is None:
            legends = active or next(
                (item for item in cards if item is not patch_2026),
                None,
            )
            if legends is None:
                legends = {
                    "id": uuid.uuid4().hex,
                    "created_at": datetime.now().isoformat(timespec="seconds"),
                    "updated_at": "",
                }
                cards.append(legends)
            legends["patch"] = "legends"
            changed = True

        if patch_2026 is None:
            patch_2026 = {
                "id": uuid.uuid4().hex,
                "nickname": "PES 2026",
                "patch": "2026",
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "updated_at": "",
            }
            cards.append(patch_2026)
            changed = True

        if brasil_classico is None:
            brasil_classico = {
                "id": uuid.uuid4().hex,
                "nickname": "PES Brasil Clássico",
                "patch": "brasil-classico",
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "updated_at": "",
            }
            cards.append(brasil_classico)
            changed = True

        if legends_2026 is None:
            legends_2026 = {
                "id": uuid.uuid4().hex,
                "nickname": "Lendas + Seleções 2026",
                "patch": "legends-2026",
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "updated_at": "",
            }
            cards.append(legends_2026)
            changed = True

        normalized = (
            (patch_2026, "PES 2026", "2026"),
            (brasil_classico, "PES Brasil Clássico", "brasil-classico"),
            (legends, "PES Lendas", "legends"),
            (legends_2026, "Lendas + Seleções 2026", "legends-2026"),
        )
        for card, nickname, patch in normalized:
            if card.get("nickname") != nickname or card.get("patch") != patch:
                card["nickname"] = nickname
                card["patch"] = patch
                changed = True
        for card in cards:
            if self._pes_patch_save_key(card) in {
                "2026", "brasil-classico", "legends", "legends-2026"
            }:
                self._migrate_legacy_save_card_folder(card)
                self._save_card_files(card).mkdir(parents=True, exist_ok=True)

        valid_ids = {str(card["id"]) for card in cards}
        if str(data.get("active_id", "")) not in valid_ids:
            data["active_id"] = legends["id"]
            changed = True
        for card in cards:
            if self._pes_patch_save_key(card) == "brasil-classico":
                self._apply_brasil_classico_save_fix(card, data)
        self._seed_legends_2026_save(legends_2026, legends, data)
        if changed:
            self._write_save_cards(data)
        return [patch_2026, brasil_classico, legends, legends_2026]

    def _detected_save_path(self) -> Path | None:
        configured = self.__dict__.get("config_data", {}).get("game_save_paths", {})
        configured_value = str(configured.get(self.selected_game_id, "")).strip()
        configured_path = Path(configured_value) if configured_value else None
        if configured_path and configured_path.is_dir():
            return configured_path
        documents = Path.home() / "Documents"
        local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        candidates: list[Path] = []
        if self.selected_game_id == "demo_pes2021":
            root = documents / "KONAMI" / "eFootball PES 2021 SEASON UPDATE"
            if root.is_dir():
                candidates.extend(
                    child / "save"
                    for child in root.iterdir()
                    if child.is_dir() and child.name.isdigit()
                )
        elif self.selected_game_id == "sparking_zero":
            candidates.append(local / "SparkingZERO" / "Saved" / "SaveGames")
        elif self.selected_game_id == "demo_spiderman":
            candidates.extend([
                documents / "Marvel's Spider-Man Miles Morales",
                documents / "Marvels Spider-Man Miles Morales",
            ])
        return next((path for path in candidates if path.is_dir()), None)

    @staticmethod
    def _safe_save_path(path: Path) -> bool:
        try:
            resolved = path.resolve()
            home = Path.home().resolve()
        except OSError:
            return False
        return (
            resolved.is_dir()
            and resolved != Path(resolved.anchor)
            and resolved != home
            and len(resolved.parts) >= 4
        )

    @staticmethod
    def _copy_save_contents(source: Path, destination: Path) -> None:
        destination.mkdir(parents=True, exist_ok=True)
        for item in source.iterdir():
            target = destination / item.name
            if item.is_dir():
                shutil.copytree(item, target, dirs_exist_ok=True)
            elif item.is_file():
                shutil.copy2(item, target)

    @staticmethod
    def _remove_save_tree(path: Path) -> None:
        """Remove somente uma árvore temporária, inclusive itens somente leitura."""
        if not path.exists():
            return

        def make_writable_and_retry(function, target, _error) -> None:
            os.chmod(target, stat.S_IREAD | stat.S_IWRITE)
            function(target)

        shutil.rmtree(path, onexc=make_writable_and_retry)

    def _snapshot_save_card(self, card: dict, save_path: Path) -> bool:
        if not self._safe_save_path(save_path):
            return False
        files = self._save_card_files(card)
        temporary = files.with_name("files-new")
        try:
            if temporary.exists():
                self._remove_save_tree(temporary)
            self._copy_save_contents(save_path, temporary)
            if files.exists():
                old = files.with_name("files-old")
                if old.exists():
                    self._remove_save_tree(old)
                files.replace(old)
                temporary.replace(files)
                self._remove_save_tree(old)
            else:
                temporary.replace(files)
            card["updated_at"] = datetime.now().isoformat(timespec="seconds")
            return True
        except OSError as error:
            messagebox.showerror(
                "Memory Card", f"Não foi possível guardar o save atual.\n\n{error}"
            )
            return False

    def _pes_patch_card_ready(self, card: dict) -> bool:
        """Impede que os patches 2026 sejam iniciados com um card incompleto."""
        patch = str(card.get("patch", "")).casefold()
        if patch not in {"2026", "brasil-classico", "legends-2026"}:
            return True
        files = self._save_card_files(card)
        required = {"EDIT00000000", "SYSTEM00000000", "FILELIST00000000"}
        try:
            names = {item.name for item in files.iterdir() if item.is_file()}
        except OSError:
            names = set()
        missing = sorted(required - names)
        if len(names) >= 100 and not missing:
            return True
        patch_name = (
            "Brasil Clássico"
            if patch == "brasil-classico"
            else "Lendas + Seleções 2026"
            if patch == "legends-2026"
            else "2026"
        )
        detail = "\n".join(missing) if missing else "arquivos do save 2026"
        messagebox.showerror(
            f"Memory Card {patch_name} incompleto",
            "O jogo não será aberto com um save vazio ou de outro patch.\n\n"
            f"Está faltando:\n{detail}\n\n"
            "Execute o reparo do Liga Dus Cria e tente novamente.",
        )
        return False

    def _activate_save_card(self, card: dict, save_path: Path, data: dict) -> bool:
        if not self._safe_save_path(save_path):
            return False
        current = next(
            (item for item in data["cards"] if item["id"] == data.get("active_id")),
            None,
        )
        if current and current["id"] == card["id"]:
            if self.selected_game_id == "demo_pes2021":
                self.selected_pes_patch = str(card.get("patch", "legends"))
            self.active_save_card = {
                "game_id": self.selected_game_id,
                "card_id": card["id"],
                "save_path": str(save_path),
            }
            return True
        if current and current["id"] != card["id"]:
            if not self._snapshot_save_card(current, save_path):
                return False
        source = self._save_card_files(card)
        source.mkdir(parents=True, exist_ok=True)
        staging = save_path.with_name(f"{save_path.name}.ldc-new")
        backup = save_path.with_name(f"{save_path.name}.ldc-backup")
        original_moved = False
        try:
            if staging.exists():
                self._remove_save_tree(staging)
            self._copy_save_contents(source, staging)
            if backup.exists():
                self._remove_save_tree(backup)
            save_path.replace(backup)
            original_moved = True
            staging.replace(save_path)
            data["active_id"] = card["id"]
            self._write_save_cards(data)
            if self.selected_game_id == "demo_pes2021":
                self.selected_pes_patch = str(card.get("patch", "legends"))
            self.active_save_card = {
                "game_id": self.selected_game_id,
                "card_id": card["id"],
                "save_path": str(save_path),
            }
            try:
                self._remove_save_tree(backup)
            except OSError:
                # O cartão anterior já foi salvo. Uma sobra de recuperação não
                # deve transformar uma troca concluída em erro para o usuário.
                pass
            return True
        except OSError as error:
            if original_moved and backup.exists():
                try:
                    if save_path.exists():
                        self._remove_save_tree(save_path)
                    backup.replace(save_path)
                except OSError:
                    pass
            messagebox.showerror(
                "Memory Card", f"Não foi possível carregar esse save.\n\n{error}"
            )
            return False

    def _create_save_card(
        self, save_path: Path, data: dict, copy_current: bool
    ) -> dict | None:
        nickname = simpledialog.askstring(
            "Novo Memory Card", "Digite um apelido para este save:", parent=self
        )
        if not nickname or not nickname.strip():
            return None
        nickname = nickname.strip()[:40]
        if any(item.get("nickname", "").casefold() == nickname.casefold()
               for item in data["cards"]):
            messagebox.showwarning("Memory Card", "Já existe um save com esse apelido.")
            return None
        card = {
            "id": uuid.uuid4().hex,
            "nickname": nickname,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "updated_at": "",
        }
        data["cards"].append(card)
        files = self._save_card_root() / card["id"] / "files"
        try:
            files.mkdir(parents=True, exist_ok=True)
            if copy_current:
                self._copy_save_contents(save_path, files)
                card["updated_at"] = datetime.now().isoformat(timespec="seconds")
            self._write_save_cards(data)
            return card
        except OSError as error:
            data["cards"].remove(card)
            messagebox.showerror("Memory Card", str(error))
            return None

    def _create_pes_patch_save_card(
        self,
        save_path: Path,
        data: dict,
        patch: str,
        source_card: dict,
    ) -> dict | None:
        """Cria outro save dentro do patch, partindo de um save valido dele."""
        nickname = simpledialog.askstring(
            "Novo save do patch",
            "Digite um apelido para este save:",
            parent=self,
        )
        if not nickname or not nickname.strip():
            return None
        nickname = nickname.strip()[:40]
        patch = self._pes_patch_save_key({"patch": patch})
        if any(
            self._pes_patch_save_key(item) == patch
            and str(item.get("nickname", "")).casefold() == nickname.casefold()
            for item in data["cards"]
        ):
            messagebox.showwarning(
                "Memory Card",
                "Ja existe um save com esse apelido neste patch.",
            )
            return None

        # Se a origem esta ativa, registra primeiro as alteracoes mais recentes
        # feitas no jogo antes de clona-la para o novo save.
        if str(data.get("active_id", "")) == str(source_card["id"]):
            if not self._snapshot_save_card(source_card, save_path):
                return None

        card = {
            "id": uuid.uuid4().hex,
            "nickname": nickname,
            "patch": patch,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        }
        files = self._save_card_files(card)
        source = self._save_card_files(source_card)
        try:
            files.mkdir(parents=True, exist_ok=False)
            self._copy_save_contents(source, files)
            data["cards"].append(card)
            self._write_save_cards(data)
            return card
        except OSError as error:
            if files.parent.exists():
                try:
                    self._remove_save_tree(files.parent)
                except OSError:
                    pass
            messagebox.showerror(
                "Memory Card",
                f"Nao foi possivel criar o novo save.\n\n{error}",
            )
            return None

    def _choose_save_folder(self) -> Path | None:
        selected = filedialog.askdirectory(
            title=f"Selecione a pasta de saves de {self._selected_game()['name']}",
            mustexist=True,
        )
        path = Path(selected) if selected else None
        if not path or not self._safe_save_path(path):
            if selected:
                messagebox.showwarning(
                    "Pasta não permitida",
                    "Escolha somente a pasta específica onde esse jogo grava os saves.",
                )
            return None
        configured = dict(self.config_data.get("game_save_paths", {}))
        configured[self.selected_game_id] = str(path)
        self.config_data["game_save_paths"] = configured
        save_json(CONFIG_PATH, self.config_data)
        return path

    def _show_pes_patch_save_modal(
        self,
        patch_window: tk.Toplevel,
        save_path: Path,
        data: dict,
        patch: str,
    ) -> None:
        """Depois do patch, sempre pergunta qual save usar ou se deve criar outro."""
        patch = self._pes_patch_save_key({"patch": patch})
        cards = [
            card
            for card in data["cards"]
            if self._pes_patch_save_key(card) == patch
        ]
        if not cards:
            return

        names = {
            "2026": "PATCH 2026",
            "brasil-classico": "BRASIL CLÁSSICO",
            "legends": "PATCH LENDAS",
            "legends-2026": "LENDAS + SELEÇÕES 2026",
        }
        win = tk.Toplevel(patch_window)
        win.title(f"Save — {names[patch]}")
        win.geometry("660x500")
        win.resizable(False, False)
        win.configure(bg=COLORS["bg"])
        win.transient(patch_window)
        win.grab_set()
        win.lift()
        win.attributes("-topmost", True)
        win.after(400, lambda: win.attributes("-topmost", False))
        win.after(50, win.focus_force)

        tk.Label(
            win,
            text=f"ESCOLHA O SAVE — {names[patch]}",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=("Bahnschrift Condensed", 21, "bold"),
        ).pack(anchor="w", padx=28, pady=(24, 2))
        tk.Label(
            win,
            text=(
                "Use um save existente ou crie outro separado para este patch.\n"
                "Cada save fica guardado em sua própria pasta."
            ),
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            justify="left",
            font=("Segoe UI", 9),
        ).pack(anchor="w", padx=28, pady=(0, 14))

        listbox = tk.Listbox(
            win,
            bg=COLORS["card"],
            fg=COLORS["text"],
            selectbackground=COLORS["accent"],
            selectforeground="#090909",
            relief="flat",
            borderwidth=0,
            font=("Segoe UI", 11),
            height=10,
        )
        listbox.pack(fill="both", expand=True, padx=28)

        active_id = str(data.get("active_id", ""))
        default_index = 0
        for index, card in enumerate(cards):
            active = "  • EM USO" if str(card["id"]) == active_id else ""
            listbox.insert("end", f"  {card['nickname']}{active}")
            if str(card["id"]) == active_id:
                default_index = index
        listbox.selection_set(default_index)

        def selected_card() -> dict:
            selection = listbox.curselection()
            return cards[selection[0] if selection else default_index]

        def launch(card: dict) -> None:
            if not self._pes_patch_card_ready(card):
                return
            if not self._activate_save_card(card, save_path, data):
                return
            win.destroy()
            patch_window.destroy()
            self._launch_game_after_save_selection()

        def create_new() -> None:
            card = self._create_pes_patch_save_card(
                save_path,
                data,
                patch,
                selected_card(),
            )
            if card:
                launch(card)

        def close() -> None:
            win.destroy()
            if patch_window.winfo_exists():
                patch_window.grab_set()
                patch_window.focus_force()

        actions = tk.Frame(win, bg=COLORS["bg"])
        actions.pack(fill="x", padx=28, pady=20)
        tk.Button(
            actions,
            text="CRIAR NOVO SAVE",
            command=create_new,
            bg=COLORS["card"],
            fg=COLORS["text"],
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=14,
            pady=11,
        ).pack(side="left")
        tk.Button(
            actions,
            text="USAR SAVE EXISTENTE",
            command=lambda: launch(selected_card()),
            bg=COLORS["accent"],
            fg="#090909",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=16,
            pady=11,
        ).pack(side="right")
        listbox.bind("<Double-Button-1>", lambda _event: launch(selected_card()))
        win.protocol("WM_DELETE_WINDOW", close)

    def _show_pes_patch_modal(
        self,
        save_path: Path,
        data: dict,
        patch_cards: list[dict],
    ) -> None:
        """Mostra os quatro patches do PES como cartões selecionáveis."""
        win = tk.Toplevel(self)
        win.title("Patch e Memory Card — Liga Dus Cria")
        win.geometry("1260x500")
        win.resizable(False, False)
        win.configure(bg=COLORS["bg"])
        win.transient(self)
        win.grab_set()
        win.lift()
        win.attributes("-topmost", True)
        win.after(500, lambda: win.attributes("-topmost", False))
        win.after(50, win.focus_force)

        tk.Label(
            win,
            text="ESCOLHA O PATCH DO PES 2021",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=("Bahnschrift Condensed", 22, "bold"),
        ).pack(anchor="w", padx=28, pady=(24, 2))
        tk.Label(
            win,
            text=(
                "Cada patch usa seu próprio Sider e seu próprio Memory Card.\n"
                "As edições e o progresso de um não serão misturados com o outro."
            ),
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            justify="left",
            font=("Segoe UI", 9),
        ).pack(anchor="w", padx=28, pady=(0, 18))

        default_id = str(data.get("active_id", ""))
        if default_id not in {str(card["id"]) for card in patch_cards}:
            active = next(
                (
                    card
                    for card in data["cards"]
                    if str(card["id"]) == default_id
                ),
                None,
            )
            active_patch = self._pes_patch_save_key(active or {})
            representative = next(
                (
                    card
                    for card in patch_cards
                    if self._pes_patch_save_key(card) == active_patch
                ),
                patch_cards[-1],
            )
            default_id = str(representative["id"])
        selected_id = tk.StringVar(value=default_id)
        panels: dict[str, tk.Frame] = {}

        cards_row = tk.Frame(win, bg=COLORS["bg"])
        cards_row.pack(fill="both", expand=True, padx=28)

        def select(card_id: str) -> None:
            selected_id.set(card_id)
            for current_id, panel in panels.items():
                chosen = current_id == card_id
                panel.configure(
                    highlightbackground=(
                        COLORS["accent"] if chosen else COLORS["line"]
                    ),
                    highlightthickness=3 if chosen else 1,
                )

        for card in patch_cards:
            card_id = str(card["id"])
            patch = str(card.get("patch", "")).casefold()
            patch_save_count = sum(
                1
                for item in data["cards"]
                if self._pes_patch_save_key(item) == self._pes_patch_save_key(card)
            )
            is_2026 = patch == "2026"
            is_brasil_classico = patch == "brasil-classico"
            is_legends_2026 = patch == "legends-2026"
            panel = tk.Frame(
                cards_row,
                bg=COLORS["card"],
                cursor="hand2",
                highlightbackground=COLORS["line"],
                highlightthickness=1,
                width=285,
                height=205,
            )
            panel.pack(side="left", fill="both", expand=True, padx=6)
            panel.pack_propagate(False)
            panels[card_id] = panel

            tk.Label(
                panel,
                text=(
                    "PATCH 2026"
                    if is_2026
                    else "BRASIL CLÁSSICO"
                    if is_brasil_classico
                    else "LENDAS + 2026"
                    if is_legends_2026
                    else "PATCH LENDAS"
                ),
                bg=COLORS["card"],
                fg=COLORS["accent"],
                font=("Bahnschrift Condensed", 21, "bold"),
            ).pack(anchor="w", padx=20, pady=(22, 4))
            tk.Label(
                panel,
                text=(
                    "Sider antigo • temporada 2026"
                    if is_2026
                    else "2026 + 6 seleções históricas"
                    if is_brasil_classico
                    else "Lendas + 110 seleções atuais"
                    if is_legends_2026
                    else "Sider atual • edição Lendas"
                ),
                bg=COLORS["card"],
                fg=COLORS["text"],
                font=("Segoe UI", 10, "bold"),
            ).pack(anchor="w", padx=20)
            tk.Label(
                panel,
                text=(
                    f"{patch_save_count} save"
                    f"{'s' if patch_save_count != 1 else ''} separado"
                    f"{'s' if patch_save_count != 1 else ''}\npara este patch"
                    + (
                        "\n\n● SAVE EM USO"
                        if card_id == str(data.get("active_id", ""))
                        else "\n\n○ SAVE DISPONÍVEL"
                    )
                ),
                bg=COLORS["card"],
                fg=(
                    COLORS["success"]
                    if card_id == str(data.get("active_id", ""))
                    else COLORS["muted"]
                ),
                justify="left",
                font=("Segoe UI", 9),
            ).pack(anchor="w", padx=20, pady=(18, 0))

            def bind_card(widget: tk.Widget, identifier: str = card_id) -> None:
                widget.bind("<Button-1>", lambda _event: select(identifier))
                for child in widget.winfo_children():
                    bind_card(child, identifier)

            bind_card(panel)

        select(default_id)

        def play() -> None:
            card = next(
                (
                    item
                    for item in patch_cards
                    if str(item["id"]) == selected_id.get()
                ),
                None,
            )
            if card:
                self._show_pes_patch_save_modal(
                    win,
                    save_path,
                    data,
                    self._pes_patch_save_key(card),
                )

        actions = tk.Frame(win, bg=COLORS["bg"])
        actions.pack(fill="x", padx=28, pady=20)
        tk.Button(
            actions,
            text="JOGAR COM O PATCH ESCOLHIDO",
            command=play,
            bg=COLORS["accent"],
            fg="#090909",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=18,
            pady=11,
        ).pack(side="right")

    def _show_save_card_modal(self, game: Path) -> None:
        save_path = self._detected_save_path() or self._choose_save_folder()
        if not save_path:
            return
        data = self._load_save_cards()
        if self.selected_game_id == "demo_pes2021":
            patch_cards = self._ensure_pes_patch_cards(data)
            self._show_pes_patch_modal(save_path, data, patch_cards)
            return
        if not data["cards"]:
            initial = {
                "id": uuid.uuid4().hex,
                "nickname": "Meu save atual",
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "updated_at": "",
            }
            data["cards"].append(initial)
            data["active_id"] = initial["id"]
            (self._save_card_root() / initial["id"] / "files").mkdir(
                parents=True, exist_ok=True
            )
            self._write_save_cards(data)

        win = tk.Toplevel(self)
        win.title("Memory Card — Liga Dus Cria")
        win.geometry("620x470")
        win.resizable(False, False)
        win.configure(bg=COLORS["bg"])
        win.transient(self)
        win.grab_set()
        win.lift()
        win.attributes("-topmost", True)
        win.after(500, lambda: win.attributes("-topmost", False))
        win.after(50, win.focus_force)
        tk.Label(
            win, text="ESCOLHA SEU MEMORY CARD", bg=COLORS["bg"],
            fg=COLORS["text"], font=("Bahnschrift Condensed", 22, "bold"),
        ).pack(anchor="w", padx=28, pady=(24, 2))
        tk.Label(
            win,
            text=f"{self._selected_game()['name']}\n"
                 "Cada apelido mantém suas edições e progresso separados.",
            bg=COLORS["bg"], fg=COLORS["muted"], justify="left",
            font=("Segoe UI", 9),
        ).pack(anchor="w", padx=28, pady=(0, 14))
        listbox = tk.Listbox(
            win, bg=COLORS["card"], fg=COLORS["text"],
            selectbackground=COLORS["accent"], selectforeground="#090909",
            relief="flat", borderwidth=0, font=("Segoe UI", 11), height=9,
        )
        listbox.pack(fill="both", expand=True, padx=28)

        def refresh(select_id: str = "") -> None:
            listbox.delete(0, "end")
            for index, item in enumerate(data["cards"]):
                active = "  • EM USO" if item["id"] == data.get("active_id") else ""
                listbox.insert("end", f"  {item['nickname']}{active}")
                if item["id"] == select_id:
                    listbox.selection_set(index)
            if not listbox.curselection() and data["cards"]:
                listbox.selection_set(0)

        def create(copy_current: bool) -> None:
            card = self._create_save_card(save_path, data, copy_current)
            if card:
                refresh(card["id"])

        def play() -> None:
            selection = listbox.curselection()
            card = data["cards"][selection[0]] if selection else None
            if card and self._activate_save_card(card, save_path, data):
                win.destroy()
                self._launch_game_after_save_selection()

        refresh(data.get("active_id", ""))
        actions = tk.Frame(win, bg=COLORS["bg"])
        actions.pack(fill="x", padx=28, pady=18)
        tk.Button(
            actions, text="NOVO LIMPO", command=lambda: create(False),
            bg=COLORS["card"], fg=COLORS["text"], relief="flat",
            font=("Segoe UI", 9, "bold"), padx=12, pady=10,
        ).pack(side="left")
        tk.Button(
            actions, text="COPIAR SAVE ATUAL", command=lambda: create(True),
            bg=COLORS["card"], fg=COLORS["text"], relief="flat",
            font=("Segoe UI", 9, "bold"), padx=12, pady=10,
        ).pack(side="left", padx=8)
        tk.Button(
            actions, text="JOGAR COM ESTE SAVE", command=play,
            bg=COLORS["accent"], fg="#090909", relief="flat",
            font=("Segoe UI", 9, "bold"), padx=15, pady=10,
        ).pack(side="right")
        listbox.bind("<Double-Button-1>", lambda _event: play())

    def _save_active_memory_card(self) -> None:
        active = self.active_save_card
        if not active:
            return
        data = self._load_save_cards()
        card = next(
            (item for item in data["cards"] if item["id"] == active.get("card_id")),
            None,
        )
        path = Path(str(active.get("save_path", "")))
        if card and self._snapshot_save_card(card, path):
            self._write_save_cards(data)
        self.active_save_card = None

    def _start_game_process(self, game: Path, sider_ready: bool = False) -> None:
        try:
            self._stop_menu_music()
            if (
                game.name.lower() == "pes2021.exe"
                and not sider_ready
            ):
                self._backup_pes_controller_settings()
                if not self._prepare_pes_sider(game):
                    self._play_menu_music()
                    return
                self.play_status.configure(
                    text="● Sider preparado — iniciando PES 2021...",
                    fg=COLORS["accent"],
                )
                self.after(1200, lambda: self._start_game_process(game, sider_ready=True))
                return
            emulator = self._selected_game().get("emulator")
            if emulator:
                emulator_path = Path(emulator)
                if not emulator_path.is_file():
                    messagebox.showwarning("Emulador não encontrado",
                                           "Instale o PCSX2 para abrir este jogo de PS2.")
                    self._play_menu_music()
                    return
                if self.selected_game_id == "demo_mk1":
                    if not self._configure_ryujinx_controller(emulator_path):
                        self._play_menu_music()
                        return
                emulator_args = self._selected_game().get("emulator_args", [])
                command = ([str(emulator_path)] + list(emulator_args)
                           if emulator_args else [str(emulator_path), "-batch", str(game)])
                working_dir = emulator_path.parent
            else:
                command = [str(game)]
                working_dir = game.parent
            preferred_language = self.config_data.get(
                "preferred_language", "Português (Brasil)"
            )
            if (
                self.selected_game_id == "sparking_zero"
                and preferred_language == "Português (Brasil)"
            ):
                # Os pacotes de dublagem PT-BR substituem o banco de voz inglês.
                # A cultura mantém menus/legendas em português; no menu de voz
                # oficial do jogo, "Inglês" passa a reproduzir a dublagem.
                command.append("-culture=pt-BR")
            startupinfo = None
            creationflags = 0
            game_environment = os.environ.copy()
            language_code = {
                "Português (Brasil)": "pt_BR", "English": "en_US",
                "Español": "es_ES", "Français": "fr_FR", "Deutsch": "de_DE",
                "Italiano": "it_IT", "日本語": "ja_JP",
            }.get(preferred_language, "")
            if language_code:
                # Jogos que aceitam preferência regional pelo ambiente recebem o idioma;
                # os demais simplesmente ignoram estas variáveis e usam o nativo.
                game_environment["LANG"] = language_code
                game_environment["LANGUAGE"] = language_code
                game_environment["LC_ALL"] = language_code
            if self.selected_game_id == "sparking_zero":
                self._prepare_sparking_zero_mods(game)
            # O processo do Ryujinx também é dono da janela gráfica. Ocultar o
            # processo aqui esconderia o jogo junto com o console.
            self.game_process = subprocess.Popen(command, cwd=str(working_dir),
                                                 startupinfo=startupinfo,
                                                 creationflags=creationflags,
                                                 env=game_environment)
            self.game_pid = self.game_process.pid
            self.game_executable_name = Path(command[0]).name.lower()
            self.game_window_executable_names = {self.game_executable_name}
            if self.selected_game_id == "sparking_zero":
                self.game_window_executable_names.add(
                    "sparkingzero-win64-shipping.exe"
                )
            voice_pack_count = int(getattr(self, "sparking_voice_pack_count", 0))
            self.play_status.configure(
                text=(
                    f"● Patch e {voice_pack_count} pacotes de voz carregados"
                    if self.selected_game_id == "sparking_zero" and voice_pack_count
                    else "● Jogo iniciado — abrindo janela..."
                ),
                fg=COLORS["success"],
            )
            self._set_game_running_ui()
            # Mantém o launcher visível e traz a janela do jogo para frente quando ela aparecer.
            self.window_focus_attempts = 0
            self.after(700, self._focus_game_window)
            self.window_mode_attempts = 0
            for delay in (600, 1600, 3500, 6500, 10000):
                self.after(delay, self._apply_game_display_mode)
            if emulator:
                for delay in (150, 700, 1800, 3500):
                    self.after(delay, self._hide_emulator_console)
            if self.selected_game_id == "sparking_zero":
                for delay in (500, 1200, 2500, 4500, 7000, 10000):
                    self.after(delay, self._hide_sparking_zero_console)
            if self.config_data.get("minimize_while_playing", True):
                self.after(1800, self._minimize_launcher_for_game)
            self.after(1000, self._watch_standalone_game)
        except OSError as error:
            self._play_menu_music()
            if getattr(error, "winerror", None) == 740 and sys.platform == "win32":
                self._start_elevated_game(game)
            else:
                messagebox.showerror("Não foi possível iniciar", str(error))

    def _minimize_launcher_for_game(self) -> None:
        if self._game_still_running():
            self.iconify()

    def _prepare_sparking_zero_mods(self, game: Path) -> None:
        """Mantém o bootstrapper e as vozes instaladas ativos na abertura direta."""
        win64 = game.parent / "SparkingZERO" / "Binaries" / "Win64"
        bootstrapper = win64 / "Reloaded.Mod.Loader.Bootstrapper.asi"
        paks = game.parent / "SparkingZERO" / "Content" / "Paks"
        voice_packs = []
        if paks.is_dir():
            try:
                voice_packs = [
                    item
                    for item in paks.rglob("*.pak")
                    if any(
                        marker in str(item).casefold()
                        for marker in ("ptbr", "pt-br", "dublad")
                    )
                ]
            except OSError:
                voice_packs = []
        self.sparking_voice_pack_count = len(voice_packs)
        reloaded_config = (
            Path(os.environ.get("APPDATA", ""))
            / "Reloaded-Mod-Loader-II"
            / "ReloadedII.json"
        )
        if bootstrapper.is_file() and reloaded_config.is_file():
            try:
                settings = json.loads(reloaded_config.read_text(encoding="utf-8"))
                if isinstance(settings, dict) and settings.get("ShowConsole", True):
                    settings["ShowConsole"] = False
                    atomic_write_json(reloaded_config, settings)
            except (OSError, json.JSONDecodeError):
                pass
        if voice_packs:
            self.play_status.configure(
                text=f"● Patch carregado — {len(voice_packs)} pacote"
                f"{'s' if len(voice_packs) != 1 else ''} de voz detectado"
                f"{'s' if len(voice_packs) != 1 else ''}",
                fg=COLORS["success"],
            )

    def _hide_sparking_zero_console(self) -> None:
        """Oculta somente o console de diagnóstico criado pelo mod Reloaded-II."""
        if sys.platform != "win32":
            return
        user32 = ctypes.windll.user32
        callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        diagnostic_title = "sparkingzero-win64-shipping.exe"
        terminal_window_classes = {
            "consolewindowclass",
            "cascadia_hosting_window_class",
        }
        terminal_processes = {
            "windowsterminal.exe",
            "openconsole.exe",
            "conhost.exe",
            "cmd.exe",
            "powershell.exe",
            "pwsh.exe",
        }

        def hide_window(hwnd: int, _lparam: int) -> bool:
            title_length = user32.GetWindowTextLengthW(hwnd)
            if not title_length:
                return True
            title = ctypes.create_unicode_buffer(title_length + 1)
            user32.GetWindowTextW(hwnd, title, title_length + 1)
            if diagnostic_title not in title.value.lower():
                return True
            class_name = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, class_name, len(class_name))
            window_class = class_name.value.lower()
            process_id = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
            process_name = self._process_image_name(process_id.value)
            # A janela gráfica pertence ao executável Shipping e normalmente usa
            # UnrealWindow. A janela de diagnóstico pertence ao console/terminal.
            if (
                window_class == "unrealwindow"
                or hwnd == getattr(self, "game_window", None)
            ):
                return True
            if (
                window_class in terminal_window_classes
                or process_name in terminal_processes
                or process_id.value != getattr(self, "game_pid", None)
            ):
                user32.ShowWindow(hwnd, 0)
            return True

        user32.EnumWindows(callback_type(hide_window), 0)

    def _backup_pes_controller_settings(self) -> None:
        """Preserva a configuração nativa do PES antes de iniciar a integração."""
        settings = (
            Path.home()
            / "Documents"
            / "KONAMI"
            / "eFootball PES 2021 SEASON UPDATE"
            / "settings.dat"
        )
        backup = settings.with_name("settings.controller-backup.dat")
        try:
            if settings.is_file() and not backup.exists():
                shutil.copy2(settings, backup)
        except OSError:
            pass

    def _prepare_pes_sider(self, game: Path) -> bool:
        """Inicia o Sider da instalação selecionada antes do PES 2021."""
        patch = str(getattr(self, "selected_pes_patch", "legends")).casefold()
        is_patch_2026 = patch == "2026"
        is_brasil_classico = patch == "brasil-classico"
        is_legends_2026 = patch == "legends-2026"
        if is_patch_2026:
            sider = game.parent / "sider-7.1.4" / "sider.exe"
            patch_name = "2026"
        elif is_brasil_classico:
            sider = game.parent / "sider-brasil-classico" / "sider.exe"
            patch_name = "Brasil Clássico"
        elif is_legends_2026:
            sider = game.parent / "sider-lendas-selecoes-2026" / "sider.exe"
            patch_name = "Lendas + Seleções 2026"
        else:
            sider = game.parent / "sider.exe"
            patch_name = "Lendas"
        if not sider.is_file():
            messagebox.showwarning(
                f"Sider do patch {patch_name} não encontrado",
                "O jogo não será aberto com o patch errado.\n\n"
                f"Arquivo esperado:\n{sider}",
            )
            return False
        if is_patch_2026 and not self._restore_pes_sider_full_mode(sider):
            return False
        if not self._disable_sider_steam_autostart(sider):
            return False
        if self.sider_process and self.sider_process.poll() is None:
            tracked_path = Path(str(self.sider_process.args[0])).resolve()
            if tracked_path == sider.resolve():
                return True
            self._terminate_pes_sider()
        if self._running_process_ids({"sider.exe"}):
            if self._running_process_ids({"pes2021.exe"}):
                return True
            subprocess.run(
                ["taskkill", "/IM", "sider.exe", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        try:
            startupinfo = None
            creationflags = 0
            if sys.platform == "win32":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 0
                creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            self.sider_process = subprocess.Popen(
                [str(sider)],
                cwd=str(sider.parent),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                startupinfo=startupinfo,
                creationflags=creationflags,
            )
            self.sider_started_by_launcher = True
            return True
        except (AttributeError, OSError) as error:
            messagebox.showerror(
                "Não foi possível iniciar o Sider",
                f"{error}\n\nArquivo: {sider}",
            )
            self.sider_process = None
            self.sider_started_by_launcher = False
            return False

    def _restore_pes_sider_full_mode(self, sider: Path) -> bool:
        """Reativa os módulos do Sider 2026 que versões anteriores desabilitaram."""
        config = sider.parent / "sider.ini"
        backup = config.with_name("sider.full-mods-backup.ini")
        if not config.is_file() or not backup.is_file():
            return True
        try:
            current = config.read_text(encoding="utf-8")
            if "modo seguro Liga Dus Cria" in current:
                config.write_text(backup.read_text(encoding="utf-8"), encoding="utf-8")
            return True
        except OSError as error:
            messagebox.showerror(
                "Não foi possível preparar o patch 2026",
                f"Os módulos do Sider antigo não puderam ser reativados.\n\n{error}",
            )
            return False

    def _hide_sider_windows(self) -> None:
        """Oculta as janelas do Sider sem encerrar a injeção no PES."""
        if sys.platform != "win32":
            return
        try:
            process_ids = self._running_process_ids({"sider.exe"})
            if not process_ids:
                return
            user32 = ctypes.windll.user32
            callback_type = ctypes.WINFUNCTYPE(
                wintypes.BOOL, wintypes.HWND, wintypes.LPARAM
            )

            def hide_window(hwnd: int, _lparam: int) -> bool:
                process_id = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
                if process_id.value in process_ids:
                    user32.ShowWindow(hwnd, 0)  # SW_HIDE
                return True

            user32.EnumWindows(callback_type(hide_window), 0)
        except (AttributeError, OSError, ValueError):
            pass

    def _configure_pes_sider_safe_mode(self, sider: Path) -> bool:
        """Mantém os LiveCPK, mas desativa scripts incompatíveis com este PES."""
        config = sider.parent / "sider.ini"
        if not config.is_file():
            return True
        backup = config.with_name("sider.full-mods-backup.ini")
        try:
            original = config.read_text(encoding="utf-8")
            if not backup.exists():
                shutil.copy2(config, backup)
            updated_lines: list[str] = []
            for line in original.splitlines(keepends=True):
                content = line.lstrip()
                lowered = content.casefold()
                indentation = line[:len(line) - len(content)]
                if lowered.startswith("lua.module"):
                    updated_lines.append(
                        f"{indentation}; modo seguro Liga Dus Cria: {content}"
                    )
                elif lowered.startswith("lua.enabled"):
                    updated_lines.append(f"{indentation}lua.enabled = 0\n")
                elif lowered.startswith("luajit.ext.enabled"):
                    updated_lines.append(f"{indentation}luajit.ext.enabled = 0\n")
                elif lowered.startswith("overlay.enabled"):
                    updated_lines.append(f"{indentation}overlay.enabled = 0\n")
                else:
                    updated_lines.append(line)
            config.write_text("".join(updated_lines), encoding="utf-8")
            return True
        except OSError as error:
            messagebox.showerror(
                "Não foi possível preparar o Sider",
                f"O modo seguro do Sider não pôde ser aplicado.\n\n{error}",
            )
            return False

    def _disable_sider_steam_autostart(self, sider: Path) -> bool:
        """Impede o Sider de chamar steam:, pois o launcher abre o PES localmente."""
        config = sider.parent / "sider.ini"
        if not config.is_file():
            return True
        try:
            original = config.read_text(encoding="utf-8")
            updated_lines: list[str] = []
            changed = False
            for line in original.splitlines(keepends=True):
                content = line.lstrip()
                if (
                    content.lower().startswith("start.game")
                    and content.partition("=")[2].strip().strip('"')
                ):
                    indentation = line[:len(line) - len(content)]
                    updated_lines.append(
                        f"{indentation}; Liga Dus Cria abre o jogo após preparar o Sider:\n"
                    )
                    updated_lines.append(f"{indentation}; {content}")
                    updated_lines.append(f'{indentation}start.game = ""\n')
                    changed = True
                else:
                    updated_lines.append(line)
            if changed:
                config.write_text("".join(updated_lines), encoding="utf-8")
            return True
        except OSError as error:
            messagebox.showerror(
                "Não foi possível preparar o Sider",
                "O Liga Dus Cria não conseguiu desativar a abertura automática "
                f"do Steam no sider.ini.\n\n{error}",
            )
            return False

    def _terminate_pes_sider(self) -> None:
        """Encerra apenas o Sider iniciado por esta sessão do launcher."""
        process = self.sider_process
        if self.sider_started_by_launcher and process and process.poll() is None:
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=8,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except (OSError, subprocess.TimeoutExpired):
                try:
                    process.terminate()
                except OSError:
                    pass
        self.sider_process = None
        self.sider_started_by_launcher = False

    def _focus_game_window(self) -> None:
        """Traz a janela do jogo para frente sem esconder o launcher."""
        if sys.platform != "win32" or not getattr(self, "game_executable_name", ""):
            return
        hwnd = self._find_game_window()
        if not hwnd:
            self.window_focus_attempts = getattr(self, "window_focus_attempts", 0) + 1
            if self.window_focus_attempts < 40:
                self.after(500, self._focus_game_window)
            return
        try:
            user32 = ctypes.windll.user32
            mode = self.config_data.get("game_display_mode", "Tela cheia sem bordas")
            if mode == "Janela maximizada":
                user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
            elif mode == "Iniciar minimizado":
                user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE
            elif mode == "Tela cheia sem bordas":
                user32.ShowWindow(hwnd, 5)  # SW_SHOW, sem restaurar o tamanho anterior
            else:
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.BringWindowToTop(hwnd)
            if mode != "Iniciar minimizado":
                user32.SetForegroundWindow(hwnd)
            self.play_status.configure(text="● Jogo aberto", fg=COLORS["success"])
        except (AttributeError, OSError, tk.TclError):
            pass
    def _apply_game_display_mode(self) -> None:
        """Aplica e reafirma o modo escolhido enquanto a janela do jogo inicializa."""
        if sys.platform != "win32" or not getattr(self, "game_executable_name", ""):
            return
        hwnd = self._find_game_window()
        if not hwnd:
            self.window_mode_attempts = getattr(self, "window_mode_attempts", 0) + 1
            if self.window_mode_attempts < 40:
                self.after(500, self._apply_game_display_mode)
            return
        user32 = ctypes.windll.user32
        mode = self.config_data.get("game_display_mode", "Tela cheia sem bordas")
        if (
            self.selected_game_id == "demo_pes2021"
            and mode not in ("Janela", "Iniciar minimizado")
        ):
            # O PES costuma restaurar o próprio estilo depois da tela inicial.
            # Maximizado e tela cheia usam borda zero para preencher o monitor.
            mode = "Tela cheia sem bordas"
        graphics = self.config_data.get("graphics_profile", {})
        try:
            selected_width, selected_height = (
                int(value.strip())
                for value in graphics.get("resolution", "1920 x 1080").split("x")
            )
        except (AttributeError, TypeError, ValueError):
            selected_width, selected_height = 1920, 1080
        if mode == "Tela cheia sem bordas":
            style = user32.GetWindowLongW(hwnd, -16)
            borderless_style = (style & ~0x00CF0000) | 0x80000000
            user32.SetWindowLongW(hwnd, -16, borderless_style)

            class RECT(ctypes.Structure):
                _fields_ = [
                    ("left", ctypes.c_long),
                    ("top", ctypes.c_long),
                    ("right", ctypes.c_long),
                    ("bottom", ctypes.c_long),
                ]

            class MONITORINFO(ctypes.Structure):
                _fields_ = [
                    ("cbSize", wintypes.DWORD),
                    ("rcMonitor", RECT),
                    ("rcWork", RECT),
                    ("dwFlags", wintypes.DWORD),
                ]

            monitor = user32.MonitorFromWindow(hwnd, 2)
            monitor_info = MONITORINFO()
            monitor_info.cbSize = ctypes.sizeof(monitor_info)
            if monitor and user32.GetMonitorInfoW(monitor, ctypes.byref(monitor_info)):
                left = monitor_info.rcMonitor.left
                top = monitor_info.rcMonitor.top
                width = monitor_info.rcMonitor.right - left
                height = monitor_info.rcMonitor.bottom - top
            else:
                left = top = 0
                width = user32.GetSystemMetrics(0)
                height = user32.GetSystemMetrics(1)
            user32.ShowWindow(hwnd, 5)
            user32.SetWindowPos(
                hwnd, -1, left, top, width, height,
                0x0020 | 0x0040 | 0x0010,
            )
            user32.SetWindowPos(
                hwnd, -2, left, top, width, height,
                0x0020 | 0x0040 | 0x0010,
            )
        elif mode == "Janela maximizada":
            user32.ShowWindow(hwnd, 3)
        elif mode == "Iniciar minimizado":
            user32.ShowWindow(hwnd, 6)
        else:
            user32.ShowWindow(hwnd, 9)
            screen_width = user32.GetSystemMetrics(0)
            screen_height = user32.GetSystemMetrics(1)
            left = max(0, (screen_width - selected_width) // 2)
            top = max(0, (screen_height - selected_height) // 2)
            user32.SetWindowPos(
                hwnd, 0, left, top, selected_width, selected_height,
                0x0020 | 0x0040,
            )

    def _hide_emulator_console(self) -> None:
        """Oculta somente o console de diagnóstico; mantém a janela do jogo visível."""
        if sys.platform != "win32":
            return
        user32 = ctypes.windll.user32
        callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def hide_console(hwnd: int, _lparam: int) -> bool:
            length = user32.GetWindowTextLengthW(hwnd)
            if not length:
                return True
            title = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, title, length + 1)
            if "Ryujinx Console" in title.value:
                user32.ShowWindow(hwnd, 0)
            return True

        user32.EnumWindows(callback_type(hide_console), 0)

    def _start_elevated_game(self, game: Path) -> None:
        """Solicita o UAC quando a instalação autorizada exige administrador."""
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", str(game), None, str(game.parent), 1
        )
        if result <= 32:
            if result == 5:
                self.play_status.configure(text="● Permissão de administrador cancelada",
                                           fg=COLORS["danger"])
                return
            messagebox.showerror("Não foi possível iniciar",
                                 f"O Windows não conseguiu abrir o jogo como administrador (código {result}).")
            return
        self.game_process = None
        self.game_pid = None
        self.game_executable_name = game.name.lower()
        self.game_window_executable_names = {self.game_executable_name}
        if self.selected_game_id == "sparking_zero":
            self.game_window_executable_names.add("sparkingzero-win64-shipping.exe")
        self.play_status.configure(text="● Jogo iniciado como administrador", fg=COLORS["success"])
        self._set_game_running_ui()
        self.window_focus_attempts = 0
        self.window_mode_attempts = 0
        self.after(800, self._focus_game_window)
        for delay in (900, 2200, 5000, 9000):
            self.after(delay, self._apply_game_display_mode)
        if self.selected_game_id == "sparking_zero":
            for delay in (900, 2000, 4500, 8000):
                self.after(delay, self._hide_sparking_zero_console)
        self.after(1200, self._watch_standalone_game)

    def _set_game_running_ui(self) -> None:
        button = getattr(self, "play_button", None)
        if button and button.winfo_exists():
            button.configure(text="■   FECHAR JOGO", command=self.confirm_close_game,
                             bg=COLORS["danger"], fg="white", activebackground="#f43f5e")

    def confirm_close_game(self) -> None:
        if not self._game_still_running():
            self.show_library()
            return
        if messagebox.askyesno("Fechar jogo",
                               "Deseja realmente fechar o jogo? O progresso não salvo poderá ser perdido."):
            self.close_game()

    def _controller_bridge_path(self) -> Path:
        installed = Path(sys.executable).resolve().parent / "controller-support" / "DS4Windows" / "DS4Windows.exe"
        development = APP_DIR / "controller-support" / "DS4Windows" / "DS4Windows.exe"
        return installed if installed.is_file() else development

    def _ryujinx_xinput_device_id(self, emulator_path: Path) -> str:
        """Obtém o identificador SDL usado pelo Ryujinx para o controle XInput."""
        sdl_path = emulator_path.parent / "SDL2.dll"
        if not sdl_path.is_file() or sys.platform != "win32":
            return ""
        sdl = None
        initialized = False
        try:
            sdl = ctypes.WinDLL(str(sdl_path))
            sdl.SDL_InitSubSystem.argtypes = [ctypes.c_uint32]
            sdl.SDL_InitSubSystem.restype = ctypes.c_int
            sdl.SDL_NumJoysticks.restype = ctypes.c_int
            sdl.SDL_IsGameController.argtypes = [ctypes.c_int]
            sdl.SDL_IsGameController.restype = ctypes.c_int
            sdl.SDL_GameControllerMappingForDeviceIndex.argtypes = [ctypes.c_int]
            sdl.SDL_GameControllerMappingForDeviceIndex.restype = ctypes.c_void_p
            sdl.SDL_free.argtypes = [ctypes.c_void_p]
            sdl.SDL_QuitSubSystem.argtypes = [ctypes.c_uint32]
            subsystem = 0x00002000
            initialized = sdl.SDL_InitSubSystem(subsystem) == 0
            if not initialized:
                return ""
            fallback = ""
            for index in range(max(0, sdl.SDL_NumJoysticks())):
                if not sdl.SDL_IsGameController(index):
                    continue
                pointer = sdl.SDL_GameControllerMappingForDeviceIndex(index)
                if not pointer:
                    continue
                try:
                    mapping = ctypes.string_at(pointer).decode("utf-8", "ignore")
                finally:
                    sdl.SDL_free(pointer)
                fields = mapping.split(",")
                guid_text = fields[0].strip()
                if len(guid_text) == 32:
                    dotnet_guid = str(uuid.UUID(bytes_le=bytes.fromhex(guid_text)))
                    device_id = f"{index}-{dotnet_guid}"
                    name = fields[1].lower() if len(fields) > 1 else ""
                    # DS4Windows publica dois dispositivos: o DualShock físico e o
                    # Xbox 360 virtual. Ryujinx deve receber somente o virtual.
                    is_virtual_xbox = ("xbox" in name or "xinput" in name or
                                       ("5e04" in guid_text and "8e02" in guid_text))
                    if is_virtual_xbox:
                        return device_id
                    if not fallback:
                        fallback = device_id
            return fallback
        except (OSError, ValueError, AttributeError):
            return ""
        finally:
            if sdl is not None and initialized:
                try:
                    sdl.SDL_QuitSubSystem(0x00002000)
                except (OSError, AttributeError):
                    pass
        return ""

    def _configure_ryujinx_controller(self, emulator_path: Path) -> bool:
        """Configura o Jogador 1 como Pro Controller completo via XInput."""
        if not self._xinput_controller_count():
            messagebox.showwarning(
                "Controle não preparado",
                "O modo XInput ainda não ficou pronto. Reconecte o controle e tente novamente.",
            )
            return False
        config_path = emulator_path.parent.parent / "Data" / "Config.json"
        if not config_path.is_file():
            messagebox.showwarning("Configuração não encontrada",
                                   "O perfil do Ryujinx não foi localizado.")
            return False
        device_id = self._ryujinx_xinput_device_id(emulator_path)
        if not device_id:
            device_id = "0-00000003-045e-0000-8e02-000000007200"
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
            backup = config_path.with_name("Config.controller-backup.json")
            if not backup.exists():
                shutil.copy2(config_path, backup)
            profile = {
                "left_joycon_stick": {"joystick": "Left", "invert_stick_x": False,
                    "invert_stick_y": False, "rotate90_cw": False,
                    "stick_button": "LeftStick"},
                "right_joycon_stick": {"joystick": "Right", "invert_stick_x": False,
                    "invert_stick_y": False, "rotate90_cw": False,
                    "stick_button": "RightStick"},
                "deadzone_left": 0.1, "deadzone_right": 0.1,
                "range_left": 1.0, "range_right": 1.0, "trigger_threshold": 0.5,
                "motion": {"motion_backend": "GamepadDriver", "sensitivity": 100,
                    "gyro_deadzone": 1, "enable_motion": False},
                "rumble": {"strong_rumble": 1.0, "weak_rumble": 1.0,
                    "enable_rumble": True},
                "left_joycon": {"button_minus": "Back", "button_l": "LeftShoulder",
                    "button_zl": "LeftTrigger", "button_sl": "Unbound",
                    "button_sr": "Unbound", "dpad_up": "DpadUp",
                    "dpad_down": "DpadDown", "dpad_left": "DpadLeft",
                    "dpad_right": "DpadRight"},
                "right_joycon": {"button_plus": "Start", "button_r": "RightShoulder",
                    "button_zr": "RightTrigger", "button_sl": "Unbound",
                    "button_sr": "Unbound", "button_x": "Y", "button_b": "A",
                    "button_y": "X", "button_a": "B"},
                "version": 1, "backend": "GamepadSDL2", "id": device_id,
                "controller_type": "ProController", "player_index": "Player1",
            }
            config["input_config"] = [profile]
            config["enable_keyboard"] = False
            temporary = config_path.with_suffix(".controller.tmp")
            temporary.write_text(json.dumps(config, ensure_ascii=False, indent=2),
                                 encoding="utf-8")
            temporary.replace(config_path)
            self.play_status.configure(text="● Controle configurado — iniciando Mortal Kombat",
                                       fg=COLORS["success"])
            return True
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror("Não foi possível configurar o controle", str(error))
            return False

    def _controller_bridge_running(self) -> bool:
        """Reconhece também uma instância do DS4Windows iniciada anteriormente."""
        if self.controller_process and self.controller_process.poll() is None:
            return True
        return bool(self._running_process_ids({"DS4Windows.exe"}))

    @staticmethod
    def _process_is_elevated(process_id: int) -> bool:
        """Informa se um processo está elevado sem exigir privilégios administrativos."""
        if sys.platform != "win32" or not process_id:
            return False
        process_handle = None
        token_handle = wintypes.HANDLE()
        kernel32 = None
        try:
            kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)
            advapi32 = ctypes.WinDLL("advapi32.dll", use_last_error=True)

            class TOKEN_ELEVATION(ctypes.Structure):
                _fields_ = [("TokenIsElevated", wintypes.DWORD)]

            process_handle = kernel32.OpenProcess(0x1000, False, process_id)
            if not process_handle:
                return False
            if not advapi32.OpenProcessToken(
                process_handle,
                0x0008,
                ctypes.byref(token_handle),
            ):
                return False
            elevation = TOKEN_ELEVATION()
            returned = wintypes.DWORD()
            if not advapi32.GetTokenInformation(
                token_handle,
                20,
                ctypes.byref(elevation),
                ctypes.sizeof(elevation),
                ctypes.byref(returned),
            ):
                return False
            return bool(elevation.TokenIsElevated)
        except (AttributeError, OSError, ValueError):
            return False
        finally:
            try:
                if kernel32 is not None and token_handle.value:
                    kernel32.CloseHandle(token_handle)
                if kernel32 is not None and process_handle:
                    kernel32.CloseHandle(process_handle)
            except (AttributeError, OSError):
                pass

    def _restart_controller_bridge(self, slots: int) -> bool:
        """Reinicia uma instância normal travada, preservando o vínculo Bluetooth."""
        bridge = self._controller_bridge_path()
        if not bridge.is_file():
            return False
        process_ids = self._running_process_ids({"DS4Windows.exe"})
        if any(self._process_is_elevated(process_id) for process_id in process_ids):
            # Um processo normal não pode encerrar outro elevado sem gerar UAC.
            # O instalador 7.3.13 encerra essa instância elevada uma única vez.
            self.controller_recovery_blocked_by_elevation = True
            return False
        try:
            if process_ids:
                subprocess.run(
                    ["taskkill", "/IM", "DS4Windows.exe", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            self.controller_process = None
            startupinfo = None
            if sys.platform == "win32":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 6
            self.controller_process = subprocess.Popen(
                [str(bridge), "-m"],
                cwd=str(bridge.parent),
                startupinfo=startupinfo,
            )
            for delay in (250, 900, 2200):
                self.after(delay, self._hide_controller_bridge_windows)
            self.after(1800, lambda: self._reload_ds4_profiles(slots))
            return True
        except (OSError, subprocess.TimeoutExpired):
            self.controller_process = None
            return False

    def _start_controller_bridge(self, silent: bool = False) -> bool:
        bridge = self._controller_bridge_path()
        if not bridge.is_file():
            if not silent:
                messagebox.showwarning("Compatibilidade não instalada",
                                       "Instale novamente o Liga Dus Cria e marque o componente de compatibilidade com controles.")
            return False
        try:
            directinput = self._directinput_controller_count()
            raw_hid = self._raw_hid_controller_count()
            xinput = self._xinput_controller_count()
            detected_controllers = self._physical_controller_count(
                directinput, raw_hid, xinput
            )
            configured_slots = max(
                1, min(4, int(self.config_data.get("controller_slots", 2)))
            )
            manual_slots = bool(self.config_data.get("controller_slots_manual", False))
            controller_slots = (
                max(configured_slots, min(4, detected_controllers))
                if manual_slots
                else max(2, min(4, detected_controllers or configured_slots))
            )
            if controller_slots != configured_slots:
                self.config_data["controller_slots"] = controller_slots
                save_json(CONFIG_PATH, self.config_data)
            needs_profile_upgrade = (
                int(self.config_data.get("controller_profile_version", 0))
                < CONTROLLER_PROFILE_VERSION
            )
            needs_profile_write = (
                needs_profile_upgrade
                or getattr(self, "_controller_profile_slots_written", None)
                != controller_slots
            )
            profile_updated = True
            if needs_profile_write:
                profile_updated = self._write_ds4_universal_profile(controller_slots)
            if profile_updated:
                self._controller_profile_slots_written = controller_slots
            if needs_profile_upgrade and profile_updated:
                # Esta migração é feita uma única vez. Ela elimina a entrada duplicada
                # (controle físico + virtual) que faz alguns jogos alternarem de dispositivo.
                if self._controller_bridge_running():
                    subprocess.run(
                        ["taskkill", "/IM", "DS4Windows.exe", "/F"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                    self.controller_process = None
                self.config_data["controller_profile_version"] = CONTROLLER_PROFILE_VERSION
                save_json(CONFIG_PATH, self.config_data)
            if self._controller_bridge_running():
                self._reload_ds4_profiles(controller_slots)
                self._hide_controller_bridge_windows()
                return True
            startupinfo = None
            if sys.platform == "win32":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 6  # SW_MINIMIZE
            self.controller_process = subprocess.Popen([str(bridge), "-m"], cwd=str(bridge.parent),
                                                       startupinfo=startupinfo)
            # O DS4Windows pode restaurar a janela após concluir a inicialização.
            # Ocultamos novamente em alguns intervalos, mantendo somente o ícone da bandeja.
            for delay in (250, 900, 2200):
                self.after(delay, self._hide_controller_bridge_windows)
            self.after(2400, lambda: self._reload_ds4_profiles(controller_slots))
            return True
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            if not silent:
                messagebox.showerror("Não foi possível preparar o controle", str(error))
            return False

    def _monitor_controllers(self) -> None:
        """Mantém controles conectados preparados, mesmo sem jogo aberto."""
        try:
            latest: dict[str, int] | None = None
            while not self.controller_scan_results.empty():
                latest = self.controller_scan_results.get_nowait()
            if latest is not None:
                self.controller_counts = latest
                self.controller_scan_in_progress = False
            if latest is None and not self.controller_scan_in_progress:
                self.controller_scan_in_progress = True
                threading.Thread(
                    target=self._scan_controller_counts_worker,
                    daemon=True,
                    name="LigaDusCria-ControllerScan",
                ).start()
            counts = self.controller_counts
            physical = counts["directinput"] or counts["hid"]
            if physical:
                if (
                    not self._controller_bridge_running()
                    or int(self.config_data.get("controller_profile_version", 0))
                    < CONTROLLER_PROFILE_VERSION
                ):
                    self._start_controller_bridge(silent=True)
                self._hide_controller_bridge_windows()
            status = getattr(self, "controller_status", None)
            if status and status.winfo_exists():
                total = max(counts.values())
                status.configure(text=self._controller_status_text(counts),
                                 fg=COLORS["success"] if total else COLORS["danger"])
                if hasattr(self, "controller_slots_frame"):
                    self._render_controller_slots()
                if (hasattr(self, "controller_type") and
                        self.controller_type.get() == "Detectar automaticamente"):
                    self._update_controller_diagram()
        finally:
            if self.winfo_exists():
                delay = 400 if self.controller_scan_in_progress else 2500
                self.controller_monitor_job = self.after(delay, self._monitor_controllers)

    def _scan_controller_counts_worker(self) -> None:
        try:
            counts = {
                "xinput": self._xinput_controller_count(),
                "directinput": self._directinput_controller_count(),
                "hid": self._raw_hid_controller_count(),
            }
        except (OSError, ValueError, AttributeError):
            counts = {"xinput": 0, "directinput": 0, "hid": 0}
        self.controller_scan_results.put(counts)

    def _hide_controller_bridge_windows(self) -> None:
        """Mantém o DS4Windows na bandeja, sem janela ou botão próprio na barra de tarefas."""
        if sys.platform != "win32":
            return
        try:
            user32 = ctypes.windll.user32
            callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def hide_window(hwnd: int, _lparam: int) -> bool:
                length = user32.GetWindowTextLengthW(hwnd)
                if not length:
                    return True
                title = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, title, length + 1)
                if "DS4Windows" in title.value:
                    user32.ShowWindow(hwnd, 0)  # SW_HIDE
                return True

            user32.EnumWindows(callback_type(hide_window), 0)
        except (AttributeError, OSError):
            pass

    def _wait_for_controller_bridge(self, game: Path, attempt: int) -> None:
        expected = max(
            1,
            min(4, int(getattr(self, "expected_xinput_controllers", 1))),
        )
        directinput = self._directinput_controller_count()
        raw_hid = self._raw_hid_controller_count()
        xinput_count = self._xinput_controller_count()
        physical_count = self._physical_controller_count(
            directinput,
            raw_hid,
            xinput_count,
        )
        if physical_count > expected:
            expected = min(4, physical_count)
            self.expected_xinput_controllers = expected
        if xinput_count >= expected:
            if int(self.config_data.get("controller_profile_version", 0)) < CONTROLLER_PROFILE_VERSION:
                self._start_controller_bridge(silent=True)
                self.after(500, lambda: self._wait_for_controller_bridge(game, attempt + 1))
                return
            self.play_status.configure(
                text=f"● {expected} "
                f"{'controles prontos' if expected != 1 else 'controle pronto'}"
                " — iniciando jogo",
                fg=COLORS["success"],
            )
            self.after(500, lambda: self._start_game_process(game))
            return
        if (
            attempt >= 6
            and physical_count
            and not self.controller_recovery_attempted
        ):
            self.controller_recovery_attempted = True
            slots = max(
                2,
                expected,
                min(4, int(self.config_data.get("controller_slots", 2))),
            )
            if self._restart_controller_bridge(slots):
                self.play_status.configure(
                    text="● Recuperando o controle Bluetooth/USB...",
                    fg=COLORS["accent"],
                )
                self.after(
                    1200,
                    lambda: self._wait_for_controller_bridge(game, attempt + 1),
                )
                return
        if attempt < 30:
            self.after(500, lambda: self._wait_for_controller_bridge(game, attempt + 1))
            return
        self.play_status.configure(text="● Controle não respondeu", fg=COLORS["danger"])
        if self.controller_recovery_blocked_by_elevation:
            messagebox.showinfo(
                "DS4Windows aberto como administrador",
                "Uma cópia antiga do DS4Windows está aberta como administrador e "
                "bloqueou a recuperação automática.\n\n"
                "Instale a versão 7.3.13 do Liga Dus Cria. O instalador encerrará "
                "essa cópia antiga e o DS4Windows voltará a abrir normalmente, "
                "sem pedido de administrador.",
            )
            return
        messagebox.showinfo(
            "Controle não funcional",
            "O controle foi encontrado, mas o driver virtual não criou todas as "
            "saídas XInput necessárias.\n\n"
            "Reconecte por Bluetooth ou USB. Se continuar, reinstale o componente "
            "de controles para reparar o ViGEmBus. O jogo não foi aberto.",
        )

    def _watch_standalone_game(self) -> None:
        if self._game_still_running():
            self._game_missing_checks = 0
            self.after(1000, self._watch_standalone_game)
            return
        self._game_missing_checks = getattr(self, "_game_missing_checks", 0) + 1
        if self._game_missing_checks < 2:
            self.after(1000, self._watch_standalone_game)
            return
        self._save_active_memory_card()
        self._terminate_pes_sider()
        self.game_process = None
        self.game_pid = None
        self.game_window = None
        self.deiconify()
        self.lift()
        self.show_library()

    def show_game_host(self) -> None:
        self._clear()
        shell = tk.Frame(self.container, bg=COLORS["bg"])
        shell.pack(fill="both", expand=True)
        toolbar = tk.Frame(shell, bg=COLORS["panel"], height=58,
                           highlightthickness=1, highlightbackground=COLORS["line"])
        toolbar.pack(fill="x")
        toolbar.pack_propagate(False)
        if self.app_icon:
            self.game_logo = self.app_icon.subsample(4, 4)
            tk.Label(toolbar, image=self.game_logo, bg=COLORS["panel"],
                     borderwidth=0).pack(side="left", padx=(16, 8))
        tk.Label(toolbar, text="LIGA DUS CRIA", bg=COLORS["panel"], fg=COLORS["text"],
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        self.embed_status = tk.Label(toolbar, text="Preparando o jogo...", bg=COLORS["panel"],
                                     fg=COLORS["muted"], font=("Segoe UI", 9))
        self.embed_status.pack(side="left", padx=24)
        tk.Button(toolbar, text="Fechar jogo", command=self.close_game, cursor="hand2",
                  bg=COLORS["danger"], fg="white", activebackground="#f43f5e",
                  relief="flat", font=("Segoe UI", 9, "bold")).pack(side="right", padx=14, ipady=7, ipadx=8)
        tk.Button(toolbar, text="⚙  Configurações", command=self.launch_settings, cursor="hand2",
                  bg=COLORS["card"], fg=COLORS["text"], activebackground=COLORS["line"],
                  activeforeground=COLORS["text"], relief="flat",
                  font=("Segoe UI", 9, "bold")).pack(side="right", ipady=7, ipadx=8)
        self.game_host = tk.Frame(shell, bg="#000000")
        self.game_host.pack(fill="both", expand=True)
        self.game_host.bind("<Configure>", self._resize_embedded_game)
        self.update_idletasks()

    @staticmethod
    def _process_image_name(pid: int) -> str:
        if sys.platform != "win32" or not pid:
            return ""
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return ""
        try:
            size = wintypes.DWORD(32768)
            buffer = ctypes.create_unicode_buffer(size.value)
            if kernel32.QueryFullProcessImageNameW(
                handle, 0, buffer, ctypes.byref(size)
            ):
                return Path(buffer.value).name.casefold()
            return ""
        finally:
            kernel32.CloseHandle(handle)

    @staticmethod
    def _running_process_ids(executable_names: set[str]) -> set[int]:
        if sys.platform != "win32" or not executable_names:
            return set()
        normalized = {name.casefold() for name in executable_names if name}
        if not normalized:
            return set()
        kernel32 = ctypes.windll.kernel32

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        snapshot = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)
        invalid_handle = ctypes.c_void_p(-1).value
        if snapshot in (0, invalid_handle):
            return set()
        found: set[int] = set()
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(entry)
            if not kernel32.Process32FirstW(snapshot, ctypes.byref(entry)):
                return set()
            while True:
                if entry.szExeFile.casefold() in normalized:
                    found.add(int(entry.th32ProcessID))
                if not kernel32.Process32NextW(snapshot, ctypes.byref(entry)):
                    return found
        finally:
            kernel32.CloseHandle(snapshot)

    def _game_still_running(self) -> bool:
        if self.game_process and self.game_process.poll() is None:
            return True
        names = set(
            getattr(
                self,
                "game_window_executable_names",
                {getattr(self, "game_executable_name", "")},
            )
        )
        return bool(self._running_process_ids(names))

    def _find_game_window(self) -> int | None:
        if sys.platform != "win32" or not getattr(self, "game_executable_name", ""):
            return None
        user32 = ctypes.windll.user32
        found: list[tuple[int, int, int]] = []
        callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        executable_names = set(
            getattr(
                self,
                "game_window_executable_names",
                {self.game_executable_name.casefold()},
            )
        )

        def visit(hwnd: int, _lparam: int) -> bool:
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
                length = user32.GetWindowTextLengthW(hwnd)
                title = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, title, length + 1)
                if "ryujinx console" in title.value.lower():
                    return True
                if self._process_image_name(pid.value) in executable_names:
                    rectangle = wintypes.RECT()
                    user32.GetWindowRect(hwnd, ctypes.byref(rectangle))
                    area = max(0, rectangle.right - rectangle.left) * max(
                        0, rectangle.bottom - rectangle.top
                    )
                    found.append((area, hwnd, pid.value))
            return True

        callback = callback_type(visit)
        user32.EnumWindows(callback, 0)
        if found:
            _, hwnd, pid = max(found)
            self.game_pid = pid
            self.game_window = hwnd
            return hwnd
        return None

    def _try_embed_game(self) -> None:
        hwnd = self._find_game_window()
        if hwnd:
            self._embed_window(hwnd)
            return
        self.embed_attempts += 1
        if self.embed_attempts < 40:
            self.after(500, self._try_embed_game)
        else:
            self.embed_status.configure(
                text="Não foi possível encaixar. Use modo janela nas Configurações.",
                fg=COLORS["danger"],
            )

    def _embed_window(self, hwnd: int) -> None:
        user32 = ctypes.windll.user32
        self.game_window = hwnd
        self._hide_game_taskbar_button(hwnd)
        host_hwnd = self.game_host.winfo_id()
        style = user32.GetWindowLongW(hwnd, -16)
        style = (style & ~0x00C00000 & ~0x00040000 & ~0x80000000) | 0x40000000
        user32.SetWindowLongW(hwnd, -16, style)
        user32.SetParent(hwnd, host_hwnd)
        user32.SetWindowPos(hwnd, 0, 0, 0, self.game_host.winfo_width(),
                            self.game_host.winfo_height(), 0x0040 | 0x0004)
        self.embed_status.configure(text="●  PES 2021 em execução", fg=COLORS["accent"])
        self.after(1000, self._watch_game)

    def _hide_game_taskbar_button(self, hwnd: int) -> None:
        """Transforma a janela do jogo em janela pertencente ao launcher."""
        user32 = ctypes.windll.user32
        root_hwnd = self.winfo_id()
        get_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
        set_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
        get_long.argtypes = [wintypes.HWND, ctypes.c_int]
        get_long.restype = ctypes.c_ssize_t
        set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        set_long.restype = ctypes.c_ssize_t
        ex_style = get_long(hwnd, -20)
        ex_style = (ex_style & ~0x00040000) | 0x00000080
        set_long(hwnd, -20, ex_style)
        set_long(hwnd, -8, root_hwnd)
        user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0,
                            0x0001 | 0x0002 | 0x0004 | 0x0020)

    def _resize_embedded_game(self, _event=None) -> None:
        if self.game_window and hasattr(self, "game_host"):
            ctypes.windll.user32.MoveWindow(
                self.game_window, 0, 0, self.game_host.winfo_width(),
                self.game_host.winfo_height(), True,
            )

    def _watch_game(self) -> None:
        if self.game_window and ctypes.windll.user32.IsWindow(self.game_window):
            self.after(1000, self._watch_game)
        else:
            self._save_active_memory_card()
            self.game_window = None
            self.game_process = None
            self.game_pid = None
            self.show_library()

    def close_game(self) -> None:
        self._terminate_game()
        self._save_active_memory_card()
        self._terminate_pes_sider()
        self.game_window = None
        self.game_process = None
        self.game_pid = None
        self.show_library()

    def _terminate_game(self) -> None:
        process = self.game_process
        pid = self.game_pid or (process.pid if process else None)
        process_ids = {pid} if pid else set()
        process_ids.update(
            self._running_process_ids(
                set(getattr(self, "game_window_executable_names", set()))
            )
        )
        if process and process.poll() is None:
            process_ids.add(process.pid)
        for process_id in process_ids:
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(process_id), "/T", "/F"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except (OSError, subprocess.TimeoutExpired):
                if process and process.pid == process_id:
                    try:
                        process.terminate()
                    except OSError:
                        pass

    def on_close(self) -> None:
        """Mantém o jogo aberto; o botão dedicado continua responsável por encerrá-lo."""
        if self._game_still_running():
            self.iconify()
            return
        self._terminate_pes_sider()
        self._terminate_settings()
        if getattr(self, "controller_monitor_job", None):
            self.after_cancel(self.controller_monitor_job)
            self.controller_monitor_job = None
        self._terminate_controller_bridge()
        self._stop_menu_music()
        self.destroy()

    def _terminate_controller_bridge(self) -> None:
        process = self.controller_process
        if process and process.poll() is None:
            try:
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except (OSError, subprocess.TimeoutExpired):
                pass
        self.controller_process = None

    def launch_settings(self) -> None:
        self.show_settings_center()

    def show_settings_center(self) -> None:
        """Central unificada; grava apenas formatos conhecidos e seguros."""
        existing = getattr(self, "settings_window", None)
        if existing and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            return

        win = tk.Toplevel(self)
        self.settings_window = win
        win.title("Central de Configurações — Liga Dus Cria")
        win.geometry("980x680")
        win.minsize(900, 620)
        win.configure(bg=COLORS["bg"])
        win.transient(self)
        if self.app_icon:
            win.iconphoto(True, self.app_icon)

        header = tk.Frame(win, bg=COLORS["panel"], height=96,
                          highlightthickness=1, highlightbackground=COLORS["line"])
        header.pack(fill="x")
        header.pack_propagate(False)
        if self.app_icon:
            self.settings_logo = self.app_icon.subsample(16, 16)
            tk.Label(header, image=self.settings_logo, bg=COLORS["panel"], borderwidth=0).pack(
                side="left", padx=(26, 16), pady=8)
        tk.Frame(header, bg=COLORS["accent"], width=7).pack(side="right", fill="y")
        tk.Label(header, text="CENTRAL DE CONFIGURAÇÕES", bg=COLORS["panel"],
                 fg=COLORS["text"], font=("Bahnschrift Condensed", 22, "bold")).pack(anchor="w", pady=(18, 0))
        tk.Label(header, text="Imagem, controles e idioma para toda a biblioteca",
                 bg=COLORS["panel"], fg=COLORS["muted"],
                 font=("Bahnschrift Condensed", 9, "bold")).pack(anchor="w")

        body = tk.Frame(win, bg=COLORS["bg"])
        body.pack(fill="both", expand=True, padx=24, pady=20)
        nav = tk.Frame(body, bg=COLORS["panel"], width=210,
                       highlightthickness=1, highlightbackground=COLORS["line"])
        nav.pack(side="left", fill="y", padx=(0, 18))
        nav.pack_propagate(False)
        content = tk.Frame(body, bg=COLORS["card"], highlightthickness=1,
                           highlightbackground=COLORS["line"])
        content.pack(side="left", fill="both", expand=True)

        pages: dict[str, tk.Frame] = {}
        nav_buttons: dict[str, tk.Button] = {}

        def open_page(key: str) -> None:
            for page in pages.values():
                page.pack_forget()
            pages[key].pack(fill="both", expand=True, padx=28, pady=24)
            for name, button in nav_buttons.items():
                button.configure(bg=COLORS["accent"] if name == key else COLORS["panel"],
                                 fg="#090909" if name == key else COLORS["muted"])

        for key, label in (("imagem", "▣  Imagem"),
                           ("controles", "🎮  Controles"),
                           ("idioma", "A  Idioma")):
            pages[key] = tk.Frame(content, bg=COLORS["card"])
            button = tk.Button(nav, text=label, anchor="w", command=lambda k=key: open_page(k),
                               bg=COLORS["panel"], fg=COLORS["muted"], relief="flat",
                               activebackground=COLORS["accent_hover"], activeforeground="#090909",
                               cursor="hand2", font=("Bahnschrift Condensed", 11, "bold"), padx=16, pady=14)
            button.pack(fill="x", padx=8, pady=(8 if key == "imagem" else 0, 2))
            nav_buttons[key] = button

        self._build_general_settings_page(pages["imagem"])
        self._build_controls_page(pages["controles"])
        self._build_language_page(pages["idioma"])
        open_page("imagem")

    def _setting_title(self, parent: tk.Widget, title: str, subtitle: str) -> None:
        tk.Label(parent, text=title, bg=COLORS["card"], fg=COLORS["text"],
                 font=("Bahnschrift Condensed", 20, "bold")).pack(anchor="w")
        tk.Label(parent, text=subtitle, bg=COLORS["card"], fg=COLORS["muted"],
                 font=("Segoe UI", 9), wraplength=600, justify="left").pack(anchor="w", pady=(3, 20))

    def _build_general_settings_page(self, page: tk.Frame) -> None:
        self._setting_title(
            page, "Imagem",
            "Uma configuração visual para toda a biblioteca. Cada opção é aplicada aos jogos compatíveis; os demais mantêm o padrão nativo.")
        form = tk.Frame(page, bg=COLORS["card"])
        form.pack(fill="x")
        graphics = self.config_data.get("graphics_profile", {})
        self.universal_resolution = tk.StringVar(value=graphics.get("resolution", "1920 x 1080"))
        self.universal_screen = tk.StringVar(
            value=self.config_data.get("game_display_mode", "Tela cheia sem bordas"))
        self.universal_quality = tk.StringVar(value=graphics.get("quality", "Alta"))
        self.universal_vsync = tk.BooleanVar(value=bool(graphics.get("vsync", True)))

        def row(label: str, variable: tk.StringVar, values: tuple[str, ...]) -> None:
            line = tk.Frame(form, bg=COLORS["card"])
            line.pack(fill="x", pady=7)
            tk.Label(line, text=label, width=21, anchor="w", bg=COLORS["card"],
                     fg=COLORS["text"], font=("Segoe UI", 10, "bold")).pack(side="left")
            menu = tk.OptionMenu(line, variable, *values)
            menu.configure(bg=COLORS["input"], fg=COLORS["text"], activebackground=COLORS["line"],
                           activeforeground=COLORS["text"], relief="flat", width=23,
                           highlightthickness=1, highlightbackground=COLORS["line"])
            menu["menu"].configure(bg=COLORS["input"], fg=COLORS["text"])
            menu.pack(side="left")

        row("Resolução", self.universal_resolution, ("1280 x 720", "1600 x 900", "1920 x 1080", "2560 x 1440", "3840 x 2160"))
        row("Modo ao abrir o jogo", self.universal_screen,
            ("Tela cheia sem bordas", "Janela maximizada", "Janela", "Iniciar minimizado"))
        row("Qualidade gráfica", self.universal_quality, ("Baixa", "Média", "Alta", "Ultra"))
        check = tk.Checkbutton(form, text="Sincronização vertical (V-Sync)", variable=self.universal_vsync,
                               bg=COLORS["card"], fg=COLORS["text"], selectcolor=COLORS["input"],
                               activebackground=COLORS["card"], activeforeground=COLORS["text"],
                               font=("Segoe UI", 10))
        check.pack(anchor="w", pady=(12, 20))
        tk.Button(page, text="APLICAR PERFIL PARA TODOS OS JOGOS", command=self._apply_universal_profile,
                  bg=COLORS["accent"], fg="#03120d", activebackground=COLORS["accent_hover"],
                  relief="flat", cursor="hand2", font=("Segoe UI", 10, "bold"), pady=12).pack(fill="x")

    def _build_language_page(self, page: tk.Frame) -> None:
        self._setting_title(
            page, "Idioma",
            "Escolha um único idioma preferido. Ele será aplicado automaticamente quando o jogo oferecer suporte; caso contrário, o idioma nativo será preservado.")
        self.universal_language = tk.StringVar(
            value=self.config_data.get("preferred_language", "Português (Brasil)"))
        card = tk.Frame(page, bg=COLORS["input"], highlightthickness=1,
                        highlightbackground=COLORS["line"])
        card.pack(fill="x", pady=(0, 14))
        tk.Label(card, text="IDIOMA PREFERIDO", bg=COLORS["input"], fg=COLORS["muted"],
                 font=("Segoe UI", 8, "bold"), padx=16, pady=12).pack(anchor="w")
        menu = tk.OptionMenu(card, self.universal_language,
                             "Português (Brasil)", "English", "Español", "Français",
                             "Deutsch", "Italiano", "日本語")
        menu.configure(bg=COLORS["panel"], fg=COLORS["text"], relief="flat", anchor="w",
                       activebackground=COLORS["line"], activeforeground=COLORS["text"],
                       highlightthickness=1, highlightbackground=COLORS["line"])
        menu["menu"].configure(bg=COLORS["input"], fg=COLORS["text"])
        menu.pack(fill="x", padx=16, pady=(0, 16))
        tk.Label(page, text="✓ Usa o idioma selecionado quando disponível\n"
                            "✓ Mantém o idioma original quando não houver tradução\n"
                            "✓ A preferência também acompanha novos jogos adicionados",
                 bg=COLORS["card"], fg=COLORS["muted"], justify="left",
                 font=("Segoe UI", 9), pady=10).pack(anchor="w")
        tk.Button(page, text="APLICAR IDIOMA PARA TODOS OS JOGOS",
                  command=self._apply_universal_language,
                  bg=COLORS["accent"], fg="#03120d", activebackground=COLORS["accent_hover"],
                  relief="flat", cursor="hand2", font=("Segoe UI", 10, "bold"),
                  pady=12).pack(fill="x", pady=(18, 0))

    def _apply_universal_language(self) -> None:
        language = self.universal_language.get()
        self.config_data["preferred_language"] = language
        save_json(CONFIG_PATH, self.config_data)
        installed = [game["name"] for game in self._games()
                     if game.get("path") and Path(game["path"]).is_file()]
        sparking_note = (
            "\n\nDRAGON BALL: Sparking! ZERO: selecione INGLÊS no menu de voz. "
            "Os pacotes de dublagem brasileira substituem esse canal; o jogo "
            "oficial não exibe uma terceira opção de voz em português."
            if language == "Português (Brasil)"
            and any(game["id"] == "sparking_zero" and game.get("path")
                    and Path(game["path"]).is_file() for game in self._games())
            else ""
        )
        messagebox.showinfo(
            "Idioma universal salvo",
            f"Preferência definida como {language}.\n\n"
            "O Liga Dus Cria tentará usar esse idioma em toda a biblioteca. "
            "Jogos sem essa tradução continuarão no idioma nativo."
            + ("\n\nJogos localizados: " + ", ".join(installed) + "." if installed else "")
            + sparking_note,
            parent=self.settings_window)

    def _build_game_settings_page(self, page: tk.Frame, game_id: str) -> None:
        game = next(g for g in self._games() if g["id"] == game_id)
        safe_direct = game_id in ("naruto4",)
        controller_managed = game_id in ("demo_mk1", "demo_spiderman")
        if controller_managed:
            subtitle = ("Controle detectado automaticamente pelo Liga Dus Cria e convertido "
                        "para o padrão XInput tradicional ao iniciar o jogo.")
        elif safe_direct:
            subtitle = "Compatível com aplicação direta pela Central."
        else:
            subtitle = ("O formato interno do PES é fechado. Use o Settings oficial para "
                        "vídeo, áudio e controle sem risco.")
        self._setting_title(page, game["name"], subtitle)
        status_color = COLORS["success"] if Path(game["path"]).is_file() else COLORS["danger"]
        tk.Label(page, text="● Instalado e localizado" if Path(game["path"]).is_file() else "● Jogo não localizado",
                 bg=COLORS["card"], fg=status_color, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 22))
        features = "Resolução  •  Tela cheia  •  Qualidade  •  V-Sync" if safe_direct else "Vídeo  •  Áudio  •  Teclado  •  Controle USB"
        tk.Label(page, text=features, bg=COLORS["input"], fg=COLORS["muted"],
                 font=("Segoe UI", 10), padx=16, pady=16).pack(fill="x", pady=(0, 16))
        tk.Button(page, text=("ABRIR CONFIGURAÇÃO AVANÇADA" if game.get("settings") else
                             "TESTAR E CALIBRAR CONTROLE"),
                  command=lambda gid=game_id: self._launch_native_settings(gid),
                  bg=COLORS["panel"], fg=COLORS["text"], activebackground=COLORS["line"],
                  activeforeground=COLORS["text"], relief="flat", cursor="hand2",
                  font=("Segoe UI", 10, "bold"), pady=12).pack(fill="x")
        if controller_managed and game.get("settings"):
            tk.Button(page, text="TESTAR BOTÕES E CALIBRAR",
                      command=self._open_game_controllers,
                      bg=COLORS["card"], fg=COLORS["accent"], relief="flat",
                      cursor="hand2", font=("Segoe UI", 9, "bold"), pady=10).pack(
                          fill="x", pady=8)
        if game.get("language"):
            tk.Button(page, text="ALTERAR IDIOMA", command=lambda gid=game_id: self._launch_native_language(gid),
                      bg=COLORS["card"], fg=COLORS["accent"], relief="flat", cursor="hand2",
                      font=("Segoe UI", 9, "bold"), pady=10).pack(fill="x", pady=8)

    def _build_controls_page(self, page: tk.Frame) -> None:
        self._setting_title(page, "Controles", "Mapeamento automático universal para toda a biblioteca.")
        saved = self.config_data.get("controller_profile", {})
        self.controller_type = tk.StringVar(value=saved.get("type", "Detectar automaticamente"))
        self.controller_player = tk.StringVar(value=saved.get("player", "Jogador 1"))
        self.controller_layout = tk.StringVar(value=saved.get("layout", "Padrão Xbox / XInput"))
        self.controller_deadzone = tk.IntVar(value=int(saved.get("deadzone", 12)))
        self.controller_vibration = tk.BooleanVar(value=bool(saved.get("vibration", True)))
        self.controller_slot_count = tk.IntVar(
            value=max(1, min(4, int(self.config_data.get("controller_slots", 2)))))
        self.controller_slots_manual = bool(
            self.config_data.get("controller_slots_manual", False)
        )

        detection = tk.Frame(page, bg=COLORS["input"], highlightthickness=1,
                             highlightbackground=COLORS["line"])
        detection.pack(fill="x", pady=(0, 8))
        self.controller_status = tk.Label(detection, text=self._controller_status_text(),
                                          bg=COLORS["input"], fg=COLORS["success"],
                                          font=("Segoe UI", 9, "bold"), padx=14, pady=12)
        self.controller_status.pack(side="left")
        tk.Button(detection, text="ESCANEAR CONTROLES", command=self._scan_controllers,
                  bg=COLORS["panel"], fg=COLORS["accent"], relief="flat", cursor="hand2",
                  font=("Segoe UI", 8, "bold"), padx=12, pady=7).pack(side="right", padx=8)
        tk.Button(detection, text="TESTAR E CALIBRAR", command=self._open_game_controllers,
                  bg=COLORS["panel"], fg=COLORS["text"], relief="flat", cursor="hand2",
                  font=("Segoe UI", 8, "bold"), padx=12, pady=7).pack(side="right")

        toolbar = tk.Frame(page, bg=COLORS["panel"], highlightthickness=1,
                           highlightbackground=COLORS["line"])
        toolbar.pack(fill="x", pady=(0, 8))
        type_menu = tk.OptionMenu(toolbar, self.controller_type,
                                  "Detectar automaticamente", "PS4", "PS5", "Xbox")
        type_menu.configure(bg=COLORS["input"], fg=COLORS["text"], relief="flat",
                            activebackground=COLORS["line"], activeforeground=COLORS["text"],
                            highlightthickness=0, width=19)
        type_menu["menu"].configure(bg=COLORS["input"], fg=COLORS["text"])
        type_menu.pack(side="left", padx=(8, 2), pady=7)
        player_menu = tk.OptionMenu(toolbar, self.controller_player,
                                    "Jogador 1", "Jogador 2", "Jogador 3", "Jogador 4")
        player_menu.configure(bg=COLORS["input"], fg=COLORS["text"], relief="flat",
                              activebackground=COLORS["line"], activeforeground=COLORS["text"],
                              highlightthickness=0, width=13)
        player_menu["menu"].configure(bg=COLORS["input"], fg=COLORS["text"])
        player_menu.pack(side="left", padx=8, pady=7)
        tk.Button(toolbar, text="+ CONTROLE", command=self._add_controller_slot,
                  bg=COLORS["panel"], fg=COLORS["accent"], relief="flat", cursor="hand2",
                  font=("Segoe UI", 8, "bold"), padx=10).pack(side="left")
        tk.Button(toolbar, text="− CONTROLE", command=self._remove_controller_slot,
                  bg=COLORS["panel"], fg=COLORS["muted"], relief="flat", cursor="hand2",
                  font=("Segoe UI", 8, "bold"), padx=8).pack(side="left")
        tk.Button(toolbar, text="MAPEAMENTO AUTOMÁTICO", command=self._save_controller_profile,
                  bg=COLORS["accent"], fg="#090909", relief="flat", cursor="hand2",
                  font=("Segoe UI", 8, "bold"), padx=14, pady=8).pack(side="right", padx=8, pady=6)

        self.controller_slots_frame = tk.Frame(page, bg=COLORS["card"])
        self.controller_slots_frame.pack(fill="x", pady=(0, 8))
        self._render_controller_slots()

        mapping = tk.Frame(page, bg="#303030", highlightthickness=1,
                           highlightbackground=COLORS["line"])
        mapping.pack(fill="both", expand=True)
        mapping.columnconfigure(0, weight=1)
        mapping.columnconfigure(1, weight=2)
        mapping.columnconfigure(2, weight=1)

        def map_column(column: int, entries: tuple[tuple[str, str], ...]) -> None:
            panel = tk.Frame(mapping, bg="#303030")
            panel.grid(row=0, column=column, sticky="nsew", padx=8, pady=8)
            for label, binding in entries:
                tk.Label(panel, text=label, bg="#303030", fg=COLORS["text"],
                         font=("Segoe UI", 8)).pack(anchor="w")
                tk.Button(panel, text=binding, command=self._save_controller_profile,
                          bg="#454545", fg="white", activebackground="#555555",
                          activeforeground="white", relief="flat", cursor="hand2",
                          font=("Segoe UI", 7), pady=3).pack(fill="x", pady=(1, 4))

        map_column(0, (("Direcional", "D-Pad automático"), ("Analógico esquerdo", "Left X / Left Y"),
                       ("L1", "Left Shoulder"), ("L2", "Left Trigger"),
                       ("L3", "Left Stick"), ("Motor grande", "Vibração forte")))
        map_column(2, (("Triângulo / Y", "Y / Triangle"), ("Quadrado / X", "X / Square"),
                       ("Círculo / B", "B / Circle"), ("Cruz / A", "A / Cross"),
                       ("Analógico direito", "Right X / Right Y"), ("R1 / R2 / R3", "RB / RT / Right Stick")))

        center = tk.Frame(mapping, bg="#303030")
        center.grid(row=0, column=1, sticky="nsew", padx=4, pady=8)
        tk.Label(center, text="SHARE / SELECT       OPTIONS / START", bg="#303030",
                 fg=COLORS["muted"], font=("Segoe UI", 7, "bold")).pack(pady=(0, 3))
        self.controller_diagram_label = tk.Label(center, bg="#303030", borderwidth=0)
        self.controller_diagram_label.pack(expand=True)
        self.controller_type.trace_add("write", lambda *_: self._update_controller_diagram())
        self._update_controller_diagram()
        tk.Checkbutton(center, text="Vibração", variable=self.controller_vibration,
                       bg="#303030", fg=COLORS["text"], selectcolor=COLORS["input"],
                       activebackground="#303030", activeforeground=COLORS["text"],
                       font=("Segoe UI", 8)).pack()

    def _update_controller_diagram(self) -> None:
        label = getattr(self, "controller_diagram_label", None)
        if not label or not label.winfo_exists():
            return
        selected = self.controller_type.get()
        if selected == "Detectar automaticamente":
            counts = self.controller_counts
            if counts["xinput"]:
                selected = "Xbox"
            elif counts["directinput"] or counts["hid"]:
                selected = "PS4"
            else:
                selected = "PS4"
        filename = {"PS4": "controle-ps4.png", "PS5": "controle-ps5.png",
                    "Xbox": "controle-xbox.png"}.get(selected, "controle-ps4.png")
        try:
            self.controller_diagram_image = load_photo(APP_DIR / filename).subsample(4, 4)
            label.configure(image=self.controller_diagram_image, text="")
        except (OSError, tk.TclError):
            label.configure(image="", text=selected, fg=COLORS["accent"],
                            font=("Bahnschrift Condensed", 20, "bold"), pady=70)

    def _render_controller_slots(self) -> None:
        frame = getattr(self, "controller_slots_frame", None)
        if not frame or not frame.winfo_exists():
            return
        for child in frame.winfo_children():
            child.destroy()
        xinput = self.controller_counts["xinput"]
        directinput = self.controller_counts["directinput"]
        raw_hid = self.controller_counts["hid"]
        detected = max(xinput, directinput or raw_hid)
        player_colors = (
            ("AZUL", "#1664d9"),
            ("VERMELHO", "#d62828"),
            ("AMARELO", "#e6b800"),
            ("VERDE", "#159447"),
        )
        for index in range(self.controller_slot_count.get()):
            row = tk.Frame(frame, bg=COLORS["input"], highlightthickness=1,
                           highlightbackground=player_colors[index][1])
            row.pack(side="left", fill="x", expand=True, padx=(0 if index == 0 else 3, 0))
            connected = index < detected
            tk.Label(
                row,
                text=f"J{index + 1}  •  {player_colors[index][0]}",
                bg=COLORS["input"],
                fg=player_colors[index][1],
                font=("Segoe UI", 8, "bold"),
                padx=8,
                pady=5,
            ).pack()
            tk.Label(
                row,
                text="● PRONTO" if connected else "○ AGUARDANDO",
                bg=COLORS["input"],
                fg=COLORS["success"] if connected else COLORS["muted"],
                font=("Segoe UI", 7, "bold"),
                padx=8,
            ).pack(pady=(0, 5))

    def _add_controller_slot(self) -> None:
        if self.controller_slot_count.get() >= 4:
            messagebox.showinfo("Limite de controles", "O perfil universal aceita até 4 controles.",
                                parent=self.settings_window)
            return
        self.controller_slot_count.set(self.controller_slot_count.get() + 1)
        self.controller_slots_manual = True
        self._render_controller_slots()

    def _remove_controller_slot(self) -> None:
        if self.controller_slot_count.get() > 1:
            self.controller_slot_count.set(self.controller_slot_count.get() - 1)
            self.controller_slots_manual = True
            self._render_controller_slots()

    def _xinput_controller_count(self) -> int:
        if sys.platform != "win32":
            return 0
        for dll_name in ("xinput1_4.dll", "xinput1_3.dll", "xinput9_1_0.dll"):
            try:
                xinput = ctypes.WinDLL(dll_name)
                return sum(1 for index in range(4)
                           if xinput.XInputGetState(index, ctypes.create_string_buffer(16)) == 0)
            except OSError:
                continue
        return 0

    def _directinput_controller_count(self) -> int:
        """Detecta controles HID/DirectInput, incluindo vários modelos Bluetooth."""
        if sys.platform != "win32":
            return 0
        try:
            winmm = ctypes.WinDLL("winmm.dll")
            maximum = min(int(winmm.joyGetNumDevs()), 16)

            class JOYINFOEX(ctypes.Structure):
                _fields_ = [("dwSize", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                            ("dwXpos", wintypes.DWORD), ("dwYpos", wintypes.DWORD),
                            ("dwZpos", wintypes.DWORD), ("dwRpos", wintypes.DWORD),
                            ("dwUpos", wintypes.DWORD), ("dwVpos", wintypes.DWORD),
                            ("dwButtons", wintypes.DWORD), ("dwButtonNumber", wintypes.DWORD),
                            ("dwPOV", wintypes.DWORD), ("dwReserved1", wintypes.DWORD),
                            ("dwReserved2", wintypes.DWORD)]

            connected = 0
            for index in range(maximum):
                state = JOYINFOEX()
                state.dwSize = ctypes.sizeof(JOYINFOEX)
                state.dwFlags = 0x000000FF
                if winmm.joyGetPosEx(index, ctypes.byref(state)) == 0:
                    connected += 1
            return connected
        except (OSError, ValueError):
            return 0

    @staticmethod
    def _physical_controller_count(
        directinput: int,
        raw_hid: int,
        xinput: int,
    ) -> int:
        """Conta controles reais sem somar novamente os Xbox virtuais."""
        if raw_hid:
            return max(0, min(4, raw_hid))
        # Em alguns computadores, o WinMM inclui os controles XInput virtuais
        # na contagem DirectInput. Descontá-los impede que dois controles reais
        # sejam tratados como quatro jogadores.
        return max(0, min(4, directinput - xinput))

    def _raw_hid_controller_count(self) -> int:
        """Detecta gamepads HID que não são publicados como XInput/joystick clássico."""
        if sys.platform != "win32":
            return 0
        try:
            user32 = ctypes.WinDLL("user32.dll")
            hid = ctypes.WinDLL("hid.dll")

            class RAWINPUTDEVICELIST(ctypes.Structure):
                _fields_ = [("hDevice", wintypes.HANDLE), ("dwType", wintypes.DWORD)]

            class HIDP_CAPS(ctypes.Structure):
                _fields_ = [("Usage", ctypes.c_ushort), ("UsagePage", ctypes.c_ushort),
                            ("InputReportByteLength", ctypes.c_ushort),
                            ("OutputReportByteLength", ctypes.c_ushort),
                            ("FeatureReportByteLength", ctypes.c_ushort),
                            ("Reserved", ctypes.c_ushort * 17),
                            ("NumberLinkCollectionNodes", ctypes.c_ushort),
                            ("NumberInputButtonCaps", ctypes.c_ushort),
                            ("NumberInputValueCaps", ctypes.c_ushort),
                            ("NumberInputDataIndices", ctypes.c_ushort),
                            ("NumberOutputButtonCaps", ctypes.c_ushort),
                            ("NumberOutputValueCaps", ctypes.c_ushort),
                            ("NumberOutputDataIndices", ctypes.c_ushort),
                            ("NumberFeatureButtonCaps", ctypes.c_ushort),
                            ("NumberFeatureValueCaps", ctypes.c_ushort),
                            ("NumberFeatureDataIndices", ctypes.c_ushort)]

            total = wintypes.UINT(0)
            item_size = ctypes.sizeof(RAWINPUTDEVICELIST)
            if user32.GetRawInputDeviceList(None, ctypes.byref(total), item_size) != 0 or not total.value:
                return 0
            devices = (RAWINPUTDEVICELIST * total.value)()
            if user32.GetRawInputDeviceList(devices, ctypes.byref(total), item_size) == 0xFFFFFFFF:
                return 0
            connected_devices: set[str] = set()
            for device in devices[:total.value]:
                if device.dwType != 2:  # RIM_TYPEHID
                    continue
                name_size = wintypes.UINT(0)
                user32.GetRawInputDeviceInfoW(
                    device.hDevice, 0x20000007, None, ctypes.byref(name_size)
                )
                device_name = ""
                if name_size.value:
                    name_buffer = ctypes.create_unicode_buffer(name_size.value + 1)
                    if user32.GetRawInputDeviceInfoW(
                        device.hDevice,
                        0x20000007,
                        name_buffer,
                        ctypes.byref(name_size),
                    ) != 0xFFFFFFFF:
                        device_name = name_buffer.value
                data_size = wintypes.UINT(0)
                user32.GetRawInputDeviceInfoW(device.hDevice, 0x20000005, None, ctypes.byref(data_size))
                if not data_size.value:
                    continue
                data = ctypes.create_string_buffer(data_size.value)
                if user32.GetRawInputDeviceInfoW(device.hDevice, 0x20000005, data,
                                                  ctypes.byref(data_size)) == 0xFFFFFFFF:
                    continue
                caps = HIDP_CAPS()
                if hid.HidP_GetCaps(data, ctypes.byref(caps)) >= 0 and caps.UsagePage == 1 and caps.Usage in (4, 5):
                    normalized_name = device_name.casefold()
                    if (
                        "vid_045e&pid_028e" in normalized_name
                        or "root#vigembus" in normalized_name
                    ):
                        # Saída Xbox 360 virtual do DS4Windows: não representa
                        # um controle físico adicional.
                        continue
                    # Um DualShock pode publicar mais de uma coleção HID. Remove o
                    # sufixo COLxx para que cada controle físico conte apenas uma vez.
                    physical_name = re.sub(
                        r"&col[0-9a-f]+", "", device_name, flags=re.IGNORECASE
                    )
                    connected_devices.add(
                        physical_name.casefold() or f"handle:{device.hDevice!s}"
                    )
            return len(connected_devices)
        except (OSError, ValueError, ctypes.ArgumentError):
            return 0

    def _controller_status_text(self, counts: dict[str, int] | None = None) -> str:
        counts = counts or self.controller_counts
        xinput = counts["xinput"]
        directinput = counts["directinput"]
        if xinput:
            return (
                f"● {xinput} controle{'s' if xinput != 1 else ''} XInput "
                f"conectado{'s' if xinput != 1 else ''}"
            )
        if directinput:
            return (
                f"● {directinput} controle{'s' if directinput != 1 else ''} "
                f"Bluetooth/DirectInput conectado{'s' if directinput != 1 else ''}"
            )
        raw_hid = counts["hid"]
        if raw_hid:
            return (
                f"● {raw_hid} controle{'s' if raw_hid != 1 else ''} "
                f"Bluetooth/HID conectado{'s' if raw_hid != 1 else ''}"
            )
        return "● Nenhum controle detectado"

    def _refresh_controller_status(self) -> None:
        count = max(self.controller_counts.values())
        self.controller_status.configure(text=self._controller_status_text(self.controller_counts),
                                         fg=COLORS["success"] if count else COLORS["danger"])
        self._update_controller_diagram()
        self._render_controller_slots()

    def _scan_controllers(self) -> None:
        """Refaz a leitura de controles USB, Bluetooth, DirectInput e XInput."""
        status = getattr(self, "controller_status", None)
        if not status or not status.winfo_exists():
            return
        status.configure(text="● Escaneando controles conectados...", fg=COLORS["accent"])
        if getattr(self, "controller_monitor_job", None):
            try:
                self.after_cancel(self.controller_monitor_job)
            except (tk.TclError, ValueError):
                pass
            self.controller_monitor_job = None
        if not self.controller_scan_in_progress:
            self.controller_scan_in_progress = True
            threading.Thread(
                target=self._scan_controller_counts_worker,
                daemon=True,
                name="LigaDusCria-ManualControllerScan",
            ).start()
        self.controller_monitor_job = self.after(150, self._monitor_controllers)

    def _open_game_controllers(self) -> None:
        try:
            subprocess.Popen(["control.exe", "joy.cpl"])
        except OSError as error:
            messagebox.showerror("Não foi possível abrir", str(error), parent=self.settings_window)

    def _save_controller_profile(self) -> None:
        slots = self.controller_slot_count.get()
        self.config_data["controller_profile"] = {
            "type": self.controller_type.get(), "player": self.controller_player.get(),
            "layout": self.controller_layout.get(), "deadzone": self.controller_deadzone.get(),
            "vibration": self.controller_vibration.get(),
        }
        self.config_data["controller_slots"] = slots
        self.config_data["controller_slots_manual"] = bool(self.controller_slots_manual)
        save_json(CONFIG_PATH, self.config_data)
        self._start_controller_bridge(silent=True)
        profile_updated = self._write_ds4_universal_profile(slots)
        self._reload_ds4_profiles(slots)
        messagebox.showinfo("Perfil salvo",
                            f"Mapeamento automático ativado para {slots} controle"
                            f"{'s' if slots != 1 else ''}.\n\n"
                            "Cada controle conectado será convertido para o padrão XInput tradicional "
                            "e funcionará como Jogador 1, 2, 3 ou 4 em todos os jogos."
                            + ("" if profile_updated else
                               "\n\nO perfil foi salvo, mas o DS4Windows ainda precisa ser configurado neste computador."),
                            parent=self.settings_window)

    @staticmethod
    def _xml_set(root: ET.Element, tag: str, value: object) -> None:
        node = root.find(tag)
        if node is None:
            node = ET.SubElement(root, tag)
        node.text = str(value)

    def _write_ds4_universal_profile(self, slots: int) -> bool:
        """Cria um perfil XInput e uma cor de identificação para cada jogador."""
        appdata = os.environ.get("APPDATA")
        if not appdata:
            return False
        ds4_dir = Path(appdata) / "DS4Windows"
        profile_path = ds4_dir / "Profiles" / "Default.xml"
        settings_path = ds4_dir / "Profiles.xml"
        if not profile_path.is_file() or not settings_path.is_file():
            return False
        try:
            profile_tree = ET.parse(profile_path)
            profile_root = profile_tree.getroot()
            stored_profile = self.config_data.get("controller_profile", {})
            deadzone_variable = getattr(self, "controller_deadzone", None)
            vibration_variable = getattr(self, "controller_vibration", None)
            deadzone_value = (deadzone_variable.get() if deadzone_variable is not None
                              else stored_profile.get("deadzone", 12))
            vibration_value = (vibration_variable.get() if vibration_variable is not None
                               else stored_profile.get("vibration", True))
            deadzone = max(0, min(100, int(deadzone_value)))
            for tag, value in (("OutputContDevice", "X360"), ("DinputOnly", "False"),
                               ("LSDeadZone", deadzone), ("RSDeadZone", deadzone),
                               ("RumbleBoost", 100 if vibration_value else 0),
                               ("idleDisconnectTimeout", 0)):
                self._xml_set(profile_root, tag, value)
            # Sem remapeamentos parciais: o mapeamento padrão do XInput entrega
            # direcionais, analógicos, A/B/X/Y, gatilhos, bumpers, Start e Back.
            for tag in ("Control", "ShiftControl"):
                node = profile_root.find(tag)
                if node is None:
                    ET.SubElement(profile_root, tag)
                else:
                    node.clear()
            profile_tree.write(profile_path, encoding="utf-8", xml_declaration=True)
            player_colors = (
                ("LigaDusCria-P1", "0,0,255"),      # azul
                ("LigaDusCria-P2", "255,0,0"),      # vermelho
                ("LigaDusCria-P3", "255,255,0"),    # amarelo
                ("LigaDusCria-P4", "0,255,0"),      # verde
            )
            for profile_name, color in player_colors:
                player_root = ET.fromstring(ET.tostring(profile_root, encoding="utf-8"))
                self._xml_set(player_root, "Color", color)
                self._xml_set(player_root, "ledAsBatteryIndicator", "False")
                self._xml_set(player_root, "FlashType", 0)
                ET.ElementTree(player_root).write(
                    profile_path.with_name(f"{profile_name}.xml"),
                    encoding="utf-8",
                    xml_declaration=True,
                )

            settings_tree = ET.parse(settings_path)
            settings_root = settings_tree.getroot()
            for tag, value in (("useExclusiveMode", "True"),
                               ("startMinimized", "True"), ("CloseMinimizes", "True"),
                               ("minimizeToTaskbar", "False"),
                               ("DisconnectBTAtStop", "False")):
                self._xml_set(settings_root, tag, value)
            for index in range(1, 5):
                self._xml_set(
                    settings_root,
                    f"Controller{index}",
                    player_colors[index - 1][0] if index <= slots else "",
                )
            settings_tree.write(settings_path, encoding="utf-8", xml_declaration=True)
            return True
        except (OSError, ET.ParseError, ValueError):
            return False

    def _reload_ds4_profiles(self, slots: int) -> None:
        """Recarrega as vagas em execução sem matar o DS4Windows nem oscilar o Bluetooth."""
        bridge = self._controller_bridge_path()
        if not bridge.is_file() or not self._controller_bridge_running():
            return
        if self._game_still_running():
            # O jogo já enumerou as vagas; recarregá-las agora pode trocar P1/P2.
            return
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        for index in range(1, slots + 1):
            profile_name = f"LigaDusCria-P{index}"
            try:
                subprocess.Popen(
                    [str(bridge), "-command", f"LoadProfile.{index}.{profile_name}"],
                                 cwd=str(bridge.parent), stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, creationflags=flags)
            except OSError:
                break

    def _apply_universal_profile(self) -> None:
        width, height = (int(value.strip()) for value in self.universal_resolution.get().split("x"))
        mode = self.universal_screen.get()
        quality = {"Baixa": 1, "Média": 2, "Alta": 3, "Ultra": 4}[self.universal_quality.get()]
        vsync = 1 if self.universal_vsync.get() else 0
        self.config_data["game_display_mode"] = mode
        self.config_data["graphics_profile"] = {
            "resolution": self.universal_resolution.get(),
            "quality": self.universal_quality.get(),
            "vsync": self.universal_vsync.get(),
        }
        save_json(CONFIG_PATH, self.config_data)
        self._start_controller_bridge(silent=True)
        changed: list[str] = []
        fullscreen = mode in ("Tela cheia sem bordas", "Janela maximizada")
        try:
            naruto_game = next(
                (game for game in self._games() if game["id"] == "naruto4"),
                {},
            )
            naruto = Path(str(naruto_game.get("settings", "")))
            if naruto.is_file():
                parser = configparser.ConfigParser()
                parser.optionxform = str
                parser.read(naruto, encoding="utf-8")
                screen = parser["screenSetting"]
                screen["width"], screen["height"] = str(width), str(height)
                screen["windowed"] = "0" if fullscreen else "1"
                screen["vsync"] = str(vsync)
                screen["shadowQuality"] = str(min(quality, 2))
                screen["msaa"] = "0" if quality == 1 else "1"
                screen["fxaa"] = "0" if quality == 1 else "1"
                with naruto.open("w", encoding="utf-8") as output:
                    parser.write(output, space_around_delimiters=False)
                changed.append("Naruto Storm 4")
            sparking_settings = (
                Path(os.environ.get("LOCALAPPDATA", ""))
                / "SparkingZERO"
                / "Saved"
                / "Config"
                / "Windows"
                / "GameUserSettings.ini"
            )
            if sparking_settings.is_file():
                parser = configparser.ConfigParser(
                    interpolation=None,
                    strict=False,
                )
                parser.optionxform = str
                parser.read(sparking_settings, encoding="utf-8")
                unreal = "/Script/SS.SSGameUserSettings"
                if not parser.has_section(unreal):
                    parser.add_section(unreal)
                screen_mode = "1" if fullscreen else "2"
                for key, value in (
                    ("ResolutionSizeX", width),
                    ("ResolutionSizeY", height),
                    ("LastUserConfirmedResolutionSizeX", width),
                    ("LastUserConfirmedResolutionSizeY", height),
                    ("FullscreenMode", screen_mode),
                    ("LastConfirmedFullscreenMode", screen_mode),
                    ("PreferredFullscreenMode", screen_mode),
                    ("Option_ResolutionX", width),
                    ("Option_ResolutionY", height),
                    ("Option_Vsync", str(bool(vsync))),
                    ("bUseVSync", str(bool(vsync))),
                ):
                    parser.set(unreal, key, str(value))
                quality_value = str(max(0, quality - 1))
                if not parser.has_section("ScalabilityGroups"):
                    parser.add_section("ScalabilityGroups")
                for key in (
                    "sg.ViewDistanceQuality",
                    "sg.AntiAliasingQuality",
                    "sg.ShadowQuality",
                    "sg.PostProcessQuality",
                    "sg.TextureQuality",
                    "sg.EffectsQuality",
                    "sg.FoliageQuality",
                    "sg.ShadingQuality",
                ):
                    parser.set("ScalabilityGroups", key, quality_value)
                backup = sparking_settings.with_name(
                    "GameUserSettings.liga-dus-cria-backup.ini"
                )
                if not backup.exists():
                    shutil.copy2(sparking_settings, backup)
                temporary = sparking_settings.with_suffix(".ini.tmp")
                with temporary.open("w", encoding="utf-8", newline="\n") as output:
                    parser.write(output, space_around_delimiters=False)
                os.replace(temporary, sparking_settings)
                changed.append("DRAGON BALL: Sparking! ZERO")
            installed = [game["name"] for game in self._games()
                         if game.get("path") and Path(game["path"]).is_file()]
            messagebox.showinfo(
                "Perfil aplicado para todos os jogos",
                "Imagem, resolução, modo de abertura, V-Sync e detecção de controle "
                "foram associados a toda a biblioteca."
                + (f"\n\n{len(installed)} jogos receberão o perfil automaticamente ao iniciar:\n"
                   + ", ".join(installed) + "." if installed else ""),
                parent=self.settings_window)
        except (OSError, ValueError, KeyError, configparser.Error) as error:
            messagebox.showerror("Não foi possível aplicar", str(error), parent=self.settings_window)

    def _launch_native_settings(self, game_id: str) -> None:
        if game_id == "demo_pes2021":
            pes_game = next((g for g in self._games() if g["id"] == "demo_pes2021"), None)
            pes_settings = (Path(pes_game["settings"]) if (pes_game and pes_game.get("settings"))
                            else Path.home() / "Documents" / "Jogos"
                            / "eFootball PES 2021" / "Settings.exe")
            if pes_settings.is_file():
                old_id = self.selected_game_id
                self.selected_game_id = game_id
                try:
                    self._open_native_settings()
                finally:
                    self.selected_game_id = old_id
                return
            messagebox.showerror(
                "Settings.exe não encontrado",
                "O executável oficial de configurações (Settings.exe) não foi encontrado na pasta do PES 2021.\n\n"
                f"Caminho verificado: {pes_settings}",
                parent=getattr(self, "settings_window", self),
            )
            return
        old_id = self.selected_game_id
        self.selected_game_id = game_id
        try:
            if self._selected_game().get("settings"):
                self._open_native_settings()
            else:
                self._open_game_controllers()
        finally:
            self.selected_game_id = old_id

    def _launch_native_language(self, game_id: str) -> None:
        old_id = self.selected_game_id
        self.selected_game_id = game_id
        try:
            self.launch_language_selector()
        finally:
            self.selected_game_id = old_id

    def _open_native_settings(self) -> None:
        settings = Path(self._selected_game()["settings"])
        if not settings.is_file():
            messagebox.showwarning(
                "Configurações não encontradas",
                "O arquivo Settings.exe não foi encontrado ao lado do jogo.",
            )
            return
        try:
            # O Settings do PES pode permanecer como processo sem janela depois
            # de uma abertura anterior. Encerra somente instâncias cujo caminho
            # completo corresponde ao Settings.exe selecionado.
            if sys.platform == "win32" and settings.suffix.lower() == ".exe":
                expected_path = settings.resolve()
                kernel32 = ctypes.windll.kernel32
                for process_id in self._running_process_ids({settings.name}):
                    handle = kernel32.OpenProcess(0x1000, False, process_id)
                    if not handle:
                        continue
                    try:
                        size = wintypes.DWORD(32768)
                        buffer = ctypes.create_unicode_buffer(size.value)
                        matches = (
                            kernel32.QueryFullProcessImageNameW(
                                handle, 0, buffer, ctypes.byref(size)
                            )
                            and Path(buffer.value).resolve() == expected_path
                        )
                    finally:
                        kernel32.CloseHandle(handle)
                    if matches:
                        subprocess.run(
                            ["taskkill", "/PID", str(process_id), "/T", "/F"],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            timeout=5,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                        )
            if self.settings_process and self.settings_process.poll() is None:
                self.settings_process.terminate()
                self.settings_process.wait(timeout=3)
            if settings.suffix.lower() == ".exe":
                command = [str(settings), *self._selected_game().get("settings_args", [])]
            else:
                command = ["notepad.exe", str(settings)]
            startupinfo = None
            if sys.platform == "win32":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 1
            self.settings_process = subprocess.Popen(
                command, cwd=str(settings.parent), startupinfo=startupinfo
            )
            if (
                sys.platform == "win32"
                and self.selected_game_id == "demo_pes2021"
                and settings.suffix.lower() == ".exe"
            ):
                process_id = self.settings_process.pid
                self.after(
                    1400,
                    lambda: self._ensure_pes_settings_visible(settings, process_id),
                )
            status = getattr(self, "embed_status", None)
            if status and status.winfo_exists():
                status.configure(text="● Configurações abertas", fg=COLORS["accent"])
            elif hasattr(self, "play_status") and self.play_status.winfo_exists():
                self.play_status.configure(text="● Configurações abertas", fg=COLORS["success"])
        except OSError as error:
            messagebox.showerror("Não foi possível abrir as configurações", str(error))

    def _ensure_pes_settings_visible(self, settings: Path, process_id: int) -> None:
        """Restaura a janela do Settings ou repete a abertura como administrador."""
        if sys.platform != "win32":
            return
        user32 = ctypes.windll.user32
        visible_windows: list[int] = []
        callback_type = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM
        )

        def find_window(hwnd: int, _lparam: int) -> bool:
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == process_id and user32.IsWindowVisible(hwnd):
                visible_windows.append(hwnd)
            return True

        user32.EnumWindows(callback_type(find_window), 0)
        if visible_windows:
            hwnd = visible_windows[0]
            user32.ShowWindow(hwnd, 9)
            user32.SetForegroundWindow(hwnd)
            return
        process = self.settings_process
        if process and process.pid == process_id and process.poll() is None:
            try:
                process.terminate()
                process.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                pass
        self.settings_process = None
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", str(settings), None, str(settings.parent), 1
        )
        if result <= 32:
            messagebox.showerror(
                "Settings do PES 2021",
                "O Windows não conseguiu abrir o Settings.exe. "
                "Autorize a janela de administrador e tente novamente.",
            )

    def launch_language_selector(self) -> None:
        language = self._selected_game().get("language")
        if not language or not Path(language).is_file():
            messagebox.showwarning("Seletor não encontrado", "O seletor de idioma não foi encontrado.")
            return
        try:
            if self.settings_process and self.settings_process.poll() is None:
                return
            self.settings_process = subprocess.Popen([language], cwd=str(Path(language).parent))
        except OSError as error:
            messagebox.showerror("Não foi possível abrir o seletor", str(error))

    def _terminate_settings(self) -> None:
        process = self.settings_process
        if process and process.poll() is None:
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except (OSError, subprocess.TimeoutExpired):
                try:
                    process.terminate()
                except OSError:
                    pass
        self.settings_process = None

    def logout(self) -> None:
        try:
            SESSION_PATH.unlink(missing_ok=True)
        except OSError:
            pass
        self.show_login()


if __name__ == "__main__":
    if not acquire_single_instance():
        sys.exit(0)
    try:
        Launcher().mainloop()
    except KeyboardInterrupt:
        sys.exit(0)


