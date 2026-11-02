#!/usr/bin/env python3
"""Build and remount-verify the private, standalone Apple Silicon DMG."""
import argparse
import json
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile

import build_bundle as build
import distribution_payload as payload
import package_release as release


def standalone_extras(app):
    resources = Path(app) / "Contents/Resources"
    pinned = build.BASE / "config/distribution-assets.json"
    supplied = resources / "config/distribution-assets.json"
    if release.digest(pinned) != release.digest(supplied):
        raise ValueError("Distribution manifest changed")
    data = json.loads(pinned.read_text())
    if payload.tree_manifest(resources, ("python",)) != data["python"]:
        raise ValueError("Bundled Python changed")
    if payload.tree_manifest(resources, ("python-licenses",)) != data["python_licenses"]:
        raise ValueError("Bundled Python notices changed")
    extras = {"Contents/Resources/" + name: value for group in ("python", "python_licenses")
              for name, value in data[group].items()}
    for name, sha in (("config/distribution-assets.json", release.digest(pinned)),
                      ("payload/runtime.tar.gz", data["runtime_sha256"]),
                      ("payload/runtime-manifest.json", data["runtime_manifest_sha256"])):
        if release.digest(resources / name) != sha:
            raise ValueError("Bundled runtime changed")
        extras["Contents/Resources/" + name] = {"type": "file", "sha256": sha}
    for name in build.NOTICES:
        extras["Contents/Resources/third-party/" + Path(name).name] = {"type": "file", "sha256": release.digest(build.BASE / name)}
    # Empty, known Python installation directories are checked by tree_manifest.
    return extras


def package(output=None):
    root, app = build.BASE, build.APP
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=root, text=True).strip():
        raise ValueError("Commit source changes before creating the release")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    extras = standalone_extras(app)
    files, metadata = release.validate_bundle(app, root, extras=extras)
    if metadata["source_commit"] != head:
        raise ValueError("Rebuild from the current source commit")
    arch = subprocess.check_output(["/usr/bin/lipo", "-archs", str(app / "Contents/MacOS/NSGS")], text=True).strip()
    if arch != "arm64":
        raise ValueError("This standalone release is Apple Silicon only")
    config = build.release_configuration()
    folder = release.new_output_directory(output or root / "dist/releases" / (config["release_id"] + "-arm64-dmg"), root)
    dmg = folder / ("NSGS-" + config["release_id"] + "-AppleSilicon.dmg")
    with tempfile.TemporaryDirectory(prefix="nsgs-dmg-", dir=root / "artifacts") as temp:
        stage = Path(temp) / "volume"; stage.mkdir()
        subprocess.run(["/usr/bin/ditto", "--norsrc", "--noextattr", str(app), str(stage / "NSGS.app")], check=True)
        (stage / "Applications").symlink_to("/Applications")
        for name in ("INSTALL.md", "RELEASE_NOTES.md", "COMPONENTS.md"):
            shutil.copyfile(root / "packaging" / name, stage / name)
            shutil.copyfile(root / "packaging" / name, folder / name)
        subprocess.run(["/usr/bin/hdiutil", "create", "-srcfolder", str(stage), "-volname", "NSGS " + config["release_id"],
                        "-format", "UDZO", "-imagekey", "zlib-level=6", str(dmg)], check=True, capture_output=True)
    if dmg.stat().st_size >= 2 * 1024**3:
        raise ValueError("DMG exceeds the release asset size limit")
    mounted = plistlib.loads(subprocess.check_output(["/usr/bin/hdiutil", "attach", "-readonly", "-nobrowse", "-plist", str(dmg)]))
    volume = next(Path(e["mount-point"]) for e in mounted["system-entities"] if "mount-point" in e)
    try:
        mounted_files, _ = release.validate_bundle(volume / "NSGS.app", root, extras=extras)
        if mounted_files != files:
            raise ValueError("Mounted DMG differs from verified app")
        if (volume / "Applications").readlink() != Path("/Applications"):
            raise ValueError("Unexpected installation shortcut")
    finally:
        subprocess.run(["/usr/bin/hdiutil", "detach", str(volume)], check=True, capture_output=True)
    manifest = {"schema": 1, "release_id": config["release_id"], "source_commit": head,
                "architecture": "arm64", "minimum_macos": "15.0", "archive": dmg.name,
                "archive_sha256": release.digest(dmg), "archive_bytes": dmg.stat().st_size,
                "app_files_sha256": files, "signature": "ad-hoc", "notarized": False,
                "runtime_embedded": True, "python_embedded": True, "account_data_embedded": False,
                "steam_and_game_downloaded_on_first_use": True, "cross_mac_game_verified": False}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (folder / "SHA256SUMS").write_text("\n".join(f"{release.digest(p)}  {p.name}" for p in sorted(folder.iterdir()) if p.is_file()) + "\n")
    print(json.dumps({k: manifest[k] for k in ("release_id", "source_commit", "archive_sha256", "archive_bytes")}))
    print(str(dmg))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    package(parser.parse_args().output_dir)
