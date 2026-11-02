#!/usr/bin/env python3
"""Prepare a new, private NSGS root from the shipped account-free payload.

An interrupted setup may be resumed only with this installer's exact receipt.
An existing prepared runtime or unrelated directory is never overwritten. Raw
Wine output stays in that new root, while stdout contains only fixed JSON keys.
"""
import argparse
import contextlib
import datetime
import fcntl
import io
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import time

import distribution_payload as payload
import p1

RESOURCES = Path(__file__).resolve().parent.parent
CONFIG_FILES = ("p1-engine.json", "p1-engine-sikarugir10.json", "p1-engine-sikarugir10-dxmt.json", "p2-runtime-integrity.json")
CREATOR = "nsgs-bootstrap-v1"
STAGES = ("extracting", "initializing", "downloading_steam", "installing_steam", "updating_steam", "ready")


class SetupError(Exception):
    pass


def read_receipt(root):
    path = root / ".nsgs-runtime.json"
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16384:
        raise SetupError("existing_directory")
    try:
        value = json.loads(path.read_text())
    except (ValueError, OSError):
        raise SetupError("existing_directory")
    if not isinstance(value, dict):
        raise SetupError("existing_directory")
    return value


def check_destination(root, archive_hash):
    root = Path(root)
    if not root.is_absolute() or root != root.resolve() or root.name in ("", ".", ".."):
        raise SetupError("unsafe_path")
    if os.path.lexists(root):
        if root.is_symlink() or not root.is_dir():
            raise SetupError("existing_directory")
        receipt = read_receipt(root)
        if receipt.get("status") == "complete":
            raise SetupError("already_prepared")
        if (receipt.get("schema") != 1 or receipt.get("created_by") != CREATOR
                or receipt.get("status") != "preparing" or receipt.get("payload_sha256") != archive_hash):
            raise SetupError("existing_directory")
        if root.stat().st_uid != os.getuid() or stat_mode(root) & 0o077:
            raise SetupError("unsafe_path")


def stat_mode(path):
    return path.stat().st_mode & 0o777


def write_receipt(root, archive_hash, stage, complete=False):
    if stage not in STAGES:
        raise SetupError("invalid_stage")
    pending = root / ".nsgs-runtime.new"
    target = root / ".nsgs-runtime.json"
    if pending.is_symlink() or target.is_symlink():
        raise SetupError("unsafe_path")
    value = {"schema": 1, "created_by": CREATOR, "status": "complete" if complete else "preparing",
             "payload_sha256": archive_hash, "stage": stage,
             "updated_at": datetime.datetime.now().astimezone().isoformat()}
    fd = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as out:
        json.dump(value, out)
    pending.replace(target)


def check_platform():
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise SetupError("apple_silicon_required")
    result = subprocess.run(["/usr/bin/arch", "-x86_64", "/usr/bin/true"], capture_output=True, timeout=10)
    if result.returncode != 0:
        raise SetupError("rosetta_required")


def confined(root, relative):
    path = root / relative
    if path.is_symlink() or not path.parent.resolve().is_relative_to(root):
        raise SetupError("unsafe_path")
    return path


def prepare_files(root, manifest, resources):
    staging = confined(root, ".payload")
    runtime = confined(root, "runtime")
    if not runtime.exists():
        if staging.exists():
            # This is only an incomplete immutable payload, never a prefix.
            if not staging.is_dir():
                raise SetupError("unsafe_path")
            shutil.rmtree(staging)
        payload.extract(resources / "payload/runtime.tar.gz", staging, manifest["sha256"], tuple(payload.RUNTIME_ROOTS))
        if payload.tree_manifest(staging, payload.RUNTIME_ROOTS) != manifest["files"]:
            raise SetupError("payload_checksum_failed")
        (staging / "runtime").rename(runtime)
        staging.rmdir()
    if payload.tree_manifest(root, payload.RUNTIME_ROOTS) != manifest["files"]:
        raise SetupError("payload_checksum_failed")
    configs = confined(root, "config")
    configs.mkdir(exist_ok=True, mode=0o700)
    for name in CONFIG_FILES:
        source, target = resources / "config" / name, confined(root, "config/" + name)
        if target.exists():
            if payload.digest(source) != payload.digest(target):
                raise SetupError("configuration_changed")
        else:
            with target.open("xb") as out:
                out.write(source.read_bytes())
            target.chmod(0o600)


def initialize_prefix(root):
    p1.BASE = root
    p1.select_candidate("sikarugir10-dxmt")
    prefix = confined(root, p1.CONFIG["prefix"])
    prefix.parent.mkdir(exist_ok=True, mode=0o700)
    if prefix.exists():
        p1.require_owned_prefix()
    else:
        prefix.mkdir(mode=0o700)
        p1.OWNER.write_text(json.dumps({"engine": p1.CONFIG["id"], "wine_root": p1.CONFIG["wine_root"]}))
        p1.OWNER.chmod(0o600)
    if not (prefix / "system.reg").is_file():
        result = p1.run_wine("setup-wineboot", ["wineboot.exe", "-i"], timeout=180)
        if result.get("returncode") != 0:
            raise SetupError("wineboot_failed")
    p1.isolate_shell_folders()
    if not p1.wait_prefix(3):
        p1.stop_prefix()
    bridge = confined(root, p1.CONFIG["prefix"] + "/drive_c/windows/syswow64/winemetal.dll.nsgs-new")
    # Replace the newly initialized prefix's bridge, not the shared engine link.
    source = root / "runtime/renderers/dxmt-v0.74/wine/i386-windows/winemetal.dll"
    with bridge.open("wb") as out:
        out.write(source.read_bytes())
    bridge.replace(bridge.with_name("winemetal.dll"))
    for folder, expected, marker in (("system32", "x86_64", "AMD64"), ("syswow64", "x86", "x86")):
        exe = prefix / "drive_c/windows" / folder / "cmd.exe"
        result = p1.run_wine("setup-smoke-" + expected, [str(exe), "/c", "echo NSGS_SETUP_%PROCESSOR_ARCHITECTURE%"], timeout=45)
        if (p1.pe_arch(exe) != expected or result.get("returncode") != 0
                or "NSGS_SETUP_" + marker not in Path(result["log"]).read_text(errors="replace")):
            raise SetupError("mixed_architecture_failed")
    if not p1.wait_prefix(3):
        p1.stop_prefix()


