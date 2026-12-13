from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.db.models import AuditEvent, User
from backend.db.session import Base
from scripts.usage_metrics import collect_usage_metrics


def test_usage_rollup_excludes_test_accounts_and_counts_successful_outcomes(tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    now = datetime(2026, 12, 13, tzinfo=timezone.utc)
    with Session(engine) as db:
        candidate = User(id="candidate", email="candidate@real.invalid-domain", password_hash="x",
                         role="candidate", display_name="Candidate", status="active")
        recruiter = User(id="recruiter", email="recruiter@company.testdomain", password_hash="x",
                         role="recruiter", display_name="Recruiter", status="active")
        smoke = User(id="smoke", email="qa@example.com", password_hash="x",
                     role="candidate", display_name="Smoke", status="active")
        internal = User(id="internal", email="dev@company.testdomain", password_hash="x",
                        role="candidate", display_name="Developer", status="active")
        db.add_all([candidate, recruiter, smoke, internal])
        db.flush()

        def event(actor, action, details=None, days_ago=1):
            db.add(AuditEvent(actor_id=actor, action=action, details=details or {},
                              created_at=now - timedelta(days=days_ago)))

        event("candidate", "login")
        event("recruiter", "login", days_ago=40)
        event("candidate", "resume_uploaded")
        event("candidate", "resume_version_uploaded")
        event("candidate", "analysis_created")
        event("recruiter", "job_created")
        event("recruiter", "screening_batch_uploaded", {"parsed": 3, "failed": 1, "duplicates": 2})
        event("recruiter", "screening_candidate_retried", {"status": "parsed"})
        event("recruiter", "screening_candidate_retried", {"status": "failed"})
        event("candidate", "gemini_feedback_requested", {"outcome": "ok"})
        event("candidate", "gemini_roadmap_requested", {"outcome": "error"})
        event("candidate", "gemini_roadmap_requested", {"outcome": "legacy"})
        event("smoke", "analysis_created")
        event("internal", "analysis_created")
        db.commit()

        result = collect_usage_metrics(
            db, active_days=30, now=now, excluded_emails={"dev@company.testdomain"},
            log_dir=tmp_path, log_file="api.log", confirm_exclusions_complete=True,
        )

    assert result["adoption_counts_valid"] is True
    assert result["excluded_account_count"] == 2
    assert result["current_registered_accounts"] == {
        "total": 2, "candidates": 1, "recruiters": 1,
        "limitation": "Current retained accounts only; deleted accounts are not included.",
    }
    assert result["distinct_active_accounts"]["total"] == 1
    assert result["successful_events_within_audit_window"] == {
        "candidate_resume_uploads_including_versions": 2,
        "saved_candidate_analyses": 1,
        "recruiter_jobs_created": 1,
        "successfully_screened_resume_files": 4,
        "saved_ai_coach_results": 1,
        "saved_career_roadmaps": 0,
    }
    assert "candidate@real.invalid-domain" not in str(result)
    engine.dispose()


def test_usage_report_marks_adoption_unvalidated_without_explicit_internal_exclusions(tmp_path: Path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        result = collect_usage_metrics(db, excluded_emails=set(), log_dir=tmp_path,
                                      confirm_exclusions_complete=True)
    assert result["adoption_counts_valid"] is False
    assert "TALENTSYNC_METRICS_EXCLUDE_EMAILS" in result["adoption_counts_note"]
    engine.dispose()


def test_request_log_rollup_excludes_health_and_reports_only_status_buckets(tmp_path: Path):
    (tmp_path / "api.log").write_text(
        "INFO request id=aaa method=GET path=/health status=200 processing_time=0.01\n"
        "INFO request id=bbb method=POST path=/auth/login status=200 processing_time=0.02\n"
        "INFO request id=ccc method=POST path=/analysis status=422 processing_time=0.03\n"
        "INFO request id=ddd method=GET path=/jobs status=503 processing_time=0.04\n",
        encoding="utf-8",
    )
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        result = collect_usage_metrics(db, excluded_emails=set(), log_dir=tmp_path, log_file="api.log")
    assert result["request_logs"]["available"] is True
    assert result["request_logs"]["success_2xx"] == 1
    assert result["request_logs"]["client_error_4xx"] == 1
    assert result["request_logs"]["server_error_5xx"] == 1
    assert result["request_logs"]["other"] == 0
    engine.dispose()
