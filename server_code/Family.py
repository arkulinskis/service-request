"""Family helper: a daughter, a son or a friend looks after the jobs of somebody who doesn't want to do it alone.

The parent (whoever is being helped) always has the last word:
  invited  one of the two made a link
  asked    the helper opened the parent's link; the parent has to tick yes
  active   the parent agreed. The helper can post at the address the parent saved, pick helpers up to the limit, check
           the work and call for snow. Everything is written down in the link's log and in the job's own story.
  ended    either one ended it, at once and without a reason. The helper sees nothing any more.
What a family helper can never do: change the address (they can suggest one, the parent says yes), say something was
paid, see the e-Transfer address, read or write the parent's chat, or go over the parent's limit per job.
"""
import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables

from . import common as C
from . import Bounties, Snow, Trust, Work

CAP_DEFAULT, CAP_MAX = 80, 200
POSTS_A_WEEK = 3
MAX_LINKS = 3


def _log(link, who, text):
    link["log"] = (list(link["log"] or []) + [{"at": C.iso(C.now()), "who": C.public_name(who), "text": C.text(text, 200)}])[-80:]


def _side(link, me):
    if link["parent"] is not None and link["parent"] == me:
        return "parent"
    if link["child"] is not None and link["child"] == me:
        return "child"
    return None


def _mine(link_id, side=None, statuses=("active",)):
    me = C.require_user()
    link = C.row_by_id(app_tables.family_links, link_id)
    mine = _side(link, me) if link is not None else None
    if mine is None or (side and mine != side) or link["status"] not in statuses:
        return me, None
    return me, link


def _live(user, col):
    return [x for x in app_tables.family_links.search(**{col: user}) if x["status"] in ("invited", "asked", "active")]


def _named(user):
    return bool((user["display_name"] or "").strip())


def _view(link, me):
    side = _side(link, me)
    other = link["child"] if side == "parent" else link["parent"]
    active = link["status"] == "active"
    place = link["place"] if side == "parent" or active else None
    return {"id": link.get_id(), "side": side, "status": link["status"], "relation": link["relation"] or "", "cap": link["cap"],
            "other": C.public_name(other) if other is not None else "", "code": link["code"] if link["status"] == "invited" else None,
            "place": place, "new_place": link["new_place"] if side == "parent" or active else None, "agreed": C.iso(link["agreed"]),
            "ended": C.iso(link["ended"]), "log": list(reversed(link["log"] or []))[:40] if side == "parent" or active else []}


@anvil.server.callable(require_user=True)
@C.feature("family_links")
def get_family():
    me = C.require_user()
    rows = {x.get_id(): x for col in ("parent", "child") for x in app_tables.family_links.search(tables.order_by("created", ascending=False), **{col: me})}
    items = [_view(x, me) for x in rows.values()]
    items = [x for x in items if x["status"] != "ended"] + [x for x in items if x["status"] == "ended"][:5]
    return C.ok(links=items, cap_max=CAP_MAX, posts=POSTS_A_WEEK, named=_named(me))


@anvil.server.callable(require_user=True)
@C.feature("family_links")
@tables.in_transaction
def family_invite(side, relation=""):
    """side "parent": I'd like help, here is a link for them. "child": I help somebody, this link is for them to agree."""
    me = C.require_user()
    if side not in ("parent", "child"):
        return C.fail("Who is helping whom?")
    if not _named(me):
        return C.fail("Add your first name in Your profile first, so they know who is asking.")
    if len(_live(me, side)) >= MAX_LINKS:
        return C.fail("You already have %d links. End one first." % MAX_LINKS)
    link = app_tables.family_links.add_row(code=C.token(16), made_by=side, relation=Trust.redact(C.text(relation, 40))[0], status="invited",
                                           cap=CAP_DEFAULT, place=None, new_place=None, log=[], created=C.now(), **{side: me})
    _log(link, me, "Made the link.")
    return C.ok(id=link.get_id(), code=link["code"])


@anvil.server.callable
@C.feature("family_links")
def get_family_invite(code):
    if C.rate_limited("family_code", 30, 3600):
        return C.fail("Too many tries. Please wait a while.")
    link = app_tables.family_links.get(code=code, status="invited") if isinstance(code, str) and len(code) >= 10 else None
    if link is None:
        return C.fail("This link has ended. Ask for a new one.")
    maker = link[link["made_by"]]
    me = C.me()
    return C.ok(invite={"from": C.public_name(maker), "relation": link["relation"] or "", "you": "parent" if link["made_by"] == "child" else "child",
                        "own": me is not None and maker == me, "cap": link["cap"]})


