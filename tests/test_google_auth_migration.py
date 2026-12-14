"""Migration compatibility coverage against an isolated SQLite or PostgreSQL database."""

from datetime import datetime, timedelta, timezone
import os
import uuid

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _migration_url(tmp_path):
    """Use a separately-created disposable PostgreSQL database in CI."""
    configured = os.environ.get("TEST_DATABASE_URL", "")
    if not configured.startswith(("postgresql://", "postgresql+psycopg://")):
        return f"sqlite:///{tmp_path / 'legacy-to-google.db'}", None

    service_url = make_url(configured)
    database_name = f"talentsync_google_migration_{uuid.uuid4().hex}"
    admin_url = service_url.set(database="postgres")
    admin_engine = create_engine(admin_url)
    with admin_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.exec_driver_sql(f'CREATE DATABASE "{database_name}"')
    return service_url.set(database=database_name).render_as_string(hide_password=False), (admin_engine, database_name)


def test_google_auth_migration_preserves_existing_users_and_sessions(tmp_path):
    url, disposable_postgres = _migration_url(tmp_path)
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.attributes["url"] = url
    engine = create_engine(url)
    try:
        command.upgrade(config, "0004")
        now = datetime.now(timezone.utc)
        with engine.begin() as connection:
            connection.execute(text(
                "INSERT INTO users (id,email,password_hash,role,display_name,status,created_at,updated_at) "
                "VALUES ('legacy-user','legacy@example.test','$argon2id$old','candidate','Legacy','active',:now,:now)"
            ), {"now": now})
            connection.execute(text(
                "INSERT INTO user_sessions (id,token_hash,user_id,created_at,expires_at) "
                "VALUES ('legacy-session',:token,'legacy-user',:now,:expires)"
            ), {"token": "a" * 64, "now": now, "expires": now + timedelta(hours=1)})

        command.upgrade(config, "head")
        with engine.connect() as connection:
            user = connection.execute(text(
                "SELECT email,password_hash,role FROM users WHERE id='legacy-user'"
            )).one()
            session = connection.execute(text(
                "SELECT auth_method FROM user_sessions WHERE id='legacy-session'"
            )).one()
            migration = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        columns = {column["name"]: column for column in inspect(engine).get_columns("users")}
        tables = set(inspect(engine).get_table_names())

        assert tuple(user) == ("legacy@example.test", "$argon2id$old", "candidate")
        assert session.auth_method == "password"
        assert migration == "0005"
        assert columns["password_hash"]["nullable"] is True
        assert "google_identities" in tables and "google_oauth_pending" in tables
    finally:
        engine.dispose()
        if disposable_postgres is not None:
            admin_engine, database_name = disposable_postgres
            with admin_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
                connection.execute(text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname=:database_name AND pid <> pg_backend_pid()"
                ), {"database_name": database_name})
                connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{database_name}"')
            admin_engine.dispose()
