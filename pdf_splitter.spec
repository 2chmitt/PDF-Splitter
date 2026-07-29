# -*- mode: python ; coding: utf-8 -*-

a = Analysis(["pdf_splitter/app.py"], pathex=["."], binaries=[], datas=[], hiddenimports=["fitz"], hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="DivisorPDF", debug=False, bootloader_ignore_signals=False, strip=False, upx=True, console=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=True, upx_exclude=[], name="DivisorPDF")
