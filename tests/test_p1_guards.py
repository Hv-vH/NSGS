"""Safety boundaries for the experiment runner, without launching Wine."""

import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import sys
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
sys.path.insert(0, str(BASE / "scripts"))
performance = load("prepare_p1_performance")


class Guards(unittest.TestCase):
    def test_experimental_renderer_rejects_missing_or_changed_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            config = {"wine_dllpath_prepend": "renderer/wine", "renderer_files_sha256": {"renderer/dll": "0" * 64}}
            with patch.object(runner, "BASE", root), patch.object(runner, "CONFIG", config):
                with self.assertRaises(RuntimeError):
                    runner.require_renderer()
                (root / "renderer").mkdir()
                (root / "renderer/dll").write_bytes(b"changed")
                with self.assertRaises(RuntimeError):
                    runner.require_renderer()

    def test_quit_does_not_start_steam_when_prefix_is_idle(self):
        with patch.object(runner, "select_candidate"), patch.object(runner, "require_owned_prefix"), \
                patch.object(runner, "wait_prefix", return_value=True), \
                patch.object(runner, "steam_is_running") as inspect, \
                patch.object(runner, "run_wine") as launch, patch.object(runner, "stop_prefix") as stop, \
                patch.object(runner.sys, "argv", ["p1.py", "quit"]), patch.object(runner.sys, "stdout", io.StringIO()):
            runner.main()
            launch.assert_not_called()
            stop.assert_not_called()
            inspect.assert_not_called()

    def test_quit_cleans_orphan_helpers_without_starting_steam(self):
        with patch.object(runner, "select_candidate"), patch.object(runner, "require_owned_prefix"), \
                patch.object(runner, "wait_prefix", return_value=False), \
                patch.object(runner, "steam_is_running", return_value=False), \
                patch.object(runner, "run_wine") as launch, patch.object(runner, "stop_prefix") as stop, \
                patch.object(runner.sys, "argv", ["p1.py", "quit"]):
            runner.main()
            launch.assert_not_called()
            stop.assert_called_once_with()

    def test_steam_detection_requires_selected_prefix_file(self):
        selected = Path("/project/prefixes/performance/Steam/steam.exe")
        processes = SimpleNamespace(stdout="101 C:\\Steam\\steam.exe\n102 /other/Steam/steam.exe\n")
        other = SimpleNamespace(returncode=0, stdout="p101\nn/other/Steam/steam.exe\n")
        own = SimpleNamespace(returncode=0, stdout="p102\nn" + str(selected) + "\n")
        with patch.object(runner, "STEAM", selected), patch.object(runner.subprocess, "run") as run:
            run.side_effect = [processes, other, other]
            self.assertFalse(runner.steam_is_running())
            run.side_effect = [processes, other, own]
            self.assertTrue(runner.steam_is_running())

    def test_quit_falls_back_only_after_normal_shutdown_times_out(self):
        with tempfile.TemporaryDirectory() as directory:
            steam = Path(directory) / "steam.exe"
            steam.touch()
            with patch.object(runner, "STEAM", steam), patch.object(runner, "select_candidate"), \
                    patch.object(runner, "require_owned_prefix"), \
                    patch.object(runner, "wait_prefix", side_effect=[False, False]) as wait, \
                    patch.object(runner, "steam_is_running", return_value=True), \
                    patch.object(runner, "run_wine") as launch, patch.object(runner, "stop_prefix") as stop, \
                    patch.object(runner.sys, "argv", ["p1.py", "quit"]):
                runner.main()
                launch.assert_called_once_with("shutdown", [str(steam), "-shutdown"], wait=True, timeout=15)
                self.assertEqual([x.args[0] for x in wait.call_args_list], [2, 12])
                stop.assert_called_once_with()

    def test_performance_clone_refuses_running_source_before_copy(self):
        with patch.object(performance.p1, "select_candidate"), \
                patch.object(performance.p1, "require_owned_prefix"), \
                patch.object(performance.p1, "wait_prefix", return_value=False), \
                patch.object(performance.shutil, "copytree") as copy:
            with self.assertRaises(RuntimeError):
                performance.clone_prefix()
            copy.assert_not_called()

    def test_copy_manifest_preserves_symlink_without_reading_external_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source = base / "prefix"
            source.mkdir()
            outside = base / "external"
            outside.mkdir()
            (outside / "not-for-copy").write_text("outside prefix")
            (source / "drive").symlink_to(outside)
            (source / "file").write_bytes(b"same contents")
            result = performance.manifest(source)
            self.assertEqual(result["drive"], ["link", str(outside)])
            self.assertEqual(set(result), {"drive", "file"})

    def test_renderer_write_rejects_symlinks_and_conflicting_existing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / "renderer"
            root.mkdir()
            (root / "escape").symlink_to(base)
            with self.assertRaises(ValueError):
                performance.write_new_or_identical(root / "escape/dll", b"test", root)
            path = root / "dll"
            path.write_bytes(b"original")
            with self.assertRaises(ValueError):
                performance.write_new_or_identical(path, b"different", root)
            self.assertEqual(path.read_bytes(), b"original")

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
                         "WINEDLLPATH_PREPEND": "/other-renderer", "DXMT_CONFIG": "foreign-settings",
                         "DYLD_INSERT_LIBRARIES": "/unrelated.dylib", "GST_PLUGIN_PATH_1_0": "/other-plugins"}
            with patch.dict(runner.os.environ, inherited), patch.object(runner, "PREFIX", prefix):
                env = runner.environment()
            self.assertEqual(env["WINEPREFIX"], str(prefix))
            self.assertNotIn("DYLD_INSERT_LIBRARIES", env)
            self.assertNotIn("WINEDLLPATH", env)
            self.assertNotIn("WINEDLLPATH_PREPEND", env)
            self.assertNotIn("DXMT_CONFIG", env)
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
