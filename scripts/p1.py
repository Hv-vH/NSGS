#!/usr/bin/env python3
"""Run the bounded NSGS P1 experiment in its own Wine prefix.

Raw output stays in ignored, owner-only files. This tool never changes Surge,
imports another prefix, or invokes a global process-name kill.
"""

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

BASE = Path(__file__).resolve().parent.parent
CONFIG = json.loads((BASE / "config/p1-engine.json").read_text())


def local_path(value):
    path = (BASE / value).resolve()
    if not path.is_relative_to(BASE):
        raise ValueError("Runtime path escapes the NSGS project")
    return path


ROOT = local_path(CONFIG["wine_root"])
PREFIX = local_path(CONFIG["prefix"])
RAW = BASE / "evidence/raw/p1"
STEAM = PREFIX / "drive_c/Program Files (x86)/Steam/steam.exe"
OWNER = PREFIX / ".nsgs-p1.json"


def select_candidate(candidate):
    global CONFIG, ROOT, PREFIX, RAW, STEAM, OWNER
    filename = {"staging": "p1-engine.json", "cx24": "p1-engine-cx24.json",
                "sikarugir10": "p1-engine-sikarugir10.json",
                "sikarugir10-dxmt": "p1-engine-sikarugir10-dxmt.json"}[candidate]
    CONFIG = json.loads((BASE / "config" / filename).read_text())
    ROOT = local_path(CONFIG["wine_root"])
    PREFIX = local_path(CONFIG["prefix"])
    RAW = local_path(CONFIG.get("log_directory", "evidence/raw/p1"))
    STEAM = PREFIX / "drive_c/Program Files (x86)/Steam/steam.exe"
    OWNER = PREFIX / ".nsgs-p1.json"


def wine_binary():
    path = (ROOT / CONFIG.get("wine_executable", "bin/wine")).resolve()
    if not path.is_relative_to(ROOT):
        raise RuntimeError("Wine executable escapes its engine directory")
    return path


def require_owned_prefix():
    if not OWNER.is_file():
        raise RuntimeError("Refusing to operate on a prefix without an NSGS ownership marker")
    owner = json.loads(OWNER.read_text())
    if owner.get("engine") != CONFIG["id"] or owner.get("wine_root") != CONFIG["wine_root"]:
        raise RuntimeError("Prefix belongs to a different engine; use a separate experiment")


def require_renderer():
    if not CONFIG.get("wine_dllpath_prepend"):
        return
    if not CONFIG.get("renderer_files_sha256"):
        raise RuntimeError("Renderer has no verified file manifest")
    for name, expected in CONFIG["renderer_files_sha256"].items():
        path = local_path(name)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise RuntimeError("Experimental renderer is missing or changed; prepare it before launch")


def environment():
    env = dict(os.environ)
    for key in list(env):
        if key.startswith(("WINE", "DXVK_", "DXMT_", "VK_", "GST_", "DYLD_")):
            env.pop(key)
    env.update({
        "WINEPREFIX": str(PREFIX),
        "WINEARCH": "win64",
        "WINEDEBUG": "-all",
        "WINEDLLOVERRIDES": "winemenubuilder.exe=d",
        "PATH": str(ROOT / "bin") + ":/usr/bin:/bin:/usr/sbin:/sbin",
    })
    if CONFIG.get("wine_dllpath"):
        env["WINEDLLPATH"] = str(local_path(CONFIG["wine_dllpath"]))
    if CONFIG.get("wine_dllpath_prepend"):
        env["WINEDLLPATH_PREPEND"] = str(local_path(CONFIG["wine_dllpath_prepend"]))
    libraries = [str(local_path(value)) for value in CONFIG.get("library_directories", [])]
    gst = local_path(CONFIG["gstreamer_root"])
    if gst.exists():
        (PREFIX / ".cache").mkdir(exist_ok=True)
        env.update({
            "DYLD_FALLBACK_LIBRARY_PATH": ":".join([str(gst / "lib"), str(ROOT / "lib"), *libraries, "/usr/lib"]),
            "GST_PLUGIN_SYSTEM_PATH_1_0": str(gst / "lib/gstreamer-1.0"),
            "GST_PLUGIN_SCANNER_1_0": str(gst / "libexec/gstreamer-1.0/gst-plugin-scanner"),
            "GST_REGISTRY_1_0": str(PREFIX / ".cache/gstreamer-registry.x86_64.bin"),
        })
    elif libraries:
        env["DYLD_FALLBACK_LIBRARY_PATH"] = ":".join([*libraries, "/usr/lib"])
    return env


