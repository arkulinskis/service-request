"""Job bundles: one street, one trip. A helper offers on several small jobs near each other at once. Every poster gets
an ordinary offer and decides alone; they read "part of a trip with 3 jobs", never whose or where. Accepted jobs of one
trip count as one active job (Trust.can_help), because they are one outing.
Nearness is worked out from the public pins, which are moved 200 to 450 m on purpose, so distances are "about".
"""
import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables

from . import common as C
from . import Trust

NEAR_KM = 1.2
MAX_JOBS = 5


def bundle_of(o):
    try:
        return o["bundle"] or None
    except tables.TransactionConflict:
        raise
    except Exception:  # the column isn't there until the schema is accepted
        return None


def size(o):
    code = bundle_of(o)
    row = app_tables.bundles.get(code=code) if code and getattr(app_tables, "bundles", None) is not None else None
    return len(row["jobs"] or []) if row is not None else 0


def count(jobs, user, extra=None):
    """How many outings these active jobs are. `extra` = the trip of the job about to be added: it is free if that trip
    already has a job among them."""
    seen, n = set(), 0
    for b in jobs:
        o = app_tables.offers.get(bounty=b, helper=user)
        code = bundle_of(o) if o is not None else None
        if code is None:
            n += 1
        elif code not in seen:
            seen.add(code)
            n += 1
    return max(0, n - 1) if extra and extra in seen else n


@anvil.server.callable
def get_trips(lat=None, lng=None):
    """Groups of open jobs within about a kilometre of each other."""
    from . import Bounties
    me = C.me()
    center = Bounties.center_for(me, lat, lng)
    cards = []
    for b in app_tables.bounties.search(tables.order_by("created", ascending=False), status="open")[:200]:
        if (me is not None and b["poster"] == me) or Bounties.hidden_from(b, me) or b["lat"] is None:
            continue
        if me is not None and app_tables.offers.get(bounty=b, helper=me) is not None:
            continue
        cards.append(Bounties.card(b, me, center))
    cards.sort(key=lambda c: c["dist"] if c["dist"] is not None else 999)
    groups, used = [], set()
    for c in cards:
        if c["id"] in used:
            continue
        near = [x for x in cards if x["id"] not in used and C.km(c["lat"], c["lng"], x["lat"], x["lng"]) <= NEAR_KM][:MAX_JOBS]
        if len(near) >= 2:
            used.update(x["id"] for x in near)
            groups.append({"area": c["area"], "dist": c["dist"], "jobs": near, "total": sum(x["base"] for x in near)})
    trips = []
    if me is not None and getattr(app_tables, "bundles", None) is not None:
        for t in app_tables.bundles.search(tables.order_by("created", ascending=False), helper=me)[:6]:
            rows: list = []
            for bid in t["jobs"] or []:
                b = C.row_by_id(app_tables.bounties, bid)
                o = app_tables.offers.get(bounty=b, helper=me) if b is not None else None
                if o is not None:
                    rows.append({"id": bid, "title": b["title"], "task": b["task"], "ask": o["ask"], "area": b["area"] or "",
                                 "answer": {"accepted": "Yes", "declined": "No", "pending": "Waiting"}.get(o["status"], "Withdrawn")})
            trips.append({"id": t.get_id(), "at": C.iso(t["created"]), "when": t["when_text"] or "", "jobs": rows,
                          "yes": sum(x["ask"] or 0 for x in rows if x["answer"] == "Yes")})
    return C.ok(groups=groups[:12], trips=trips, near=NEAR_KM, max=MAX_JOBS)


@anvil.server.callable(require_user=True)
@C.feature("bundles")
def offer_trip(bounty_ids, message, when_text=""):
    """One message, several ordinary offers at each job's own price. Each poster answers separately."""
    from . import Work
    me = C.require_user()
    ids = list(dict.fromkeys(x for x in bounty_ids if isinstance(x, str))) if isinstance(bounty_ids, list) else []
    if not 2 <= len(ids) <= MAX_JOBS:
        return C.fail("Pick 2 to %d jobs for one trip." % MAX_JOBS)
    rows = [C.row_by_id(app_tables.bounties, i) for i in ids]
    if any(b is None or b["status"] != "open" for b in rows):
        return C.fail("One of these jobs was just taken. Have another look.")
    if any(C.km(rows[0]["pub_lat"], rows[0]["pub_lng"], b["pub_lat"], b["pub_lng"]) > NEAR_KM * 2 for b in rows):
        return C.fail("These jobs are too far apart for one trip.")
    why = Trust.can_help(me)
    if why:
        return C.fail(why)
    code, sent, problems = C.token(12), [], []
    for i in ids:
        r = Work.make_offer(i, message, when_text)
        if r.get("ok"):
            sent.append(i)
        else:
            problems.append(r.get("error"))
    if not sent:
        return C.fail(problems[0])
    if len(sent) > 1:
        _save(code, me, sent, message, when_text)
    return C.ok(sent=len(sent), problems=problems)


@tables.in_transaction
def _save(code, me, sent, message, when_text):
    app_tables.bundles.add_row(code=code, helper=me, jobs=sent, message=Trust.redact(C.text(message, 500))[0], when_text=C.text(when_text, 80), created=C.now())
    for i in sent:
        o = app_tables.offers.get(bounty=C.row_by_id(app_tables.bounties, i), helper=me)
        if o is not None:
            o["bundle"] = code
