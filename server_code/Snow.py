"""Snow season mode: one helper, one address, one price per visit, all winter.

A season (table seasons):  proposed -> (asked) -> active -> ended
  proposed  the poster asked a helper they know from a finished job, or made a link for a neighbour (helper is empty)
  asked     somebody opened that link and offered; the poster says yes or no (their address stays hidden until then)
  active    both agreed. `depth` = the cm they agreed on, `price` = dollars per visit, `ends` = last day
A visit (table visits), one per storm:
  called -> coming -> done (photos) -> confirmed (owed) -> paid -> settled        off / cant / problem on the side
Nobody pays for a season in advance: a visit is owed only after photos and the poster's one "It's clear" (or 48 hours
without an answer). A deputy steps in when the helper can't come; the poster says yes to them first, and they see the
address only while a visit is theirs.

There is no timer: the app notices a storm when somebody opens the page (Weather.py), so both people also have a
one-tap button. A city by-law or a fall is never something this page promises to prevent.
"""
import datetime as dt

import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables

from . import common as C
from . import Bounties, Catalog, Lifetime, Safety, Shots, Trust, Weather
from .Bounties import log, ping

WHATS = {"steps": "Front steps and walkway", "drive": "Driveway", "both": "Steps, walkway and driveway", "car": "Dig out the car"}
SUGGEST = {"steps": "sidewalk", "drive": "driveway", "both": "driveway", "car": "digout"}
LIVE = ("called", "coming", "done", "problem")
MAX_PRICE = 200
MAX_POSTED, MAX_HELPED = 3, 8
AUTO_HOURS = 48
PAY_HOURS = 72


def season_end(today=None):
    """15 April of this winter."""
    d = today or C.now().date()
    return dt.date(d.year if d.month < 5 else d.year + 1, 4, 15)


def _role(s, me):
    if me is None:
        return "visitor"
    if s["poster"] == me:
        return "poster"
    if s["helper"] is not None and s["helper"] == me:
        return "helper"
    if s["deputy"] is not None and s["deputy"] == me:
        return "deputy"
    return "admin" if C.is_admin(me) else "visitor"


def _visits(s):
    return list(app_tables.visits.search(tables.order_by("created", ascending=False), season=s))


def _live(s):
    return next((v for v in _visits(s) if v["status"] in LIVE), None)


def _find(season_id, need=None):
    me = C.require_user()
    s = C.row_by_id(app_tables.seasons, season_id)
    r = _role(s, me) if s is not None else "visitor"
    if r == "visitor" or (need and r not in need):
        return me, None, r
    return me, s, r


def _deputy_ok(s):
    return s["deputy"] is not None and bool((s["info"] or {}).get("deputy_ok"))


def _info(s, **changes):
    x = dict(s["info"] or {})
    x.update(changes)
    s["info"] = x


# ---------------------------------------------------------------------------------- agreeing on a season
def _terms(data):
    price, depth = C.number(data.get("price")), C.number(data.get("depth"))
    if price is None or price != int(price) or not Catalog.MIN_BASE <= price <= MAX_PRICE:
        return None, "The price per visit is a whole number from $%d to $%d." % (Catalog.MIN_BASE, MAX_PRICE)
    if depth is None or not 1 <= depth <= 40:
        return None, "Pick a depth between 1 and 40 cm."
    what = data.get("what")
    if what not in WHATS:
        return None, "Say what should be cleared."
    pay = data.get("pay_method")
    if pay not in ("cash", "etransfer", "either"):
        return None, "Say how you'll pay: cash, e-Transfer, or either."
    ends = season_end()
    if data.get("ends"):
        try:
            ends = dt.date.fromisoformat(str(data["ends"])[:10])
        except ValueError:
            return None, "That last day doesn't look right."
    today = C.now().date()
    if not today < ends <= today + dt.timedelta(days=300):
        return None, "The last day is after today and within ten months."
    note = C.text(data.get("note"), 400, multiline=True)
    stop = Safety.stops(note)
    if stop:
        return None, stop[0]["say"]
    if Trust.scan(note):
        return None, "The note can't mention: %s. Leave that out, please." % "; ".join(Trust.scan(note))
    return dict(price=int(price), depth=int(depth), what=what, pay_method=pay, ends=ends, note=Trust.redact(note)[0]), None


