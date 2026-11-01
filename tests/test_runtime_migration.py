import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import migrate_runtime as migration
import launcher_service as service


class RuntimeMigrationTests(unittest.TestCase):
    def fixture(self, folder):
        base = Path(folder).resolve()
        source = base / "source with spaces"; source.mkdir()
        runtime = source / "runtime"; runtime.mkdir()
        (runtime / "engine").write_bytes(b"engine fixture")
        (runtime / "engine").chmod(0o755)
        (runtime / "relative").symlink_to("engine")
        (runtime / "absolute").symlink_to(runtime / "engine")
        prefix = source / "prefixes/p1-steam-sikarugir10-dxmt/dosdevices"
        prefix.mkdir(parents=True)
        (prefix / "z:").symlink_to("/")
        (source / "prefixes/private-account-fixture").write_text("fake credential fixture")
        destination = base / "destination with spaces"
        roots = ["runtime", "prefixes"]
        entries = migration.inventory(source, roots)
        plan = {"schema": 1, "source": str(source), "destination": str(destination), "roots": roots,
                "entries": entries, "summary": migration.statistics(entries)}
        plan["plan_id"] = migration.json_digest(plan)
        return source, destination, plan

    def apply(self, plan):
        with patch.object(migration, "selected_roots", return_value=plan["roots"]), \
             patch.object(migration, "check_runtime"), patch.object(migration, "require_idle"):
            return migration.apply_plan(plan)

    def test_copy_hashes_permissions_and_internal_links_preserve_source(self):
        with tempfile.TemporaryDirectory() as folder:
            source, destination, plan = self.fixture(folder)
            report = self.apply(plan)
            self.assertTrue(report["destination_verified"])
            self.assertEqual(destination.stat().st_mode & 0o777, 0o700)
            self.assertEqual(migration.inventory(source, plan["roots"]), plan["entries"])
            self.assertEqual(migration.inventory(destination, plan["roots"]),
                             migration.relocated_entries(source, destination, plan["entries"]))
            self.assertEqual(os.readlink(destination / "runtime/absolute"), "engine")
            self.assertEqual(os.readlink(destination / "runtime/relative"), "engine")
            self.assertEqual(os.readlink(destination / "prefixes/p1-steam-sikarugir10-dxmt/dosdevices/z:"), "/")
            marker = destination / migration.MARKER
            self.assertEqual(marker.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(marker.read_text())["status"], "complete")
            for value in ("credential", "private-account", str(source)):
                self.assertNotIn(value, json.dumps(report))

    def test_existing_destination_and_dangling_link_are_never_overwritten(self):
        for kind in ("directory", "link", "file"):
            with tempfile.TemporaryDirectory() as folder:
                source, destination, plan = self.fixture(folder)
                if kind == "directory": destination.mkdir()
                elif kind == "link": destination.symlink_to(Path(folder) / "missing")
                else: destination.write_text("preserve")
                with self.assertRaisesRegex(migration.MigrationError, "destination_exists"):
                    self.apply(plan)
                self.assertTrue(os.path.lexists(destination))
                if kind == "file": self.assertEqual(destination.read_text(), "preserve")

    def test_overlapping_and_linked_parent_destinations_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            source, _, _ = self.fixture(folder)
            with self.assertRaisesRegex(migration.MigrationError, "overlapping"):
                migration.validate_destination(source, source / "copy")
            link = Path(folder).resolve() / "linked"; link.symlink_to(source)
            with self.assertRaisesRegex(migration.MigrationError, "parent_is_link"):
                migration.validate_destination(source, link / "new")

    def test_unknown_external_link_cannot_copy_or_follow_external_data(self):
        with tempfile.TemporaryDirectory() as folder:
            source, destination, plan = self.fixture(folder)
            (source / "runtime/external").symlink_to(Path(folder).resolve())
            entries = migration.inventory(source, plan["roots"])
            self.assertNotIn("runtime/external/source with spaces", entries)
            with self.assertRaisesRegex(migration.MigrationError, "external_or_dangling"):
                migration.relocated_entries(source, destination, entries)
            self.assertFalse(destination.exists())

    def test_only_stock_runtime_framework_header_link_can_be_dangling(self):
        with tempfile.TemporaryDirectory() as folder:
            source, destination, plan = self.fixture(folder)
            framework = source / "runtime/deps/GStreamer.framework"
            (framework / "Versions/1.0").mkdir(parents=True)
            (framework / "Versions/Current").symlink_to("1.0")
            headers = framework / "Headers"
            headers.symlink_to("Versions/Current/Headers")
            entries = migration.inventory(source, plan["roots"])
            copied = migration.relocated_entries(source, destination, entries)
            self.assertEqual(copied[str(headers.relative_to(source))], entries[str(headers.relative_to(source))])
            headers.unlink()
            headers.symlink_to("Versions/Current/Unknown")
            with self.assertRaisesRegex(migration.MigrationError, "external_or_dangling"):
                migration.relocated_entries(source, destination, migration.inventory(source, plan["roots"]))

    def test_special_files_are_rejected_without_opening_them(self):
        with tempfile.TemporaryDirectory() as folder:
            source, _, plan = self.fixture(folder)
            os.mkfifo(source / "runtime/fifo")
            with self.assertRaisesRegex(migration.MigrationError, "special_file"):
                migration.inventory(source, plan["roots"])

    def test_changed_source_stops_before_destination_creation(self):
        with tempfile.TemporaryDirectory() as folder:
            source, destination, plan = self.fixture(folder)
            (source / "runtime/engine").write_bytes(b"changed after plan")
            with self.assertRaisesRegex(migration.MigrationError, "source_changed_since_plan"):
                self.apply(plan)
            self.assertFalse(destination.exists())

    def test_partial_copy_is_retained_and_cannot_be_reused_or_launched(self):
        with tempfile.TemporaryDirectory() as folder:
            source, destination, plan = self.fixture(folder)
            def fail(*args):
                (destination / "partial").write_text("partial fixture")
                raise OSError("simulated copy failure")
            with patch.object(migration, "copy_entries", side_effect=fail):
                with self.assertRaises(OSError): self.apply(plan)
            self.assertEqual(json.loads((destination / migration.MARKER).read_text())["status"], "copying")
            self.assertEqual(migration.inventory(source, plan["roots"]), plan["entries"])
            self.assertIn("migration_incomplete", service.inspect_profile(destination, service.PROFILES[0])["issues"])
            with self.assertRaisesRegex(migration.MigrationError, "destination_exists"): self.apply(plan)

    def test_change_during_copy_is_detected_without_restoring_over_new_source(self):
        with tempfile.TemporaryDirectory() as folder:
            source, destination, plan = self.fixture(folder)
            original = migration.copy_entries
            def change(*args):
                original(*args)
                (source / "runtime/engine").write_bytes(b"external source change")
            with patch.object(migration, "copy_entries", side_effect=change):
                with self.assertRaisesRegex(migration.MigrationError, "source_changed_during_copy"): self.apply(plan)
            self.assertEqual((source / "runtime/engine").read_bytes(), b"external source change")
            self.assertEqual(json.loads((destination / migration.MARKER).read_text())["status"], "copying")

    def test_running_source_or_pending_launch_blocks_copy(self):
        with patch.object(service, "scan_sessions", return_value={"profile": {"game_pids": [123]}}):
            with self.assertRaisesRegex(migration.MigrationError, "source_is_running"):
                migration.require_idle(Path("."))
        with patch.object(service, "scan_sessions", return_value={"profile": {"game_pids": []}}), \
             patch.object(service, "read_pending", return_value={"time": 1}):
            with self.assertRaisesRegex(migration.MigrationError, "source_is_running"):
                migration.require_idle(Path("."))

    def test_manifest_is_private_immutable_and_checked_for_tampering(self):
        with tempfile.TemporaryDirectory() as folder:
            _, _, plan = self.fixture(folder)
            path = Path(folder).resolve() / "plan.json"
            migration.new_private_json(path, plan)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(migration.read_plan(path), plan)
            with self.assertRaises(FileExistsError): migration.new_private_json(path, {})
            altered = dict(plan, destination="/different")
            path.write_text(json.dumps(altered))
            with self.assertRaisesRegex(migration.MigrationError, "plan_changed"): migration.read_plan(path)

    def test_copy_path_escape_is_rejected_before_creating_parents(self):
        with tempfile.TemporaryDirectory() as folder:
            source, destination, _ = self.fixture(folder); destination.mkdir()
            entries = {"../escaped/new/file": {"kind": "file", "mode": 0o600}}
            with self.assertRaisesRegex(migration.MigrationError, "unsafe_relative_path"):
                migration.copy_entries(source, destination, entries)
            self.assertFalse((destination.parent / "escaped").exists())

    def test_insufficient_space_does_not_create_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            _, destination, plan = self.fixture(folder)
            with patch.object(migration.shutil, "disk_usage", return_value=type("Usage", (), {"free": 0})()):
                with self.assertRaisesRegex(migration.MigrationError, "insufficient_space"): self.apply(plan)
            self.assertFalse(destination.exists())


if __name__ == "__main__": unittest.main()
