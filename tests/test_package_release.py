import hashlib
import json
from pathlib import Path
import plistlib
import stat
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_bundle as build
import package_release as package


class ReleaseProtectionTests(unittest.TestCase):
    def fixture(self, folder):
        app = Path(folder) / "NSGS.app"
        for name in package.APP_FILES:
            path = app / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"fixture")
        release = build.release_configuration()
        info = {"CFBundleIdentifier":build.IDENTIFIER,"CFBundleExecutable":"NSGS",
                "CFBundleShortVersionString":release["version"],"CFBundleVersion":release["build"],
                "NSGSReleaseIdentifier":release["release_id"],"NSGSChannelTitle":release["channel_title"]}
        (app / "Contents/Info.plist").write_bytes(plistlib.dumps(info))
        resources = app / "Contents/Resources"
        (resources / "installation.json").write_text("{}")
        metadata = {"source_commit":"a"*40,"source_dirty":False,"configuration":"release",
                    "portable":True,"release_id":release["release_id"]}
        (resources / "build-info.json").write_text(json.dumps(metadata))
        manifest = {str(p.relative_to(build.BASE)):package.digest(p) for p in build.source_inputs()}
        (resources / "source-fingerprints.json").write_text(json.dumps(manifest))
        for name in build.BUNDLED_SOURCES:
            (resources / name).write_bytes((build.BASE / name).read_bytes())
        (app / "Contents/MacOS/NSGS").chmod(0o755)
        return app

    def validate(self, app):
        return package.validate_bundle(app, build.BASE, check_signature=False)

    def test_known_launcher_files_and_current_sources_are_accepted(self):
        with tempfile.TemporaryDirectory() as folder:
            app = self.fixture(folder)
            files, metadata = self.validate(app)
            self.assertEqual(set(files), package.APP_FILES)
            self.assertFalse(metadata["source_dirty"])

    def test_unexpected_files_or_even_empty_runtime_directories_are_rejected(self):
        for name, directory in [("Contents/Resources/loginusers.vdf",False),
                                ("Contents/Resources/prefixes",True)]:
            with tempfile.TemporaryDirectory() as folder:
                app = self.fixture(folder); extra = app / name
                extra.mkdir() if directory else extra.write_text("private fixture")
                with self.assertRaises(ValueError): self.validate(app)

    def test_bundle_links_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            app = self.fixture(folder)
            icon = app / "Contents/Resources/NSGS.icns"
            icon.unlink(); icon.symlink_to(Path(folder) / "outside")
            with self.assertRaises(ValueError): self.validate(app)

    def test_standalone_extras_require_exact_files_and_internal_known_links(self):
        with tempfile.TemporaryDirectory() as folder:
            app = self.fixture(folder); python = app / "Contents/Resources/python"
            python.mkdir(); executable = python / "python3"; executable.write_bytes(b"pinned interpreter")
            (python / "python").symlink_to("python3")
            extras = {"Contents/Resources/python/python3": {"type": "file", "sha256": package.digest(executable)},
                      "Contents/Resources/python/python": {"type": "link", "target": "python3"}}
            self.assertEqual(package.inventory(app, extras)["Contents/Resources/python/python"], "symlink:python3")
            executable.write_bytes(b"unexpected replacement")
            with self.assertRaises(ValueError): package.inventory(app, extras)
            executable.write_bytes(b"pinned interpreter")
            (python / "account.vdf").write_text("private fixture")
            with self.assertRaises(ValueError): package.inventory(app, extras)
            (python / "account.vdf").unlink(); (python / "python").unlink(); (python / "python").symlink_to("/private")
            extras["Contents/Resources/python/python"]["target"] = "/private"
            with self.assertRaises(ValueError): package.inventory(app, extras)

    def test_private_installation_or_embedded_build_paths_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            app = self.fixture(folder)
            installation = app / "Contents/Resources/installation.json"
            installation.write_text(json.dumps({"root":str(build.BASE)}))
            with self.assertRaises(ValueError): self.validate(app)
            installation.write_text("{}")
            (app / "Contents/MacOS/NSGS").write_text(str(build.BASE))
            with self.assertRaises(ValueError): self.validate(app)

    def test_modified_service_and_stale_fingerprints_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            app = self.fixture(folder)
            service = app / "Contents/Resources/scripts/launcher_service.py"
            service.write_text("modified")
            with self.assertRaises(ValueError): self.validate(app)
            service.write_bytes((build.BASE / "scripts/launcher_service.py").read_bytes())
            (app / "Contents/Resources/source-fingerprints.json").write_text("{}")
            with self.assertRaises(ValueError): self.validate(app)

    def test_debug_dirty_or_nonportable_build_cannot_be_packaged(self):
        for key, value in [("source_dirty",True),("configuration","debug"),("portable",False),("source_commit","not-a-commit")]:
            with tempfile.TemporaryDirectory() as folder:
                app = self.fixture(folder); path = app / "Contents/Resources/build-info.json"
                metadata = json.loads(path.read_text()); metadata[key] = value
                path.write_text(json.dumps(metadata))
                with self.assertRaises(ValueError): self.validate(app)

    def test_mismatched_release_metadata_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            app = self.fixture(folder); path = app / "Contents/Info.plist"
            info = plistlib.loads(path.read_bytes()); info["CFBundleShortVersionString"] = "0.1.0"
            path.write_bytes(plistlib.dumps(info))
            with self.assertRaises(ValueError): self.validate(app)

    def test_existing_output_and_path_escape_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "dist/releases/candidate"
            package.new_output_directory(output, root)
            (output / "preserve").write_text("original")
            with self.assertRaises(FileExistsError): package.new_output_directory(output, root)
            self.assertEqual((output / "preserve").read_text(), "original")
            with self.assertRaises(ValueError): package.new_output_directory(root / "elsewhere", root)
            (root / "dist/releases/link").symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError): package.new_output_directory(root / "dist/releases/link/escape", root)

    def test_archive_bytes_must_match_and_extra_members_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "app.zip"
            expected = {"Contents/MacOS/NSGS":hashlib.sha256(b"app").hexdigest()}
            with zipfile.ZipFile(path,"w") as zipped:
                zipped.writestr("NSGS.app/Contents/MacOS/NSGS",b"app")
            package.verify_archive(path,expected)
            with zipfile.ZipFile(path,"a") as zipped:
                zipped.writestr("NSGS.app/private-directory/",b"")
            with self.assertRaises(ValueError): package.verify_archive(path,expected)
            for name, data in [("NSGS.app/Contents/MacOS/NSGS",b"changed"),
                               ("NSGS.app/Contents/Resources/loginusers.vdf",b"private")]:
                with zipfile.ZipFile(path,"w") as zipped: zipped.writestr(name,data)
                with self.assertRaises(ValueError): package.verify_archive(path,expected)

    def test_archive_escape_and_symlinks_are_rejected_before_extraction(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "unsafe.zip"
            for name in ("/absolute", "NSGS.app/../outside", "other/file", "NSGS.app\\outside"):
                with zipfile.ZipFile(path,"w") as zipped: zipped.writestr(name,b"data")
                with self.assertRaises(ValueError): package.verify_archive(path,{})
            link = zipfile.ZipInfo("NSGS.app/link")
            link.create_system = 3; link.external_attr = (stat.S_IFLNK | 0o777) << 16
            with zipfile.ZipFile(path,"w") as zipped: zipped.writestr(link,b"/private")
            with self.assertRaises(ValueError): package.verify_archive(path,{})


if __name__ == "__main__": unittest.main()
