import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import distribution_payload as payload
import restore_distribution_inputs as restore


class RestoreTests(unittest.TestCase):
    def fixture(self, root):
        resources = root / "NSGS.app/Contents/Resources"
        for name in ("python", "python-licenses", "payload", "config"):
            (resources / name).mkdir(parents=True)
        (resources / "python/interpreter").write_bytes(b"public python fixture")
        (resources / "python-licenses/NOTICE").write_text("notice")
        (resources / "payload/runtime.tar.gz").write_bytes(b"public runtime fixture")
        (resources / "payload/runtime-manifest.json").write_text("{}")
        expected = {"python": payload.tree_manifest(resources, ("python",)),
                    "python_licenses": payload.tree_manifest(resources, ("python-licenses",)),
                    "runtime_sha256": payload.digest(resources / "payload/runtime.tar.gz"),
                    "runtime_manifest_sha256": payload.digest(resources / "payload/runtime-manifest.json")}
        (root / "config").mkdir()
        for path in (root / "config/distribution-assets.json", resources / "config/distribution-assets.json"):
            path.write_text(json.dumps(expected))
        return resources

    def test_only_verified_public_inputs_copied_and_existing_destination_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve(); resources = self.fixture(root)
            (resources / "prefixes").mkdir(); (resources / "prefixes/private").write_text("private fixture")
            destination = root / "artifacts/inputs"
            with patch.object(restore, "BASE", root):
                self.assertTrue(restore.restore(root / "NSGS.app", destination)["restored"])
                self.assertFalse((destination / "prefixes").exists())
                before = payload.tree_manifest(destination, ("python-stage", "python-licenses"))
                with self.assertRaises(ValueError): restore.restore(root / "NSGS.app", destination)
                self.assertEqual(payload.tree_manifest(destination, ("python-stage", "python-licenses")), before)

    def test_tampered_input_and_redirected_destination_rejected_before_write(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve(); resources = self.fixture(root)
            outside = root / "outside"; outside.mkdir()
            (root / "artifacts").mkdir(); (root / "artifacts/link").symlink_to(outside)
            with patch.object(restore, "BASE", root):
                with self.assertRaises(ValueError): restore.restore(root / "NSGS.app", root / "artifacts/link/new")
                self.assertFalse((outside / "new").exists())
                (resources / "payload/runtime.tar.gz").write_bytes(b"changed")
                with self.assertRaises(ValueError): restore.restore(root / "NSGS.app", root / "artifacts/new")
                self.assertFalse((root / "artifacts/new").exists())


if __name__ == "__main__": unittest.main()
