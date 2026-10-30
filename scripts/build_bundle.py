#!/usr/bin/env python3
"""Build project-owned app resources; never embed runtime or account files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import signal
import subprocess
import time

BASE = Path(__file__).resolve().parent.parent
APP = BASE / "dist/NSGS.app"
IDENTIFIER = "io.github.Hv-vH.NSGS"


def launcher_pids():
    rows = subprocess.run(["/bin/ps", "-axo", "pid=,comm="], capture_output=True,
                          text=True, check=True).stdout.splitlines()
    expected = str(APP / "Contents/MacOS/NSGS")
    return [int(row.strip().split(None, 1)[0]) for row in rows
            if len(row.strip().split(None, 1)) == 2 and row.strip().split(None, 1)[1] == expected]


def stop_launcher():
    for pid in launcher_pids():
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    for _ in range(30):
        if not launcher_pids():
            return
        time.sleep(0.1)
    raise RuntimeError("The project launcher has not stopped; not replacing it")


def bundle():
    bindir = subprocess.run(["/usr/bin/swift", "build", "--show-bin-path"], cwd=BASE,
                            capture_output=True, text=True, check=True).stdout.strip()
    binary = Path(bindir) / "NSGS"
    if not binary.is_file():
        raise RuntimeError("Build the NSGS product first")
    if APP.is_symlink():
        raise RuntimeError("Refusing to replace an app symlink")
    if APP.exists():
        info = plistlib.loads((APP / "Contents/Info.plist").read_bytes())
        if info.get("CFBundleIdentifier") != IDENTIFIER:
            raise RuntimeError("Existing bundle is not the generated NSGS app")
        shutil.rmtree(APP)
    contents = APP / "Contents"
    resources = contents / "Resources"
    (contents / "MacOS").mkdir(parents=True)
    (resources / "scripts").mkdir(parents=True)
    (resources / "config").mkdir()
    shutil.copy2(binary, contents / "MacOS/NSGS")
    sources = ["scripts/p1.py", "scripts/launcher_service.py", "scripts/session_journal.py", "config/p1-engine.json",
               "config/p1-engine-sikarugir10.json", "config/p1-engine-sikarugir10-dxmt.json",
               "config/p2-runtime-integrity.json"]
    for name in sources:
        shutil.copy2(BASE / name, resources / name)
    (resources / "installation.json").write_text(json.dumps({"root": str(BASE)}, indent=2) + "\n")
    source_files = sorted([*BASE.glob("Sources/**/*.swift"), *(BASE / name for name in sources)])
    manifest = {str(p.relative_to(BASE)): hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files}
    (resources / "source-fingerprints.json").write_text(json.dumps(manifest, indent=2) + "\n")
    iconset = BASE / ".build/NSGS.iconset"
    subprocess.run(["/usr/bin/swift", str(BASE / "packaging/MakeIcon.swift"), str(iconset)], check=True)
    subprocess.run(["/usr/bin/iconutil", "-c", "icns", str(iconset), "-o", str(resources / "NSGS.icns")], check=True)
    info = {"CFBundleExecutable": "NSGS", "CFBundleIdentifier": IDENTIFIER, "CFBundleName": "NSGS",
            "CFBundleDisplayName": "NSGS", "CFBundlePackageType": "APPL", "CFBundleVersion": "1",
            "CFBundleShortVersionString": "0.3.0", "LSMinimumSystemVersion": "15.0",
            "NSPrincipalClass": "NSApplication", "NSHighResolutionCapable": True,
            "CFBundleIconFile": "NSGS", "CFBundleDevelopmentRegion": "zh_CN",
            "CFBundleLocalizations": ["zh_CN"], "NSHumanReadableCopyright": "NSGS · Personal preview"}
    (contents / "Info.plist").write_bytes(plistlib.dumps(info))
    subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", "--timestamp=none", str(APP)], check=True)
    subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(APP)], check=True)
    print(json.dumps({"app": str(APP), "version": "0.3.0", "signature": "ad-hoc", "embedded_runtime": False}))


def verify_launcher():
    for _ in range(30):
        pids = launcher_pids()
        if pids:
            print(json.dumps({"launcher_pids": pids, "ui_verified": False}))
            return
        time.sleep(0.2)
    raise RuntimeError("Launcher process not found after open")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("stop-launcher", "bundle", "verify-launcher"))
    options = parser.parse_args()
    {"stop-launcher": stop_launcher, "bundle": bundle, "verify-launcher": verify_launcher}[options.action]()
