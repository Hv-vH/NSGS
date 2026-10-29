"""Bounded, local-only session evidence. Process observations are not gameplay proof."""
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import re
import tempfile
import uuid

PROFILES = {"sikarugir10", "sikarugir10-dxmt"}
OBSERVATIONS = {"steam_usable", "hall", "match", "audio_ok", "audio_problem",
                "input_ok", "input_problem", "startup_problem", "disconnect"}
EXITS = {"normal_shutdown", "forced_prefix_stop", "already_stopped", "observed_stopped", "not_observed"}
KEYS = {"id", "profile", "requested_at", "config_sha256", "cold_start", "steam_seen_at", "game_seen_at",
        "ended_at", "exit_method", "command_ms", "steam_after_ms", "game_after_ms", "user_steam",
        "user_hall", "matches", "confirmed_minutes", "unmeasured_matches", "audio", "input",
        "startup_problem", "disconnect", "action_error", "feedback_ids"}


def now():
    return dt.datetime.now(dt.timezone.utc)


def timestamp(value):
    result = dt.datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    return result


def valid_id(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{32}", value) is not None


def validate(record):
    if not isinstance(record, dict) or set(record) != KEYS:
        raise ValueError("Invalid session schema")
    if not valid_id(record["id"]) or record["profile"] not in PROFILES:
        raise ValueError("Invalid session identity")
    if not isinstance(record["config_sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", record["config_sha256"]):
        raise ValueError("Invalid fingerprint")
    if not isinstance(record["requested_at"], str):
        raise ValueError("Missing timestamp")
    for key in ("requested_at", "steam_seen_at", "game_seen_at", "ended_at"):
        if record[key] is not None:
            timestamp(record[key])
    for key in ("cold_start", "user_steam", "user_hall", "startup_problem", "disconnect"):
        if type(record[key]) is not bool:
            raise ValueError("Invalid boolean")
    for key in ("command_ms", "steam_after_ms", "game_after_ms"):
        if record[key] is not None and (type(record[key]) is not int or not 0 <= record[key] <= 1000000000):
            raise ValueError("Invalid count")
    for key in ("matches", "confirmed_minutes", "unmeasured_matches"):
        if type(record[key]) is not int or not 0 <= record[key] <= 24000000:
            raise ValueError("Invalid usage count")
    if record["matches"] > 100000 or record["unmeasured_matches"] > record["matches"] or record["confirmed_minutes"] > record["matches"] * 240:
        raise ValueError("Inconsistent usage count")
    if record["audio"] not in ("unknown", "ok", "problem") or record["input"] not in ("unknown", "ok", "problem"):
        raise ValueError("Invalid feedback")
    if record["exit_method"] is not None and record["exit_method"] not in EXITS:
        raise ValueError("Invalid exit")
    if record["action_error"] not in (None, "launch_failed", "exit_failed"):
        raise ValueError("Invalid error")
    if not isinstance(record["feedback_ids"], list) or not all(valid_id(v) for v in record["feedback_ids"]):
        raise ValueError("Invalid feedback identifiers")


class Journal:
    def __init__(self, root):
        base = Path(root).resolve(strict=True)
        self.folder = base / "local-private"
        if self.folder.is_symlink() or not self.folder.resolve().is_relative_to(base):
            raise ValueError("Unsafe journal directory")
        self.folder.mkdir(mode=0o700, exist_ok=True)
        self.folder.chmod(0o700)
        self.path = self.folder / "launcher-sessions.json"

    def transaction(self, operation):
        lock = os.open(self.folder / "sessions.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX)
            records = []
            if self.path.is_symlink():
                raise ValueError("Unsafe journal file")
            if self.path.exists():
                if self.path.stat().st_size > 1024 * 1024:
                    raise ValueError("Journal size limit")
                records = json.loads(self.path.read_text())
                if not isinstance(records, list):
                    raise ValueError("Invalid journal")
                for record in records:
                    validate(record)
            before = json.dumps(records, sort_keys=True)
            result = operation(records)
            for record in records:
                validate(record)
            data = json.dumps(records, sort_keys=True, indent=2)
            if len(data.encode()) > 1024 * 1024:
                raise ValueError("Journal size limit")
            if json.dumps(records, sort_keys=True) != before:
                fd, name = tempfile.mkstemp(prefix=".sessions-", dir=self.folder)
                try:
                    with os.fdopen(fd, "w") as stream:
                        stream.write(data + "\n"); stream.flush(); os.fsync(stream.fileno())
                    os.replace(name, self.path)
                finally:
                    if os.path.exists(name): os.unlink(name)
            return result
        finally:
            os.close(lock)

    def begin(self, profile, active, fingerprint):
        def change(records):
            existing = next((r for r in reversed(records) if r["profile"] == profile and not r["ended_at"]), None)
            if active and existing:
                return existing["id"]
            if existing:
                existing["ended_at"] = now().isoformat()
                existing["exit_method"] = "observed_stopped" if existing["steam_seen_at"] or existing["game_seen_at"] else "not_observed"
            record = {"id": uuid.uuid4().hex, "profile": profile, "requested_at": now().isoformat(),
                      "config_sha256": fingerprint, "cold_start": not active,
                      "steam_seen_at": None, "game_seen_at": None, "ended_at": None, "exit_method": None,
                      "command_ms": None, "steam_after_ms": None, "game_after_ms": None,
                      "user_steam": False, "user_hall": False, "matches": 0, "confirmed_minutes": 0,
                      "unmeasured_matches": 0, "audio": "unknown", "input": "unknown",
                      "startup_problem": False, "disconnect": False, "action_error": None, "feedback_ids": []}
            records.append(record)
            return record["id"]
        return self.transaction(change)

    def observe(self, profiles):
        def change(records):
            current = now()
            for item in profiles:
                record = next((r for r in reversed(records) if r["profile"] == item["id"] and not r["ended_at"]), None)
                if not record: continue
                elapsed = max(0, int((current - timestamp(record["requested_at"])).total_seconds() * 1000))
                for kind in ("steam", "game"):
                    if item[kind + "_pids"] and record[kind + "_seen_at"] is None:
                        record[kind + "_seen_at"] = current.isoformat()
                        record[kind + "_after_ms"] = elapsed
                active = item["launch_pending"] or any(item[k] for k in ("game_pids", "steam_pids", "server_pids", "helper_pids"))
                seen = record["steam_seen_at"] or record["game_seen_at"]
                if not active and (seen or elapsed >= 120000):
                    record["ended_at"] = current.isoformat()
                    record["exit_method"] = "observed_stopped" if seen else "not_observed"
            # Return a bounded allowlisted view, with no local deduplication details.
            return [{k: v for k, v in r.items() if k != "feedback_ids"} for r in reversed(records[-100:])]
        return self.transaction(change)

    def finish_action(self, profile, milliseconds, exit_method=None, error=None):
        def change(records):
            record = next((r for r in reversed(records) if r["profile"] == profile), None)
            if not record: return
            if exit_method:
                # An idle retry must not rewrite the outcome of a completed session.
                if record["ended_at"] and (record["exit_method"] != "observed_stopped" or exit_method == "already_stopped"):
                    return
                record["exit_method"] = exit_method
                record["ended_at"] = now().isoformat()
            elif not error and record["command_ms"] is None:
                record["command_ms"] = milliseconds
            if error: record["action_error"] = error
        self.transaction(change)

    def report(self, session_id, profile, observation, event_id, minutes=None, audio=None, input_state=None):
        if observation not in OBSERVATIONS or not valid_id(session_id) or not valid_id(event_id):
            raise ValueError("Invalid observation")
        if minutes is not None and (observation != "match" or type(minutes) is not int or not 1 <= minutes <= 240):
            raise ValueError("Invalid duration")
        for value in (audio, input_state):
            if value is not None and (observation != "match" or value not in ("unknown", "ok", "problem")):
                raise ValueError("Invalid match feedback")
        def change(records):
            record = next((r for r in records if r["id"] == session_id and r["profile"] == profile), None)
            if not record: raise ValueError("Unknown session")
            if event_id in record["feedback_ids"]: return
            if observation in ("hall", "match", "audio_ok", "audio_problem", "input_ok", "input_problem") and not record["game_seen_at"]:
                raise ValueError("No observed game session")
            if observation == "steam_usable" and not record["steam_seen_at"]:
                raise ValueError("No observed Steam session")
            if observation == "steam_usable": record["user_steam"] = True
            elif observation == "hall": record["user_hall"] = True
            elif observation == "match":
                record["matches"] += 1
                record["confirmed_minutes"] += minutes or 0
                record["unmeasured_matches"] += int(minutes is None)
                if audio and audio != "unknown": record["audio"] = audio
                if input_state and input_state != "unknown": record["input"] = input_state
            elif observation.startswith(("audio_", "input_")):
                key, value = observation.split("_", 1); record[key] = value
            else: record[observation] = True
            record["feedback_ids"].append(event_id)
        self.transaction(change)
