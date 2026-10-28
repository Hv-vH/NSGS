"""Safety boundaries for the experiment runner, without launching Wine."""

import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runner = load("p1")
prepare = load("prepare_p1")


class Guards(unittest.TestCase):
    def test_game_rendering_switches_stay_after_appid_and_are_not_persistent(self):
        with tempfile.TemporaryDirectory() as directory:
            steam = Path(directory) / "steam.exe"
            steam.touch()
            with patch.object(runner, "STEAM", steam), patch.object(runner, "select_candidate"), \
                    patch.object(runner, "require_owned_prefix"), \
                    patch.object(runner, "CONFIG", {"appid": "1180320", "steam_arguments": ["-cef-disable-gpu"]}), \
                    patch.object(runner, "run_wine") as launch:
                with patch.object(runner.sys, "argv", ["p1.py", "game", "--game-software-rendering"]):
                    runner.main()
                self.assertEqual(launch.call_args.args[1],
                                 [str(steam), "-cef-disable-gpu", "-applaunch", "1180320",
                                  "--disable-gpu", "--disable-gpu-compositing"])
                with patch.object(runner.sys, "argv", ["p1.py", "game"]):
                    runner.main()
                self.assertEqual(launch.call_args.args[1],
                                 [str(steam), "-cef-disable-gpu", "-applaunch", "1180320"])
                with patch.object(runner.sys, "argv", ["p1.py", "steam", "--game-software-rendering"]), \
                        patch.object(runner.sys, "stderr", io.StringIO()):
                    with self.assertRaises(SystemExit) as result:
                        runner.main()
                    self.assertEqual(result.exception.code, 2)

    def test_stop_and_wait_target_only_selected_prefix(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "engine"
            prefix = Path(directory) / "prefix"
            marker = Path(directory) / "owner.json"
            marker.write_text(json.dumps({"engine": runner.CONFIG["id"], "wine_root": runner.CONFIG["wine_root"]}))
            with patch.object(runner, "ROOT", root), patch.object(runner, "PREFIX", prefix), \
                    patch.object(runner, "OWNER", marker), patch.object(runner, "select_candidate"), \
                    patch.object(runner, "environment", return_value={"WINEPREFIX": str(prefix)}), \
                    patch.object(runner.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run, \
                    patch.object(runner.sys, "argv", ["p1.py", "stop"]), patch.object(runner.sys, "stdout", io.StringIO()):
                with self.assertRaises(SystemExit) as result:
                    runner.main()
                self.assertEqual(result.exception.code, 0)
            self.assertEqual([call.args[0] for call in run.call_args_list],
                             [[str(root / "bin/wineserver"), "-k"], [str(root / "bin/wineserver"), "-w"]])
            for call in run.call_args_list:
                self.assertEqual(call.kwargs["env"]["WINEPREFIX"], str(prefix))

    def test_external_path_and_symlink_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "project"
            base.mkdir()
            (base / "escape").symlink_to(base.parent)
            with patch.object(runner, "BASE", base):
                for path in ("../outside", "escape/outside", "/tmp/outside"):
                    with self.subTest(path=path), self.assertRaises(ValueError):
                        runner.local_path(path)

    def test_unowned_or_other_engine_prefix_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "owner.json"
            with patch.object(runner, "OWNER", marker):
                with self.assertRaises(RuntimeError):
                    runner.require_owned_prefix()
                marker.write_text(json.dumps({"engine": "another-engine", "wine_root": "other"}))
                with self.assertRaises(RuntimeError):
                    runner.require_owned_prefix()

    def test_inherited_prefix_and_injection_variables_are_not_used(self):
        with tempfile.TemporaryDirectory() as directory:
            prefix = Path(directory)
            inherited = {"WINEPREFIX": "/existing-user-bottle", "WINEDLLPATH": "/other-engine",
                         "DYLD_INSERT_LIBRARIES": "/unrelated.dylib", "GST_PLUGIN_PATH_1_0": "/other-plugins"}
            with patch.dict(runner.os.environ, inherited), patch.object(runner, "PREFIX", prefix):
                env = runner.environment()
            self.assertEqual(env["WINEPREFIX"], str(prefix))
            self.assertNotIn("DYLD_INSERT_LIBRARIES", env)
            self.assertNotIn("WINEDLLPATH", env)
            self.assertNotIn("GST_PLUGIN_PATH_1_0", env)

    def test_archive_path_escape_is_rejected_before_extraction(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "bad.tar.xz"
            with tarfile.open(archive, "w:xz") as tar:
                member = tarfile.TarInfo("../outside")
                member.size = 4
                tar.addfile(member, io.BytesIO(b"test"))
            with self.assertRaises(ValueError):
                prepare.extract_engine(archive, root / "engine")
            self.assertFalse((root / "outside").exists())

    def test_checksum_mismatch_does_not_overwrite_cached_asset(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / "downloads").mkdir()
            asset = base / "downloads/asset"
            asset.write_bytes(b"original")
            with patch.object(prepare, "BASE", base), patch.object(prepare.subprocess, "run") as run:
                with self.assertRaises(RuntimeError):
                    prepare.fetch("https://example.invalid/asset", "asset", "0" * 64)
                run.assert_not_called()
            self.assertEqual(asset.read_bytes(), b"original")


if __name__ == "__main__":
    unittest.main()