@anvil.server.callable(require_user=True)
@C.feature("seasons", "visits")
@tables.in_transaction
def season_start(data):
    """data: price, depth, what, pay_method, note, ends + either bounty_id (same helper, same address as that job) or
    an address with a pin (then a link is made for a neighbour)."""
    me = C.require_user()
    if not isinstance(data, dict):
        return C.fail("Something was missing. Please try again.")
    if Trust.paused(me):
        return C.fail("Your account is paused after reports, so you can't start a season right now.")
    live = [s for s in app_tables.seasons.search(poster=me) if s["status"] in ("proposed", "asked", "active")]
    if len(live) >= MAX_POSTED:
        return C.fail("You already have %d seasons going. End one first." % MAX_POSTED)
    terms, problem = _terms(data)
    if problem:
        return C.fail(problem)
    now, helper, src = C.now(), None, None
    if data.get("bounty_id"):
        src = C.row_by_id(app_tables.bounties, data["bounty_id"])
        if src is None or src["poster"] != me or src["helper"] is None or src["status"] not in ("validated", "paid", "done"):
            return C.fail("Pick a finished job of yours: its helper and address are used for the season.")
        helper = src["helper"]
        place = dict(address=src["address"], lat=src["lat"], lng=src["lng"], area=src["area"])
        if any(s["helper"] == helper and s["address"] == src["address"] for s in live):
            return C.fail("You already have a season with %s at this address." % C.public_name(helper))
    else:
        lat, lng = C.number(data.get("lat")), C.number(data.get("lng"))
        if lat is None or lng is None or not (41 <= lat <= 84 and -142 <= lng <= -52):
            return C.fail("Put a pin on the map where the snow is (Canada only for now).")
        place = dict(address=C.text(data.get("address"), 160), area=C.text(data.get("area"), 60), lat=lat, lng=lng)
        if len(place["address"]) < 5 or len(place["area"]) < 2:
            return C.fail("Add the street address and the neighbourhood. Only your helper sees the address.")
    s = app_tables.seasons.add_row(code=C.token(16), poster=me, helper=helper, deputy=None, deputy_code=None, bounty=src, status="proposed",
                                   info={}, log=[], poster_unread=0, helper_unread=0, created=now, updated=now, **place, **terms)
    log(s, "poster", "Proposed the season: %s, from %d cm, %s per visit." % (WHATS[s["what"]], s["depth"], C.money(s["price"])))
    if helper is not None:
        ping(s, "helper")
    return C.ok(id=s.get_id(), code=s["code"] if helper is None else None)


def _public(s, deputy=False):
    return {"area": s["area"], "price": s["price"], "depth": s["depth"], "what": WHATS.get(s["what"], ""), "ends": C.iso(s["ends"]),
            "pay": s["pay_method"], "poster": C.public_name(s["poster"]), "deputy": deputy,
            "helper": C.public_name(s["helper"]) if s["helper"] is not None else ""}


def _by_code(code):
    """(season, is it the deputy's link?)"""
    if not isinstance(code, str) or not 10 <= len(code) <= 30:
        return None, False
    s = app_tables.seasons.get(code=code)
    if s is not None:
        return s, False
    return app_tables.seasons.get(deputy_code=code), True


@anvil.server.callable
@C.feature("seasons", "visits")
def get_season_invite(code):
    """What somebody with the link sees, signed in or not: never the address."""
    if C.rate_limited("season_code", 40, 3600):
        return C.fail("Too many tries. Please wait a while.")
    s, deputy = _by_code(code)
    me = C.me()
    if s is not None and me is not None and _role(s, me) in ("poster", "helper", "deputy"):
        return C.ok(yours=s.get_id())
    if s is None or (deputy and (s["status"] != "active" or s["deputy"] is not None)) or (not deputy and (s["status"] != "proposed" or s["helper"] is not None)):
        return C.fail("This link has ended. Ask your neighbour for a new one.")
    return C.ok(invite=_public(s, deputy))