@anvil.server.callable(require_user=True)
@C.feature("family_links")
@tables.in_transaction
def family_accept(code, tick):
    """The other side opens the link. A parent's tick makes it active; a helper's makes it wait for the parent's yes."""
    me = C.require_user()
    link = app_tables.family_links.get(code=code, status="invited") if isinstance(code, str) and len(code) >= 10 else None
    if link is None:
        return C.fail("This link has ended. Ask for a new one.")
    side = "parent" if link["made_by"] == "child" else "child"
    if link[link["made_by"]] == me:
        return C.fail("This link is for the other person. Send it to them, or open it on their phone while they are signed in.")
    if tick is not True:
        return C.fail("Tick the box to say you agree.")
    if not _named(me):
        return C.fail("Add your first name in Your profile first.")
    if len(_live(me, side)) >= MAX_LINKS:
        return C.fail("You already have %d links. End one first." % MAX_LINKS)
    now = C.now()
    link.update(code=C.token(16), **{side: me})
    if side == "parent":
        link.update(status="active", agreed=now)
        _log(link, me, "Agreed: %s may help with jobs." % C.public_name(link["child"]))
    else:
        link["status"] = "asked"
        _log(link, me, "Opened the link. Waiting for a yes.")
    return C.ok(id=link.get_id(), status=link["status"])


@anvil.server.callable(require_user=True)
@C.feature("family_links")
@tables.in_transaction
def family_answer(link_id, yes, tick=False):
    """The parent's own yes, after seeing the name of the person who opened their link."""
    me, link = _mine(link_id, "parent", ("asked",))
    if link is None:
        return C.fail("There's nothing to answer here any more.")
    if not yes:
        link.update(status="ended", ended=C.now())
        _log(link, me, "Said no.")
        return C.ok(status="ended")
    if tick is not True:
        return C.fail("Tick the box to say you agree.")
    link.update(status="active", agreed=C.now())
    _log(link, me, "Agreed: %s may help with jobs." % C.public_name(link["child"]))
    return C.ok(status="active")


@anvil.server.callable(require_user=True)
@C.feature("family_links")
@tables.in_transaction
def family_end(link_id):
    me, link = _mine(link_id, None, ("invited", "asked", "active"))
    if link is None:
        return C.fail("This has already ended.")
    link.update(status="ended", ended=C.now(), new_place=None)
    _log(link, me, "Ended the family help.")
    return C.ok()


@anvil.server.callable(require_user=True)
@C.feature("family_links")
@tables.in_transaction
def family_cap(link_id, cap):
    me, link = _mine(link_id, "parent")
    if link is None:
        return C.fail("Only the person being helped can change the limit.")
    cap = C.number(cap)
    if cap is None or cap != int(cap) or not 20 <= cap <= CAP_MAX:
        return C.fail("The limit per job is a whole number from $20 to $%d." % CAP_MAX)
    link["cap"] = int(cap)
    _log(link, me, "Set the limit to %s per job." % C.money(cap))
    return C.ok()


def _place(d):
    d = d if isinstance(d, dict) else {}
    lat, lng = C.number(d.get("lat")), C.number(d.get("lng"))
    address, area = C.text(d.get("address"), 160), C.text(d.get("area"), 60)
    if lat is None or lng is None or not (41 <= lat <= 84 and -142 <= lng <= -52) or len(address) < 5 or len(area) < 2:
        return None
    return {"lat": lat, "lng": lng, "address": address, "area": area}


@anvil.server.callable(require_user=True)
@C.feature("family_links")
@tables.in_transaction
def family_place(link_id, place):
    """The parent saves the address. A family helper can only suggest one: it waits for the parent's yes."""
    me, link = _mine(link_id)
    p = _place(place)
    if link is None:
        return C.fail("This family link isn't active.")
    if p is None:
        return C.fail("Put a pin on the map and write the street address.")
    if _side(link, me) == "parent":
        link.update(place=p, new_place=None)
        _log(link, me, "Saved the address for jobs.")
        return C.ok(waiting=False)
    link["new_place"] = p
    _log(link, me, "Suggested an address. It counts once %s says yes." % C.public_name(link["parent"]))
    return C.ok(waiting=True)


