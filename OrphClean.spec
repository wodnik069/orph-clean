# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all

wv_datas, wv_binaries, wv_hiddenimports = collect_all('webview')
wv_hiddenimports = [
    m for m in wv_hiddenimports
    if not any(m.startswith(p) for p in (
        'webview.platforms.android',
        'webview.platforms.cocoa',
        'webview.platforms.gtk',
        'webview.platforms.qt',
        'webview.platforms.cef',
    ))
]

# Exclude unused heavy modules (especially tkinter/Tcl/Tk: >700 tiny files).
# Source runs still support `--tk` fallback via cleaner/gui_tk.py.
EXCLUDES = [
    'tkinter',
    '_tkinter',
    'cleaner.gui_tk',
    'cleaner.ui_widgets',
    'unittest',
    'pydoc',
    'doctest',
    'test',
    'xmlrpc',
    'ftplib',
    'imaplib',
    'poplib',
    'smtplib',
    'telnetlib',
    'pdb',
    'bdb',
    'turtle',
    'turtledemo',
    'webview.platforms.android',
    'webview.platforms.cocoa',
    'webview.platforms.gtk',
    'webview.platforms.qt',
    'webview.platforms.cef',
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=wv_binaries,
    datas=[
        ('assets/app_icon.ico', 'assets'),
        ('assets/app_icon.png', 'assets'),
        ('cleaner/ui', 'cleaner/ui'),
    ] + wv_datas,
    hiddenimports=['clr_loader', 'pythonnet'] + wv_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)

# --onedir mode: zero temp-folder extraction on every launch for instant startup.
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='OrphClean',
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
    icon=['assets/app_icon.ico'],
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='OrphClean',
)
