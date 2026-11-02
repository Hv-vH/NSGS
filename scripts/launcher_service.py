#!/usr/bin/env python3
"""Narrow JSON bridge for NSGS.app. No raw logs or account data in replies."""

import argparse
import contextlib
import datetime
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import time

import p1
from session_journal import Journal, OBSERVATIONS

REFERENCE = Path(__file__).resolve().parent.parent / "config"
PROFILES = ("sikarugir10-dxmt", "sikarugir10")


class ServiceError(Exception):
    def __init__(self, code):
        self.code = code


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def bind(root, candidate):
    if candidate not in PROFILES:
        raise ServiceError("invalid_profile")
    p1.BASE = Path(root).resolve(strict=True)
    migration = p1.BASE / ".nsgs-runtime.json"
    if os.path.lexists(migration):
        if migration.is_symlink() or not migration.is_file() or migration.stat().st_size > 16384:
            raise ServiceError("migration_incomplete")
        try:
            receipt = json.loads(migration.read_text())
            if receipt.get("schema") != 1 or receipt.get("status") != "complete":
                raise ServiceError("migration_incomplete")
        except (ValueError, AttributeError):
            raise ServiceError("migration_incomplete")
    filename = "p1-engine-" + candidate + ".json"
    actual = p1.local_path("config/" + filename)
    if not actual.is_file():
        raise ServiceError("configuration_missing")
    if digest(actual) != digest(REFERENCE / filename):
        raise ServiceError("configuration_changed")
    p1.select_candidate(candidate)


def inspect_profile(root, candidate, full=False):
    issues = []
    checks = {}
    try:
        bind(root, candidate)
    except ServiceError as error:
        return {"id": candidate, "issues": [error.code], "checks": {}}
    except (OSError, ValueError):
        return {"id": candidate, "issues": ["configuration_changed"], "checks": {}}
    try:
        p1.require_owned_prefix()
        checks["ownership"] = True
    except (OSError, ValueError, RuntimeError):
        checks["ownership"] = False
        issues.append("ownership_invalid")
    checks["engine"] = p1.wine_binary().is_file() and (p1.ROOT / "bin/wineserver").is_file()
    if not checks["engine"]:
        issues.append("engine_missing")
    for name, path, arch in (("steam", p1.STEAM, "x86_64"),
                             ("game", p1.STEAM.parent / "steamapps/common/Sgsc10th/Sgsc10th.exe", "x86")):
        try:
            checks[name] = p1.pe_arch(path) == arch
        except (OSError, ValueError, IndexError, struct.error):
            checks[name] = False
        if not checks[name]:
            issues.append(name + "_missing_or_architecture")
    # The official installer initially supplies an x86 updater, which installs
    # the required x64 client. Only a newly bootstrapped NSGS root may resume it.
    checks["bootstrap_steam"] = False
    receipt_path = p1.BASE / ".nsgs-runtime.json"
    try:
        receipt = json.loads(receipt_path.read_text()) if receipt_path.is_file() and not receipt_path.is_symlink() and receipt_path.stat().st_size < 16384 else {}
        checks["bootstrap_steam"] = (receipt.get("created_by") == "nsgs-bootstrap-v1" and receipt.get("status") == "complete"
                                     and checks["ownership"] and not checks["steam"] and p1.pe_arch(p1.STEAM) == "x86")
    except (OSError, ValueError, AttributeError, struct.error):
        pass
    if full:
        try:
            verify_engine()
            p1.require_renderer()
            checks["integrity"] = True
        except (OSError, ValueError, RuntimeError, ServiceError):
            checks["integrity"] = False
            issues.append("integrity_failed")
    return {"id": candidate, "issues": issues, "checks": checks}


def verify_engine():
    manifest = json.loads((REFERENCE / "p2-runtime-integrity.json").read_text())
    for name, expected in manifest["files_sha256"].items():
        if digest(p1.local_path(name)) != expected:
            raise ServiceError("integrity_failed")


