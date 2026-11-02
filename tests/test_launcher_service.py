"""Native bridge boundaries. No Wine or real user sessions are launched."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import launcher_service as service


def profile(name):
    return {"id": name, "issues": [], "checks": {}, "game_pids": [], "steam_pids": [],
            "server_pids": [], "helper_pids": [], "launch_pending": False}


def state():
    return {"schema": 1, "ok": True, "profiles": [profile(name) for name in service.PROFILES]}


class LauncherGuards(unittest.TestCase):
    def test_unprepared_directory_inspection_does_not_create_tracking_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sessions = {name: {key: [] for key in ("game_pids", "steam_pids", "server_pids", "helper_pids")}
                        for name in service.PROFILES}
            with patch.object(service, "scan_sessions", return_value=sessions):
                result = service.snapshot(root)
            self.assertEqual(result["sessions"], [])
            self.assertTrue(all("configuration_missing" in item["issues"] for item in result["profiles"]))
            self.assertEqual(list(root.iterdir()), [])

    def test_other_profile_and_pending_launch_prevent_double_start(self):
        snapshot = state()
        snapshot["profiles"][1]["server_pids"] = [123]
        with self.assertRaises(service.ServiceError) as error:
            service.check_launch_allowed(snapshot, service.PROFILES[0], "game")
        self.assertEqual(error.exception.code, "other_profile_active")
        snapshot = state()
        snapshot["profiles"][0]["launch_pending"] = True
        self.assertFalse(service.check_launch_allowed(snapshot, service.PROFILES[0], "game"))
        snapshot["profiles"][0]["launch_pending"] = False
        snapshot["profiles"][0]["game_pids"] = [456]
        self.assertFalse(service.check_launch_allowed(snapshot, service.PROFILES[0], "game"))

    def test_missing_game_still_allows_steam_installation(self):
        snapshot = state()
        snapshot["profiles"][0]["issues"] = ["game_missing_or_architecture"]
        self.assertTrue(service.check_launch_allowed(snapshot, service.PROFILES[0], "steam"))
        with self.assertRaises(service.ServiceError):
            service.check_launch_allowed(snapshot, service.PROFILES[0], "game")

    def test_x86_updater_resume_requires_a_new_installer_receipt_and_no_other_fault(self):
        snapshot = state(); selected = snapshot["profiles"][0]
        selected["issues"] = ["steam_missing_or_architecture", "game_missing_or_architecture"]
        with self.assertRaises(service.ServiceError): service.check_launch_allowed(snapshot, service.PROFILES[0], "bootstrap-steam")
        selected["checks"]["bootstrap_steam"] = True
        self.assertTrue(service.check_launch_allowed(snapshot, service.PROFILES[0], "bootstrap-steam"))
        with self.assertRaises(service.ServiceError): service.check_launch_allowed(snapshot, service.PROFILES[0], "game")
        with self.assertRaises(service.ServiceError): service.check_launch_allowed(snapshot, service.PROFILES[0], "steam")
        selected["issues"].append("integrity_failed")
        with self.assertRaises(service.ServiceError): service.check_launch_allowed(snapshot, service.PROFILES[0], "bootstrap-steam")

    def test_changed_configuration_and_escaping_symlink_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve(); root = base / "workspace"; reference = base / "reference"
            (root / "config").mkdir(parents=True); reference.mkdir()
            name = "p1-engine-sikarugir10.json"
            (reference / name).write_text('{"id":"trusted"}')
            (root / "config" / name).write_text('{"id":"changed"}')
            with patch.object(service, "REFERENCE", reference), patch.object(service.p1, "BASE", root):
                with self.assertRaises(service.ServiceError): service.bind(root, "sikarugir10")
                (root / "config" / name).unlink()
                (root / "config" / name).symlink_to(reference / name)
                with self.assertRaises(ValueError): service.bind(root, "sikarugir10")

    def test_private_receipt_cannot_follow_external_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory); root = base / "root"; root.mkdir()
            (root / "local-private").symlink_to(base)
            with self.assertRaises(service.ServiceError): service.read_pending(root)
            with self.assertRaises(service.ServiceError): service.private_directory(root)

    def test_action_lock_rejects_another_operation(self):
        with tempfile.TemporaryDirectory() as directory:
            with service.action_lock(directory):
                with self.assertRaises(service.ServiceError) as error:
                    with service.action_lock(directory): pass
            self.assertEqual(error.exception.code, "action_in_progress")
            self.assertEqual((Path(directory) / "local-private/launcher.lock").stat().st_mode & 0o777, 0o600)

    def test_quit_uses_selected_prefix_and_discards_raw_output(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            def run():
                calls.append(list(sys.argv))
                print('{"raw_log":"private-account-data"}')
            with patch.object(service, "snapshot", return_value=state()), patch.object(service, "bind"), \
                    patch.object(service, "verify_engine"), patch.object(service.p1, "require_owned_prefix"), \
                    patch.object(service.p1, "main", side_effect=run):
                result = service.action(directory, "sikarugir10", "quit")
            self.assertEqual(calls, [["p1.py", "--candidate", "sikarugir10", "quit"]])
            self.assertNotIn("private-account-data", json.dumps(result))

    def test_inventory_does_not_attribute_another_bottle(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            for name in service.PROFILES: (base / name).mkdir()
            def bind(root, name): service.p1.PREFIX = base / name
            process = SimpleNamespace(stdout="20 C:\\Steam\\steam.exe\n21 C:\\Sgsc10th.exe\n", returncode=0)
            foreign = SimpleNamespace(stdout="p20\nn/another-bottle/Steam/steam.exe\n", returncode=0)
            owned = SimpleNamespace(stdout="p21\nn" + str(base / service.PROFILES[0] / "game/Sgsc10th.exe") + "\n", returncode=0)
            with patch.object(service, "bind", side_effect=bind), patch.object(service.p1, "PREFIX", base), \
                    patch.object(service.p1, "require_owned_prefix"), \
                    patch.object(service.subprocess, "run", side_effect=[process, foreign, owned]):
                result = service.scan_sessions(base)
            self.assertEqual(result[service.PROFILES[0]]["game_pids"], [21])
            self.assertEqual(result[service.PROFILES[0]]["steam_pids"], [])
            self.assertTrue(all(not value for value in result[service.PROFILES[1]].values()))

    def test_unreadable_live_process_is_not_reported_idle(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            for name in service.PROFILES: (base / name).mkdir()
            def bind(root, name): service.p1.PREFIX = base / name
            process = SimpleNamespace(stdout="20 C:\\Steam\\steam.exe\n", returncode=0)
            unreadable = SimpleNamespace(stdout="", returncode=1)
            with patch.object(service, "bind", side_effect=bind), patch.object(service.p1, "PREFIX", base), \
                    patch.object(service.p1, "require_owned_prefix"), patch.object(service.os, "kill"), \
                    patch.object(service.subprocess, "run", side_effect=[process, unreadable]):
                with self.assertRaises(service.ServiceError) as error: service.scan_sessions(base)
            self.assertEqual(error.exception.code, "process_inspection_failed")


if __name__ == "__main__": unittest.main()