def install_steam(root, progress):
    if p1.STEAM.exists():
        if p1.STEAM.is_symlink() or p1.pe_arch(p1.STEAM) not in ("x86", "x86_64"):
            raise SetupError("steam_install_failed")
        return
    folder = confined(root, "downloads")
    folder.mkdir(mode=0o700, exist_ok=True)
    installer = confined(root, "downloads/SteamSetup.exe")
    pending = confined(root, "downloads/SteamSetup.exe.partial")
    progress("downloading_steam")
    if not installer.exists():
        result = subprocess.run(["/usr/bin/curl", "--fail", "--location", "--silent", "--show-error",
                                 "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "20", "--max-time", "180",
                                 "--output", str(pending), p1.CONFIG["steam_installer_url"]], capture_output=True, timeout=190)
        if result.returncode != 0:
            raise SetupError("steam_download_failed")
        if payload.digest(pending) != p1.CONFIG["steam_installer_observed_sha256"]:
            raise SetupError("steam_installer_changed")
        pending.replace(installer)
    if payload.digest(installer) != p1.CONFIG["steam_installer_observed_sha256"]:
        raise SetupError("steam_installer_changed")
    progress("installing_steam")
    result = p1.run_wine("setup-steam-install", [str(installer), "/S"], timeout=180)
    if result.get("returncode") != 0 or not p1.STEAM.is_file():
        raise SetupError("steam_install_failed")
    # The installer may launch Steam. Stop only this newly created prefix before
    # handing its session over to the regular launcher service.
    if not p1.wait_prefix(3):
        p1.stop_prefix()


def updater_has_finished_win32():
    """Recognize only the installer's finished x86 update, never a login failure."""
    log = p1.STEAM.parent / "logs/bootstrap_log.txt"
    try:
        if p1.pe_arch(p1.STEAM) != "x86" or log.is_symlink() or log.stat().st_size > 4 * 1024**2:
            return False
        text = log.read_text(errors="replace")
        return text.rstrip().endswith("Shutdown") and "Installing update" in text and "win32" in text
    except (OSError, ValueError, struct.error):
        return False


def finish_initial_update(timeout=180):
    deadline = time.monotonic() + timeout
    restarted = False
    while time.monotonic() < deadline:
        try:
            if p1.pe_arch(p1.STEAM) == "x86_64":
                return True
        except (OSError, ValueError, struct.error):
            pass
        if not restarted and updater_has_finished_win32():
            # Reproduce the already-proven P1 handoff only after Steam itself
            # logged completed installation and Shutdown. Never restart on a
            # generic delay, login error, or network timeout.
            p1.require_owned_prefix()
            if not p1.wait_prefix(2):
                p1.stop_prefix()
            p1.run_wine("setup-continue-update", [str(p1.STEAM), *p1.CONFIG.get("steam_arguments", []),
                                                 "steam://install/1180320"], wait=False)
            restarted = True
        time.sleep(2)
    return False  # The main UI exposes a scoped end/start retry for this stage.


def prepare(root, resources=RESOURCES):
    check_platform()
    manifest = json.loads((resources / "payload/runtime-manifest.json").read_text())
    if manifest.get("schema") != 1 or manifest.get("roots") != list(payload.RUNTIME_ROOTS):
        raise SetupError("invalid_payload")
    check_destination(root, manifest["sha256"])
    root.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(root.parent).free < manifest["expanded_bytes"] + 5 * 1024**3:
        raise SetupError("insufficient_space")
    created = False
    if not root.exists():
        root.mkdir(mode=0o700)
        created = True
    lock = confined(root, ".nsgs-setup.lock")
    fd = os.open(lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SetupError("setup_in_progress")
        if not created:
            check_destination(root, manifest["sha256"])
        progress = lambda stage: write_receipt(root, manifest["sha256"], stage)
        progress("extracting")
        prepare_files(root, manifest, resources)
        progress("initializing")
        initialize_prefix(root)
        install_steam(root, progress)
        # Steam performs its own update and asks the user to sign in locally.
        progress("updating_steam")
        p1.run_wine("setup-open-steam", [str(p1.STEAM), *p1.CONFIG.get("steam_arguments", []),
                                       "steam://install/1180320"], wait=False)
        steam_x64 = finish_initial_update()
        write_receipt(root, manifest["sha256"], "ready", complete=True)
    finally:
        os.close(fd)
    return {"schema": 1, "ok": True, "mixed_architecture_verified": True, "steam_x64": steam_x64}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        # p1 prints private log paths; suppress them at this service boundary.
        with contextlib.redirect_stdout(io.StringIO()):
            result = prepare(Path(args.root))
    except SetupError as error:
        result = {"schema": 1, "ok": False, "error": str(error)}
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError):
        result = {"schema": 1, "ok": False, "error": "setup_failed"}
    print(json.dumps(result), flush=True)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
