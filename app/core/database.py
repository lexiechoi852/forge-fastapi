from sqlalchemy import Engine
from sqlalchemy.pool import NullPool
from sqlmodel import Session, create_engine

from app.core.config import Settings, settings


def build_engine(settings: Settings) -> Engine:
    if settings.is_production:
        # On a serverless host an instance can be frozen between requests, leaving
        # pooled connections dead. Open one per request instead; Neon's pooled
        # address makes that cheap.
        return create_engine(settings.DATABASE_URL, poolclass=NullPool)
    return create_engine(settings.DATABASE_URL, pool_pre_ping=True)


engine = build_engine(settings)


def get_session():
    with Session(engine) as session:
        yield session
