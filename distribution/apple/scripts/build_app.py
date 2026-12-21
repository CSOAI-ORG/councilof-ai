#!/usr/bin/env python3
"""Build the local macOS app using the pinned Swift package."""
from pathlib import Path
import argparse
import json
import plistlib
import shutil
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--configuration", choices=("release", "debug"), default="release")
configuration = parser.parse_args().configuration
root = Path(__file__).resolve().parents[1]
subprocess.run(["swift", "build", "-c", configuration, "--jobs", "2"], cwd=root, check=True)
binary_dir = Path(subprocess.check_output(
    ["swift", "build", "-c", configuration, "--show-bin-path"], cwd=root, text=True).strip())
app_name = "CouncilReader-Debug.app" if configuration == "debug" else "CouncilReader.app"
app = root / "build" / app_name
macos = app / "Contents" / "MacOS"
macos.mkdir(parents=True, exist_ok=True)
shutil.copy2(binary_dir / "CouncilReader", macos / "CouncilReader")
helpers = app / "Contents" / "Helpers"
helpers.mkdir(parents=True, exist_ok=True)
shutil.copy2(binary_dir / "CouncilReaderCheck", helpers / "CouncilReaderCheck")
resources = app / "Contents" / "Resources"
resources.mkdir(parents=True, exist_ok=True)
for bundle in binary_dir.glob("*.bundle"):
    shutil.copytree(bundle, resources / bundle.name, dirs_exist_ok=True)
# Preserve the pinned dependencies' redistribution notices in the app.
licenses = resources / "ThirdPartyLicenses"
licenses.mkdir(parents=True, exist_ok=True)
for dependency in sorted((root / ".build" / "checkouts").iterdir()):
    if not dependency.is_dir():
        continue
    notices = sorted(p for p in dependency.iterdir()
        if p.is_file() and (p.name.upper().startswith("LICENSE") or p.name.upper().startswith("NOTICE")))
    if not notices:
        raise RuntimeError(f"No license notice found for {dependency.name}")
    destination = licenses / dependency.name
    destination.mkdir(parents=True, exist_ok=True)
    for notice in notices:
        shutil.copy2(notice, destination / notice.name)
shutil.copy2(root / "Package.resolved", licenses / "Package.resolved")
project_license = root.parents[1] / "LICENSE"
if project_license.is_file():
    shutil.copy2(project_license, resources / "LICENSE.txt")
info = {
    "CFBundleName": "Council Reader", "CFBundleDisplayName": "Council Reader",
    "CFBundleExecutable": "CouncilReader",
    "CFBundleIdentifier": "ai.councilof.reader.debug" if configuration == "debug" else "ai.councilof.reader",
    "CFBundlePackageType": "APPL", "CFBundleShortVersionString": "0.1.0",
    "CFBundleVersion": "1", "LSMinimumSystemVersion": "15.0",
    "NSHighResolutionCapable": True, "NSPrincipalClass": "NSApplication",
}
with (app / "Contents" / "Info.plist").open("wb") as stream:
    plistlib.dump(info, stream)
subprocess.run(["codesign", "--force", "--sign", "-", "--timestamp=none", str(helpers / "CouncilReaderCheck")], check=True)
subprocess.run(["codesign", "--force", "--sign", "-", "--timestamp=none", str(app)], check=True)
subprocess.run(["codesign", "--verify", "--strict", "--deep", str(app)], check=True)
print(json.dumps({"app": str(app), "configuration": configuration, "signing": "local ad-hoc; not notarized"}))
