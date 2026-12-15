#!/bin/sh
# Builds dist/GetClip.app and dist/GetClip.zip on macOS.
set -e
cd "$(dirname "$0")"

python3 -m pip install -q -r requirements-build.txt
python3 -m PyInstaller --noconfirm GetClip.mac.spec

rm -f dist/GetClip.zip
ditto -c -k --keepParent dist/GetClip.app dist/GetClip.zip
echo "Built dist/GetClip.app and dist/GetClip.zip"
