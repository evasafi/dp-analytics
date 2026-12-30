import threading
from contextlib import contextmanager

from sqlalchemy import text

from app.db import engine

WINDOW_MINUTES = 5
MAX_PER_USER = 5
MAX_PER_IP = 20


def is_locked(username: str, ip: str) -> bool:
    with engine.connect() as c:
        u = c.execute(
            text("SELECT count(*) FROM login_failures WHERE username = :u "
                 "AND ts > now() - make_interval(mins => :m)"),
            {"u": username, "m": WINDOW_MINUTES},
        ).scalar_one()
        i = c.execute(
            text("SELECT count(*) FROM login_failures WHERE ip = :ip "
                 "AND ts > now() - make_interval(mins => :m)"),
            {"ip": ip, "m": WINDOW_MINUTES},
        ).scalar_one()
    return u >= MAX_PER_USER or i >= MAX_PER_IP


def record_failure(username: str, ip: str) -> None:
    with engine.begin() as c:
        c.execute(
            text("INSERT INTO login_failures (username, ip) VALUES (:u, :ip)"),
            {"u": username[:100], "ip": ip},
        )

_STRIPES = 64
_locks = [threading.Lock() for _ in range(_STRIPES)]


@contextmanager
def attempt_guard(username: str, ip: str):
    """Make attempts for one username, and for one address, wait for each other.

    Without this, guesses that arrive together all pass the check before any of them is recorded, so the limit
    of 5 means nothing for a burst. Within one server process this closes that gap. Across processes it does
    not. Waiting here holds no database connection. The two locks are always taken in the same order."""
    ids = sorted({hash(("u", username)) % _STRIPES, hash(("i", ip)) % _STRIPES})
    for i in ids:
        _locks[i].acquire()
    try:
        yield
    finally:
        for i in reversed(ids):
            _locks[i].release()


REGISTER_KEY = "__register__"
MAX_REGISTRATIONS_PER_HOUR = 5


def registration_blocked(ip: str) -> bool:
    with engine.connect() as c:
        n = c.execute(
            text("SELECT count(*) FROM login_failures WHERE username = :k AND ip = :ip "
                 "AND ts > now() - make_interval(hours => 1)"),
            {"k": REGISTER_KEY, "ip": ip},
        ).scalar_one()
    return n >= MAX_REGISTRATIONS_PER_HOUR


def record_registration(ip: str) -> None:
    record_failure(REGISTER_KEY, ip)