@anvil.server.callable(require_user=True)
@C.feature("family_links")
@tables.in_transaction
def family_place_answer(link_id, yes):
    me, link = _mine(link_id, "parent")
    if link is None or not link["new_place"]:
        return C.fail("There's no address waiting.")
    if yes:
        link["place"] = link["new_place"]
    link["new_place"] = None
    _log(link, me, "Said yes to the new address." if yes else "Said no to the new address.")
    return C.ok()


# ---------------------------------------------------------------------------------- doing things in the parent's name
def _posts_this_week(link):
    import datetime as dt
    since = C.iso(C.now() - dt.timedelta(days=7))
    return len([x for x in link["log"] or [] if x["text"].startswith("Posted a job") and x["at"] > since])


def _jobs():
    d = Work.get_jobs()
    return C.ok(jobs=d["posted"])


def _job(bounty_id):
    r = Bounties.get_bounty(bounty_id)
    b = r.get("bounty")
    if not b or b.get("role") != "poster":
        return C.fail("That job isn't theirs.")
    for private in ("messages", "payout", "payment"):
        b.pop(private, None)
    return r


def _post(link, data):
    data = dict(data) if isinstance(data, dict) else {}
    if not link["place"]:
        return C.fail("%s hasn't saved an address yet. Suggest one, and they say yes." % C.public_name(link["parent"]))
    if (C.number(data.get("base"), 0) or 0) + (C.number(data.get("bonus"), 0) or 0) > (link["cap"] or CAP_DEFAULT):
        return C.fail("The limit is %s per job. %s can raise it." % (C.money(link["cap"] or CAP_DEFAULT), C.public_name(link["parent"])))
    if _posts_this_week(link) >= POSTS_A_WEEK:
        return C.fail("A family helper can post %d jobs a week. %s can post more themselves." % (POSTS_A_WEEK, C.public_name(link["parent"])))
    data.update(link["place"])  # always the address the parent saved, whatever the page sent
    data.update(photo_keys=[], on_behalf="")
    return Bounties.post_bounty(data)


def _pick(link, offer_id):
    o = C.row_by_id(app_tables.offers, offer_id)
    if o is not None and o["bounty"]["poster"] == link["parent"] and (o["ask"] or 0) + (o["bounty"]["bonus"] or 0) > (link["cap"] or CAP_DEFAULT):
        return C.fail("This offer is above the limit of %s. %s has to pick it." % (C.money(link["cap"]), C.public_name(link["parent"])))
    return Work.accept_offer(offer_id)


def _step(visit_id, step, text=""):
    if step not in ("ok", "off", "problem"):
        return C.fail("%s does that themselves." % C.public_name(C.me()))
    return Snow.visit_step(visit_id, step, text)


READ = {"jobs": _jobs, "job": _job, "snow": Snow.get_snow, "season": Snow.get_season}
WRITE = {"pick": "Picked a helper.", "decline": "Said no to an offer.", "check": "Checked the work.", "cancel": "Cancelled a job.",
         "come": "Asked the snow helper to come.", "step": "Answered a snow visit.", "post": "Posted a job."}


@anvil.server.callable(require_user=True)
@C.feature("family_links")
def family_do(link_id, action, args=None):
    """A family helper reads or does one of the listed things for the parent. Nothing outside READ and WRITE exists."""
    child, link = _mine(link_id, "child")
    if link is None:
        return C.fail("This family link isn't active any more.")
    if Trust.paused(child):
        return C.fail("Your account is paused after reports.")
    args = list(args)[:4] if isinstance(args, (list, tuple)) else []
    parent = link["parent"]
    do = dict(READ, pick=lambda oid: _pick(link, oid), decline=Work.decline_offer, check=Work.validate_work, cancel=Bounties.cancel_bounty,
              come=Snow.visit_start, step=_step, post=lambda data: _post(link, data)).get(action)
    if do is None:
        return C.fail("A family helper can't do that.")
    with C.acting_for(parent, child):
        try:
            r = do(*args)
        except TypeError:
            r = C.fail("Something was missing. Please try again.")
    if action in ("check", "job"):
        r.pop("payout", None)
    if action in WRITE and r.get("ok"):
        _note(link, child, WRITE[action] if action != "post" else "Posted a job: %s." % C.text((args[0] or {}).get("title"), 90))
    return r


@tables.in_transaction
def _note(link, child, text):
    _log(link, child, text)
