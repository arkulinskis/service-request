"""The simple way and the call desk: posting a small job in a few plain questions.

simple_job() turns the answers (task, size, day, price, address) into a full job from the catalogue, checklist included.
The call desk uses the same questions while somebody is on the phone: desk_read_back() checks the answers and returns the
job in plain words WITHOUT saving anything; only desk_save(..., said_yes=True) stores it. The job belongs to the person
at the desk (they answer for it) and says who it is for; a family helper can put it in the parent's own account instead.
There is no phone number and no phone service: the number on the page is one an admin typed in, off until then.
"""
import datetime as dt
import re

import anvil.server

from . import common as C
from . import Bounties, Catalog, Family, Safety, Trust

SIMPLE = ["sidewalk", "driveway", "digout", "leaves", "curb", "furniture", "dropoff", "techhelp", "dogwalk"]
WHEN = {"today": ("Today, please", 0), "tomorrow": ("Tomorrow is fine", 1), "week": ("Any day this week", 6)}


def _full(d):
    """(full job for Bounties.post_bounty, problem)"""
    d = d if isinstance(d, dict) else {}
    t = Catalog.task(d.get("task"))
    if t is None:
        return None, "Pick what should be done."
    size = d.get("size") if d.get("size") in Catalog.SIZE_INDEX else "medium"
    note = C.text(d.get("note"), 600, multiline=True)
    stop = Safety.stops(note)
    if stop:
        return None, stop[0]["say"]
    base = C.number(d.get("base"), Catalog.suggested(t["key"], size))
    if base != int(base) or not Catalog.MIN_BASE <= base <= Catalog.MAX_BASE:
        return None, "The price is a whole number from $%d to $%d." % (Catalog.MIN_BASE, Catalog.MAX_BASE)
    if t["key"] == "other" and len(note) < 15:
        return None, "Say in a sentence what should be done."
    when_note, days = WHEN.get(d.get("when"), WHEN["week"])
    title = t["name"] if t["key"] != "other" else note[:60]
    return {"task": t["key"], "title": title, "details": (t["blurb"] + (" " + note if note else "")), "size": size, "base": int(base), "bonus": 0,
            "bar": 80, "pay_method": d.get("pay_method") if d.get("pay_method") in ("cash", "etransfer", "either") else "cash",
            "lat": d.get("lat"), "lng": d.get("lng"), "area": d.get("area"), "address": d.get("address"), "checklist": list(t["checklist"]),
            "when_date": (C.now() - dt.timedelta(hours=5)).date().isoformat() if days == 0 else (C.now() - dt.timedelta(hours=5) + dt.timedelta(days=days)).date().isoformat(),
            "when_note": when_note, "photo_keys": [], "first_hours": d.get("first_hours")}, None


@anvil.server.callable(require_user=True)
def simple_job(d, link_id=None):
    """One plain form -> an ordinary job on the board. link_id: a family helper posts it for the parent."""
    C.require_user()
    job, problem = _full(d)
    if problem:
        return C.fail(problem)
    if link_id:
        return Family.family_do(link_id, "post", [job])
    return Bounties.post_bounty(job)


@anvil.server.callable
def get_desk():
    me = C.me()
    fam = []
    if me is not None:
        r = Family.get_family()
        fam = [{"id": x["id"], "name": x["other"], "place": x["place"]} for x in r.get("links") or [] if x["side"] == "child" and x["status"] == "active"]
    return C.ok(phone=C.get_setting("desk_phone", "") or "", hours=C.get_setting("desk_hours", "") or "", family=fam, simple=SIMPLE,
                admin=C.is_admin(me))


def _lines(job, name, address, area):
    t = Catalog.task(job["task"])
    size = next(s for s in Catalog.SIZES if s["key"] == job["size"])
    pay = {"cash": "in cash", "etransfer": "by e-Transfer", "either": "in cash or by e-Transfer"}[job["pay_method"]]
    out = ["This is for %s." % name, "The job: %s. Size: %s." % (t["name"].lower(), size["name"].lower()), "When: %s." % job["when_note"].rstrip(".").lower(),
           "Where: %s, %s. Only the helper you pick sees the street address." % (address, area),
           "You pay %s, %s, straight to the helper, after the work is done. Never before." % (C.money(job["base"]), pay)]
    extra = job["details"][len(t["blurb"]):].strip()
    if extra:
        out.insert(2, "You also said: %s" % extra)
    return out


def _call(d):
    job, problem = _full(d)
    if problem:
        return None, None, problem
    name = Trust.redact(C.text(d.get("name"), 40))[0]
    if len(name) < 2:
        return None, None, "Ask for the caller's first name."
    if d.get("consent") is not True:
        return None, None, "Read the consent sentence out loud first, and tick it when they say yes."
    if len(C.text(d.get("address"), 160)) < 5 or C.number(d.get("lat")) is None:
        return None, None, "Ask for the street address and put the pin on the map."
    return job, name, None


@anvil.server.callable(require_user=True)
def desk_read_back(d):
    """The draft in plain words, to read out loud. Nothing is stored."""
    C.require_user()
    job, name, problem = _call(d if isinstance(d, dict) else {})
    if problem:
        return C.fail(problem)
    return C.ok(lines=_lines(job, name, C.text(d.get("address"), 160), C.text(d.get("area"), 60)))


@anvil.server.callable(require_user=True)
def desk_save(d, said_yes, link_id=None):
    C.require_user()
    if said_yes is not True:
        return C.fail("Nothing was saved. Save it only after the caller says yes.")
    job, name, problem = _call(d if isinstance(d, dict) else {})
    if problem:
        return C.fail(problem)
    if link_id:
        return Family.family_do(link_id, "post", [job])
    job["on_behalf"] = name
    return Bounties.post_bounty(job)


@anvil.server.callable(require_user=True)
def admin_set_desk_phone(phone, hours=""):
    """The number shown on the call desk and the first page. Empty = nothing is shown."""
    C.require_admin()
    phone = C.text(phone, 30)
    if phone and not re.fullmatch(r"\+?[\d\s().-]{7,30}", phone):
        return C.fail("That doesn't look like a phone number.")
    C.set_setting("desk_phone", phone)
    C.set_setting("desk_hours", C.text(hours, 60))
    return C.ok()
