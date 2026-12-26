"""Trusted circle: the helpers somebody would gladly have back. A job can be offered to them first, for a stated time;
after that it goes on the board by itself (there is no timer: the board simply compares the clock when it is opened).
Saying "not this time" leaves no mark on a helper, and nobody is told who is in whose circle except the helper.
The first offer lives in bounties.extra["first"] = {ids, until, no}; Bounties.first_offer() reads it.
"""
import datetime as dt

import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables

from . import common as C
from . import Bounties, Trust, Work

HOURS = (2, 12, 24)
MAX_CIRCLE = 12


def _of(owner):
    if getattr(app_tables, "circle", None) is None:
        return []
    return [c for c in app_tables.circle.search(tables.order_by("created"), owner=owner) if c["status"] == "active" and c["helper"] is not None]


def _worked(owner, helper):
    return any(b["status"] in ("validated", "paid", "done") for b in app_tables.bounties.search(poster=owner, helper=helper))


def offer_first(b, me, hours, only=None):
    """Called while a job is being posted: keep it for the circle (or for one helper) for `hours`."""
    hours = C.number(hours)
    if hours not in HOURS:
        return False
    ids = [c["helper"].get_id() for c in _of(me)]
    if isinstance(only, str) and only:
        h = C.row_by_id(app_tables.users, only)
        ids = [only] if h is not None and (only in ids or _worked(me, h)) else []
    if not ids:
        return False
    until = C.now() + dt.timedelta(hours=hours)
    return C.set_extra(b, first={"ids": ids, "until": C.iso(until), "no": []})


@anvil.server.callable(require_user=True)
@C.feature("circle")
def get_circle():
    """My circle, helpers I could add, circles I'm in, and jobs offered to me first."""
    me = C.require_user()
    mine = _of(me)
    ids = [c["helper"].get_id() for c in mine]
    could = {}
    for b in app_tables.bounties.search(tables.order_by("updated", ascending=False), poster=me):
        h = b["helper"]
        if h is not None and not h["is_demo"] and b["status"] in ("validated", "paid", "done") and h.get_id() not in ids and h.get_id() not in could:
            could[h.get_id()] = {"id": h.get_id(), "name": C.public_name(h), "job": b["title"]}
    asked = [dict(Bounties.card(b, me, Bounties.center_for(me)), until=Bounties.first_offer(b)["until"])
             for b in app_tables.bounties.search(status="open")
             if (Bounties.first_offer(b) or {}).get("ids") and me.get_id() in Bounties.first_offer(b)["ids"]
             and me.get_id() not in (Bounties.first_offer(b).get("no") or []) and app_tables.offers.get(bounty=b, helper=me) is None]
    return C.ok(circle=[{"id": c.get_id(), "user": c["helper"].get_id(), "name": C.public_name(c["helper"]), "area": c["helper"]["spot_label"] or "",
                         "since": C.iso(c["created"])} for c in mine],
                could=list(could.values())[:10], asked=asked, hours=list(HOURS),
                inside=[{"id": c.get_id(), "name": C.public_name(c["owner"])} for c in app_tables.circle.search(helper=me) if c["status"] == "active"])


@anvil.server.callable(require_user=True)
@C.feature("circle")
@tables.in_transaction
def circle_add(user_id):
    me = C.require_user()
    h = C.row_by_id(app_tables.users, user_id)
    if h is None or h == me or not _worked(me, h):
        return C.fail("You can add helpers who finished a job for you.")
    rows = _of(me)
    if any(c["helper"] == h for c in rows):
        return C.fail("%s is already in your circle." % C.public_name(h))
    if any(c["status"] == "left" for c in app_tables.circle.search(owner=me, helper=h)):
        return C.fail("%s prefers to see your jobs on the board." % C.public_name(h))
    if len(rows) >= MAX_CIRCLE:
        return C.fail("A circle holds up to %d people." % MAX_CIRCLE)
    app_tables.circle.add_row(owner=me, helper=h, status="active", created=C.now())
    return C.ok(name=C.public_name(h))


@anvil.server.callable(require_user=True)
@C.feature("circle")
@tables.in_transaction
def circle_remove(row_id):
    """The owner takes somebody out, or a helper leaves (then they can't be put back without asking them)."""
    me = C.require_user()
    c = C.row_by_id(app_tables.circle, row_id)
    if c is None or me not in (c["owner"], c["helper"]):
        return C.fail("That isn't yours to change.")
    c["status"] = "removed" if c["owner"] == me else "left"
    return C.ok()


@anvil.server.callable(require_user=True)
@tables.in_transaction
def first_no(bounty_id):
    """A helper of the circle says "not this time". No mark anywhere; when everybody said so, the job goes on the board."""
    me = C.require_user()
    b = C.row_by_id(app_tables.bounties, bounty_id)
    f = Bounties.first_offer(b) if b is not None else None
    if f is None or me.get_id() not in f["ids"]:
        return C.fail("This job isn't waiting for your answer.")
    if me.get_id() not in f["no"]:
        C.set_extra(b, first=dict(f, no=list(f["no"]) + [me.get_id()]))
    b["updated"] = C.now()
    return C.ok(open=Bounties.first_offer(b) is None)


@anvil.server.callable(require_user=True)
@tables.in_transaction
def open_to_all(bounty_id):
    me = C.require_user()
    b = C.row_by_id(app_tables.bounties, bounty_id)
    if b is None or b["poster"] != me or Bounties.first_offer(b) is None:
        return C.fail("This job is already for everybody.")
    C.set_extra(b, first=None)
    Bounties.log(b, "poster", "Opened to everybody.")
    return C.ok()


@anvil.server.callable(require_user=True)
def book_again(bounty_id, when_date=None, base=None):
    """The same job, same place, same helper first (24 hours), then the board."""
    me = C.require_user()
    b = C.row_by_id(app_tables.bounties, bounty_id)
    if b is None or b["poster"] != me or b["status"] != "done" or b["helper"] is None:
        return C.fail("You can book a finished job of yours again.")
    if Trust.paused(b["helper"]):
        return C.fail("%s isn't taking jobs right now." % C.public_name(b["helper"]))
    base = b["base"] if base in (None, "") else base
    return Bounties.post_bounty({"task": b["task"], "title": b["title"], "details": b["details"], "size": b["size"], "base": base,
                                 "bonus": min(b["bonus"] or 0, C.number(base, 0) or 0), "bar": b["bar"] or 80, "pay_method": b["pay_method"], "lat": b["lat"], "lng": b["lng"],
                                 "area": b["area"], "address": b["address"], "when_date": when_date, "when_note": "", "checklist": list(b["checklist"] or []),
                                 "photo_keys": [], "first_hours": 24, "first_to": b["helper"].get_id()})
