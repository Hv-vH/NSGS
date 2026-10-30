#!/usr/bin/env python3
"""Bounded read-only Surge correlation; discard unrelated and sensitive fields in memory."""
import argparse
import collections
import datetime as dt
import json
import math
from pathlib import Path
import subprocess
import time
from urllib.parse import urlsplit

import launcher_service as service

CLI = "/Applications/Surge.app/Contents/Applications/surge-cli"
RULES = {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "RULE-SET", "DOMAIN-SET", "PROCESS-NAME",
         "IP-CIDR", "IP-CIDR6", "GEOIP", "FINAL", "AND", "OR", "NOT", "DEST-PORT", "PROTOCOL"}
STEAM_DOMAINS = ("steampowered.com", "steamcommunity.com", "steamstatic.com", "steamcontent.com", "steamserver.net", "valve.net")


def sanitized(row, owners, since, until):
    # Every accepted PID was independently attributed to this prefix using cwd/mappings.
    if not isinstance(row, dict) or type(row.get("pid")) is not int or row["pid"] not in owners:
        return None
    stamp = row.get("startDate")
    if type(stamp) not in (int, float) or not math.isfinite(stamp) or not 0 < stamp or not since <= stamp <= until:
        return None
    host = str(row.get("remoteHost", "")).lower().rstrip(".")
    category = "steam" if any(host == domain or host.endswith("." + domain) for domain in STEAM_DOMAINS) else "other"
    rule = str(row.get("rule", "")).split(",", 1)[0].strip()
    policy = row.get("policyName")
    try:
        scheme = urlsplit(str(row.get("URL", ""))).scheme.lower()
    except ValueError:
        scheme = ""
    setup = row.get("setupCompletedDate")
    return {"process": owners[row["pid"]], "started_at": dt.datetime.fromtimestamp(stamp, dt.timezone.utc).isoformat(),
            "domain_category": category, "rule_category": rule if rule in RULES else "unknown",
            "outbound": "direct" if policy == "DIRECT" else "reject" if policy in ("REJECT", "REJECT-DROP") else "configured_policy" if isinstance(policy, str) and policy else "unknown",
            "transport": "udp" if scheme == "udp" else "tcp" if scheme in ("tcp", "http", "https") else "unknown",
            "failed": row.get("failed") is True, "rejected": row.get("rejected") is True,
            "completed": row.get("completed") is True,
            "setup_observed": type(setup) in (int, float) and math.isfinite(setup) and setup > 0}


class ActiveObservations:
    """Track existing owned connections; export only sanitized metadata and deltas."""

    def __init__(self):
        self.entries = {}

    def add(self, row, owners, observed_at):
        if not isinstance(row, dict) or row.get("completed") is not False or type(row.get("id")) is not int:
            return
        value = sanitized(row, owners, 0, observed_at + 2)
        if value is None:
            return
        # Request IDs alone do not establish process identity or connection lifetime.
        key = (row["pid"], row["id"], row["startDate"])
        current = (row.get("inBytes"), row.get("outBytes"))
        if not all(type(v) is int and 0 <= v <= 2**63 - 1 for v in current):
            current = None
        entry = self.entries.setdefault(key, {"record": value, "first_seen": observed_at,
            "last_seen": observed_at, "first": None, "last": None, "valid": 0, "samples": 0, "reset": False})
        entry["record"] = value
        entry["last_seen"] = observed_at
        entry["samples"] += 1
        if current is not None:
            if entry["last"] is not None and any(a < b for a, b in zip(current, entry["last"])):
                entry["reset"] = True
            if entry["first"] is None:
                entry["first"] = current
            entry["last"] = current
            entry["valid"] += 1

    def records(self):
        records = []
        for entry in self.entries.values():
            usable = entry["valid"] >= 2 and not entry["reset"]
            delta = [b - a for a, b in zip(entry["first"], entry["last"])] if usable else [None, None]
            value = dict(entry["record"])
            value.update({"first_observed_at": dt.datetime.fromtimestamp(entry["first_seen"], dt.timezone.utc).isoformat(),
                "last_observed_at": dt.datetime.fromtimestamp(entry["last_seen"], dt.timezone.utc).isoformat(),
                "observations": entry["samples"], "valid_counter_samples": entry["valid"],
                "received_bytes_delta": delta[0], "sent_bytes_delta": delta[1], "counter_decreased": entry["reset"]})
            records.append(value)
        return records


def collect(root, candidate, samples, include_existing_active=False):
    started = time.time()
    found = {}; errors = 0; observed = set()
    activity = ActiveObservations()
    for index in range(samples):
        inventory = service.scan_sessions(root)[candidate]
        owners = {pid: kind for key, kind in (("steam_pids", "steam"), ("game_pids", "game"), ("helper_pids", "helper"))
                  for pid in inventory[key]}
        observed.update(owners.values())
        for endpoint in (("active",) if include_existing_active else ("active", "recent")):
            try:
                reply = subprocess.run([CLI, "--raw", "dump", endpoint], capture_output=True, text=True, timeout=4)
                if reply.returncode: raise ValueError("Unavailable")
                rows = json.loads(reply.stdout)["requests"]
                if not isinstance(rows, list): raise ValueError("Invalid shape")
                for row in rows:
                    if include_existing_active:
                        activity.add(row, owners, time.time())
                        continue
                    value = sanitized(row, owners, started - 2, time.time() + 2)
                    if value is not None and type(row.get("id")) is int:
                        found[(row["pid"], row["id"], row["startDate"])] = value
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                errors += 1
        if index + 1 < samples: time.sleep(2)
    records = activity.records() if include_existing_active else list(found.values())
    return {"started_at": dt.datetime.fromtimestamp(started, dt.timezone.utc).isoformat(),
            "completed_at": dt.datetime.now(dt.timezone.utc).isoformat(), "candidate": candidate,
            "association": "Surge PID matched a live process independently attributed to the NSGS prefix",
            "capture_scope": "existing_and_new_active_connections" if include_existing_active else "new_connections_only",
            "process_kinds_observed": sorted(observed), "samples": samples, "read_errors": errors,
            "matched_records": len(records), "by_process": dict(collections.Counter(r["process"] for r in records)),
            "records": records, "surge_modified": False,
            "limits": "A bounded live sample, not full traffic coverage or proof of authentication/gameplay; no endpoints, policies, paths, headers or bodies retained. Active counter deltas require at least two valid samples without counter decrease; final bytes after a connection closes may be missed. Gameplay phase must be confirmed separately by the user."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--candidate", choices=service.PROFILES, default=service.PROFILES[0])
    parser.add_argument("--samples", type=int, default=12, choices=range(1, 21))
    parser.add_argument("--include-existing-active", action="store_true",
                        help="Sample active owned connections, including those opened earlier, and report observed byte differences.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = collect(args.root, args.candidate, args.samples, args.include_existing_active)
    # Never overwrite a previous observation or follow an output symlink.
    with args.output.open("x") as stream: json.dump(result, stream, indent=2); stream.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "records"}))
