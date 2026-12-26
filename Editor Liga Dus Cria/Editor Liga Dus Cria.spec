# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

root = Path.cwd()
converter = root / "converter"

a = Analysis(
    [str(root / "editor_liga_dus_cria.py")],
    pathex=[str(root)],
    binaries=[
        (str(converter / "PES APK Extractor.exe"), "converter"),
        (str(converter / "APK.dll"), "converter"),
        (str(converter / "FreeImage.dll"), "converter"),
        (str(converter / "FreeImageNET.dll"), "converter"),
        (str(converter / "OpenTK.dll"), "converter"),
        (str(converter / "OpenTK.GLControl.dll"), "converter"),
    ],
    hiddenimports=["pywinauto", "pywinauto.application", "pywinauto.controls.win32_controls", "win32api", "win32con", "win32gui", "comtypes"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Editor Liga Dus Cria",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    uac_admin=True,
)
