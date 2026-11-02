#!/usr/bin/env python3
"""Recover public build inputs from a verified standalone NSGS.app after cleanup.

No prefix, account directory or environment preferences are read or copied.
"""
import argparse
import json
import os
from pathlib import Path
import shutil

import distribution_payload as payload

BASE = Path(__file__).resolve().parent.parent


def validate(resources, expected):
    if payload.tree_manifest(resources, ("python",)) != expected["python"]:
        raise ValueError("Python input differs from the pinned manifest")
    if payload.tree_manifest(resources, ("python-licenses",)) != expected["python_licenses"]:
        raise ValueError("Python notice input differs from the pinned manifest")
    folder = resources / "payload"
    if payload.digest(folder / "runtime.tar.gz") != expected["runtime_sha256"]:
        raise ValueError("Runtime archive differs from the pinned manifest")
    if payload.digest(folder / "runtime-manifest.json") != expected["runtime_manifest_sha256"]:
        raise ValueError("Runtime manifest differs from the pinned manifest")


def restore(app, destination):
    resources = Path(app).resolve(strict=True) / "Contents/Resources"
    expected = json.loads((BASE / "config/distribution-assets.json").read_text())
    if json.loads((resources / "config/distribution-assets.json").read_text()) != expected:
        raise ValueError("This app uses a different dependency revision")
    validate(resources, expected)
    destination = Path(destination).absolute()
    allowed = (BASE / "artifacts").resolve()
    if os.path.lexists(destination) or destination != destination.resolve() or not destination.is_relative_to(allowed) or destination == allowed:
        raise ValueError("Choose a new directory inside project artifacts")
    destination.mkdir(parents=True)
    (destination / "python-stage").mkdir()
    shutil.copytree(resources / "python", destination / "python-stage/python", symlinks=True)
    shutil.copytree(resources / "python-licenses", destination / "python-licenses", symlinks=True)
    for name in ("runtime.tar.gz", "runtime-manifest.json"):
        shutil.copy2(resources / "payload" / name, destination / name)
    if payload.tree_manifest(destination / "python-stage", ("python",)) != expected["python"]:
        raise ValueError("Copied Python input did not verify")
    if payload.tree_manifest(destination, ("python-licenses",)) != expected["python_licenses"]:
        raise ValueError("Copied Python notices did not verify")
    if payload.digest(destination / "runtime.tar.gz") != expected["runtime_sha256"]:
        raise ValueError("Copied runtime archive did not verify")
    if payload.digest(destination / "runtime-manifest.json") != expected["runtime_manifest_sha256"]:
        raise ValueError("Copied runtime manifest did not verify")
    return {"restored": True, "runtime_sha256": expected["runtime_sha256"], "account_data_copied": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, required=True)
    parser.add_argument("--destination", type=Path, default=BASE / "artifacts/distribution")
    args = parser.parse_args()
    print(json.dumps(restore(args.app, args.destination)))
