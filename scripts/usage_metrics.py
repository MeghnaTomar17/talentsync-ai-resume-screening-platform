"""Print privacy-preserving, owner-run aggregate TalentSync usage counts.

Run only on the private API host with its server-side environment configured:
    python -m scripts.usage_metrics --active-days 30

This is a local operator utility, not an HTTP endpoint. It prints counts only.
Audit-derived event totals cover at most AUDIT_RETENTION_DAYS (normally 365).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.db.models import AuditEvent, User
from backend.db.session import SessionLocal


TEST_DOMAINS = {"example.com", "example.net", "example.org", "test", "invalid"}
REQUEST_LINE = re.compile(r"request id=[^ ]+ method=[A-Z]+ path=([^ ]+) status=(\d{3}) ")


def _excluded_emails() -> set[str]:
    return {
        email.strip().casefold()
        for email in os.getenv("TALENTSYNC_METRICS_EXCLUDE_EMAILS", "").split(",")
        if email.strip()
    }


def _is_test_email(email: str) -> bool:
    domain = email.rpartition("@")[2].casefold()
    return domain in TEST_DOMAINS or domain.endswith((".test", ".invalid"))


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _request_log_counts(log_dir: Path, log_file: str) -> dict[str, Any]:
    paths = sorted(log_dir.glob(f"{log_file}*")) if log_dir.exists() else []
    counts: Counter[str] = Counter()
    seen_files = 0
    for path in paths:
        if not path.is_file():
            continue
        try:
            with path.open("r", encoding="utf-8", errors="replace") as handle:
                seen_files += 1
                for line in handle:
                    match = REQUEST_LINE.search(line)
                    if not match or match.group(1).split("?", 1)[0] in {"/health", "/ready"}:
                        continue
                    status = int(match.group(2))
                    counts["success_2xx" if 200 <= status < 300 else "client_error_4xx" if 400 <= status < 500 else "server_error_5xx" if status >= 500 else "other"] += 1
        except OSError:
            continue
    return {
        "available": seen_files > 0,
        "retained_log_files_read": seen_files,
        "success_2xx": counts["success_2xx"],
        "client_error_4xx": counts["client_error_4xx"],
        "server_error_5xx": counts["server_error_5xx"],
        "other": counts["other"],
        "limitation": "Operational request totals only; user identity and test-account attribution are not logged, so these are not adoption metrics.",
    }


def collect_usage_metrics(db: Session, *, active_days: int = 30, now: datetime | None = None,
                          excluded_emails: set[str] | None = None, log_dir: Path | None = None,
                          log_file: str | None = None,
                          confirm_exclusions_complete: bool = False) -> dict[str, Any]:
    if active_days < 1:
        raise ValueError("active_days must be at least 1")
    now = now or datetime.now(timezone.utc)
    exclusions = {email.casefold() for email in (excluded_emails or set())}
    users = db.query(User).all()
    eligible = {
        user.id: user for user in users
        if user.email.casefold() not in exclusions and not _is_test_email(user.email)
    }
    window_days = max(1, settings.audit_retention_days)
    audit_cutoff = now - timedelta(days=window_days)
    events = db.query(AuditEvent).filter(AuditEvent.created_at >= audit_cutoff).all()
    event_rows = [event for event in events if event.actor_id in eligible]
    active_cutoff = now - timedelta(days=active_days)
    active = {
        event.actor_id for event in event_rows
        if event.action == "login" and eligible[event.actor_id].status == "active"
        and _as_utc(event.created_at) >= active_cutoff
    }

    candidate_events = [event for event in event_rows if eligible[event.actor_id].role == "candidate"]
    recruiter_events = [event for event in event_rows if eligible[event.actor_id].role == "recruiter"]
    uploads = sum(event.action in {"resume_uploaded", "resume_version_uploaded"} for event in candidate_events)
    analyses = sum(event.action == "analysis_created" for event in candidate_events)
    jobs = sum(event.action == "job_created" for event in recruiter_events)
    screened = sum(
        int((event.details or {}).get("parsed", 0) or 0)
        for event in recruiter_events if event.action == "screening_batch_uploaded"
    ) + sum(
        (event.details or {}).get("status") == "parsed"
        for event in recruiter_events if event.action == "screening_candidate_retried"
    )
    coach = sum(
        event.action == "gemini_feedback_requested" and (event.details or {}).get("outcome") == "ok"
        for event in candidate_events
    )
    roadmap = sum(
        event.action == "gemini_roadmap_requested" and (event.details or {}).get("outcome") == "ok"
        for event in candidate_events
    )
    return {
        "as_of_utc": now.astimezone(timezone.utc).isoformat(),
        "adoption_counts_valid": bool(exclusions) and confirm_exclusions_complete,
        "adoption_counts_note": (
            "Operator confirmed the explicit internal-account exclusion list is complete; reserved test domains are also excluded."
            if exclusions and confirm_exclusions_complete else
            "Not validated for adoption reporting: configure TALENTSYNC_METRICS_EXCLUDE_EMAILS with every internal/developer email, verify the list is complete, and rerun with --confirm-internal-exclusions."
        ),
        "excluded_account_count": len(users) - len(eligible),
        "active_window_days": active_days,
        "audit_event_window_days": window_days,
        "current_registered_accounts": {
            "total": len(eligible),
            "candidates": sum(user.role == "candidate" for user in eligible.values()),
            "recruiters": sum(user.role == "recruiter" for user in eligible.values()),
            "limitation": "Current retained accounts only; deleted accounts are not included.",
        },
        "distinct_active_accounts": {
            "total": len(active),
            "candidates": sum(eligible[user_id].role == "candidate" for user_id in active),
            "recruiters": sum(eligible[user_id].role == "recruiter" for user_id in active),
            "definition": f"Distinct retained accounts with a successful login audit event in the last {active_days} days.",
        },
        "successful_events_within_audit_window": {
            "candidate_resume_uploads_including_versions": uploads,
            "saved_candidate_analyses": analyses,
            "recruiter_jobs_created": jobs,
            "successfully_screened_resume_files": screened,
            "saved_ai_coach_results": coach,
            "saved_career_roadmaps": roadmap,
        },
        "request_logs": _request_log_counts(log_dir or settings.log_path.parent, log_file or settings.log_file),
        "privacy": "Aggregate counts only; no account identifiers, filenames, resume content, or individual event rows are emitted.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--active-days", type=int, default=30)
    parser.add_argument("--confirm-internal-exclusions", action="store_true",
                        help="confirm TALENTSYNC_METRICS_EXCLUDE_EMAILS covers every internal/developer account")
    args = parser.parse_args()
    try:
        with SessionLocal() as db:
            result = collect_usage_metrics(db, active_days=args.active_days, excluded_emails=_excluded_emails(),
                                           confirm_exclusions_complete=args.confirm_internal_exclusions)
    except Exception as exc:
        print(f"Usage metrics unavailable ({type(exc).__name__}); no database details were printed.", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
