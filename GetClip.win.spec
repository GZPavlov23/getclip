# PyInstaller spec for the Windows build. Run on Windows: pyinstaller GetClip.win.spec
# ffmpeg comes from the imageio-ffmpeg package; PyInstaller's hook for it bundles the binary.
#
# It makes two builds from one analysis:
#   dist/GetClip.exe  one file you can run from anywhere (it unpacks itself on each start)
#   dist/GetClip/     the same app as a folder, which the installer (installer/GetClip.iss)
#                     copies into place; it starts faster because nothing needs unpacking

# The licenses travel with the app: FFmpeg's GPL requires it, and the others ask for it.
a = Analysis(
    ["main.py"],
    datas=[("assets/icon.png", "assets"), ("THIRD-PARTY-NOTICES.txt", "."), ("LICENSE", "."), ("licenses", "licenses")],
)
pyz = PYZ(a.pure)

portable = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="GetClip",
    console=False,
    icon="assets/icon.ico",
)

installed = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name="GetClip",
    console=False,
    icon="assets/icon.ico",
)
COLLECT(installed, a.binaries, a.datas, name="GetClip")