def log_path(action):
    RAW.mkdir(parents=True, exist_ok=True, mode=0o700)
    RAW.chmod(0o700)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return RAW / f"{stamp}-{action}.log"


def run_wine(action, args, wait=True, timeout=180):
    if not wine_binary().is_file():
        raise RuntimeError("Pinned Wine engine is not prepared")
    path = log_path(action)
    with path.open("xb") as log:
        path.chmod(0o600)
        process = subprocess.Popen(
            [str(wine_binary()), *args], cwd=BASE,
            env=environment(), stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    result = {"action": action, "pid": process.pid, "log": str(path)}
    if wait:
        try:
            result["returncode"] = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            result["state"] = "still-running-after-timeout"
    else:
        result["state"] = "started"
    print(json.dumps(result), flush=True)
    return result


def pe_arch(path):
    with path.open("rb") as file:
        header = file.read(64)
        if header[:2] != b"MZ":
            raise ValueError("Not a PE executable")
        file.seek(struct.unpack_from("<I", header, 60)[0])
        pe = file.read(6)
    if pe[:4] != b"PE\0\0":
        raise ValueError("Invalid PE header")
    return {0x14C: "x86", 0x8664: "x86_64"}.get(struct.unpack_from("<H", pe, 4)[0], "other")


def wait_prefix(timeout):
    try:
        result = subprocess.run([str(ROOT / "bin/wineserver"), "-w"],
                                env=environment(), capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False
    if result.returncode != 0:
        raise RuntimeError("Cannot verify selected prefix has stopped")
    return True


def stop_prefix():
    result = subprocess.run([str(ROOT / "bin/wineserver"), "-k"], env=environment(), capture_output=True)
    if result.returncode != 0:
        raise RuntimeError("Failed to stop selected prefix")
    if not wait_prefix(15):
        raise RuntimeError("Stop requested, but this prefix did not exit within 15 seconds")
    print(json.dumps({"stopped_prefix": str(PREFIX), "returncode": 0}))


def steam_is_running():
    """Match the selected Steam executable without reading process arguments."""
    rows = subprocess.run(["/bin/ps", "-axo", "pid=,comm="],
                          capture_output=True, text=True, check=True).stdout.splitlines()
    for row in rows:
        fields = row.strip().split(None, 1)
        if len(fields) != 2 or not fields[1].lower().endswith("steam.exe"):
            continue
        files = subprocess.run(["/usr/sbin/lsof", "-p", fields[0], "-Fn"],
                               capture_output=True, text=True)
        if files.returncode not in (0, 1):
            raise RuntimeError("Cannot inspect the selected Steam process")
        if "n" + str(STEAM) in files.stdout.splitlines():
            return True
    return False


def isolate_shell_folders():
    """Replace only freshly created external folder links in this prefix."""
    users = PREFIX / "drive_c/users"
    changed = []
    for user in users.iterdir():
        if not user.is_dir() or user.is_symlink():
            continue
        for name in ("Desktop", "Documents", "Downloads", "Music", "Pictures", "Videos"):
            path = user / name
            if path.is_symlink() and not path.resolve().is_relative_to(PREFIX):
                path.unlink()
                path.mkdir(mode=0o700)
                changed.append(name)
    print(json.dumps({"isolated_new_prefix_folder_links": changed}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["info", "init", "smoke", "install-steam", "steam", "game", "shutdown", "quit", "stop"])
    parser.add_argument("--default-gpu", action="store_true", help="Omit the experimental Steam CEF GPU workaround")
    parser.add_argument("--game-software-rendering", action="store_true",
                        help="Game-only experiment: pass CEF software rendering switches after AppID")
    parser.add_argument("--candidate", choices=["staging", "cx24", "sikarugir10", "sikarugir10-dxmt"], default="staging")
    options = parser.parse_args()
    if options.game_software_rendering and options.action != "game":
        parser.error("--game-software-rendering is only valid for the game action")
    select_candidate(options.candidate)
    action = options.action
    if action not in ("info", "init"):
        require_owned_prefix()
    if action in ("smoke", "steam", "game", "install-steam", "init"):
        require_renderer()
    if action == "info":
        print(json.dumps({"engine": CONFIG["id"], "wine": str(wine_binary()),
                          "prefix": str(PREFIX), "steam_exists": STEAM.exists()}))
    elif action == "init":
        if PREFIX.exists():
            raise RuntimeError("Refusing to initialize over an existing prefix")
        PREFIX.mkdir(parents=True, mode=0o700)
        OWNER.write_text(json.dumps({"engine": CONFIG["id"], "wine_root": CONFIG["wine_root"]}) + "\n")
        OWNER.chmod(0o600)
        result = run_wine("wineboot", ["wineboot.exe", "-i"], timeout=180)
        if result.get("returncode") != 0:
            raise RuntimeError("wineboot did not finish successfully; inspect the private log")
        isolate_shell_folders()
    elif action == "smoke":
        results = []
        for folder, expected in [("system32", "x86_64"), ("syswow64", "x86")]:
            exe = PREFIX / "drive_c/windows" / folder / "cmd.exe"
            arch = pe_arch(exe)
            marker = "NSGS_SMOKE_" + expected
            result = run_wine("smoke-" + expected, [str(exe), "/c", "echo " + marker + "_%PROCESSOR_ARCHITECTURE%"], timeout=60)
            output = Path(result["log"]).read_text(errors="replace")
            expected_env = "AMD64" if expected == "x86_64" else "x86"
            result = {"expected": expected, "pe_arch": arch,
                      "returncode": result.get("returncode"),
                      "marker_verified": marker + "_" + expected_env in output}
            result["passed"] = arch == expected and result["returncode"] == 0 and result["marker_verified"]
            results.append(result)
        evidence = BASE / "docs/evidence" / ("p1-smoke.json" if options.candidate == "staging" else "p1-smoke-" + options.candidate + ".json")
        evidence.write_text(json.dumps({"engine": CONFIG["id"], "results": results}, indent=2) + "\n")
        print(json.dumps({"smoke_results": results}))
        if not all(r["passed"] for r in results):
            raise SystemExit(1)
    elif action == "install-steam":
        if STEAM.exists():
            raise RuntimeError("Steam already exists in this prefix")
        installer = BASE / "downloads/SteamSetup.exe"
        if hashlib.sha256(installer.read_bytes()).hexdigest() != CONFIG["steam_installer_observed_sha256"]:
            raise RuntimeError("Steam installer changed from recorded download")
        result = run_wine("steam-install", [str(installer), "/S"], timeout=180)
        installed = STEAM.is_file()
        print(json.dumps({"steam_exists": installed}))
        if result.get("returncode") != 0 or not installed:
            raise RuntimeError("Steam installation did not finish successfully; inspect the private log")
    elif action in ("steam", "game", "shutdown"):
        if not STEAM.is_file():
            raise RuntimeError("Install Steam into this prefix first")
        args = [str(STEAM)]
        if action != "shutdown" and not options.default_gpu:
            args += CONFIG.get("steam_arguments", [])
        if action == "game":
            args += ["-applaunch", CONFIG["appid"]]
            if options.game_software_rendering:
                args += ["--disable-gpu", "--disable-gpu-compositing"]
        elif action == "shutdown":
            args += ["-shutdown"]
        run_wine(action, args, wait=False)
    elif action == "quit":
        if wait_prefix(2):
            print(json.dumps({"prefix_already_stopped": str(PREFIX)}))
        elif not steam_is_running():
            # A webhelper or game may survive closing Steam. Starting steam.exe
            # just to request shutdown can create a new session in this state.
            stop_prefix()
        else:
            run_wine("shutdown", [str(STEAM), "-shutdown"], wait=True, timeout=15)
            if not wait_prefix(12):
                stop_prefix()
            else:
                print(json.dumps({"prefix_exited_normally": str(PREFIX)}))
    elif action == "stop":
        stop_prefix()
        raise SystemExit(0)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError) as error:
        print(f"P1: {error}", file=sys.stderr)
        raise SystemExit(1)
