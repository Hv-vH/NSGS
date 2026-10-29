#!/usr/bin/env python3
"""Prepare the pinned x86 DXMT experiment without modifying the playable prefix."""

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile

import p1
import prepare_p1

BASE = p1.BASE
TARGET = "runtime/renderers/dxmt-v0.74"
ARCHIVE_ROOT = "Template-1.0.11.app/Contents/Frameworks/renderer/dxmt/"
FILES = ("LICENSE", "version", "wine/i386-windows/d3d11.dll",
         "wine/i386-windows/dxgi.dll", "wine/i386-windows/d3d10core.dll",
         "wine/i386-windows/winemetal.dll", "wine/x86_64-unix/winemetal.so")
BRIDGE = "wine/x86_64-unix/winemetal.so"
BUILD_HOST_MACDRV = "/Users/runner/work/dxmt/dxmt/toolchains/wine/lib/wine/x86_64-unix/winemac.so"


def write_new_or_identical(path, content, root, mode=0o644):
    if not path.parent.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise ValueError("Renderer write escapes destination or targets a symlink")
    if path.exists():
        if not path.is_file() or hashlib.sha256(path.read_bytes()).digest() != hashlib.sha256(content).digest():
            raise ValueError("Refusing to overwrite different renderer content")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content)
    path.chmod(mode)


