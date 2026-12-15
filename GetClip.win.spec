# PyInstaller spec for the Windows build. Run on Windows: pyinstaller GetClip.win.spec
# ffmpeg comes from the imageio-ffmpeg package; PyInstaller's hook for it bundles the binary.

a = Analysis(["main.py"], datas=[("assets/icon.png", "assets")])
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="GetClip",
    console=False,
    icon="assets/icon.ico",
)
