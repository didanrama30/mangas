# -*- mode: python ; coding: utf-8 -*-
# Build a single-file executable:  pyinstaller packaging/mangapdf.spec
# Run it on each OS you want a binary for (PyInstaller cannot cross-compile).
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

# Textual and Rich load some modules lazily, so collect them explicitly.
hiddenimports = collect_submodules("textual") + collect_submodules("rich")
datas = collect_data_files("textual")

a = Analysis(
    ["entry.py"],
    pathex=[os.path.join(SPECPATH, "..", "src")],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="mangapdf",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
