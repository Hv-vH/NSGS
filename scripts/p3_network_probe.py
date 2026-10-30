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
    if not isinstance(stamp, (int, float)) or not math.isfinite(stamp) or not since <= stamp <= until:
        return None
    host = str(row.get("remoteHost", "")).lower().rstrip(".")
    category = "steam" if any(host == domain or host.endswith("." + domain) for domain in STEAM_DOMAINS) else "other"
    rule = str(row.get("rule", "")).split(",", 1)[0].strip()
    policy = row.get("policyName")
    scheme = urlsplit(str(row.get("URL", ""))).scheme.lower()
    return {"process": owners[row["pid"]], "started_at": dt.datetime.fromtimestamp(stamp, dt.timezone.utc).isoformat(),
            "domain_category": category, "rule_category": rule if rule in RULES else "unknown",
            "outbound": "direct" if policy == "DIRECT" else "reject" if policy in ("REJECT", "REJECT-DROP") else "configured_policy",
            "transport": "udp" if scheme == "udp" else "tcp" if scheme in ("tcp", "http", "https") else "unknown",
            "failed": row.get("failed") is True, "rejected": row.get("rejected") is True,
            "completed": row.get("completed") is True,
            "setup_observed": isinstance(row.get("setupCompletedDate"), (int, float)) and row["setupCompletedDate"] > 0}


def collect(root, candidate, samples):
    started = time.time()
    found = {}; errors = 0; observed = set()
    for index in range(samples):
        inventory = service.scan_sessions(root)[candidate]
        owners = {pid: kind for key, kind in (("steam_pids", "steam"), ("game_pids", "game"), ("helper_pids", "helper"))
                  for pid in inventory[key]}
        observed.update(owners.values())
        for endpoint in ("active", "recent"):
            try:
                reply = subprocess.run([CLI, "--raw", "dump", endpoint], capture_output=True, text=True, timeout=4)
                if reply.returncode: raise ValueError("Unavailable")
                rows = json.loads(reply.stdout)["requests"]
                if not isinstance(rows, list): raise ValueError("Invalid shape")
                for row in rows:
                    value = sanitized(row, owners, started - 2, time.time() + 2)
                    if value is not None and type(row.get("id")) is int:
                        found[row["id"]] = value
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                errors += 1
        if index + 1 < samples: time.sleep(2)
    records = list(found.values())
    return {"started_at": dt.datetime.fromtimestamp(started, dt.timezone.utc).isoformat(),
            "completed_at": dt.datetime.now(dt.timezone.utc).isoformat(), "candidate": candidate,
            "association": "Surge PID matched a live process independently attributed to the NSGS prefix",
            "process_kinds_observed": sorted(observed), "samples": samples, "read_errors": errors,
            "matched_records": len(records), "by_process": dict(collections.Counter(r["process"] for r in records)),
            "records": records, "surge_modified": False,
            "limits": "A bounded live sample, not full traffic coverage or proof of authentication/gameplay; no endpoints, policies, paths, headers or bodies retained."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--candidate", choices=service.PROFILES, default=service.PROFILES[0])
    parser.add_argument("--samples", type=int, default=12, choices=range(1, 21))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = collect(args.root, args.candidate, args.samples)
    # Never overwrite a previous observation or follow an output symlink.
    with args.output.open("x") as stream: json.dump(result, stream, indent=2); stream.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "records"}))
