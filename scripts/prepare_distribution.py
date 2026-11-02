#!/usr/bin/env python3
"""Seal the previously verified, account-free local distribution inputs."""
import json
from pathlib import Path
import subprocess

import distribution_payload as payload

BASE = Path(__file__).resolve().parent.parent
STAGE = BASE / "artifacts/distribution"
MAGICS = {b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca"}


def sign_python():
    signed = 0
    for path in sorted((STAGE / "python-stage/python").rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open("rb") as stream:
            magic = stream.read(4)
        if magic in MAGICS:
            subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", "--timestamp=none", str(path)],
                           check=True, capture_output=True)
            subprocess.run(["/usr/bin/codesign", "--verify", "--strict", str(path)], check=True, capture_output=True)
            signed += 1
    return signed


def seal():
    config = json.loads((BASE / "config/distribution-python.json").read_text())
    if payload.digest(BASE / "downloads/p6" / config["archive_file"]) != config["archive_sha256"]:
        raise ValueError("Python archive checksum failed")
    if payload.digest(BASE / "downloads/p6/cpython-full.tar.zst") != config["full_archive_sha256"]:
        raise ValueError("Python full archive checksum failed")
    signed = sign_python()
    python = payload.tree_manifest(STAGE / "python-stage", ("python",))
    licenses = payload.tree_manifest(STAGE, ("python-licenses",))
    runtime = json.loads((STAGE / "runtime-manifest.json").read_text())
    if payload.digest(STAGE / "runtime.tar.gz") != runtime["sha256"]:
        raise ValueError("Runtime payload checksum failed")
    manifest = {"schema": 1, "python": python, "python_licenses": licenses,
                "runtime_sha256": runtime["sha256"], "runtime_manifest_sha256": payload.digest(STAGE / "runtime-manifest.json"),
                "python_source_sha256": config["archive_sha256"], "python_signed_macho_files": signed}
    dest = BASE / "config/distribution-assets.json"
    dest.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"python_entries": len(python), "python_signed_macho_files": signed,
                      "license_entries": len(licenses), "runtime_archive_bytes": (STAGE / "runtime.tar.gz").stat().st_size}))


if __name__ == "__main__":
    seal()
