"""Offline policy gate for the external CI pilot; no network or credentials.

Inputs must be obtained by a trusted controller from the repository API and
the actual external execution. A receipt is not a signature or proof by itself.
"""
import re

REPO = "menezesx2k26-byte/career-monitor-concursos"
CONTEXT = "ci/external-composio-tests"


def _allowed(repo, head_repo, sha):
    return repo == head_repo == REPO and isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{40}", sha) is not None


def plan_run(repo, head_repo, sha, statuses):
    """Statuses must be for this exact SHA, in newest-first API order."""
    if not _allowed(repo, head_repo, sha) or not isinstance(statuses, list):
        return "REJECT"
    for entry in statuses:
        if not isinstance(entry, dict) or not isinstance(entry.get("context"), str) or entry.get("state") not in ("success", "pending", "failure", "error"):
            return "REJECT"
    for entry in statuses:
        if entry["context"] == CONTEXT:
            return {"success": "SKIP_SUCCESS", "pending": "HOLD_PENDING", "failure": "RUN", "error": "RUN"}[entry["state"]]
    return "RUN"


def status_from_receipt(receipt, repo, sha):
    """Return error rather than success on missing or inconsistent evidence."""
    if not _allowed(repo, repo, sha) or not isinstance(receipt, dict):
        return "error"
    try:
        if receipt["repo"] != repo or receipt["sha"] != sha or receipt["source"] != "composio_remote_bash":
            return "error"
        if not isinstance(receipt["log_id"], str) or not receipt["log_id"].strip():
            return "error"
        if receipt["workflows_present"] is not False or receipt["archive_sha_verified"] is not True:
            return "error"
        code = receipt["exit_code"]
        if type(code) is not int or code < 0:
            return "error"
        tests = receipt["tests"]
        if set(tests) != {"python", "node", "self_test"}:
            return "error"
        codes = [tests[k]["exit_code"] for k in ("python", "node", "self_test")]
        if any(type(c) is not int or c < 0 for c in codes):
            return "error"
        if bool(code) != any(codes):
            return "error"
        if code:
            return "failure"
        for k in ("python", "node"):
            n = tests[k]["passed"]
            if type(n) is not int or n <= 0:
                return "error"
        if tests["self_test"]["passed"] is not True:
            return "error"
        return "success"
    except (KeyError, TypeError, AttributeError):
        return "error"
