from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk


APP_NAME = "Editor Liga Dus Cria"
VERSION = "1.0.4"
TARGET_NAME = "titlePressStart_pes.bin"
DEFAULT_TARGET = Path(
    r"C:\Users\ALIENWARE\Documents\Jogos\eFootball PES 2021\GOGOSZ\Menu\menu\common\menu\general\titlePressStart_tex\titlePressStart_pes.bin"
)


def resource_path(*parts: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root.joinpath(*parts)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest().upper()


def validate_bin(path: Path) -> None:
    if not path.is_file():
        raise ValueError("Selecione um arquivo BIN existente.")
    data = path.read_bytes()[:96]
    if len(data) < 64 or b"TXP2" not in data or b"titlePressStart" not in data:
        raise ValueError("Este arquivo não é uma tela titlePressStart compatível com o PES.")


class ConverterAutomation:
    def __init__(self, executable: Path):
        self.executable = executable

    @staticmethod
    def _desktop():
        from pywinauto import Desktop
        return Desktop(backend="win32")

    @staticmethod
    def _choose_file(dialog, path: Path) -> None:
        import win32con
        import win32gui
        win32gui.ShowWindow(dialog.handle, win32con.SW_HIDE)
        edits = [c for c in dialog.descendants() if c.friendly_class_name() == "Edit" and c.is_visible()]
        if not edits:
            edits = [c for c in dialog.descendants() if c.friendly_class_name() == "Edit"]
        if not edits:
            raise RuntimeError("O campo Nome do arquivo não foi encontrado.")
        edit = next((c for c in edits if c.control_id() == 1148), edits[-1])
        edit.set_edit_text(str(path))
        buttons = [c for c in dialog.descendants() if c.friendly_class_name() == "Button"]
        accept = next((b for b in buttons if b.control_id() == 1), None)
        if accept is None:
            accept = next(
                (b for b in buttons if b.window_text().replace("&", "").strip().lower() in {"abrir", "open"}),
                None,
            )
        if accept is None:
            raise RuntimeError("O botão Abrir não foi encontrado.")
        accept.click()

    def _start(self):
        from pywinauto.application import Application
        if not self.executable.is_file():
            raise FileNotFoundError("O conversor interno do PES não foi encontrado.")
        app = Application(backend="win32").start(str(self.executable), work_dir=str(self.executable.parent))
        window_spec = app.window(title="PES APK Extractor")
        window_spec.wait("visible enabled ready", timeout=15)
        window = window_spec.wrapper_object()
        import win32con
        import win32gui
        win32gui.ShowWindow(window.handle, win32con.SW_HIDE)
        return app, window

    @staticmethod
    def _hide_helper_windows(app) -> None:
        import win32con
        import win32gui
        try:
            for helper_window in app.windows():
                win32gui.ShowWindow(helper_window.handle, win32con.SW_HIDE)
        except Exception:
            pass

    @staticmethod
    def _browse_buttons(window):
        buttons = [
            c for c in window.descendants()
            if c.friendly_class_name() == "Button" and c.window_text() == "Browse"
        ]
        return sorted(buttons, key=lambda c: (c.rectangle().top, c.rectangle().left))

    def _browse_file(self, window, button, path: Path) -> None:
        before = {w.handle for w in self._desktop().windows()}
        button.click()
        deadline = time.time() + 8
        dialog = None
        while time.time() < deadline:
            for candidate in self._desktop().windows(class_name="#32770"):
                if candidate.handle not in before and candidate.is_visible():
                    dialog = candidate
                    break
            if dialog:
                break
            time.sleep(0.15)
        if dialog is None:
            raise RuntimeError("A janela para escolher o arquivo não abriu.")
        self._choose_file(dialog, path)
        time.sleep(0.4)

    def extract(self, bin_path: Path, output_dir: Path) -> Path:
        validate_bin(bin_path)
        output_dir.mkdir(parents=True, exist_ok=True)
        app, window = self._start()
        try:
            buttons = self._browse_buttons(window)
            if len(buttons) != 4:
                raise RuntimeError("A interface do conversor é diferente da versão compatível.")
            self._browse_file(window, buttons[2], bin_path)
            time.sleep(1)

            edits = sorted(
                [c for c in window.descendants() if c.friendly_class_name() == "Edit"],
                key=lambda c: c.rectangle().top,
            )
            if len(edits) < 4:
                raise RuntimeError("Os campos do conversor não foram encontrados.")
            edits[3].set_edit_text(str(output_dir))

            combos = [c for c in window.descendants() if c.friendly_class_name() == "ComboBox"]
            if not combos:
                raise RuntimeError("A lista de texturas não foi carregada.")
            combo = combos[0]
            combo.wait("enabled", timeout=12)
            combo.select(0)

            viewers = [
                c for c in window.descendants()
                if c.friendly_class_name() == "Button" and c.window_text() == "Viewer"
            ]
            if not viewers:
                raise RuntimeError("O botão de extração não foi encontrado.")
            viewers[0].click()
            self._hide_helper_windows(app)

            deadline = time.time() + 20
            while time.time() < deadline:
                files = sorted(output_dir.glob("*.dds"), key=lambda p: p.stat().st_mtime, reverse=True)
                if files:
                    return files[0]
                time.sleep(0.25)
            raise RuntimeError("O conversor não gerou o DDS no tempo esperado.")
        finally:
            try:
                app.kill()
            except Exception:
                pass

    def pack(self, template_bin: Path, dds_path: Path, output_dir: Path) -> Path:
        validate_bin(template_bin)
        output_dir.mkdir(parents=True, exist_ok=True)
        before = {p.resolve(): p.stat().st_mtime_ns for p in output_dir.glob("*.bin")}
        app, window = self._start()
        try:
            buttons = self._browse_buttons(window)
            if len(buttons) != 4:
                raise RuntimeError("A interface do conversor é diferente da versão compatível.")
            self._browse_file(window, buttons[0], template_bin)
            self._browse_file(window, buttons[1], dds_path)
            create = next(
                c for c in window.descendants()
                if c.friendly_class_name() == "Button" and c.window_text() == "Create APK Texture File"
            )
            create.wait("enabled", timeout=10)
            create.click()
            self._hide_helper_windows(app)

            deadline = time.time() + 25
            search_dirs = [output_dir, dds_path.parent, template_bin.parent, Path.cwd()]
            while time.time() < deadline:
                for folder in search_dirs:
                    for candidate in folder.glob("*.bin"):
                        old = before.get(candidate.resolve())
                        if candidate.name == TARGET_NAME and (old is None or candidate.stat().st_mtime_ns > old):
                            result = output_dir / TARGET_NAME
                            if candidate.resolve() != result.resolve():
                                shutil.copy2(candidate, result)
                            return result
                time.sleep(0.25)
            raise RuntimeError("O conversor não gerou o novo BIN no tempo esperado.")
        finally:
            try:
                app.kill()
            except Exception:
                pass


class EditorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} {VERSION}")
        self.geometry("1020x700")
        self.minsize(900, 640)
        self.configure(bg="#080b0d")
        self.target = tk.StringVar(value=str(DEFAULT_TARGET if DEFAULT_TARGET.exists() else ""))
        self.image_path = tk.StringVar()
        self.status = tk.StringVar(value="Pronto para editar somente a tela inicial do PES 2021.")
        self.extracted_dds: Path | None = None
        self.preview_ref = None
        self.work_dir = Path(os.getenv("LOCALAPPDATA", tempfile.gettempdir())) / APP_NAME / "Trabalho"
        self.backup_dir = Path(os.getenv("LOCALAPPDATA", tempfile.gettempdir())) / APP_NAME / "Backups"
        self.converter = ConverterAutomation(resource_path("converter", "PES APK Extractor.exe"))
        self._style()
        self._build()

    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TButton", font=("Segoe UI", 11, "bold"), padding=10, background="#ffc400")
        style.map("TButton", background=[("active", "#ffd84d")])
        style.configure("TEntry", padding=8, fieldbackground="#151a1e", foreground="white")

    def _build(self):
        header = tk.Frame(self, bg="#0d1114", height=110)
        header.pack(fill="x")
        tk.Label(header, text="EDITOR LIGA DUS CRIA", bg="#0d1114", fg="#ffc400", font=("Segoe UI", 25, "bold")).pack(anchor="w", padx=34, pady=(22, 0))
        tk.Label(header, text="Tela inicial do PES 2021 • extração, conversão, backup e instalação", bg="#0d1114", fg="#b8c0c7", font=("Segoe UI", 11)).pack(anchor="w", padx=36, pady=4)

        body = tk.Frame(self, bg="#080b0d")
        body.pack(fill="both", expand=True, padx=34, pady=24)
        left = tk.Frame(body, bg="#11161a", highlightbackground="#31383e", highlightthickness=1)
        left.pack(side="left", fill="both", expand=True, padx=(0, 18))
        right = tk.Frame(body, bg="#11161a", width=380, highlightbackground="#31383e", highlightthickness=1)
        right.pack(side="right", fill="both")
        right.pack_propagate(False)

        self._field(left, "ARQUIVO ATIVO DO PATCH LENDAS", self.target, self.choose_target)
        self._field(left, "NOVA IMAGEM (PNG, JPG OU DDS)", self.image_path, self.choose_image)

        buttons = tk.Frame(left, bg="#11161a")
        buttons.pack(fill="x", padx=24, pady=12)
        ttk.Button(buttons, text="1  EXTRAIR ORIGINAL", command=self.extract_original).pack(fill="x", pady=5)
        ttk.Button(buttons, text="2  CRIAR E INSTALAR NOVA TELA", command=self.create_and_install).pack(fill="x", pady=5)
        ttk.Button(buttons, text="RESTAURAR ORIGINAL", command=self.restore_original).pack(fill="x", pady=5)
        ttk.Button(buttons, text="ABRIR PASTA DE TRABALHO", command=self.open_work).pack(fill="x", pady=5)

        tk.Label(left, textvariable=self.status, bg="#11161a", fg="#4de38a", wraplength=500, justify="left", font=("Segoe UI", 10)).pack(fill="x", padx=26, pady=16)

        tk.Label(right, text="PRÉVIA DA NOVA ARTE", bg="#11161a", fg="white", font=("Segoe UI", 14, "bold")).pack(pady=(22, 10))
        self.preview = tk.Label(right, text="Escolha uma imagem", bg="#080b0d", fg="#89939b", font=("Segoe UI", 12))
        self.preview.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        tk.Label(right, text="O editor altera somente titlePressStart_pes.bin.\nOutros menus e logos permanecem intactos.", bg="#11161a", fg="#b8c0c7", justify="left", wraplength=330).pack(padx=20, pady=(0, 22))

    def _field(self, parent, title, variable, command):
        frame = tk.Frame(parent, bg="#11161a")
        frame.pack(fill="x", padx=24, pady=(22, 0))
        tk.Label(frame, text=title, bg="#11161a", fg="#b8c0c7", font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 7))
        row = tk.Frame(frame, bg="#11161a")
        row.pack(fill="x")
        ttk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="PROCURAR", command=command).pack(side="right", padx=(8, 0))

    def choose_target(self):
        path = filedialog.askopenfilename(title="Escolha titlePressStart_pes.bin", filetypes=[("Arquivo BIN", "*.bin")])
        if path:
            self.target.set(path)

    def choose_image(self):
        path = filedialog.askopenfilename(title="Escolha a nova arte", filetypes=[("Imagens", "*.png *.jpg *.jpeg *.dds"), ("Todos", "*.*")])
        if path:
            self.image_path.set(path)
            self._show_preview(Path(path))

    def _show_preview(self, path: Path):
        try:
            image = Image.open(path).convert("RGB")
            image.thumbnail((335, 410), Image.Resampling.LANCZOS)
            self.preview_ref = ImageTk.PhotoImage(image)
            self.preview.configure(image=self.preview_ref, text="")
        except Exception as exc:
            self.preview.configure(image="", text=f"Não foi possível visualizar:\n{exc}")

    def _run(self, label, function):
        self.status.set(label)
        self.update_idletasks()
        try:
            function()
        except Exception as exc:
            log_dir = Path(os.getenv("LOCALAPPDATA", tempfile.gettempdir())) / APP_NAME
            log_dir.mkdir(parents=True, exist_ok=True)
            (log_dir / "ultimo_erro.txt").write_text(
                f"{datetime.now().isoformat()}\n{traceback.format_exc()}", encoding="utf-8"
            )
            self.status.set(f"Erro: {exc}")
            messagebox.showerror(APP_NAME, f"{exc}\n\nO diagnóstico foi salvo em:\n{log_dir / 'ultimo_erro.txt'}")

    def extract_original(self):
        self._run("Extraindo a imagem original...", self._extract_original)

    def _extract_original(self):
        target = Path(self.target.get())
        validate_bin(target)
        folder = self.work_dir / "Original"
        if folder.exists():
            shutil.rmtree(folder)
        self.extracted_dds = self.converter.extract(target, folder)
        self.status.set(f"Imagem original extraída em: {self.extracted_dds}")
        self._show_preview(self.extracted_dds)

    def _make_dds(self, source: Path, reference: Path, destination: Path) -> None:
        ref = Image.open(reference)
        image = Image.open(source).convert("RGBA")
        if image.size != ref.size:
            image = image.resize(ref.size, Image.Resampling.LANCZOS)
        destination.parent.mkdir(parents=True, exist_ok=True)
        image.save(destination, format="DDS")

    def create_and_install(self):
        self._run("Preparando, convertendo e instalando a nova tela...", self._create_and_install)

    def _create_and_install(self):
        target = Path(self.target.get())
        source = Path(self.image_path.get())
        validate_bin(target)
        if not source.is_file():
            raise ValueError("Escolha a imagem nova antes de continuar.")
        if self.extracted_dds is None or not self.extracted_dds.exists():
            self._extract_original()

        build = self.work_dir / "NovaTela"
        build.mkdir(parents=True, exist_ok=True)
        new_dds = build / "nova_tela.dds"
        if source.suffix.lower() == ".dds":
            image = Image.open(source)
            reference = Image.open(self.extracted_dds)
            if image.size != reference.size:
                raise ValueError(f"O DDS precisa ter {reference.width} x {reference.height} pixels.")
            shutil.copy2(source, new_dds)
        else:
            self._make_dds(source, self.extracted_dds, new_dds)

        generated = self.converter.pack(target, new_dds, build)
        validate_bin(generated)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = self.backup_dir / f"{TARGET_NAME}.{stamp}.bak"
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup)

        staged = target.with_suffix(".bin.ldc-new")
        shutil.copy2(generated, staged)
        os.replace(staged, target)
        info = {"backup": str(backup), "target": str(target), "installed_sha256": sha256(target), "installed_at": datetime.now().isoformat()}
        (self.backup_dir / "ultimo_backup.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
        self.status.set("Nova tela instalada com segurança. O original foi preservado no backup.")
        messagebox.showinfo(APP_NAME, "Nova tela instalada com sucesso no Patch Lendas.")

    def restore_original(self):
        self._run("Restaurando a última cópia original...", self._restore_original)

    def _restore_original(self):
        record = self.backup_dir / "ultimo_backup.json"
        if not record.is_file():
            raise FileNotFoundError("Ainda não existe um backup criado pelo editor.")
        info = json.loads(record.read_text(encoding="utf-8"))
        backup, target = Path(info["backup"]), Path(info["target"])
        if not backup.is_file():
            raise FileNotFoundError("A cópia original não foi encontrada.")
        staged = target.with_suffix(".bin.ldc-restore")
        shutil.copy2(backup, staged)
        os.replace(staged, target)
        self.status.set("Tela original restaurada com sucesso.")
        messagebox.showinfo(APP_NAME, "A tela original foi restaurada.")

    def open_work(self):
        self.work_dir.mkdir(parents=True, exist_ok=True)
        os.startfile(self.work_dir)


if __name__ == "__main__":
    EditorApp().mainloop()
