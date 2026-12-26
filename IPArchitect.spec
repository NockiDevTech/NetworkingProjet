# -*- mode: python ; coding: utf-8 -*-
"""Spécification PyInstaller — IP Architect (Phase 6).

Construit un dossier autonome ``dist/IPArchitect`` (mode onedir) :

    pyinstaller IPArchitect.spec --noconfirm

Sur Windows, l'exécutable produit est ``dist/IPArchitect/IPArchitect.exe``
avec l'icône ``assets/icons/app.ico``. PyInstaller ne fait pas de
cross-compilation : le build se fait sur la plateforme cible
(``build_windows.bat`` sous Windows). La base SQLite est alors créée
dans ``data/`` à côté de l'exécutable (voir database/connection.py).
"""

from pathlib import Path

ROOT = Path(SPECPATH)

datas = [
    (str(ROOT / "assets" / "icons"), "assets/icons"),
    (str(ROOT / "assets" / "styles"), "assets/styles"),
    (str(ROOT / "assets" / "illustrations"), "assets/illustrations"),
    (str(ROOT / "assets" / "app-icon.png"), "assets"),
    (str(ROOT / "assets" / "logo-dark.png"), "assets"),
    (str(ROOT / "assets" / "logo-light.png"), "assets"),
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=["PySide6.QtSvg"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["matplotlib"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="IPArchitect",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "assets" / "icons" / "app.ico"),
    version=str(ROOT / "version_info.txt"),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="IPArchitect",
)
