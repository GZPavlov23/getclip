# PyInstaller spec for the macOS build. Run on macOS: ./build.sh
import sys
sys.path.insert(0, SPECPATH)
from getclip.core.config import APP_VERSION

# The licenses travel with the app: FFmpeg's GPL requires it, and the others ask for it.
a = Analysis(
    ["main.py"],
    datas=[("assets/icon.png", "assets"), ("THIRD-PARTY-NOTICES.txt", "."), ("LICENSE", "."), ("licenses", "licenses")],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name="GetClip",
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="GetClip")
app = BUNDLE(
    coll,
    name="GetClip.app",
    icon="assets/icon.icns",
    bundle_identifier="com.gzpavlov23.getclip",
    version=APP_VERSION,
    info_plist={"NSHighResolutionCapable": True},
)
