#!/usr/bin/env python3
"""Copy the validated local runtime into a new private directory; never delete its source.

Detailed manifests can contain private Steam filenames and stay in owner-only local files.
CLI output is a fixed summary, never file contents, account paths or raw exceptions.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import time

import launcher_service as service
from session_journal import validate as validate_session

TREES = (
    "runtime/engines/winesikarugir-10.0_6", "runtime/deps/GStreamer.framework",
    "runtime/renderers/dxmt-v0.74", "prefixes/p1-steam-sikarugir10",
    "prefixes/p1-steam-sikarugir10-dxmt",
)
CONFIGS = tuple("config/" + name for name in (
    "p1-engine.json", "p1-engine-sikarugir10.json",
    "p1-engine-sikarugir10-dxmt.json", "p2-runtime-integrity.json",
))
HISTORY = "local-private/launcher-sessions.json"
MARKER = ".nsgs-runtime.json"
DRIVE_LINKS = {name + "/dosdevices/z:" for name in TREES if name.startswith("prefixes/")}
# The pinned runtime-only framework omits SDK headers but retains this stock link.
# Preserve it without traversing it; other dangling links remain an error.
OPTIONAL_LINKS = {"runtime/deps/GStreamer.framework/Headers": "Versions/Current/Headers"}


class MigrationError(Exception):
    pass


def json_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def new_private_json(path, value):
    path = Path(path)
    if path.is_symlink() or path.parent.resolve() != path.parent.absolute():
        raise MigrationError("unsafe_plan_path")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(value, stream, indent=2); stream.write("\n")
        stream.flush(); os.fsync(stream.fileno())


def validate_destination(source, destination):
    source = Path(source).resolve(strict=True)
    destination = Path(destination).absolute()
    if os.path.lexists(destination):
        raise MigrationError("destination_exists")
    if destination.parent.resolve(strict=True) != destination.parent:
        raise MigrationError("destination_parent_is_link")
    if destination.is_relative_to(source) or source.is_relative_to(destination):
        raise MigrationError("overlapping_directories")
    return source, destination


def require_idle(root):
    sessions = service.scan_sessions(root)
    if any(any(pids for pids in row.values()) for row in sessions.values()) or service.read_pending(root):
        raise MigrationError("source_is_running")


def check_runtime(root):
    for profile in service.PROFILES:
        result = service.inspect_profile(root, profile, full=True)
        if result["issues"] or result["checks"].get("integrity") is not True:
            raise MigrationError("runtime_not_verified")


def selected_roots(root):
    roots = [*TREES, *CONFIGS]
    history = root / HISTORY
    if os.path.lexists(history):
        if history.is_symlink() or not history.is_file() or history.stat().st_size > 1024 * 1024:
            raise MigrationError("invalid_history")
        records = json.loads(history.read_text())
        if not isinstance(records, list): raise MigrationError("invalid_history")
        for record in records:
            validate_session(record)
            if not record["ended_at"]: raise MigrationError("history_session_open")
        roots.append(HISTORY)
    return roots


def inventory(root, roots, progress=lambda: None):
    root = Path(root).resolve(strict=True)
    result = {}

    def visit(path, name):
        progress()
        before = path.lstat()
        mode = stat.S_IMODE(before.st_mode)
        if stat.S_ISLNK(before.st_mode):
            result[name] = {"kind": "link", "target": os.readlink(path)}
        elif stat.S_ISDIR(before.st_mode):
            result[name] = {"kind": "directory", "mode": mode}
            for child in sorted(path.iterdir()):
                visit(child, name + "/" + child.name)
        elif stat.S_ISREG(before.st_mode):
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as stream:
                opened = os.fstat(stream.fileno())
                if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
                    raise MigrationError("source_changed")
                digest = hashlib.sha256()
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    progress(); digest.update(chunk)
                after = os.fstat(stream.fileno())
            if (opened.st_size, opened.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise MigrationError("source_changed")
            result[name] = {"kind": "file", "mode": mode, "size": after.st_size, "sha256": digest.hexdigest()}
        else:
            raise MigrationError("special_file")

    for name in roots:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise MigrationError("unsafe_relative_path")
        path = root / relative
        if not path.parent.resolve().is_relative_to(root):
            raise MigrationError("source_parent_escapes")
        visit(path, name)
    return result


def relocated_entries(source, destination, entries):
    """Only internal links may be relocated; the existing Wine Z drive is explicit."""
    result = {}
    for name, entry in entries.items():
        result[name] = dict(entry)
        if entry["kind"] != "link": continue
        if name in DRIVE_LINKS and entry["target"] == "/": continue
        target = (source / name).resolve()
        if (OPTIONAL_LINKS.get(name) == entry["target"] and not target.exists()
                and target.is_relative_to(source / "runtime/deps/GStreamer.framework")):
            continue
        if not target.is_relative_to(source) or str(target.relative_to(source)) not in entries:
            raise MigrationError("external_or_dangling_link")
        if Path(entry["target"]).is_absolute():
            mapped = destination / target.relative_to(source)
            result[name]["target"] = os.path.relpath(mapped, (destination / name).parent)
    return result


def statistics(entries):
    return {"entries": len(entries), "files": sum(v["kind"] == "file" for v in entries.values()),
            "bytes": sum(v.get("size", 0) for v in entries.values()),
            "links": sum(v["kind"] == "link" for v in entries.values())}


def prepare_plan(source, destination):
    source, destination = validate_destination(source, destination)
    check_runtime(source); require_idle(source)
    roots = selected_roots(source)
    entries = inventory(source, roots)
    require_idle(source)
    relocated_entries(source, destination, entries)
    stats = statistics(entries)
    if shutil.disk_usage(destination.parent).free < stats["bytes"] + 1024 ** 3:
        raise MigrationError("insufficient_space")
    payload = {"schema": 1, "source": str(source), "destination": str(destination), "roots": roots,
               "entries": entries, "summary": stats}
    return {**payload, "plan_id": json_digest(payload)}


def read_plan(path):
    path = Path(path)
    if path.is_symlink() or path.stat().st_mode & 0o077 or path.stat().st_size > 64 * 1024 ** 2:
        raise MigrationError("unsafe_plan_file")
    value = json.loads(path.read_text())
    if set(value) != {"schema", "source", "destination", "roots", "entries", "summary", "plan_id"} or value["schema"] != 1:
        raise MigrationError("invalid_plan")
    payload = {k: v for k, v in value.items() if k != "plan_id"}
    if json_digest(payload) != value["plan_id"]: raise MigrationError("plan_changed")
    return value


def copy_entries(source, destination, entries, progress=lambda: None):
    for name, entry in sorted(entries.items(), key=lambda item: (len(Path(item[0]).parts), item[0])):
        progress()
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise MigrationError("unsafe_relative_path")
        path = destination / name
        if not path.parent.resolve().is_relative_to(destination):
            raise MigrationError("copy_destination_conflict")
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not path.parent.resolve().is_relative_to(destination) or os.path.lexists(path):
            raise MigrationError("copy_destination_conflict")
        if entry["kind"] == "directory":
            path.mkdir(mode=entry["mode"])
        elif entry["kind"] == "link":
            path.symlink_to(entry["target"])
        elif entry["kind"] == "file":
            fd = os.open(source / name, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as src, path.open("xb") as dst:
                for chunk in iter(lambda: src.read(1024 * 1024), b""):
                    progress(); dst.write(chunk)
                source_stat = os.fstat(src.fileno())
            path.chmod(entry["mode"])
            os.utime(path, ns=(source_stat.st_atime_ns, source_stat.st_mtime_ns))
        else:
            raise MigrationError("invalid_entry_kind")
    # umask does not alter the recorded permissions of explicit source directories.
    for name, entry in entries.items():
        if entry["kind"] == "directory": (destination / name).chmod(entry["mode"])


def apply_plan(plan, progress=lambda: None):
    source, destination = validate_destination(plan["source"], plan["destination"])
    if plan["roots"] != selected_roots(source): raise MigrationError("selection_changed")
    # Validate the fixed configuration before creating or writing to the new root.
    check_runtime(source)
    last_check = 0.0

    def checkpoint():
        nonlocal last_check
        now = time.monotonic()
        if now - last_check >= 2:
            require_idle(source); last_check = now
        progress()

    with service.action_lock(source):
        require_idle(source)
        if inventory(source, plan["roots"], checkpoint) != plan["entries"]:
            raise MigrationError("source_changed_since_plan")
        expected = relocated_entries(source, destination, plan["entries"])
        stats = statistics(expected)
        if shutil.disk_usage(destination.parent).free < stats["bytes"] + 1024 ** 3:
            raise MigrationError("insufficient_space")
        old_umask = os.umask(0o077)
        try:
            destination.mkdir(mode=0o700)
            marker = {"schema": 1, "status": "copying", "source": str(source), "plan_id": plan["plan_id"]}
            new_private_json(destination / MARKER, marker)
            copy_entries(source, destination, expected, checkpoint)
            if inventory(destination, plan["roots"], checkpoint) != expected:
                raise MigrationError("copy_verification_failed")
            if inventory(source, plan["roots"], checkpoint) != plan["entries"]:
                raise MigrationError("source_changed_during_copy")
            require_idle(source)
            marker.update(status="complete", completed_at=datetime.datetime.now().astimezone().isoformat(),
                          files_manifest_sha256=json_digest(expected), summary=stats)
            pending = destination / (MARKER + ".complete")
            new_private_json(pending, marker)
            pending.replace(destination / MARKER)
        finally:
            os.umask(old_umask)
    check_runtime(destination)
    return {"schema": 1, "ok": True, "plan_id": plan["plan_id"], **stats,
            "source_unchanged": True, "destination_verified": True,
            "rewritten_links": sum(expected[n] != value for n, value in plan["entries"].items()),
            "preferences_changed": False, "game_tested": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "apply"))
    parser.add_argument("--source", type=Path)
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--plan-file", type=Path, required=True)
    options = parser.parse_args()
    if options.action == "plan":
        if not options.source or not options.destination: parser.error("plan requires source and destination")
        plan = prepare_plan(options.source, options.destination)
        new_private_json(options.plan_file, plan)
        print(json.dumps({"schema": 1, "ok": True, "plan_id": plan["plan_id"], **plan["summary"],
                          "source_idle": True, "destination_exists": False}), flush=True)
    else:
        print(json.dumps(apply_plan(read_plan(options.plan_file))), flush=True)


if __name__ == "__main__":
    try:
        main()
    except MigrationError as error:
        print(json.dumps({"schema": 1, "ok": False, "error": str(error)})); raise SystemExit(1)
    except (OSError, ValueError, TypeError, KeyError, service.ServiceError):
        print(json.dumps({"schema": 1, "ok": False, "error": "migration_check_failed"})); raise SystemExit(1)
