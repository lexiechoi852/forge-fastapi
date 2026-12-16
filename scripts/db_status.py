"""Read-only summary of the database that DATABASE_URL points at. Prints no secrets.

Development (reads .env):
    uv run python -m scripts.db_status
Production (environment variables from the file win over .env):
    uv run --env-file .env.production python -m scripts.db_status

Run it before any migration on production to confirm which database you are about to change.
"""

import hashlib

from sqlalchemy import Connection, create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

from app.core.config import settings

FORGE_TABLES = [
    "exercise_family",
    "exercise",
    "exercise_load",
    "exercise_muscle",
    "workout",
    "workout_exercise",
    "workout_set",
]

# The built-in catalog in a stable order, so two databases can be compared by one hash.
CATALOG_QUERIES = [
    "SELECT id, name, description, position FROM exercise_family ORDER BY id",
    "SELECT id, name, description, tracking_type, family_id FROM exercise"
    " WHERE user_id IS NULL ORDER BY id",
    "SELECT l.exercise_id, l.load_type, l.position FROM exercise_load l"
    " JOIN exercise e ON e.id = l.exercise_id WHERE e.user_id IS NULL"
    " ORDER BY l.exercise_id, l.load_type",
    "SELECT m.exercise_id, m.muscle, m.role FROM exercise_muscle m"
    " JOIN exercise e ON e.id = m.exercise_id WHERE e.user_id IS NULL"
    " ORDER BY m.exercise_id, m.muscle",
]


def fingerprint(value: str) -> str:
    """A short, one-way label that tells two hosts apart without revealing either."""
    return hashlib.sha256(value.encode()).hexdigest()[:8]


def catalog_hash(connection: Connection) -> str:
    digest = hashlib.sha256()
    for query in CATALOG_QUERIES:
        for row in connection.execute(text(query)):
            digest.update(repr(tuple(row)).encode())
    return digest.hexdigest()[:12]


def main() -> None:
    url = make_url(settings.DATABASE_URL)
    engine = create_engine(url, poolclass=NullPool)
    with engine.connect() as connection:
        # Must be the first statement of the transaction; the database then refuses any write.
        connection.execute(text("SET TRANSACTION READ ONLY"))
        inspector = inspect(connection)
        public_tables = set(inspector.get_table_names())
        has_auth_user = "neon_auth" in inspector.get_schema_names() and "user" in set(
            inspector.get_table_names(schema="neon_auth")
        )
        revision = (
            connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
            if "alembic_version" in public_tables
            else None
        )
        counts = {
            table: connection.execute(text(f'SELECT count(*) FROM "{table}"')).scalar()
            for table in FORGE_TABLES
            if table in public_tables
        }
        catalog = (
            catalog_hash(connection)
            if {"exercise_family", "exercise", "exercise_load", "exercise_muscle"} <= public_tables
            else None
        )
        version = connection.execute(text("SHOW server_version")).scalar()
        connection.rollback()

    print(f"host fingerprint   {fingerprint(url.host or '')}")
    print(f"database           {url.database}")
    print(f"postgres           {version}")
    print(f"neon_auth.user     {'present' if has_auth_user else 'MISSING'}")
    print(f"alembic revision   {revision or 'none'}")
    print(f"forge tables       {len(counts)} of {len(FORGE_TABLES)}")
    for table, count in counts.items():
        print(f"  {table:<18} {count}")
    print(f"catalog hash       {catalog or 'n/a'}")


if __name__ == "__main__":
    main()
