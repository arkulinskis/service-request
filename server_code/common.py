"""Shared server helpers: time, permissions, input cleaning, rate limits, app settings.

Every other server module imports this as `from . import common as C`.
Rules every callable follows:
  - check who is calling (C.me() / C.require_user() / C.require_admin()) before touching data
  - return JSON-friendly values only (dicts, lists, str, numbers, bools, None); dates via C.iso()
  - expected problems return C.fail("Message the user can read"); the page shows it
"""
import contextlib
import datetime as dt
import functools
import re
import threading

import anvil.server
import anvil.users
from anvil.tables import app_tables
import anvil.tables as tables


def now():
    return dt.datetime.now(dt.timezone.utc)


def iso(v):
    """date/datetime -> ISO string (datetimes in UTC), anything else unchanged."""
    if isinstance(v, dt.datetime):
        if v.tzinfo is None:
            v = v.replace(tzinfo=dt.timezone.utc)
        return v.astimezone(dt.timezone.utc).isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    return v


def fail(message):
    return {"ok": False, "error": message}


def ok(**data):
    data["ok"] = True
    return data


def text(value, limit=200, multiline=False):
    """Clean user text: str, trimmed, length-capped; single-line unless multiline."""
    s = "" if value is None else str(value)
    s = s.replace("\r\n", "\n").strip()
    if not multiline:
        s = re.sub(r"\s+", " ", s)
    else:
        s = re.sub(r"\n{3,}", "\n\n", s)
    return s[:limit]


_act = threading.local()


@contextlib.contextmanager
def acting_for(parent, child):
    """A family helper (child) does something in the parent's name (Family.family_do). While this is on, me() is the
    parent, the job's story says who acted, and nobody is an admin."""
    before = getattr(_act, "who", None)
    _act.who = (parent, child)
    try:
        yield
    finally:
        _act.who = before


def actor():
    """The family helper behind this call, or None when people act for themselves."""
    who = getattr(_act, "who", None)
    return who[1] if who else None


def me():
    who = getattr(_act, "who", None)
    return who[0] if who else anvil.users.get_user()


def require_user():
    u = me()
    if u is None:
        raise anvil.server.PermissionDenied("Please sign in first.")
    return u


def is_admin(user):
    return bool(user is not None and user["is_admin"] and actor() is None)


def require_admin():
    u = require_user()
    if not is_admin(u):
        raise anvil.server.PermissionDenied("Only admins can do that.")
    return u


def name_of(user):
    """For the person themselves and for admins. What other people see is public_name()."""
    if user is None:
        return "Someone"
    return user["display_name"] or (user["email"] or "Someone").split("@")[0].capitalize()


def row_by_id(table, row_id):
    """get_by_id that returns None for a missing or malformed id (ids come from the browser)."""
    if not isinstance(row_id, str) or not row_id:
        return None
    try:
        return table.get_by_id(row_id)
    except tables.TransactionConflict:
        raise  # Anvil runs the whole save again; swallowing it would lose one of two simultaneous saves
    except Exception:
        return None


NOT_READY = "This part isn't switched on yet. Please try again later."


def feature(*names):
    """@C.feature("seasons", "visits"): the tables a function needs. Until the site owner accepts the new database
    schema in Anvil they don't exist, and the page gets a sentence instead of an error."""
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            for n in names:
                if getattr(app_tables, n, None) is None:
                    return fail(NOT_READY)
            return fn(*args, **kwargs)
        return inner
    return wrap


def extra(b):
    """A bounty's small extras (first offer to the circle, "on behalf of", which family helper posted it)."""
    try:
        return dict(b["extra"] or {})
    except tables.TransactionConflict:
        raise
    except Exception:  # the column isn't there until the schema is accepted
        return {}


def set_extra(b, **changes):
    x = extra(b)
    x.update(changes)
    try:
        b["extra"] = {k: v for k, v in x.items() if v is not None}
        return True
    except tables.TransactionConflict:
        raise
    except Exception as e:
        print("set_extra failed: %r" % (e,))
        return False


def rate_limited(key, limit, seconds):
    """True if this browser session already did `key` `limit` times in the last `seconds`."""
    stamp = now()
    store = "rate_" + key
    recent = [t for t in (anvil.server.session.get(store) or [])
              if (stamp - dt.datetime.fromisoformat(t)).total_seconds() < seconds]
    if len(recent) >= limit:
        return True
    getattr(anvil.server, "session")[store] = recent + [stamp.isoformat()]
    return False


def _setting(key):
    """The first row for this key: two first visitors at the same second may both have added one."""
    rows = list(app_tables.app_settings.search(key=key)[:1])
    return rows[0] if rows else None


def get_setting(key, default=None):
    row = _setting(key)
    return default if row is None else row["value"]


def set_setting(key, value):
    row = _setting(key)
    if row is None:
        app_tables.app_settings.add_row(key=key, value=value)
    else:
        row["value"] = value


# ---------------------------------------------------------------------------------- Service Request helpers
import math  # noqa: E402
import secrets  # noqa: E402

_ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"


def token(n=10):
    """A random, URL-safe key (photos)."""
    return "".join(secrets.choice(_ALPHABET) for _ in range(n))


def public_name(user):
    """First name + last initial ("Maya C."): what other people see. Full names stay private, and a name is never
    made out of an email address: someone who hasn't typed one is "A neighbour"."""
    if user is None:
        return "Someone"
    full = (user["display_name"] or "").split()
    if not full or "@" in full[0]:
        return "A neighbour"
    return full[0] if len(full) == 1 else "%s %s." % (full[0], full[-1][0].upper())


def km(lat1, lng1, lat2, lng2):
    """Distance in km between two points (haversine)."""
    if None in (lat1, lng1, lat2, lng2):
        return None
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(a)))


def number(value, default=None):
    """A finite float from the browser, or default."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    return v if math.isfinite(v) else default


def money(v):
    v = round(float(v or 0), 2)
    return ("$%d" % v) if v == int(v) else ("$%.2f" % v)
