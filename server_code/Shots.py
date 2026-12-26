"""Before-and-after photos: the same view twice, for one job or one snow visit.

Only the two people of the job (and a moderator, if one is asked) get them, through links that stop working after two
hours; there is no public address. The browser redraws every photo before sending it, which drops the hidden data a
phone writes in it (place, time, model), and _strip() here takes out anything left. Each photo has an end date
(KEEP_DAYS): it is shown, the photo can't be opened after it, and the file is erased the next time anybody uses this
part of the app (there is no timer). Whoever added a photo can delete it earlier.
"""
import datetime as dt
import hashlib
import hmac

import anvil
import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables
import anvil.tables.query as q

from . import common as C
from . import Photos

KEEP_DAYS = 60
LINK_SECONDS = 2 * 3600
MAX_SIDE = 3


@tables.in_transaction
def _make_secret():
    s = C.get_setting("shot_link_secret")
    if not s:
        s = C.token(40)
        C.set_setting("shot_link_secret", s)
    return s


def secret():
    return C.get_setting("shot_link_secret") or _make_secret()


def _sign(body, key):
    return hmac.new(key.encode(), body.encode(), hashlib.sha256).hexdigest()[:32]


def link(p, key, thumb=False):
    body = "%s.%d.%s" % (p["key"], int(C.now().timestamp()) + LINK_SECONDS, "t" if thumb else "f")
    return "/shot?t=" + body + "." + _sign(body, key)


def _strip(media):
    """Drop the APP1..APP15 and comment blocks of a JPEG (EXIF, GPS, XMP), keep the picture."""
    raw = media.get_bytes()
    if raw[:2] != b"\xff\xd8":
        return media
    out, i = bytearray(b"\xff\xd8"), 2
    while i + 4 <= len(raw) and raw[i] == 0xFF:
        kind = raw[i + 1]
        if kind == 0xDA:
            break
        size = int.from_bytes(raw[i + 2:i + 4], "big")
        if size < 2:
            break
        if not (0xE1 <= kind <= 0xEF or kind == 0xFE):
            out += raw[i:i + 2 + size]
        i += 2 + size
    out += raw[i:]
    return anvil.BlobMedia("image/jpeg", bytes(out), name="photo.jpeg")


def sweep():
    """Erase photos past their end date (called when somebody uses this part of the app)."""
    now = C.now()
    for p in list(app_tables.shots.search(ends=q.less_than(now))[:40]):
        p.delete()


def _target(me, kind, target_id):
    """(row, column, may this person add "before", "after") for a job or a snow visit they take part in."""
    if kind == "visit":
        v = C.row_by_id(app_tables.visits, target_id)
        if v is None:
            return None, "", False, False
        mine, poster = v["helper"] == me, v["season"]["poster"] == me
        live = v["status"] in ("called", "coming", "problem")
        return (v if mine or poster or C.is_admin(me) else None), "visit", live and (mine or poster), live and mine
    b = C.row_by_id(app_tables.bounties, target_id) if kind == "bounty" else None
    if b is None:
        return None, "", False, False
    mine, poster = b["helper"] is not None and b["helper"] == me, b["poster"] == me
    live = b["status"] == "assigned"
    return (b if mine or poster or C.is_admin(me) else None), "bounty", live and (mine or poster), live and mine


def view(me, col, row):
    """{before: [...], after: [...]} with short-lived links. Call it only for somebody allowed to see them."""
    out: dict = {"before": [], "after": [], "ends": None}
    if getattr(app_tables, "shots", None) is None:
        return out
    now, key = C.now(), None
    for p in app_tables.shots.search(tables.order_by("created"), **{col: row}):
        if p["ends"] is None or p["ends"] <= now:
            continue
        key = key or C.get_setting("shot_link_secret")
        out[p["side"]].append({"id": p.get_id(), "full": link(p, key), "thumb": link(p, key, True), "mine": p["owner"] == me,
                               "at": C.iso(p["created"])})
        out["ends"] = max(out["ends"] or "", C.iso(p["ends"]))
    return out


def count(col, row, side):
    if getattr(app_tables, "shots", None) is None:
        return 0
    return len(app_tables.shots.search(side=side, **{col: row}))


@anvil.server.callable(require_user=True)
@C.feature("shots")
def add_shot(kind, target_id, side, full, thumb):
    me = C.require_user()
    if side not in ("before", "after"):
        return C.fail("Before or after?")
    row, col, before, after = _target(me, kind, target_id)
    if row is None:
        return C.fail("Only the two people on this job can add photos.")
    if not (before if side == "before" else after):
        return C.fail("Photos can be added while the job is under way" + (", by the person doing it." if side == "after" else "."))
    if C.rate_limited("shot", 40, 3600):
        return C.fail("That's a lot of photos in one hour. Please take a short break.")
    img, th = Photos._image(full, Photos.FULL_LIMIT), Photos._image(thumb, Photos.THUMB_LIMIT)
    if img is None or th is None:
        return C.fail("That picture didn't work. Try another photo (JPEG or PNG).")
    secret()
    sweep()
    if count(col, row, side) >= MAX_SIDE:
        return C.fail("Up to %d photos on each side." % MAX_SIDE)
    now = C.now()
    app_tables.shots.add_row(owner=me, side=side, key=C.token(24), image=_strip(img), thumb=_strip(th), created=now,
                             ends=now + dt.timedelta(days=KEEP_DAYS), **{col: row})
    return C.ok(shots=view(me, col, row))


@anvil.server.callable(require_user=True)
@C.feature("shots")
@tables.in_transaction
def delete_shot(shot_id):
    me = C.require_user()
    p = C.row_by_id(app_tables.shots, shot_id)
    if p is None:
        return C.fail("That photo is already gone.")
    if p["owner"] != me and not C.is_admin(me):
        return C.fail("Only the person who added a photo can delete it.")
    if p["side"] == "after" and p["visit"] is not None and p["visit"]["status"] in ("done", "confirmed") and not C.is_admin(me):
        return C.fail("This photo is the proof of the visit. You can delete it once the visit is paid.")
    p.delete()
    return C.ok()


@anvil.server.http_endpoint("/shot")
def shot(t=None, **kw):
    """One photo, only for somebody who holds a fresh signed link. The end date is checked again here."""
    gone = anvil.server.HttpResponse(404, "This photo link has ended.")
    parts = t.split(".") if isinstance(t, str) and len(t) < 120 else []
    if len(parts) != 4 or not parts[1].isdigit() or int(parts[1]) < C.now().timestamp():
        return gone
    key = C.get_setting("shot_link_secret")
    if not key or not hmac.compare_digest(_sign(".".join(parts[:3]), key), parts[3]):
        return gone
    p = app_tables.shots.get(key=parts[0])
    if p is None or p["ends"] is None or p["ends"] <= C.now():
        return gone
    media = p["thumb"] if parts[2] == "t" else p["image"]
    return anvil.server.HttpResponse(200, media, headers={"Cache-Control": "private, no-store", "X-Robots-Tag": "noindex",
                                                         "Content-Type": media.content_type})