def scan_sessions(root):
    """Only inspect command names, cwd and mapped file names; never argv/env."""
    prefixes = {}
    server_directories = {}
    result = {name: {"game_pids": [], "steam_pids": [], "server_pids": [], "helper_pids": []}
              for name in PROFILES}
    for name in PROFILES:
        try:
            bind(root, name)
            p1.require_owned_prefix()
            prefixes[name] = p1.PREFIX
            stat = p1.PREFIX.stat()
            server_directories[name] = f"server-{stat.st_dev:x}-{stat.st_ino:x}"
        except (OSError, ValueError, RuntimeError, ServiceError):
            continue
    rows = subprocess.run(["/bin/ps", "-axo", "pid=,comm="], capture_output=True,
                          text=True, check=True, timeout=5).stdout.splitlines()
    for row in rows:
        fields = row.strip().split(None, 1)
        if len(fields) != 2:
            continue
        pid, command = fields
        command = command.lower()
        if not command.endswith(("sgsc10th.exe", "steam.exe", "wineserver", "steamwebhelper.exe", "winedbg.exe")):
            continue
        server = command.endswith("wineserver")
        files = subprocess.run(["/usr/sbin/lsof", "-a", "-p", pid, "-d", "cwd" if server else "cwd,txt", "-Fn"],
                               capture_output=True, text=True, timeout=5)
        if files.returncode not in (0, 1):
            raise ServiceError("process_inspection_failed")
        names = [line[1:] for line in files.stdout.splitlines() if line.startswith("n")]
        if files.returncode == 1 and not names:
            try:
                os.kill(int(pid), 0)
            except ProcessLookupError:
                continue
            # A live process that cannot be inspected must not be called idle.
            raise ServiceError("process_inspection_failed")
        owners = []
        for name, prefix in prefixes.items():
            matches = any(value.startswith(str(prefix) + "/") for value in names)
            if server:
                matches = any(Path(value).name == server_directories[name]
                              and "/.wine-" + str(os.getuid()) + "/" in value for value in names)
            if matches:
                owners.append(name)
        if len(owners) > 1:
            raise ServiceError("process_inspection_failed")
        if owners:
            kind = "server_pids" if server else "game_pids" if command.endswith("sgsc10th.exe") else "steam_pids" if command.endswith("steam.exe") else "helper_pids"
            result[owners[0]][kind].append(int(pid))
    return result


def private_directory(root):
    base = Path(root).resolve(strict=True)
    path = base / "local-private"
    if path.is_symlink() or not path.resolve().is_relative_to(base):
        raise ServiceError("unsafe_path")
    path.mkdir(mode=0o700, exist_ok=True)
    path.chmod(0o700)
    return path


def read_pending(root):
    base = Path(root).resolve(strict=True)
    path = base / "local-private/launcher-launch.json"
    if path.is_symlink() or not path.parent.resolve().is_relative_to(base):
        raise ServiceError("unsafe_path")
    if not path.is_file():
        return None
    value = json.loads(path.read_text())
    if value.get("candidate") in PROFILES and 0 <= time.time() - value.get("time", 0) < 120:
        return value
    return None


def snapshot(root, full=False):
    sessions = scan_sessions(root)
    pending = read_pending(root)
    profiles = []
    for name in PROFILES:
        item = inspect_profile(root, name, full)
        item.update(sessions[name])
        awaiting_process = pending and not item["game_pids" if pending.get("action") == "game" else "steam_pids"]
        item["launch_pending"] = bool(pending and pending["candidate"] == name and awaiting_process)
        profiles.append(item)
    result = {"schema": 1, "ok": True, "checked_at": datetime.datetime.now().astimezone().isoformat(),
              "profiles": profiles}
    # A portable first launch has no selected runtime yet. Do not create tracking
    # files in the home folder or any unrelated directory chosen by mistake.
    if any(item["checks"].get("ownership") is True for item in profiles):
        try:
            result["sessions"] = Journal(root).observe(profiles)
        except (OSError, ValueError, TypeError, KeyError):
            result["tracking_error"] = True
    else:
        result["sessions"] = []
    return result


def is_active(item):
    return item["launch_pending"] or any(item[name] for name in ("game_pids", "steam_pids", "server_pids", "helper_pids"))


def check_launch_allowed(state, candidate, action):
    selected = next(item for item in state["profiles"] if item["id"] == candidate)
    if any(is_active(item) for item in state["profiles"] if item["id"] != candidate):
        raise ServiceError("other_profile_active")
    blocking = [issue for issue in selected["issues"]
                if not (action in ("steam", "bootstrap-steam") and issue == "game_missing_or_architecture")
                and not (action == "bootstrap-steam" and selected["checks"].get("bootstrap_steam") is True
                         and issue == "steam_missing_or_architecture")]
    if action == "bootstrap-steam" and selected["checks"].get("bootstrap_steam") is not True:
        raise ServiceError("steam_missing_or_architecture")
    if blocking:
        raise ServiceError(blocking[0])
    if selected["launch_pending"] or selected["game_pids"] or (action in ("steam", "bootstrap-steam") and selected["steam_pids"]):
        return False
    return True


@contextlib.contextmanager
def action_lock(root):
    path = private_directory(root) / "launcher.lock"
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ServiceError("action_in_progress")
        yield
    finally:
        os.close(descriptor)