def prepare_renderer():
    p1.select_candidate("sikarugir10")
    config = p1.CONFIG
    archive = prepare_p1.fetch(config["template_archive_url"], "Template-1.0.11.tar.xz",
                               config["template_archive_sha256"])
    target = p1.local_path(TARGET)
    payload = {}
    with tarfile.open(archive, "r|xz") as tar:
        for member in tar:
            if not member.name.startswith(ARCHIVE_ROOT):
                continue
            name = member.name[len(ARCHIVE_ROOT):]
            if name not in FILES:
                continue
            if not member.isfile() or name in payload:
                raise ValueError("Unexpected renderer member or duplicate")
            payload[name] = tar.extractfile(member).read()
    if set(payload) != set(FILES) or payload["version"].strip() != b"v0.74":
        raise ValueError("Renderer archive is incomplete or has the wrong version")
    marker = target / ".nsgs-renderer.json"
    previous = json.loads(marker.read_text()) if marker.is_file() else {}
    for name, content in payload.items():
        path = target / name
        if name == BRIDGE and path.is_file() and not path.is_symlink() and previous:
            if prepare_p1.digest(path) != previous.get("files_sha256", {}).get(name):
                raise ValueError("Relocated bridge changed; refusing to overwrite")
        else:
            write_new_or_identical(path, content, target)
    architectures = {name: p1.pe_arch(target / name) for name in FILES if name.endswith(".dll")}
    if set(architectures.values()) != {"x86"}:
        raise ValueError("Expected only x86 renderer DLLs")
    symbols = subprocess.run(["/usr/bin/nm", "-gU", str(p1.ROOT / "lib/wine/x86_64-unix/winemac.so")],
                             capture_output=True, text=True, check=True).stdout
    exports = {line.split()[-1].lstrip("_") for line in symbols.splitlines() if line.split()}
    required = {"get_win_data", "release_win_data", "macdrv_view_create_metal_view",
                "macdrv_view_get_metal_layer", "macdrv_view_release_metal_view"}
    if "macdrv_functions" not in exports and not required.issubset(exports):
        raise RuntimeError("Wine lacks the macdrv interfaces required by DXMT 0.74")
    links = {}
    for name in ("ntdll.so",):
        original = p1.ROOT / "lib/wine/x86_64-unix" / name
        link = target / "wine/x86_64-unix" / name
        if link.is_symlink():
            if link.resolve() != original.resolve():
                raise ValueError("Conflicting local bridge dependency link")
        elif link.exists():
            raise ValueError("Refusing to replace bridge dependency")
        else:
            link.symlink_to(os.path.relpath(original, link.parent))
        links[name] = str(original.relative_to(BASE))
    bridge = target / BRIDGE
    if not previous:
        subprocess.run(["/usr/bin/install_name_tool", "-id", "@rpath/winemetal.so",
                        "-change", "@rpath/ntdll.so",
                        "@loader_path/ntdll.so", str(bridge)], check=True)
        subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", "--timestamp=none", str(bridge)],
                       check=True, capture_output=True)
    subprocess.run(["/usr/bin/codesign", "--verify", "--strict", str(bridge)], check=True, capture_output=True)
    dependencies = subprocess.run(["/usr/bin/otool", "-L", str(bridge)],
                                  check=True, capture_output=True, text=True).stdout
    if BUILD_HOST_MACDRV in dependencies or not all("@loader_path/" + name in dependencies for name in links):
        raise ValueError("Bridge dependency relocation did not take effect")
    report = {"renderer": "DXMT v0.74", "scope": "x86 PE DLLs and x86_64 Unix bridge only",
              "source_archive_sha256": config["template_archive_sha256"],
              "source_files_sha256": {name: hashlib.sha256(payload[name]).hexdigest() for name in FILES},
              "files_sha256": {name: prepare_p1.digest(target / name) for name in FILES},
              "pe_architectures": architectures, "macdrv_functions_exported": "macdrv_functions" in exports,
              "bridge_relocation": "Corrected build-host LC_ID_DYLIB to @rpath/winemetal.so; ntdll dependency resolves through a local read-only engine link; ad-hoc signature verified",
              "engine_dependency_links": links,
              "runtime_loading_verified": False}
    marker.write_text(json.dumps(report, indent=2) + "\n")
    (BASE / "docs/evidence/p1-dxmt-preparation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


def manifest(root):
    """Hash local contents without printing account files or following symlinks."""
    result = {}
    for current, dirs, files in os.walk(root, followlinks=False):
        for name in sorted(dirs + files):
            path = Path(current) / name
            relative = str(path.relative_to(root))
            if path.is_symlink():
                result[relative] = ["link", os.readlink(path)]
            elif path.is_file():
                result[relative] = ["file", prepare_p1.digest(path)]
            elif path.is_dir():
                result[relative] = ["directory"]
            else:
                raise ValueError("Unexpected special file in source prefix")
    return result


def require_idle():
    if not p1.wait_prefix(2):
        raise RuntimeError("Source prefix is running; close its game and Steam before cloning")


def clone_prefix():
    p1.select_candidate("sikarugir10")
    p1.require_owned_prefix()
    source = p1.PREFIX
    require_idle()
    target_config = json.loads((BASE / "config/p1-engine-sikarugir10-dxmt.json").read_text())
    destination = p1.local_path(target_config["prefix"])
    if destination == source or destination.is_relative_to(source) or source.is_relative_to(destination):
        raise ValueError("Source and experimental prefixes must be separate")
    if destination.exists():
        raise RuntimeError("Performance prefix already exists; refusing to overwrite")
    renderer = p1.local_path(TARGET)
    report = json.loads((BASE / "docs/evidence/p1-dxmt-preparation.json").read_text())
    for name, expected in report["files_sha256"].items():
        if name not in FILES or prepare_p1.digest(renderer / name) != expected:
            raise ValueError("Prepared renderer changed")
    if set(report["files_sha256"]) != set(FILES):
        raise ValueError("Incomplete renderer manifest")
    print("Hashing closed source prefix; account contents remain local", flush=True)
    before = manifest(source)
    require_idle()
    print("Copying to a new private prefix", flush=True)
    previous_umask = os.umask(0o077)
    try:
        shutil.copytree(source, destination, symlinks=True)
    finally:
        os.umask(previous_umask)
    destination.chmod(0o700)
    require_idle()
    if manifest(source) != before or manifest(destination) != before:
        raise RuntimeError("Copy verification failed; unmodified source kept, incomplete copy retained")
    # Rewrite only links back into the source prefix. Shared immutable engine
    # links and standard drive mappings retain the original baseline semantics.
    rewritten = 0
    for name, entry in before.items():
        if entry[0] != "link":
            continue
        target = (source / name).resolve()
        if target.is_relative_to(source):
            link = destination / name
            link.unlink()
            link.symlink_to(os.path.relpath(destination / target.relative_to(source), link.parent))
            rewritten += 1
    # Replace the copied bridge locally, never write through its original link.
    bridge = destination / "drive_c/windows/syswow64/winemetal.dll"
    if not bridge.parent.resolve().is_relative_to(destination):
        raise ValueError("Bridge directory escapes experimental prefix")
    pending = bridge.with_suffix(".nsgs-new")
    write_new_or_identical(pending, (renderer / "wine/i386-windows/winemetal.dll").read_bytes(), destination)
    pending.replace(bridge)
    owner = destination / ".nsgs-p1.json"
    owner.write_text(json.dumps({"engine": target_config["id"], "wine_root": target_config["wine_root"]}) + "\n")
    owner.chmod(0o600)
    summary = {"copied_at": datetime.datetime.now().astimezone().isoformat(),
               "source": str(source.relative_to(BASE)), "destination": str(destination.relative_to(BASE)),
               "entries_verified": len(before), "source_unchanged_during_copy": True,
               "copy_matched_before_experiment_changes": True, "source_links_rewritten": rewritten,
               "changes_in_copy": ["ownership marker", "x86 winemetal.dll bridge", "local source-prefix symlinks"],
               "source_prefix_and_engine_modified": False}
    (BASE / "docs/evidence/p1-performance-clone.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["renderer", "clone"])
    args = parser.parse_args()
    {"renderer": prepare_renderer, "clone": clone_prefix}[args.action]()
