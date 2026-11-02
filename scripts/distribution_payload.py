#!/usr/bin/env python3
"""Account-free payload construction and bounded extraction shared by setup.

Only fixed runtime subtrees are eligible. Prefixes and local-private never enter
this API. Archive links stay inside the extracted tree and cannot be parents of
another member. No shell interpolation or package installer is involved.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import shutil
import stat
import tarfile

BASE = Path(__file__).resolve().parent.parent
RUNTIME_ROOTS = (
    "runtime/engines/winesikarugir-10.0_6",
    "runtime/deps/GStreamer.framework",
    "runtime/renderers/dxmt-v0.74",
)
LIMIT = 8 * 1024**3


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def clean_name(name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or ".." in path.parts or "\\" in name or "\0" in name:
        raise ValueError("unsafe_archive_path")
    normalized = str(path)
    if normalized == ".":
        raise ValueError("unsafe_archive_path")
    return normalized


def allowed(name, roots):
    return any(name == root or name.startswith(root + "/") or root.startswith(name + "/") for root in roots)


def validate_members(members, roots):
    if len(members) > 80000:
        raise ValueError("archive_too_large")
    known, links, folded, total = {}, set(), set(), 0
    for member in members:
        name = clean_name(member.name)
        if name.casefold() in folded or not allowed(name, roots):
            raise ValueError("unexpected_archive_member")
        known[name] = member
        folded.add(name.casefold())
        if member.isfile():
            if member.size < 0:
                raise ValueError("invalid_archive_size")
            total += member.size
        elif member.issym():
            link = member.linkname
            if not link or link.startswith("/") or "\\" in link or "\0" in link:
                raise ValueError("unsafe_archive_link")
            target = clean_name(posixpath.normpath(posixpath.join(posixpath.dirname(name), link)))
            if not allowed(target, roots):
                raise ValueError("unsafe_archive_link")
            links.add(name)
        elif not member.isdir():
            raise ValueError("unsupported_archive_member")
    if total > LIMIT:
        raise ValueError("archive_too_large")
    for name in known:
        if any(str(parent) in links or (str(parent) in known and not known[str(parent)].isdir())
               for parent in PurePosixPath(name).parents if str(parent) != "."):
            raise ValueError("archive_link_parent")
    # Link chains must remain lexical and cycle-free, including parent aliases.
    for name in links:
        target = name
        visited = set()
        for _ in range(len(links) + 1):
            parts = PurePosixPath(target).parts
            alias = next(("/".join(parts[:n]) for n in range(1, len(parts) + 1)
                          if "/".join(parts[:n]) in links), None)
            if alias is None:
                break
            if alias in visited:
                raise ValueError("archive_link_cycle")
            visited.add(alias)
            tail = posixpath.relpath(target, alias)
            target = clean_name(posixpath.normpath(posixpath.join(posixpath.dirname(alias), known[alias].linkname, tail)))
            if not allowed(target, roots):
                raise ValueError("unsafe_archive_link")
        else:
            raise ValueError("archive_link_cycle")
    return total


def extract(archive, destination, expected, roots):
    archive, destination = Path(archive), Path(destination)
    if digest(archive) != expected:
        raise ValueError("payload_checksum_failed")
    if os.path.lexists(destination):
        raise ValueError("destination_exists")
    with tarfile.open(archive, "r:gz") as source:
        members = source.getmembers()
        total = validate_members(members, roots)
        if shutil.disk_usage(destination.parent).free < total + 512 * 1024**2:
            raise ValueError("insufficient_space")
        destination.mkdir(mode=0o700)
        # Materialize regular nodes first; links are never followed during writes.
        for member in members:
            if member.issym():
                continue
            target = destination / clean_name(member.name)
            target.parent.mkdir(parents=True, exist_ok=True)
            if member.isdir():
                target.mkdir(exist_ok=True)
            else:
                with source.extractfile(member) as reader, target.open("xb") as writer:
                    shutil.copyfileobj(reader, writer, 1024 * 1024)
                target.chmod(0o755 if member.mode & 0o111 else 0o644)
        for member in members:
            if member.issym():
                target = destination / clean_name(member.name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(member.linkname)
    return {"entries": len(members), "bytes": total}


def tree_manifest(root, roots):
    result = {}
    for relative in roots:
        start = root / relative
        if start.is_symlink() or not start.is_dir() or not start.resolve().is_relative_to(root.resolve()):
            raise ValueError("invalid_payload_root")
        paths = [start]
        for directory, dirs, files in os.walk(start, followlinks=False):
            paths.extend(Path(directory) / name for name in dirs + files)
        for path in sorted(set(paths)):
            name = path.relative_to(root).as_posix()
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode):
                result[name] = {"type": "link", "target": os.readlink(path)}
            elif stat.S_ISREG(info.st_mode):
                result[name] = {"type": "file", "size": info.st_size, "sha256": digest(path), "executable": bool(info.st_mode & 0o111)}
            elif stat.S_ISDIR(info.st_mode):
                result[name] = {"type": "directory"}
            else:
                raise ValueError("special_payload_file")
    return result


def pack(root, roots, destination):
    destination = Path(destination)
    if os.path.lexists(destination):
        raise ValueError("destination_exists")
    manifest = tree_manifest(root, roots)
    members = []
    for name, entry in sorted(manifest.items()):
        member = tarfile.TarInfo(name)
        member.uid = member.gid = member.mtime = 0
        if entry["type"] == "file":
            member.size = entry["size"]
            member.mode = 0o755 if entry["executable"] else 0o644
        elif entry["type"] == "directory":
            member.type, member.mode = tarfile.DIRTYPE, 0o755
        else:
            member.type, member.mode, member.linkname = tarfile.SYMTYPE, 0o777, entry["target"]
        members.append(member)
    validate_members(members, roots)
    with destination.open("xb") as out, gzip.GzipFile(filename="", mode="wb", compresslevel=6, fileobj=out, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w|", format=tarfile.PAX_FORMAT) as target:
            for member in members:
                if member.isfile():
                    with (root / member.name).open("rb") as stream:
                        target.addfile(member, stream)
                else:
                    target.addfile(member)
    if tree_manifest(root, roots) != manifest:
        raise ValueError("source_changed")
    return {"schema": 1, "sha256": digest(destination), "archive_bytes": destination.stat().st_size,
            "expanded_bytes": sum(e.get("size", 0) for e in manifest.values()), "roots": list(roots), "files": manifest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("python", "runtime"))
    args = parser.parse_args()
    stage = BASE / "artifacts/distribution"
    stage.mkdir(parents=True, exist_ok=True)
    if args.action == "python":
        config = json.loads((BASE / "config/distribution-python.json").read_text())
        result = extract(BASE / "downloads/p6" / config["archive_file"], stage / "python-stage",
                         config["archive_sha256"], ("python",))
    else:
        config = json.loads((BASE / "config/p1-engine-sikarugir10-dxmt.json").read_text())
        integrity = json.loads((BASE / "config/p2-runtime-integrity.json").read_text())
        for name, expected in {**integrity["files_sha256"], **config["renderer_files_sha256"]}.items():
            if digest(BASE / name) != expected:
                raise ValueError("runtime_integrity_failed")
        result = pack(BASE, RUNTIME_ROOTS, stage / "runtime.tar.gz")
        (stage / "runtime-manifest.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
        result = {key: value for key, value in result.items() if key != "files"}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