def action(root, candidate, name):
    with action_lock(root):
        state = snapshot(root, full=name != "quit")
        if name != "quit" and not check_launch_allowed(state, candidate, name):
            state["outcome"] = "already_running"
            return state
        bind(root, candidate)
        p1.require_owned_prefix()
        verify_engine()
        tracking_failed = False
        started = time.monotonic()
        if name != "quit":
            try:
                selected = next(item for item in state["profiles"] if item["id"] == candidate)
                Journal(root).begin(candidate, is_active(selected), digest(REFERENCE / ("p1-engine-" + candidate + ".json")))
            except (OSError, ValueError, TypeError, KeyError):
                tracking_failed = True
        # The same P1 implementation owns Wine arguments, logs and scoped exit.
        output = io.StringIO()
        old_argv = sys.argv
        try:
            sys.argv = ["p1.py", "--candidate", candidate, "steam" if name == "bootstrap-steam" else name]
            with contextlib.redirect_stdout(output):
                p1.main()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            try:
                Journal(root).finish_action(candidate, 0, error="exit_failed" if name == "quit" else "launch_failed")
            except (OSError, ValueError, TypeError, KeyError):
                pass
            raise
        finally:
            sys.argv = old_argv
        pending = private_directory(root) / "launcher-launch.json"
        if pending.is_symlink():
            raise ServiceError("unsafe_path")
        if name == "quit":
            if pending.exists() and json.loads(pending.read_text()).get("candidate") == candidate:
                pending.unlink()
        else:
            descriptor = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
            with os.fdopen(descriptor, "w") as stream:
                json.dump({"candidate": candidate, "time": time.time(), "action": name}, stream)
        try:
            method = None
            if name == "quit":
                # Only recognize fixed P1 result keys. Never retain paths or raw output.
                keys = set()
                for line in output.getvalue().splitlines():
                    try:
                        value = json.loads(line)
                        if isinstance(value, dict): keys.update(value)
                    except ValueError:
                        continue
                method = ("forced_prefix_stop" if "stopped_prefix" in keys else
                          "normal_shutdown" if "prefix_exited_normally" in keys else
                          "already_stopped" if "prefix_already_stopped" in keys else None)
            Journal(root).finish_action(candidate, int((time.monotonic() - started) * 1000), exit_method=method)
        except (OSError, ValueError, TypeError, KeyError):
            tracking_failed = True
        response = snapshot(root)
        if tracking_failed: response["tracking_error"] = True
        response["outcome"] = "stopped" if name == "quit" else "started"
        return response


def surge_modes():
    path = "/Applications/Surge.app/Contents/Applications/surge-cli"
    values = {}
    for name, args in (("system_proxy", ["feature", "get", "system-proxy"]),
                       ("enhanced_mode", ["feature", "get", "enhanced-mode"]),
                       ("mode", ["mode", "get"])):
        try:
            result = subprocess.run([path, *args], capture_output=True, text=True, timeout=2)
            found = re.findall(r"\b(?:On|Off|rule|direct|global)\b", result.stdout)
            values[name] = found[-1] if result.returncode == 0 and found else "unknown"
        except (OSError, subprocess.TimeoutExpired):
            values[name] = "unknown"
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--candidate", choices=PROFILES, default=PROFILES[0])
    parser.add_argument("--session-id")
    parser.add_argument("--observation", choices=sorted(OBSERVATIONS))
    parser.add_argument("--event-id")
    parser.add_argument("--minutes", type=int)
    parser.add_argument("--audio", choices=("unknown", "ok", "problem"))
    parser.add_argument("--input-state", choices=("unknown", "ok", "problem"))
    parser.add_argument("action", choices=("status", "inspect", "game", "steam", "bootstrap-steam", "quit", "report"))
    args = parser.parse_args()
    if args.action in ("status", "inspect"):
        result = snapshot(args.root, full=args.action == "inspect")
        if args.action == "inspect":
            result["surge"] = surge_modes()
    elif args.action == "report":
        bind(args.root, args.candidate)
        p1.require_owned_prefix()
        try:
            Journal(args.root).report(args.session_id, args.candidate, args.observation, args.event_id, args.minutes, args.audio, args.input_state)
        except (OSError, ValueError, TypeError, KeyError):
            raise ServiceError("observation_failed")
        result = snapshot(args.root)
    else:
        result = action(args.root, args.candidate, args.action)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    try:
        main()
    except ServiceError as error:
        print(json.dumps({"schema": 1, "ok": False, "error": error.code}))
        raise SystemExit(1)
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError):
        print(json.dumps({"schema": 1, "ok": False, "error": "inspection_failed"}))
        raise SystemExit(1)
