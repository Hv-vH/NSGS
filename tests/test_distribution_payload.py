import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import distribution_payload as payload
import bootstrap_runtime as setup


def member(name, kind=tarfile.REGTYPE, target=""):
    result = tarfile.TarInfo(name)
    result.type = kind
    result.linkname = target
    return result


class PayloadTests(unittest.TestCase):
    def test_path_traversal_absolute_and_unexpected_roots_rejected(self):
        for name in ("/python/x", "python/../../outside", "python\\bad", "prefixes/account", "python/../outside"):
            with self.assertRaises(ValueError): payload.validate_members([member(name)], ("python",))

    def test_symlink_parent_rejected_even_when_child_precedes_link(self):
        for values in ([member("python/link/x"), member("python/link", tarfile.SYMTYPE, "real")],
                       [member("python/link", tarfile.SYMTYPE, "real"), member("python/link/x")]):
            with self.assertRaises(ValueError): payload.validate_members(values, ("python",))

    def test_escaping_cyclic_and_hard_links_rejected(self):
        for items in ([member("python/link", tarfile.SYMTYPE, "/private")],
                      [member("python/link", tarfile.SYMTYPE, "../../outside")],
                      [member("python/link", tarfile.SYMTYPE, "link")],
                      [member("python/a", tarfile.SYMTYPE, "b"), member("python/b", tarfile.SYMTYPE, "a")],
                      [member("python/a", tarfile.LNKTYPE, "python/b")]):
            with self.assertRaises(ValueError): payload.validate_members(items, ("python",))

    def test_normal_relative_framework_links_accepted(self):
        items = [member("python/lib/Versions/1.0/file"), member("python/lib/Versions/Current", tarfile.SYMTYPE, "1.0"),
                 member("python/lib/current-file", tarfile.SYMTYPE, "Versions/Current/file")]
        self.assertEqual(payload.validate_members(items, ("python",)), 0)

    def test_duplicate_and_case_collisions_rejected(self):
        for names in (("python/a", "python/a"), ("python/A", "python/a")):
            with self.assertRaises(ValueError): payload.validate_members([member(n) for n in names], ("python",))

    def test_special_files_and_size_budget_rejected(self):
        with self.assertRaises(ValueError): payload.validate_members([member("python/fifo", tarfile.FIFOTYPE)], ("python",))
        item = member("python/large"); item.size = payload.LIMIT + 1
        with self.assertRaises(ValueError): payload.validate_members([item], ("python",))

    def test_roundtrip_preserves_bytes_modes_links_and_does_not_import_sibling_private_data(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve(); source = root / "source"; (source / "python/bin").mkdir(parents=True)
            (source / "prefixes").mkdir(); (source / "prefixes/account").write_text("private fixture")
            exe = source / "python/bin/python3"; exe.write_bytes(b"public executable"); exe.chmod(0o755)
            (exe.parent / "python").symlink_to("python3")
            archive = root / "payload.gz"; manifest = payload.pack(source, ("python",), archive)
            dest = root / "new"
            payload.extract(archive, dest, manifest["sha256"], ("python",))
            self.assertEqual(payload.tree_manifest(dest, ("python",)), manifest["files"])
            self.assertFalse((dest / "prefixes").exists())
            with self.assertRaises(ValueError): payload.extract(archive, dest, manifest["sha256"], ("python",))
            with self.assertRaises(ValueError): payload.extract(archive, root / "bad", "0" * 64, ("python",))
            self.assertFalse((root / "bad").exists())

    def test_source_root_cannot_follow_an_external_parent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve(); source = root / "source"; source.mkdir()
            external = root / "external"; (external / "engine").mkdir(parents=True)
            (source / "runtime").symlink_to(external)
            with self.assertRaises(ValueError): payload.tree_manifest(source, ("runtime/engine",))


class BootstrapProtectionTests(unittest.TestCase):
    def test_new_destination_allowed_but_unrelated_or_complete_directory_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "root"
            setup.check_destination(root, "a" * 64)
            root.mkdir(mode=0o700); data = root / "keep"; data.write_text("original")
            with self.assertRaises(setup.SetupError): setup.check_destination(root, "a" * 64)
            setup.write_receipt(root, "a" * 64, "ready", complete=True)
            with self.assertRaisesRegex(setup.SetupError, "already_prepared"): setup.check_destination(root, "a" * 64)
            self.assertEqual(data.read_text(), "original")

    def test_only_matching_incomplete_installer_receipt_can_resume(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "root"; root.mkdir(mode=0o700)
            setup.write_receipt(root, "a" * 64, "initializing")
            setup.check_destination(root, "a" * 64)
            with self.assertRaises(setup.SetupError): setup.check_destination(root, "b" * 64)
            receipt = root / ".nsgs-runtime.json"
            data = json.loads(receipt.read_text()); data["created_by"] = "other"; receipt.write_text(json.dumps(data))
            with self.assertRaises(setup.SetupError): setup.check_destination(root, "a" * 64)

    def test_destination_and_receipt_symlinks_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve(); root = base / "root"; root.mkdir(mode=0o700)
            setup.write_receipt(root, "a" * 64, "extracting")
            link = base / "alias"; link.symlink_to(root)
            with self.assertRaises(setup.SetupError): setup.check_destination(link, "a" * 64)
            receipt = root / ".nsgs-runtime.json"; receipt.rename(base / "receipt"); receipt.symlink_to(base / "receipt")
            with self.assertRaises(setup.SetupError): setup.check_destination(root, "a" * 64)

    def test_child_path_cannot_escape_through_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve(); root = base / "root"; root.mkdir(mode=0o700)
            (root / "config").symlink_to(base)
            with self.assertRaises(setup.SetupError): setup.confined(root, "config/settings")

    def test_missing_rosetta_has_no_install_or_license_side_effect(self):
        with patch.object(setup.platform, "system", return_value="Darwin"), patch.object(setup.platform, "machine", return_value="arm64"), patch.object(setup.subprocess, "run") as run:
            run.return_value.returncode = 1
            with self.assertRaisesRegex(setup.SetupError, "rosetta_required"): setup.check_platform()
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0], ["/usr/bin/arch", "-x86_64", "/usr/bin/true"])

    def test_only_completed_win32_update_enables_single_handoff(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); (root / "logs").mkdir(); log = root / "logs/bootstrap_log.txt"
            with patch.object(setup.p1, "STEAM", root / "steam.exe"), patch.object(setup.p1, "pe_arch", return_value="x86"):
                for text in ("win32 Installing update", "win32 timeout Shutdown", "win64 Installing update Shutdown"):
                    log.write_text(text); self.assertFalse(setup.updater_has_finished_win32())
                log.write_text("win32\nInstalling update\nShutdown\n"); self.assertTrue(setup.updater_has_finished_win32())
                with patch.object(setup.p1, "pe_arch", return_value="x86_64"):
                    self.assertFalse(setup.updater_has_finished_win32())


if __name__ == "__main__": unittest.main()
