"""Jobs nobody waits for: expired reservations, refunds, emails and old records.

The API runs these in a background thread. To run them once by hand, for example from a scheduler:
    python -m app.maintenance
Several copies can run at the same time.
"""

import logging
import threading
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session, sessionmaker

from . import emails, ordering, storage
from .database import SessionLocal
from .models import Email, EmailStatus, LoginSession, PasswordReset, RateLimit, utcnow

log = logging.getLogger(__name__)

INTERVAL_SECONDS = 15
RUNS_PER_HOUR = 3600 // INTERVAL_SECONDS
KEEP_EMAILS = timedelta(days=30)


def delete_old_records(db: Session) -> None:
    for model in (LoginSession, PasswordReset, RateLimit):
        db.execute(delete(model).where(model.expires_at < utcnow()))
    db.execute(
        delete(Email).where(
            Email.status.in_((EmailStatus.SENT, EmailStatus.LOGGED)),
            Email.created_at < utcnow() - KEEP_EMAILS,
        )
    )
    db.commit()


def run_once(sessions: sessionmaker[Session] = SessionLocal, *, hourly: bool = True) -> None:
    """Do everything that is due. One job failing doesn't stop the others."""
    jobs: list[Callable[[Session], object]] = [
        ordering.release_expired,
        ordering.send_refunds,
        emails.send_queued,
    ]
    if hourly:
        jobs += [delete_old_records, storage.delete_unused_images]
    for job in jobs:
        try:
            with sessions() as db:
                job(db)
        except Exception:
            log.exception("A maintenance job failed")


def run_forever(stop: threading.Event) -> None:
    runs = 0
    while not stop.is_set():
        run_once(hourly=runs % RUNS_PER_HOUR == 0)
        runs += 1
        stop.wait(INTERVAL_SECONDS)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_once()
