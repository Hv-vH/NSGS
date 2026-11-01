import datetime as dt
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from session_journal import Journal
import launcher_service as service

PROFILE = "sikarugir10-dxmt"


def status(steam=False, game=False, pending=False):
    return [{"id": PROFILE, "steam_pids": [10] if steam else [], "game_pids": [11] if game else [],
             "helper_pids": [], "server_pids": [], "launch_pending": pending}]


class JournalTests(unittest.TestCase):
    def test_processes_do_not_count_as_hall_or_gameplay(self):
        with tempfile.TemporaryDirectory() as root:
            journal = Journal(root); journal.begin(PROFILE, False, "a" * 64)
            record = journal.observe(status(steam=True, game=True))[0]
            self.assertIsNotNone(record["game_seen_at"])
            self.assertFalse(record["user_hall"])
            self.assertFalse(record["user_steam"])
            self.assertEqual(record["matches"], 0)
            self.assertEqual(record["confirmed_minutes"], 0)

    def test_feedback_is_atomic_deduplicated_and_duration_is_explicit(self):
        with tempfile.TemporaryDirectory() as root:
            journal = Journal(root); identifier = journal.begin(PROFILE, False, "a" * 64)
            journal.observe(status(steam=True, game=True))
            for _ in range(2):
                journal.report(identifier, PROFILE, "match", "b" * 32, 20, "ok", "problem")
            journal.report(identifier, PROFILE, "match", "c" * 32)
            record = journal.observe(status(steam=True, game=True))[0]
            self.assertEqual((record["matches"], record["confirmed_minutes"], record["unmeasured_matches"]), (2, 20, 1))
            self.assertEqual((record["audio"], record["input"]), ("ok", "problem"))
            self.assertNotIn("feedback_ids", record)
            self.assertEqual(journal.path.stat().st_mode & 0o777, 0o600)

    def test_game_request_in_existing_steam_does_not_add_cold_start(self):
        with tempfile.TemporaryDirectory() as root:
            journal = Journal(root); identifier = journal.begin(PROFILE, False, "a" * 64)
            journal.observe(status(steam=True))
            self.assertEqual(journal.begin(PROFILE, True, "a" * 64), identifier)
            self.assertEqual(len(journal.observe(status(steam=True, game=True))), 1)

    def test_unobserved_launch_and_spontaneous_stop_are_not_success(self):
        with tempfile.TemporaryDirectory() as root:
            moment = dt.datetime(2026, 10, 29, tzinfo=dt.timezone.utc)
            with patch("session_journal.now", return_value=moment):
                journal = Journal(root); journal.begin(PROFILE, False, "a" * 64)
            with patch("session_journal.now", return_value=moment + dt.timedelta(seconds=121)):
                record = journal.observe(status())[0]
            self.assertEqual(record["exit_method"], "not_observed")
            self.assertFalse(record["user_hall"])
            journal.begin(PROFILE, False, "a" * 64)
            journal.observe(status(game=True))
            self.assertEqual(journal.observe(status())[0]["exit_method"], "observed_stopped")

    def test_normal_and_forced_exit_are_distinct(self):
        with tempfile.TemporaryDirectory() as root:
            journal = Journal(root); journal.begin(PROFILE, False, "a" * 64)
            journal.finish_action(PROFILE, 3, exit_method="normal_shutdown")
            self.assertEqual(journal.observe(status())[0]["exit_method"], "normal_shutdown")
            journal.begin(PROFILE, False, "a" * 64)
            journal.finish_action(PROFILE, 3, exit_method="forced_prefix_stop")
            self.assertEqual(journal.observe(status())[0]["exit_method"], "forced_prefix_stop")

    def test_idle_retry_preserves_original_exit_and_first_command_time(self):
        with tempfile.TemporaryDirectory() as root:
            journal = Journal(root); journal.begin(PROFILE, False, "a" * 64)
            journal.finish_action(PROFILE, 20)
            journal.finish_action(PROFILE, 5)
            journal.finish_action(PROFILE, 0, exit_method="forced_prefix_stop")
            before = journal.observe(status())[0]
            journal.finish_action(PROFILE, 0, exit_method="already_stopped")
            after = journal.observe(status())[0]
            self.assertEqual(before, after)
            self.assertEqual(after["command_ms"], 20)

    def test_invalid_usage_is_reported_as_tracking_failure_not_bad_runtime_reply(self):
        with tempfile.TemporaryDirectory() as root:
            journal = Journal(root); journal.begin(PROFILE, False, "a" * 64)
            records = json.loads(journal.path.read_text()); records[0]["matches"] = None
            journal.path.write_text(json.dumps(records))
            inventories = {name: {"steam_pids": [], "game_pids": [], "server_pids": [], "helper_pids": []} for name in service.PROFILES}
            def inspect(root, candidate, full): return {"id": candidate, "issues": [], "checks": {"ownership": True}}
            with patch.object(service, "scan_sessions", return_value=inventories), \
                 patch.object(service, "read_pending", return_value=None), patch.object(service, "inspect_profile", side_effect=inspect):
                response = service.snapshot(root)
            self.assertTrue(response["ok"])
            self.assertTrue(response["tracking_error"])
            self.assertNotIn("sessions", response)
            self.assertIsNone(json.loads(journal.path.read_text())[0]["matches"])

    def test_corruption_and_symlinks_are_preserved_and_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            journal = Journal(root); journal.path.write_text('private-invalid-data')
            with self.assertRaises(ValueError): journal.observe(status())
            self.assertEqual(journal.path.read_text(), 'private-invalid-data')
            journal.path.unlink(); target = Path(root) / "protected"; target.write_text("original")
            journal.path.symlink_to(target)
            with self.assertRaises(ValueError): journal.begin(PROFILE, False, "a" * 64)
            self.assertEqual(target.read_text(), "original")

    def test_invalid_or_unobserved_feedback_does_not_change_record(self):
        with tempfile.TemporaryDirectory() as root:
            journal = Journal(root); identifier = journal.begin(PROFILE, False, "a" * 64)
            original = journal.path.read_bytes()
            for kind, minutes in [("match", -1), ("hall", None), ("private-secret", None), ("match", 999)]:
                with self.assertRaises(ValueError): journal.report(identifier, PROFILE, kind, "b" * 32, minutes)
            self.assertEqual(journal.path.read_bytes(), original)

    def test_journal_failure_does_not_block_scoped_exit(self):
        from test_launcher_service import state
        calls = []
        with tempfile.TemporaryDirectory() as root, patch.object(service, "snapshot", return_value=state()), \
             patch.object(service, "bind"), patch.object(service, "verify_engine"), \
             patch.object(service.p1, "require_owned_prefix"), patch.object(service.p1, "main", side_effect=lambda: calls.append(True)), \
             patch.object(service.Journal, "finish_action", side_effect=OSError("private raw failure")):
            result = service.action(root, PROFILE, "quit")
            self.assertEqual(calls, [True])
            self.assertTrue(result["tracking_error"])
            self.assertNotIn("private raw failure", json.dumps(result))


if __name__ == "__main__": unittest.main()
