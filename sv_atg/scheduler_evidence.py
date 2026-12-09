"""Offline verification of independently collected scheduler and durable evidence.

No network, scheduler mutation, storage writes or delivery. The caller must obtain
the scheduler records and verified private log/readback evidence independently.
This module validates their binding, not the provenance of arbitrary dictionaries.
"""
import re
from datetime import datetime
from .host_bridge import receipt_sequence


def _instant(value):
    if not isinstance(value, str):
        raise ValueError("timestamp is not a string")
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.utcoffset() is None:
        raise ValueError("timezone required")
    return dt


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def _hex(value, length):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{%d}" % length, value) is not None


def _positive_int(value):
    return type(value) is int and value > 0


def _zero(value):
    return type(value) is int and value == 0


def validate_binding(receipt: dict, last_run: dict, latest_result: dict, persisted: dict) -> bool:
    """Fail closed unless all four independently sourced records agree."""
    try:
        if not all(isinstance(x, dict) for x in (receipt, last_run, latest_result, persisted)):
            return False
        r, s, q, p = receipt, last_run, latest_result, persisted
        for key in ("task_id", "scheduled_run_id", "run_id", "log_id"):
            if not _nonempty(r[key]):
                return False
        if r["trigger"] != "scheduled" or s["recorded_status"] != "completed" or q.get("is_failure_message") is not False:
            return False
        if not (r["scheduled_run_id"] == s["id"] == q["run_id"]):
            return False
        chat = r["chat_ref"]
        if not isinstance(chat, dict) or not _nonempty(chat.get("type")) or not _nonempty(chat.get("id")):
            return False
        if chat != s["chat_ref"] or chat != q["chat_ref"]:
            return False
        slot = _instant(r["scheduled_for"])
        if slot != _instant(s["scheduled_for"]) or slot != _instant(q["scheduled_for"]):
            return False
        start, end = _instant(s["started_at"]), _instant(s["completed_at"])
        # Bind evidence to the actual interval, not the nominal scheduler slot.
        if not start <= end or end != _instant(q["completed_at"]):
            return False
        cs, ce, ss, se = (_instant(r[k]) for k in ("capture_start", "capture_end", "shadow_started_at", "shadow_finished_at"))
        if not start <= cs <= ce <= ss <= se <= end:
            return False
        if not _hex(r["code_sha"], 40) or not _hex(r["state_sha256"], 64):
            return False
        if not _positive_int(r["store_revision"]) or not _positive_int(r["source_attempts"]) or not _positive_int(p["summary_revision"]):
            return False
        if r["coverage"] not in ("PARTIAL", "DEGRADED", "VERIFIED_RECENT") or r["coverage"] != p["coverage"]:
            return False
        if r["persistence"] != "SAVED" or r["dry_run"] is not True or r["durable_readback"] is not True:
            return False
        if not all(p[k] is True for k in ("summary_readback", "durable_readback", "restore_verified", "source_log_verified", "dry_run")):
            return False
        for record in (r, p):
            if not _zero(record["production_sends"]) or not _zero(record["cost_additional"]):
                return False
        for k in ("task_id", "run_id", "code_sha", "log_id", "store_revision", "state_sha256", "source_attempts"):
            if r[k] != p[k] or type(r[k]) is not type(p[k]):
                return False
        for k in ("capture_start", "capture_end", "shadow_started_at", "shadow_finished_at"):
            if _instant(r[k]) != _instant(p[k]):
                return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


def certify_sequence(rows: list[dict], task_id: str, code_sha: str) -> bool:
    """Validate three chronological hourly bindings, then use the existing gate."""
    if not isinstance(rows, list) or len(rows) != 3 or not _nonempty(task_id) or not _hex(code_sha, 40):
        return False
    try:
        if not all(validate_binding(row["receipt"], row["last_run"], row["latest_result"], row["persisted"]) for row in rows):
            return False
        receipts = [dict(row["receipt"]) for row in rows]
        # Existing-chat scheduler mode intentionally reuses the same chat_ref.
        if len({r["log_id"] for r in receipts}) != 3:
            return False
        if not all(a["persisted"]["summary_revision"] < b["persisted"]["summary_revision"] for a, b in zip(rows, rows[1:])):
            return False
        return receipt_sequence(receipts, task_id, code_sha)
    except (KeyError, TypeError, ValueError, OverflowError):
        return False

