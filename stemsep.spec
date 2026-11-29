# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [
    ("web", "web"),
    ("config.json", "."),
]
datas += collect_data_files("msst")

hiddenimports = [
    "msst.inference",
    "msst._inference",
    "msst.utils.settings",
    "msst.utils.model_utils",
    "msst.models.scnet",
    "msst.models.scnet.scnet",
    "msst.models.scnet.separation",
    "msst.models.bs_roformer",
    "msst.models.bs_roformer.mel_band_roformer",
    "msst.models.bs_roformer.attend",
    "einops",
    "beartype",
    "rotary_embedding_torch",
    "PoPE_pytorch",
    "librosa",
    "soundfile",
    "numba",
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "multipart",
    "multipart.multipart",
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
    "clr",
]
hiddenimports += collect_submodules("uvicorn")
hiddenimports += collect_submodules("webview")

a = Analysis(
    ["desktop.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "pytest", "matplotlib.tests", "IPython"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="3XS",
    icon="assets/3xs.ico",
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
    manifest="stemsep.manifest",
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="3XS",
)