@anvil.server.callable(require_user=True)
@C.feature("seasons", "visits")
@tables.in_transaction
def season_join(code):
    """Somebody opens the link and says "I'll do it". The poster still has to say yes."""
    me = C.require_user()
    s, deputy = _by_code(code)
    if s is None or _role(s, me) in ("poster", "helper", "deputy"):
        return C.fail("This link isn't for you, or it has ended.")
    if Trust.paused(me):
        return C.fail("Your account is paused after reports, so you can't take this on right now.")
    if not (me["display_name"] or "").strip():
        return C.fail("Add your first name in Your profile first, so your neighbour knows who is offering.")
    if deputy:
        if s["status"] != "active" or s["deputy"] is not None:
            return C.fail("This link has ended.")
        s.update(deputy=me, deputy_code=None, updated=C.now())
        _info(s, deputy_ok=False)
        log(s, "helper", "%s offered to be the deputy. %s decides." % (C.public_name(me), C.public_name(s["poster"])))
    else:
        if s["status"] != "proposed" or s["helper"] is not None:
            return C.fail("Somebody else was faster. This link has ended.")
        if len([x for x in app_tables.seasons.search(helper=me) if x["status"] == "active"]) >= MAX_HELPED:
            return C.fail("You already look after %d addresses this winter." % MAX_HELPED)
        s.update(helper=me, status="asked", code=C.token(16), updated=C.now())
        log(s, "helper", "%s would like to do it." % C.public_name(me))
    ping(s, "poster")
    return C.ok(id=s.get_id())


@anvil.server.callable(require_user=True)
@C.feature("seasons", "visits")
@tables.in_transaction
def season_answer(season_id, yes):
    """The one who was asked answers: the helper of a proposal, or the poster when somebody came by the link."""
    me, s, r = _find(season_id, ("poster", "helper"))
    if s is None or (s["status"], r) not in (("proposed", "helper"), ("asked", "poster")):
        return C.fail("There's nothing to answer here any more.")
    other = "poster" if r == "helper" else "helper"
    if yes:
        if len([x for x in app_tables.seasons.search(helper=s["helper"]) if x["status"] == "active"]) >= MAX_HELPED:
            return C.fail("%s already looks after %d addresses this winter." % (C.public_name(s["helper"]), MAX_HELPED))
        s.update(status="active", updated=C.now())
        log(s, r, "Said yes. The season is on, and the address is shared with %s." % C.public_name(s["helper"]))
    elif r == "helper":
        s.update(status="declined", updated=C.now())
        log(s, r, "Said no thank you.")
    else:
        s.update(status="proposed", helper=None, updated=C.now())
        log(s, r, "Looking for somebody else. There is a new link.")
        return C.ok(status="proposed")
    ping(s, other)
    return C.ok(status=s["status"])


@anvil.server.callable(require_user=True)
@C.feature("seasons", "visits")
@tables.in_transaction
def season_end_now(season_id, note=""):
    me, s, r = _find(season_id, ("poster", "helper"))
    if s is None or s["status"] not in ("proposed", "asked", "active"):
        return C.fail("This season has already ended.")
    v = _live(s)
    if v is not None and v["status"] in ("done", "problem"):
        return C.fail("There's a visit waiting for an answer. Settle that one first, then end the season.")
    if v is not None:
        v.update(status="off", updated=C.now())
    s.update(status="ended", updated=C.now(), deputy_code=None)
    note = Trust.redact(C.text(note, 200))[0]
    log(s, r, "Ended the season." + ((" " + note) if note else ""))
    ping(s, "helper" if r == "poster" else "poster")
    return C.ok()


@anvil.server.callable(require_user=True)
@C.feature("seasons", "visits")
@tables.in_transaction
def season_deputy(season_id, action):
    """link (helper: make a link for a friend), yes / no (poster: about the person who offered), remove (either side)."""
    me, s, r = _find(season_id, ("poster", "helper", "deputy"))
    if s is None or s["status"] != "active":
        return C.fail("A deputy can be named while the season is on.")
    if action == "link" and r == "helper":
        if s["deputy"] is not None:
            return C.fail("There's already a deputy. Remove them first.")
        if not s["deputy_code"]:
            s["deputy_code"] = C.token(16)
        return C.ok(code=s["deputy_code"])
    if s["deputy"] is None:
        return C.fail("There's no deputy to answer.")
    name = C.public_name(s["deputy"])
    if action == "yes" and r == "poster":
        _info(s, deputy_ok=True)
        log(s, "poster", "Agreed that %s may come instead when %s can't." % (name, C.public_name(s["helper"])))
        ping(s, "helper")
        return C.ok()
    if action in ("no", "remove"):
        v = _live(s)
        if v is not None and v["helper"] == s["deputy"]:
            return C.fail("%s has a visit on the go. Settle that first." % name)
        s.update(deputy=None, deputy_code=None)
        _info(s, deputy_ok=False)
        log(s, r if r != "deputy" else "helper", "%s isn't the deputy any more." % name)
        return C.ok()
    return C.fail("That isn't yours to decide.")


