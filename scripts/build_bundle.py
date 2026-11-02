#!/usr/bin/env python3
"""Build the launcher and optional verified account-free distribution payload."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import signal
import subprocess
import time
import distribution_payload as payload

BASE = Path(__file__).resolve().parent.parent
APP = BASE / "dist/NSGS.app"
IDENTIFIER = "io.github.Hv-vH.NSGS"
BUNDLED_SOURCES = ["scripts/p1.py", "scripts/launcher_service.py", "scripts/session_journal.py",
                   "scripts/bootstrap_runtime.py", "scripts/distribution_payload.py",
                   "config/p1-engine.json", "config/p1-engine-sikarugir10.json",
                   "config/p1-engine-sikarugir10-dxmt.json", "config/p2-runtime-integrity.json",
                   "config/distribution-python.json"]
NOTICES = ["packaging/COMPONENTS.md", "packaging/licenses/DXMT-0.74.txt", "packaging/licenses/GStreamer-1.28.5.txt",
           "packaging/licenses/Wine-LGPL-2.1.txt", "packaging/licenses/Wine-upstream-NOTICES.md"]


def release_configuration():
    value = json.loads((BASE / "packaging/release.json").read_text())
    if set(value) != {"version", "build", "release_id", "channel_title"}:
        raise ValueError("Invalid release configuration")
    if not re.fullmatch(r"\d+\.\d+\.\d+", value["version"]) or not re.fullmatch(r"[1-9]\d*", value["build"]):
        raise ValueError("Invalid bundle version")
    if not re.fullmatch(re.escape(value["version"]) + r"(?:-rc\.[1-9]\d*)?", value["release_id"]):
        raise ValueError("Invalid release identifier")
    if value["channel_title"] not in ("个人候选版", "个人版"):
        raise ValueError("Invalid release channel")
    return value


def source_inputs():
    files = [*BASE.glob("Sources/**/*.swift"), *(BASE / name for name in BUNDLED_SOURCES)]
    files += [BASE / name for name in ("Package.swift", "packaging/release.json", "packaging/MakeIcon.swift",
                                      "scripts/build_bundle.py", "scripts/package_release.py", "script/build_and_run.sh")]
    files += [p for p in (BASE / "config/distribution-assets.json", BASE / "scripts/prepare_distribution.py", BASE / "scripts/package_dmg.py", BASE / "scripts/restore_distribution_inputs.py") if p.is_file()]
    files += [BASE / name for name in NOTICES]
    return sorted(files)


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


def bundle(configuration="debug", portable=False, standalone=False):
    release = release_configuration()
    bindir = subprocess.run(["/usr/bin/swift", "build", "-c", configuration, "--show-bin-path"], cwd=BASE,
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
    for name in BUNDLED_SOURCES:
        shutil.copy2(BASE / name, resources / name)
    if standalone:
        stage = BASE / "artifacts/distribution"
        manifest = json.loads((BASE / "config/distribution-assets.json").read_text())
        if (payload.tree_manifest(stage / "python-stage", ("python",)) != manifest["python"] or
                payload.tree_manifest(stage, ("python-licenses",)) != manifest["python_licenses"] or
                payload.digest(stage / "runtime.tar.gz") != manifest["runtime_sha256"] or
                payload.digest(stage / "runtime-manifest.json") != manifest["runtime_manifest_sha256"]):
            raise ValueError("Distribution inputs changed; refusing to bundle")
        shutil.copytree(stage / "python-stage/python", resources / "python", symlinks=True)
        shutil.copytree(stage / "python-licenses", resources / "python-licenses")
        (resources / "payload").mkdir()
        for name in ("runtime.tar.gz", "runtime-manifest.json"):
            shutil.copy2(stage / name, resources / "payload" / name)
        shutil.copy2(BASE / "config/distribution-assets.json", resources / "config/distribution-assets.json")
        (resources / "third-party").mkdir()
        for name in NOTICES:
            shutil.copy2(BASE / name, resources / "third-party" / Path(name).name)
    (resources / "installation.json").write_text(json.dumps({} if portable else {"root": str(BASE)}, indent=2) + "\n")
    source_files = source_inputs()
    manifest = {str(p.relative_to(BASE)): hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files}
    (resources / "source-fingerprints.json").write_text(json.dumps(manifest, indent=2) + "\n")
    iconset = BASE / ".build/NSGS.iconset"
    subprocess.run(["/usr/bin/swift", str(BASE / "packaging/MakeIcon.swift"), str(iconset)], check=True)
    subprocess.run(["/usr/bin/iconutil", "-c", "icns", str(iconset), "-o", str(resources / "NSGS.icns")], check=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=BASE, text=True).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=BASE, text=True).strip())
    build_info = {"source_commit": commit, "source_dirty": dirty, "configuration": configuration,
                  "portable": portable, "release_id": release["release_id"]}
    (resources / "build-info.json").write_text(json.dumps(build_info, indent=2) + "\n")
    if configuration == "release":
        subprocess.run(["/usr/bin/strip", "-S", str(contents / "MacOS/NSGS")], check=True)
    info = {"CFBundleExecutable": "NSGS", "CFBundleIdentifier": IDENTIFIER, "CFBundleName": "NSGS",
            "CFBundleDisplayName": "NSGS", "CFBundlePackageType": "APPL", "CFBundleVersion": release["build"],
            "CFBundleShortVersionString": release["version"], "NSGSReleaseIdentifier": release["release_id"],
            "NSGSChannelTitle": release["channel_title"], "LSMinimumSystemVersion": "15.0",
            "NSPrincipalClass": "NSApplication", "NSHighResolutionCapable": True,
            "CFBundleIconFile": "NSGS", "CFBundleDevelopmentRegion": "zh_CN",
            "CFBundleLocalizations": ["zh_CN"], "NSHumanReadableCopyright": "NSGS · Personal use"}
    (contents / "Info.plist").write_bytes(plistlib.dumps(info))
    subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", "--timestamp=none", str(APP)], check=True)
    subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(APP)], check=True)
    print(json.dumps({"app": str(APP), "release": release["release_id"], "signature": "ad-hoc",
                      "embedded_runtime": standalone, "portable": portable, "configuration": configuration}))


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
    parser.add_argument("--configuration", choices=("debug", "release"), default="debug")
    parser.add_argument("--portable", action="store_true")
    parser.add_argument("--standalone", action="store_true")
    options = parser.parse_args()
    if options.action == "bundle":
        bundle(options.configuration, options.portable, options.standalone)
    else:
        {"stop-launcher": stop_launcher, "verify-launcher": verify_launcher}[options.action]()
