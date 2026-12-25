"""Database engine and the per-request session."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import settings

REQUESTS_AT_ONCE = 30  # fewer than the 40 threads that FastAPI runs requests on

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_recycle=300,
    max_overflow=REQUESTS_AT_ONCE,  # on top of the usual 5, which leaves some for maintenance
)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


def get_db() -> Iterator[Session]:
    """One session per request, so each request is one transaction."""
    with SessionLocal() as db:
        yield db