# ---------------------------------------------------------------------------------- storms and visits
def _stamp(v, step, me, **more):
    t = dict(v["times"] or {})
    t[step] = dict(more, at=C.iso(C.now()), by=C.public_name(C.actor() or me), family=C.actor() is not None)
    v["times"] = t


def _overdue(s):
    limit = C.iso(C.now() - dt.timedelta(hours=PAY_HOURS))
    return next((v for v in _visits(s) if v["status"] == "confirmed" and ((v["times"] or {}).get("ok") or {}).get("at", "9") < limit), None)


@anvil.server.callable(require_user=True)
@C.feature("seasons", "visits")
@tables.in_transaction
def visit_start(season_id, reading=None):
    """"It's snowing, please come" (poster) or "It's snowing, I'm coming" (helper). One open visit at a time."""
    me, s, r = _find(season_id, ("poster", "helper"))
    if s is None or s["status"] != "active":
        return C.fail("This season isn't on.")
    if _live(s) is not None:
        return C.fail("There's already a visit open for this snowfall. Look below.")
    if s["ends"] is not None and s["ends"] < C.now().date():
        return C.fail("The season's last day has passed. Start a new one next winter.")
    if r == "poster" and _overdue(s) is not None:
        return C.fail("Please pay the last visit first: it has been waiting for more than 3 days.")
    keep = None
    if isinstance(reading, dict):  # what the page showed when they tapped, so both remember why (words only)
        keep = {"text": C.text(reading.get("text"), 160), "kind": reading.get("kind") if reading.get("kind") in ("forecast", "measured") else "eyes"}
    now = C.now()
    v = app_tables.visits.add_row(season=s, helper=s["helper"], day=(now - dt.timedelta(hours=5)).date().isoformat(),
                                  status="called" if r == "poster" else "coming", price=s["price"], reading=keep, note="", times={},
                                  created=now, updated=now)
    _stamp(v, "called" if r == "poster" else "coming", me)
    s["updated"] = now  # two people tapping at the same second meet here: Anvil runs the second one again, and it sees the first
    log(s, r, "It's snowing: please come." if r == "poster" else "It's snowing: I'm coming.")
    ping(s, "helper" if r == "poster" else "poster")
    return C.ok(id=v.get_id())


@anvil.server.callable(require_user=True)
@C.feature("seasons", "visits")
@tables.in_transaction
def visit_step(visit_id, step, text=""):
    """coming / cant / done / got (the person on this visit) and off / ok / problem / paid (the poster)."""
    me = C.require_user()
    v = C.row_by_id(app_tables.visits, visit_id)
    s = v["season"] if v is not None else None
    if s is None:
        return C.fail("That visit doesn't exist any more.")
    worker, poster, st = v["helper"] == me, s["poster"] == me, v["status"]
    text = Trust.redact(C.text(text, 200))[0]
    if not (worker or poster):
        return C.fail("Only the people of this visit can do that.")
    mine = worker if step in ("coming", "cant", "done", "got") else poster
    allowed = {"coming": ("called",), "cant": ("called", "coming"), "done": ("called", "coming", "problem"), "got": ("confirmed", "paid"),
               "off": ("called", "coming"), "ok": ("done", "problem"), "problem": ("done",), "paid": ("confirmed",)}
    if step not in allowed or not mine:
        return C.fail("That's for the other person to say.")
    if st not in allowed[step]:
        return C.fail("Somebody was faster: this visit has moved on. Here is how it stands now.")
    who, other, now = ("helper" if worker else "poster"), ("poster" if worker else "helper"), C.now()
    if step == "coming":
        v["status"] = "coming"
        line = "On the way%s." % ((": " + text) if text else "")
    elif step == "cant":
        if s["helper"] == me and _deputy_ok(s):
            v.update(helper=s["deputy"], status="called")
            line = "%s can't come this time. %s, the deputy, is asked now and can see the address for this visit." % (C.public_name(me), C.public_name(s["deputy"]))
            ping(s, "helper")
        else:
            v["status"] = "cant"
            line = "%s can't come this time, and there is no deputy left to ask." % C.public_name(me)
    elif step == "done":
        if not Shots.count("visit", v, "after"):
            return C.fail("Add at least one photo of the cleared snow: it's your proof.")
        v.update(status="done", note=text)
        line = "The snow is cleared. Photos are waiting for a look."
    elif step == "off":
        v["status"] = "off"
        line = "No need to come this time."
    elif step == "ok":
        v["status"] = "confirmed"
        line = "It's clear, thank you. %s is owed." % C.money(v["price"])
    elif step == "problem":
        if len(text) < 10:
            return C.fail("Say what is still missing (at least 10 characters), so it can be put right.")
        v.update(status="problem", note=text)
        line = "Not finished yet: " + text
    elif step == "paid":
        v["status"] = "paid"
        line = "Paid %s%s." % (C.money(v["price"]), (" (" + text + ")") if text else "")
    else:
        v["status"] = "settled"
        line = "%s got the %s." % (C.public_name(me), C.money(v["price"]))
    v["updated"] = now
    s["updated"] = now
    _stamp(v, step, me)
    log(s, who, line)
    ping(s, other)
    return C.ok(status=v["status"])


