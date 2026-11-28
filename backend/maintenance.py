"""
Operational maintenance: retention purge, storage consistency, backup and restore.

Run from the repository root with the virtual environment active:

    python -m backend.maintenance purge [--dry-run]
    python -m backend.maintenance check-storage [--delete-orphans]
    python -m backend.maintenance backup [--out backups]
    python -m backend.maintenance restore backups/talentsync-YYYYMMDD-HHMMSS --yes

Backup and restore call PostgreSQL's pg_dump / pg_restore (installed with
PostgreSQL). If they are not on PATH, set PG_BIN to their folder, e.g.
C:\\Program Files\\PostgreSQL\\16\\bin. The database password is passed in
the environment (PGPASSWORD), never on the command line.

A backup folder contains personal data (resume files and text): keep it as
private as the database itself, and delete old backups (docs/OPERATIONS.md).
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

from sqlalchemy import delete, or_, select, text
from sqlalchemy.engine import make_url

from backend.core.config import settings
from backend.db.models import AuditEvent, ResumeVersion, ScreeningCandidate, UserSession
from backend.db.session import SessionLocal, engine
from backend.storage import LocalFileStorage

ROOT = Path(__file__).resolve().parent.parent


# ------------------------------------------------------------------
# Retention
# ------------------------------------------------------------------

def purge(dry_run: bool = False, now: Optional[datetime] = None) -> Dict[str, int]:
    """
    Delete sessions that ended (expired or signed out) more than
    SESSION_RETENTION_DAYS ago and audit events older than
    AUDIT_RETENTION_DAYS. User data (resumes, analyses, jobs, consent
    records) is kept until the user deletes it or the account.
    """
    now = now or datetime.now(timezone.utc)
    session_cutoff = now - timedelta(days=settings.session_retention_days)
    audit_cutoff = now - timedelta(days=settings.audit_retention_days)
    session_filter = or_(UserSession.expires_at < session_cutoff, UserSession.revoked_at < session_cutoff)
    audit_filter = AuditEvent.created_at < audit_cutoff
    with SessionLocal() as db:
        counts = {
            "sessions": len(db.scalars(select(UserSession.id).where(session_filter)).all()),
            "audit_events": len(db.scalars(select(AuditEvent.id).where(audit_filter)).all()),
        }
        if not dry_run:
            db.execute(delete(UserSession).where(session_filter))
            db.execute(delete(AuditEvent).where(audit_filter))
            db.commit()
    return counts


# ------------------------------------------------------------------
# Storage consistency
# ------------------------------------------------------------------

def _referenced_keys(db) -> set:
    keys = set(db.scalars(select(ResumeVersion.storage_key)))
    keys |= {k for k in db.scalars(select(ScreeningCandidate.storage_key)) if k}
    return keys


def check_storage(delete_orphans: bool = False, storage: Optional[LocalFileStorage] = None) -> Dict[str, List[str]]:
    """
    Compare stored files with the database.

    - missing: referenced by the database but not on disk (restore needed);
    - orphans: on disk but not referenced (e.g. left by a crash between
      saving a file and committing its row). Orphans are personal data
      with no owner-visible record, so --delete-orphans removes them.
    """
    storage = storage or LocalFileStorage()
    on_disk = {p.name for p in storage.root.glob("*/*.pdf")} if storage.root.exists() else set()
    with SessionLocal() as db:
        referenced = _referenced_keys(db)
    missing = sorted(k for k in referenced if not storage.exists(k))
    orphans = sorted(on_disk - referenced)
    if delete_orphans:
        for key in orphans:
            storage.delete(key)
    return {"missing": missing, "orphans": orphans}


# ------------------------------------------------------------------
# Backup and restore (PostgreSQL)
# ------------------------------------------------------------------

def _pg_tool(name: str) -> str:
    folder = os.environ.get("PG_BIN")
    exe = name + (".exe" if os.name == "nt" else "")
    if folder:
        candidate = Path(folder) / exe
        if candidate.exists():
            return str(candidate)
    found = shutil.which(name)
    if not found:
        raise SystemExit(f"{name} was not found. Add PostgreSQL's bin folder to PATH or set PG_BIN.")
    return found


def _pg_env() -> Dict[str, str]:
    """libpq environment for DATABASE_URL (password not on the command line)."""
    url = make_url(settings.database_url)
    if not url.drivername.startswith("postgresql"):
        raise SystemExit("Backup and restore need DATABASE_URL to point to PostgreSQL.")
    env = dict(os.environ)
    host = url.host or url.query.get("host")
    if isinstance(host, tuple):
        host = host[0]
    for key, value in {"PGHOST": host, "PGPORT": url.port, "PGUSER": url.username,
                       "PGPASSWORD": url.password, "PGDATABASE": url.database}.items():
        if value is not None:
            env[key] = str(value)
    return env


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _row_counts() -> Dict[str, int]:
    tables = ["users", "resumes", "resume_versions", "analyses", "consent_records",
              "jobs", "screening_candidates", "audit_events"]
    with engine.connect() as connection:
        return {t: connection.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar() for t in tables}


def _revision() -> Optional[str]:
    with engine.connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar()


def backup(out_dir: str = "backups") -> Path:
    """Write database.dump (pg_dump custom format), storage.zip and manifest.json."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    target = Path(out_dir) / f"talentsync-{stamp}"
    target.mkdir(parents=True, exist_ok=False)
    dump = target / "database.dump"
    subprocess.run([_pg_tool("pg_dump"), "--format=custom", "--no-owner", "--file", str(dump)],
                   env=_pg_env(), check=True)

    storage = LocalFileStorage()
    archive = target / "storage.zip"
    file_count = 0
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if storage.root.exists():
            for path in sorted(storage.root.glob("*/*.pdf")):
                zf.write(path, arcname=f"{path.parent.name}/{path.name}")
                file_count += 1

    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "app_version": settings.app_version,
        "alembic_revision": _revision(),
        "row_counts": _row_counts(),
        "stored_files": file_count,
        "database_dump_sha256": _sha256(dump),
        "storage_zip_sha256": _sha256(archive),
    }
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return target


