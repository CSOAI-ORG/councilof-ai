#!/usr/bin/env python3
"""Build the local arm64/macOS app using the pinned Swift package."""
from pathlib import Path
import json
import plistlib
import shutil
import subprocess

root = Path(__file__).resolve().parents[1]
subprocess.run(["swift", "build", "-c", "release", "--jobs", "2"], cwd=root, check=True)
binary_dir = Path(subprocess.check_output(
    ["swift", "build", "-c", "release", "--show-bin-path"], cwd=root, text=True).strip())
app = root / "build" / "CouncilReader.app"
macos = app / "Contents" / "MacOS"
macos.mkdir(parents=True, exist_ok=True)
shutil.copy2(binary_dir / "CouncilReader", macos / "CouncilReader")
resources = app / "Contents" / "Resources"
resources.mkdir(parents=True, exist_ok=True)
for bundle in binary_dir.glob("*.bundle"):
    shutil.copytree(bundle, resources / bundle.name, dirs_exist_ok=True)
info = {
    "CFBundleName": "Council Reader", "CFBundleDisplayName": "Council Reader",
    "CFBundleExecutable": "CouncilReader", "CFBundleIdentifier": "ai.councilof.reader",
    "CFBundlePackageType": "APPL", "CFBundleShortVersionString": "0.1.0",
    "CFBundleVersion": "1", "LSMinimumSystemVersion": "15.0",
    "NSHighResolutionCapable": True, "NSPrincipalClass": "NSApplication",
}
with (app / "Contents" / "Info.plist").open("wb") as stream:
    plistlib.dump(info, stream)
subprocess.run(["codesign", "--force", "--sign", "-", "--timestamp=none", str(app)], check=True)
subprocess.run(["codesign", "--verify", "--strict", str(app)], check=True)
print(json.dumps({"app": str(app), "signing": "local ad-hoc; not notarized"}))
