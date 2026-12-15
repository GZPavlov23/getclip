# PyInstaller spec for the Windows build. Run on Windows: pyinstaller GetClip.win.spec
import os

datas = [("assets/icon.png", "assets")]
# Bundled by scripts/fetch_ffmpeg_windows.py; optional.
if os.path.isfile("assets/win/ffmpeg.exe"):
    datas.append(("assets/win/ffmpeg.exe", "assets/win"))

a = Analysis(["main.py"], datas=datas)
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
