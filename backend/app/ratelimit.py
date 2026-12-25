"""Limits on how often the same visitor, or the same account, can try something."""

import ipaddress
import time
from datetime import timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from .models import RateLimit, utcnow


def client_ip(request: Request) -> str:
    """Behind a proxy this needs FORWARDED_ALLOW_IPS, or everyone shares the proxy's address.

    An IPv6 connection comes with a whole block of addresses, so the block counts as one visitor.
    """
    host = request.client.host if request.client else "unknown"
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host
    if address.version == 4 or address.ipv4_mapped:
        return host
    return str(ipaddress.ip_network((address.packed, 64), strict=False))


def limit(db: Session, action: str, who: str, *, tries: int, minutes: int) -> None:
    """Count one try, and refuse with a 429 once there have been too many in this window.

    Commits at once, so that a request that fails afterwards still counts.
    """
    seconds = minutes * 60
    window = int(time.time()) // seconds
    insert = postgresql.insert if db.get_bind().dialect.name == "postgresql" else sqlite.insert
    statement = (
        insert(RateLimit)
        .values(
            key=f"{action}:{window}:{who}"[:200],
            count=1,
            expires_at=utcnow() + timedelta(seconds=seconds),
        )
        .on_conflict_do_update(index_elements=["key"], set_={"count": RateLimit.count + 1})
        .returning(RateLimit.count)
    )
    count = db.scalar(statement) or 0
    db.commit()
    if count > tries:
        wait = seconds - int(time.time()) % seconds
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many tries. Please wait a few minutes and try again.",
            headers={"Retry-After": str(wait)},
        )
