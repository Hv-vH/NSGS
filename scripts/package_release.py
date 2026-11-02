#!/usr/bin/env python3
"""Package only the verified launcher, never a Wine prefix or account state."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import plistlib
import re
import shutil
import stat
import subprocess
import zipfile

import build_bundle as build

APP_FILES = {
    "Contents/Info.plist", "Contents/MacOS/NSGS", "Contents/_CodeSignature/CodeResources",
    "Contents/Resources/NSGS.icns", "Contents/Resources/installation.json",
    "Contents/Resources/source-fingerprints.json", "Contents/Resources/build-info.json",
    *("Contents/Resources/" + name for name in build.BUNDLED_SOURCES),
}


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def inventory(app, extras=None):
    app = Path(app)
    if app.is_symlink() or not app.is_dir():
        raise ValueError("App must be a real directory")
    files = {}
    extras = extras or {}
    allowed_files = APP_FILES | {name for name, entry in extras.items() if entry["type"] != "directory"}
    allowed_directories = {str(parent) for name in allowed_files for parent in PurePosixPath(name).parents}
    allowed_directories |= {name for name, entry in extras.items() if entry["type"] == "directory"}
    for path in app.rglob("*"):
        relative = str(path.relative_to(app))
        if path.is_symlink():
            expected = extras.get(relative)
            if not expected or expected.get("type") != "link" or str(path.readlink()) != expected["target"]:
                raise ValueError("Unexpected bundle symlink")
            if not path.resolve().is_relative_to(app.resolve()):
                raise ValueError("Bundle link escapes app")
            files[relative] = "symlink:" + expected["target"]
            continue
        if path.is_dir():
            if relative not in allowed_directories:
                raise ValueError("Unexpected app directory")
        elif path.is_file() and relative in allowed_files:
            if relative in extras and (extras[relative].get("type") != "file" or digest(path) != extras[relative]["sha256"]):
                raise ValueError("Distribution file changed")
            files[relative] = digest(path)
        else:
            raise ValueError("Unexpected app file")
    if set(files) != allowed_files:
        raise ValueError("Incomplete app bundle")
    return dict(sorted(files.items()))


def validate_bundle(app, source_root, *, check_signature=True, extras=None):
    app = Path(app); source_root = Path(source_root)
    files = inventory(app, extras)
    resources = app / "Contents/Resources"
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    release = build.release_configuration()
    for name, expected in (("CFBundleIdentifier", build.IDENTIFIER), ("CFBundleExecutable", "NSGS"),
                           ("CFBundleShortVersionString", release["version"]),
                           ("CFBundleVersion", release["build"]), ("NSGSReleaseIdentifier", release["release_id"]),
                           ("NSGSChannelTitle", release["channel_title"])):
        if info.get(name) != expected:
            raise ValueError("Bundle release metadata does not match")
    if json.loads((resources / "installation.json").read_text()) != {}:
        raise ValueError("Release must not contain a local installation path")
    metadata = json.loads((resources / "build-info.json").read_text())
    if set(metadata) != {"source_commit", "source_dirty", "configuration", "portable", "release_id"}:
        raise ValueError("Invalid build metadata")
    if (metadata["source_dirty"] is not False or metadata["portable"] is not True or
            metadata["configuration"] != "release" or metadata["release_id"] != release["release_id"] or
            not isinstance(metadata["source_commit"], str) or not re.fullmatch(r"[0-9a-f]{40}", metadata["source_commit"])):
        raise ValueError("Release requires a clean optimized portable build")
    expected = {str(p.relative_to(source_root)): digest(p) for p in build.source_inputs()}
    if json.loads((resources / "source-fingerprints.json").read_text()) != expected:
        raise ValueError("Bundle source fingerprints are stale")
    for name in build.BUNDLED_SOURCES:
        if digest(resources / name) != expected[name]:
            raise ValueError("Bundled service or configuration was modified")
    # Release compilation maps source paths and removes debug info; inspect the actual bytes too.
    private_paths = (str(source_root).encode(), str(Path.home()).encode())
    for name in APP_FILES:
        data = (app / name).read_bytes()
        if any(value in data for value in private_paths):
            raise ValueError("Local filesystem path found in release content")
    if not (app / "Contents/MacOS/NSGS").stat().st_mode & 0o111:
        raise ValueError("App executable is not executable")
    if check_signature:
        subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)], check=True)
    return files, metadata


def verify_archive(archive, expected):
    found = {}
    allowed_directories = {str(parent) for name in expected
                           for parent in PurePosixPath("NSGS.app", name).parents}
    with zipfile.ZipFile(archive) as zipped:
        total = 0
        for member in zipped.infolist():
            path = PurePosixPath(member.filename)
            if (path.is_absolute() or ".." in path.parts or "\\" in member.filename or
                    not path.parts or path.parts[0] != "NSGS.app" or
                    stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError("Unsafe archive entry")
            if member.is_dir():
                if str(path) not in allowed_directories:
                    raise ValueError("Unexpected archive directory")
                continue
            name = str(PurePosixPath(*path.parts[1:]))
            total += member.file_size
            if name not in expected or name in found or total > 100 * 1024 * 1024:
                raise ValueError("Unexpected or oversized archive content")
            found[name] = hashlib.sha256(zipped.read(member)).hexdigest()
    if found != expected:
        raise ValueError("Archive content does not match the verified app")


def new_output_directory(path, root):
    path = Path(path).absolute()
    allowed = Path(root).resolve() / "dist/releases"
    if path.is_symlink() or not path.resolve().is_relative_to(allowed) or path.resolve() == allowed:
        raise ValueError("Release output must be a new child of dist/releases")
    # Refuse existing outputs, including incomplete earlier attempts.
    path.mkdir(parents=True, exist_ok=False)
    return path


def package(output=None):
    root = build.BASE
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=root, text=True).strip():
        raise ValueError("Commit source changes before packaging a release")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    files, metadata = validate_bundle(build.APP, root)
    if head != metadata["source_commit"]:
        raise ValueError("Rebuild the app from the current source commit")
    release = build.release_configuration()
    architecture = subprocess.check_output(["/usr/bin/lipo", "-archs", str(build.APP / "Contents/MacOS/NSGS")], text=True).strip()
    if architecture not in ("arm64", "x86_64"):
        raise ValueError("Unrecognized executable architecture")
    folder = new_output_directory(output or root / "dist/releases" / (release["release_id"] + "-" + architecture), root)
    archive = folder / ("NSGS-" + release["release_id"] + "-" + architecture + ".zip")
    subprocess.run(["/usr/bin/ditto", "-c", "-k", "--keepParent", "--norsrc", "--noextattr", str(build.APP), str(archive)], check=True)
    verify_archive(archive, files)
    for name in ("INSTALL.md", "RELEASE_NOTES.md", "COMPONENTS.md"):
        shutil.copyfile(root / "packaging" / name, folder / name)
    manifest = {
        "release_id": release["release_id"], "version": release["version"],
        "channel": "candidate" if "-rc." in release["release_id"] else "personal",
        "source_commit": head, "architecture": architecture, "archive": archive.name,
        "archive_sha256": digest(archive), "app_files_sha256": files,
        "signature": "ad-hoc", "notarized": False, "runtime_embedded": False, "account_data_embedded": False,
        "runtime_location": "Prepared local directory selected by the user, or a verified copy in ~/Library/Application Support/NSGS. The app never migrates data automatically.",
        "toolchain": {
            "xcode": subprocess.check_output(["/usr/bin/xcodebuild", "-version"], text=True).strip(),
            "swift": subprocess.check_output(["/usr/bin/swift", "--version"], text=True).strip(),
        },
        "limits": "Validated only on the user's current Mac. Account login/switching and Surge node switching/interruption were accepted from user reports; exact recovery timings and a complete authentication trace were not captured. Rebuild steps are repeatable; byte-for-byte archive reproducibility is not claimed.",
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    sums = [f"{digest(p)}  {p.name}" for p in sorted(folder.iterdir()) if p.is_file()]
    (folder / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    return {"output": str(folder), "archive": str(archive), "sha256": manifest["archive_sha256"], "source_commit": head}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(package(args.output_dir)))