@tables.in_transaction
def _tidy(s):
    """No timer: when somebody opens the season, close what has waited long enough."""
    now = C.now()
    for v in _visits(s):
        if v["status"] == "done" and v["updated"] < now - dt.timedelta(hours=AUTO_HOURS):
            v.update(status="confirmed", updated=now)
            t = dict(v["times"] or {})
            t["ok"] = {"at": C.iso(now), "by": "48 hours without an answer", "family": False}
            v["times"] = t
            log(s, "system", "Nobody answered for 48 hours, so the photos count: %s is owed." % C.money(v["price"]))
        elif v["status"] == "paid" and v["updated"] < now - dt.timedelta(days=7):
            v.update(status="settled", updated=now)
        elif v["status"] in ("called", "coming") and v["created"] < now - dt.timedelta(days=4):
            v.update(status="off", updated=now)
            log(s, "system", "The visit of %s was closed: four days passed without photos." % v["day"])
    if s["status"] == "active" and s["ends"] is not None and s["ends"] < now.date() - dt.timedelta(days=3) and _live(s) is None:
        s.update(status="ended", updated=now)
        log(s, "system", "The season's last day has passed.")


# ---------------------------------------------------------------------------------- reading
def _visit(v, me, r, full):
    out = {"id": v.get_id(), "day": v["day"], "status": v["status"], "price": v["price"], "note": v["note"] or "", "reading": v["reading"],
           "times": v["times"] or {}, "who": C.public_name(v["helper"]), "yours": v["helper"] == me, "updated": C.iso(v["updated"])}
    if full:
        out["shots"] = Shots.view(me, "visit", v)
    if r == "poster" and v["status"] == "confirmed":
        out["payout"] = v["helper"]["payout_email"] or ""
    return out


def _line(s, me):
    r = _role(s, me)
    v = _live(s) if s["status"] == "active" else None
    owed = [x for x in _visits(s) if x["status"] == "confirmed"]
    needs = ""
    if s["status"] == "proposed" and r == "helper" or s["status"] == "asked" and r == "poster":
        needs = "Answer the proposal"
    elif s["deputy"] is not None and not _deputy_ok(s) and r == "poster":
        needs = "Say yes or no to the deputy"
    elif v is not None and v["status"] == "called" and v["helper"] == me:
        needs = "Snow: can you come?"
    elif v is not None and v["status"] == "done" and r == "poster":
        needs = "Look at the photos"
    elif owed and r == "poster":
        needs = "Pay %s" % C.money(sum(x["price"] for x in owed))
    return {"id": s.get_id(), "role": r, "status": s["status"], "what": WHATS.get(s["what"], ""), "price": s["price"], "depth": s["depth"],
            "area": s["area"], "ends": C.iso(s["ends"]), "poster": C.public_name(s["poster"]), "needs": needs,
            "helper": C.public_name(s["helper"]) if s["helper"] is not None else "", "visit": v["status"] if v is not None else ""}


