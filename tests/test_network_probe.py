import json
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from p3_network_probe import ActiveObservations, collect, sanitized


class NetworkProbeTests(unittest.TestCase):
    def record(self):
        return {"pid": 42, "startDate": 1000, "remoteHost": "store.steampowered.com",
                "rule": "RULE-SET,https://private.invalid/subscription,private-node",
                "policyName": "private-node", "processPath": "/Users/private/path",
                "URL": "https://store.steampowered.com/?token=private-secret", "notes": ["private-secret"],
                "failed": False, "completed": True, "setupCompletedDate": 1001}

    def test_only_owned_pid_and_capture_window_are_accepted(self):
        self.assertIsNone(sanitized(self.record(), {43: "game"}, 900, 1100))
        self.assertIsNone(sanitized(self.record(), {42: "steam"}, 1001, 1100))
        self.assertIsNone(sanitized(self.record(), {42: "steam"}, 900, 999))

    def test_output_drops_endpoints_credentials_and_policy_names(self):
        result = sanitized(self.record(), {42: "steam"}, 900, 1100)
        text = json.dumps(result)
        for value in ("private", "https://", "steampowered.com", "/Users", "token"):
            self.assertNotIn(value, text)
        self.assertEqual(result["rule_category"], "RULE-SET")
        self.assertEqual(result["domain_category"], "steam")
        self.assertEqual(result["outbound"], "configured_policy")

    def test_similar_domain_is_not_labeled_steam(self):
        row = self.record(); row["remoteHost"] = "steampowered.com.attacker.invalid"
        self.assertEqual(sanitized(row, {42: "steam"}, 900, 1100)["domain_category"], "other")

    def active(self, **overrides):
        row = self.record()
        row.update(id=7, completed=False, inBytes=100000, outBytes=200000)
        row.update(overrides)
        return row

    def test_existing_active_connection_keeps_only_counter_differences(self):
        window = ActiveObservations()
        window.add(self.active(), {42: "game"}, 2000)
        window.add(self.active(inBytes=100150, outBytes=200020), {42: "game"}, 2002)
        result, = window.records()
        self.assertEqual((result["received_bytes_delta"], result["sent_bytes_delta"]), (150, 20))
        self.assertEqual((result["observations"], result["valid_counter_samples"]), (2, 2))
        text = json.dumps(result)
        for private in ("private", "https://", "steampowered.com", "/Users", "token", "100000", "200000", '"pid"', '"id"'):
            self.assertNotIn(private, text)
        # Lifetime counter values and raw request rows are never exported.
        self.assertNotIn("inBytes", result)
        self.assertNotIn("outBytes", result)

    def test_active_mode_rejects_completed_unowned_and_invalid_times(self):
        window = ActiveObservations()
        rows = [self.active(completed=True), self.active(completed=None), self.active(pid=43),
                self.active(startDate=True), self.active(startDate=float("nan")),
                self.active(startDate=-1), self.active(startDate=3000), self.active(id=True)]
        for row in rows:
            window.add(row, {42: "game"}, 2000)
        self.assertEqual(window.records(), [])

    def test_missing_counters_and_single_sample_remain_unknown(self):
        for invalid in (None, True, -1, 2**63, "100", float("inf")):
            window = ActiveObservations()
            window.add(self.active(inBytes=invalid), {42: "game"}, 2000)
            window.add(self.active(), {42: "game"}, 2002)
            result, = window.records()
            self.assertIsNone(result["received_bytes_delta"])
            self.assertIsNone(result["sent_bytes_delta"])
            self.assertEqual(result["valid_counter_samples"], 1)

    def test_counter_decrease_invalidates_delta(self):
        window = ActiveObservations()
        for second, value in enumerate((100000, 90000, 110000)):
            window.add(self.active(inBytes=value), {42: "game"}, 2000 + second)
        result, = window.records()
        self.assertTrue(result["counter_decreased"])
        self.assertIsNone(result["received_bytes_delta"])
        self.assertIsNone(result["sent_bytes_delta"])

    def test_reused_request_id_cannot_combine_processes_or_lifetimes(self):
        window = ActiveObservations()
        window.add(self.active(), {42: "game"}, 2000)
        window.add(self.active(pid=43, inBytes=100300), {43: "helper"}, 2002)
        window.add(self.active(startDate=1500, inBytes=100400), {42: "game"}, 2004)
        self.assertEqual(len(window.records()), 3)
        self.assertTrue(all(r["received_bytes_delta"] is None for r in window.records()))

    def test_active_collector_uses_only_active_endpoint_and_counts_read_failure(self):
        inventory = {"sikarugir10-dxmt": {"game_pids": [42], "steam_pids": [], "helper_pids": []}}
        row = self.active()
        replies = [SimpleNamespace(returncode=0, stdout=json.dumps({"requests": [row]})),
                   SimpleNamespace(returncode=1, stdout="private failure")]
        with patch("p3_network_probe.service.scan_sessions", return_value=inventory), \
             patch("p3_network_probe.subprocess.run", side_effect=replies) as run, \
             patch("p3_network_probe.time.time", return_value=2000), patch("p3_network_probe.time.sleep"):
            result = collect(Path("."), "sikarugir10-dxmt", 2, include_existing_active=True)
        self.assertEqual([call.args[0][-1] for call in run.call_args_list], ["active", "active"])
        self.assertEqual(result["read_errors"], 1)
        self.assertEqual(result["matched_records"], 1)
        self.assertIsNone(result["records"][0]["received_bytes_delta"])
        self.assertNotIn("private", json.dumps(result))


if __name__ == "__main__": unittest.main()