def restore(backup_dir: str) -> Dict:
    """
    Restore a backup made by `backup` into DATABASE_URL and STORAGE_DIR.

    Existing tables are replaced (pg_restore --clean). Stored files from the
    backup are written back; files not in the backup are left in place
    (run check-storage afterwards). Checksums are verified first.
    """
    source = Path(backup_dir)
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    dump, archive = source / "database.dump", source / "storage.zip"
    if _sha256(dump) != manifest["database_dump_sha256"] or _sha256(archive) != manifest["storage_zip_sha256"]:
        raise SystemExit("Checksum mismatch: the backup is incomplete or was changed. Nothing was restored.")

    subprocess.run([_pg_tool("pg_restore"), "--clean", "--if-exists", "--no-owner", "--single-transaction",
                    "--dbname", _pg_env()["PGDATABASE"], str(dump)], env=_pg_env(), check=True)

    storage = LocalFileStorage()
    with zipfile.ZipFile(archive) as zf:
        for name in zf.namelist():
            key = name.split("/")[-1]
            path = storage._path(key)  # validates the key: no path traversal from the archive
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(zf.read(name))

    restored = {"alembic_revision": _revision(), "row_counts": _row_counts()}
    restored["matches_manifest"] = (restored["row_counts"] == manifest["row_counts"]
                                    and restored["alembic_revision"] == manifest["alembic_revision"])
    return restored


# ------------------------------------------------------------------
# Command line
# ------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.maintenance", description=__doc__.split("\n")[1])
    sub = parser.add_subparsers(dest="command", required=True)
    p_purge = sub.add_parser("purge", help="delete ended sessions and old audit events")
    p_purge.add_argument("--dry-run", action="store_true")
    p_check = sub.add_parser("check-storage", help="compare stored files with the database")
    p_check.add_argument("--delete-orphans", action="store_true")
    p_backup = sub.add_parser("backup", help="back up the database and stored files")
    p_backup.add_argument("--out", default="backups")
    p_restore = sub.add_parser("restore", help="restore a backup (replaces the database contents)")
    p_restore.add_argument("backup_dir")
    p_restore.add_argument("--yes", action="store_true", help="confirm that the database contents are replaced")
    args = parser.parse_args(argv)

    if args.command == "purge":
        print(json.dumps({"dry_run": args.dry_run, "deleted" if not args.dry_run else "would_delete": purge(args.dry_run)}))
    elif args.command == "check-storage":
        result = check_storage(args.delete_orphans)
        print(json.dumps({"missing": len(result["missing"]), "orphans": len(result["orphans"]),
                          "orphans_deleted": args.delete_orphans}))
        return 1 if result["missing"] else 0
    elif args.command == "backup":
        print(f"Backup written to {backup(args.out)}")
    elif args.command == "restore":
        if not args.yes:
            print("Restore replaces the current database contents. Run again with --yes to continue.")
            return 2
        result = restore(args.backup_dir)
        print(json.dumps(result, indent=2))
        return 0 if result["matches_manifest"] else 1
    return 0


if __name__ == "__main__":
    from sqlalchemy.exc import OperationalError, ProgrammingError
    try:
        sys.exit(main())
    except ProgrammingError:
        sys.exit("The database has no TalentSync tables yet. Run: alembic upgrade head")
    except OperationalError as exc:
        sys.exit(f"Cannot connect to the database ({type(exc.orig).__name__}). Check DATABASE_URL and that PostgreSQL is running.")
    except subprocess.CalledProcessError as exc:
        sys.exit(f"{Path(exc.cmd[0]).name} failed with exit code {exc.returncode}; see its message above.")
