import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from p3_network_probe import sanitized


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


if __name__ == "__main__": unittest.main()
