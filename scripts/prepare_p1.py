#!/usr/bin/env python3
"""Fetch pinned P1 assets and unpack them locally, without a system installer."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

BASE = Path(__file__).resolve().parent.parent
CONFIG = json.loads((BASE / "config/p1-engine.json").read_text())


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def fetch(url, name, expected):
    if not url.startswith("https://"):
        raise ValueError("Only HTTPS assets are allowed")
    path = BASE / "downloads" / name
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        pending = path.with_suffix(path.suffix + ".partial")
        if pending.exists():
            raise RuntimeError(f"Inspect the partial download before retrying: {pending}")
        subprocess.run(["/usr/bin/curl", "--fail", "--location", "--proto", "=https",
                        "--proto-redir", "=https", "--output", str(pending), url], check=True)
        if digest(pending) != expected:
            raise RuntimeError(f"Checksum mismatch; retained for inspection: {pending}")
        pending.rename(path)
    if digest(path) != expected:
        raise RuntimeError(f"Existing asset has changed; refusing to overwrite: {path}")
    print(f"Verified SHA-256: {name}", flush=True)
    return path


def extract_engine(archive, destination):
    if destination.exists():
        print("Existing engine kept; no files overwritten")
        return
    with tarfile.open(archive, "r:xz") as tar:
        for member in tar.getmembers():
            target = (destination / member.name).resolve()
            if not target.is_relative_to(destination.resolve()):
                raise ValueError("Archive member escapes destination")
            if member.issym() or member.islnk():
                parent = target.parent if member.issym() else destination
                if not (parent / member.linkname).resolve().is_relative_to(destination.resolve()):
                    raise ValueError("Archive link escapes destination")
            elif not (member.isfile() or member.isdir()):
                raise ValueError("Unsupported archive member type")
        destination.mkdir(parents=True)
        tar.extractall(destination)


def merge_framework(expanded, destination):
    """Merge identical shared package files; reject conflicting contents/links."""
    expected_root = Path("/Library/Frameworks/GStreamer.framework")
    for package in sorted(expanded.glob("*.pkg")):
        location = Path(ET.parse(package / "PackageInfo").getroot().attrib["install-location"])
        relative = location.relative_to(expected_root)
        source = package / "Payload"
        for path in sorted(source.rglob("*")):
            target = destination / relative / path.relative_to(source)
            # Parent symlinks must never redirect a write out of this framework.
            if not target.parent.resolve().is_relative_to(destination.resolve()):
                raise ValueError("Package path escapes framework")
            if path.is_symlink():
                link = path.readlink()
                if not (target.parent / link).resolve().is_relative_to(destination.resolve()):
                    raise ValueError("Package symlink escapes framework")
                if target.is_symlink() and target.readlink() == link:
                    continue
                if target.exists() or target.is_symlink():
                    raise ValueError(f"Conflicting framework link: {target.name}")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(link)
            elif path.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                if target.is_symlink():
                    raise ValueError("Refusing to write through a package symlink")
                if target.exists():
                    if digest(target) != digest(path):
                        raise ValueError(f"Conflicting framework file: {target.name}")
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)


def extract_cx_dependencies(archive, destination):
    """Extract only top-level dylibs, never the Template launcher or its scripts."""
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r|xz") as tar:
        for member in tar:
            parts = Path(member.name).parts
            if "Frameworks" not in parts:
                continue
            relative = Path(*parts[parts.index("Frameworks") + 1:])
            if len(relative.parts) != 1 or not relative.name.endswith(".dylib"):
                continue
            target = destination / relative
            if member.issym():
                link = Path(member.linkname)
                if link.is_absolute() or ".." in link.parts:
                    raise ValueError("Dependency link escapes local directory")
                if target.is_symlink() and target.readlink() == link:
                    continue
                if target.exists() or target.is_symlink():
                    raise ValueError("Conflicting dependency link")
                target.symlink_to(link)
            elif member.isfile():
                content = tar.extractfile(member).read()
                if target.is_symlink():
                    raise ValueError("Refusing to overwrite dependency symlink")
                if target.exists():
                    if digest(target) != hashlib.sha256(content).hexdigest():
                        raise ValueError("Conflicting dependency contents")
                    continue
                target.write_bytes(content)
                target.chmod(member.mode)
            else:
                raise ValueError("Unexpected dependency archive entry")


def main():
    global CONFIG
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", choices=["staging", "cx24", "sikarugir10"], default="staging")
    candidate = parser.parse_args().candidate
    if candidate != "staging":
        CONFIG = json.loads((BASE / "config" / ("p1-engine-" + candidate + ".json")).read_text())
    engine = fetch(CONFIG["archive_url"], Path(urlsplit(CONFIG["archive_url"]).path).name, CONFIG["archive_sha256"])
    gst = fetch(CONFIG["gstreamer_archive_url"], "gstreamer-1.0-1.28.5-universal.pkg", CONFIG["gstreamer_archive_sha256"])
    fetch(CONFIG["steam_installer_url"], "SteamSetup.exe", CONFIG["steam_installer_observed_sha256"])
    if candidate == "staging":
        extract_engine(engine, BASE / "runtime/engines" / CONFIG["id"])
    else:
        destination = (BASE / CONFIG["wine_root"]).parent
        if not destination.resolve().is_relative_to(BASE):
            raise ValueError("Engine destination escapes project")
        # The archive has one wswine.bundle root. Dependencies share its parent.
        if not (destination / "wswine.bundle").exists():
            extract_engine(engine, destination)
        template = fetch(CONFIG["template_archive_url"], "Template-1.0.11.tar.xz", CONFIG["template_archive_sha256"])
        extract_cx_dependencies(template, destination)
    deps = BASE / "runtime/deps"
    deps.mkdir(parents=True, exist_ok=True)
    expanded = deps / "gstreamer-expanded"
    if not expanded.exists():
        subprocess.run(["/usr/sbin/pkgutil", "--expand-full", str(gst), str(expanded)], check=True)
    merge_framework(expanded, deps / "GStreamer.framework")
    print("Prepared inside NSGS only; no package scripts or system installer executed")


if __name__ == "__main__":
    main()