@anvil.server.callable(require_user=True)
@C.feature("seasons", "visits")
def get_snow():
    """My seasons (all sides), and finished jobs whose helper could take the winter on."""
    me = C.require_user()
    rows, seen = [], set()
    for col in ("poster", "helper", "deputy"):
        for s in app_tables.seasons.search(tables.order_by("updated", ascending=False), **{col: me}):
            if s.get_id() not in seen and not (s["status"] == "declined" and col != "poster"):
                seen.add(s.get_id())
                rows.append(_line(s, me))
    known, had = [], set()
    for b in app_tables.bounties.search(tables.order_by("updated", ascending=False), poster=me):
        if b["helper"] is None or b["status"] not in ("validated", "paid", "done") or b["helper"]["is_demo"]:
            continue
        key = (b["helper"].get_id(), b["address"])
        if key not in had:
            had.add(key)
            known.append({"bounty": b.get_id(), "helper": C.public_name(b["helper"]), "title": b["title"], "address": b["address"] or "",
                          "area": b["area"] or "", "done": C.iso(b["done_at"] or b["updated"])})
    return C.ok(seasons=rows, known=known[:8], whats=WHATS, suggest={k: Catalog.suggested(t, "medium") for k, t in SUGGEST.items()},
                ends=C.iso(season_end()), min=Catalog.MIN_BASE, max=MAX_PRICE)


@anvil.server.callable(require_user=True)
@C.feature("seasons", "visits")
def get_season(season_id):
    me, s, r = _find(season_id)
    if s is None:
        return C.fail("This season isn't yours, or it has ended.")
    try:
        _tidy(s)
    except tables.TransactionConflict:
        pass  # the other person has the page open too and is tidying it right now
    visits = _visits(s)
    live = next((v for v in visits if v["status"] in LIVE), None)
    on_it = live is not None and live["helper"] == me
    if r == "deputy":
        visits = [v for v in visits if v["helper"] == me]
    # The address: the poster; the helper while the season is on; the deputy only while a visit is theirs. Nobody else.
    sees = r == "poster" or (r == "helper" and s["status"] == "active") or (r == "deputy" and _deputy_ok(s) and on_it)
    paid = [v for v in visits if v["status"] in ("confirmed", "paid", "settled")]
    out = _line(s, me)
    out.update(place={"address": s["address"], "lat": s["lat"], "lng": s["lng"]} if sees else None,
               note=s["note"] or "" if sees else "", pay=s["pay_method"], code=s["code"] if r == "poster" and s["helper"] is None else None,
               deputy=None if s["deputy"] is None else {"name": C.public_name(s["deputy"]), "ok": _deputy_ok(s)},
               deputy_code=s["deputy_code"] if r == "helper" else None,
               helper_id=s["helper"].get_id() if s["helper"] is not None and r != "deputy" else None, poster_id=s["poster"].get_id(),
               round=[round(s["lat"], 1), round(s["lng"], 1)],
               live=_visit(live, me, r, True) if live is not None and (r != "deputy" or on_it) else None,
               visits=[_visit(v, me, r, v["status"] in ("confirmed", "paid") or i < 3) for i, v in enumerate(visits) if v is not live][:60],
               total=sum(v["price"] for v in paid), count=len(paid),
               log=list(s["log"] or [])[-25:] if r != "deputy" else [])
    if r in ("poster", "helper") and s[r + "_unread"] and C.actor() is None:
        s[r + "_unread"] = 0
    return C.ok(season=out)


@anvil.server.callable(require_user=True)
@C.feature("seasons", "visits")
def get_season_book(season_id):
    """The printable season book (part of the paid print pack): every visit with who, when and how much. The same facts
    are free on the season's page."""
    me, s, r = _find(season_id, ("poster", "helper"))
    if s is None:
        return C.fail("This season isn't yours.")
    if not Lifetime.unlocked(me):
        return C.fail(Lifetime.LOCKED_MESSAGE)
    rows: list = []
    for v in reversed(_visits(s)):
        if v["status"] in ("off", "cant"):
            continue
        t = v["times"] or {}
        rows.append({"day": v["day"], "who": C.public_name(v["helper"]), "price": v["price"], "status": v["status"],
                     "reading": (v["reading"] or {}).get("text") or "",
                     "done": (t.get("done") or {}).get("at"), "ok": (t.get("ok") or {}).get("at"), "ok_by": (t.get("ok") or {}).get("by") or "",
                     "paid": (t.get("paid") or {}).get("at"), "got": (t.get("got") or {}).get("at")})
    return C.ok(book={"rows": rows, "what": WHATS.get(s["what"], ""), "price": s["price"], "depth": s["depth"], "area": s["area"],
                      "address": s["address"] if r == "poster" or s["status"] == "active" else "", "poster": C.public_name(s["poster"]),
                      "helper": C.public_name(s["helper"]) if s["helper"] is not None else "", "from": C.iso(s["created"]), "ends": C.iso(s["ends"]),
                      "total": sum(x["price"] for x in rows if x["status"] in ("confirmed", "paid", "settled"))})
