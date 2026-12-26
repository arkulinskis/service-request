"""References and checks: a badge that says exactly what was checked, by whom and when, and what was NOT.

Three things can honestly be checked here:
  email      the address was confirmed (Google sign-in or a confirmation link)
  reference  a neighbour with their own account opened a personal link and wrote how they know the person
  met        an admin met the person (their first name and the date are shown)
No identity papers are asked for, uploaded or stored, there is no outside checking service, and the page never says
"safe" or "verified person": it lists facts.
"""
import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables

from . import common as C
from . import Safety, Trust

NOT_CHECKED = ["Identity papers", "Police record", "Insurance", "Licences or training", "Phone number"]
HOW = ["Neighbour", "Friend", "Family", "Worked with them", "They did a job for me", "Teacher or coach"]
MAX_REFS, MAX_GIVEN = 3, 5


def _rows(u, status="confirmed"):
    if u is None or getattr(app_tables, "checks", None) is None:
        return []
    return list(app_tables.checks.search(tables.order_by("created"), person=u, status=status))


def _email_ok(u):
    try:
        return bool(u["confirmed_email"])
    except Exception:  # an Anvil app without email confirmation has no such column
        return False


def summary(u):
    items = []
    if _email_ok(u):
        items.append({"kind": "email", "text": "Email address confirmed", "by": "the app", "at": None, "known": ""})
    for c in _rows(u):
        by = C.public_name(c["by"])
        mutual = c["kind"] == "reference" and app_tables.checks.get(person=c["by"], by=u, kind="reference", status="confirmed") is not None
        items.append({"kind": c["kind"], "by": by, "at": C.iso(c["confirmed"]), "known": c["known"] or "",
                      "text": ("Reference from %s" % by) if c["kind"] == "reference" else "Met in person by %s, who runs this board" % by,
                      "note": (c["note"] or "") + (" (They are each other's reference.)" if mutual else "")})
    return {"items": items, "not_checked": NOT_CHECKED}


def short(u):
    """For an offer card: "1 reference, met in person" or ""."""
    rows = _rows(u)
    refs = len([c for c in rows if c["kind"] == "reference"])
    out = ["%d reference%s" % (refs, "" if refs == 1 else "s")] if refs else []
    if any(c["kind"] == "met" for c in rows):
        out.append("met by the board's admin")
    return ", ".join(out)


@anvil.server.callable
def get_checks(user_id):
    u = C.row_by_id(app_tables.users, user_id)
    if u is None:
        return C.fail("We couldn't find that neighbour.")
    return C.ok(name=C.public_name(u), checks=summary(u))


@anvil.server.callable(require_user=True)
@C.feature("checks")
def get_my_checks():
    me = C.require_user()
    waiting = [{"id": c.get_id(), "named": c["named"], "code": c["code"], "at": C.iso(c["created"])} for c in _rows(me, "asked")]
    mine = [{"id": c.get_id(), "kind": c["kind"], "by": C.public_name(c["by"])} for c in _rows(me)]
    given = [{"id": c.get_id(), "person": C.public_name(c["person"]), "at": C.iso(c["confirmed"])}
             for c in app_tables.checks.search(by=me, kind="reference", status="confirmed")]
    return C.ok(id=me.get_id(), checks=summary(me), waiting=waiting, mine=mine, given=given, how=HOW, max=MAX_REFS)


@anvil.server.callable(require_user=True)
@C.feature("checks")
@tables.in_transaction
def ask_reference(named):
    me = C.require_user()
    named = Trust.redact(C.text(named, 40))[0]
    if len(named) < 2:
        return C.fail("Who could say how they know you? Write their first name.")
    if not (me["display_name"] or "").strip():
        return C.fail("Add your first name in Your profile first.")
    if len(_rows(me)) + len(_rows(me, "asked")) >= MAX_REFS + 1 or len([c for c in _rows(me) if c["kind"] == "reference"]) >= MAX_REFS:
        return C.fail("Up to %d references. Remove one first." % MAX_REFS)
    c = app_tables.checks.add_row(person=me, kind="reference", by=None, code=C.token(16), named=named, status="asked", created=C.now())
    return C.ok(code=c["code"], id=c.get_id())


def _asked(code):
    return app_tables.checks.get(code=code, status="asked") if isinstance(code, str) and len(code) >= 10 else None


@anvil.server.callable
@C.feature("checks")
def get_reference(code):
    if C.rate_limited("ref_code", 30, 3600):
        return C.fail("Too many tries. Please wait a while.")
    c = _asked(code)
    if c is None:
        return C.fail("This link has ended or was already used.")
    me = C.me()
    return C.ok(person=C.public_name(c["person"]), named=c["named"], own=me is not None and me == c["person"], how=HOW)


@anvil.server.callable(require_user=True)
@C.feature("checks")
@tables.in_transaction
def give_reference(code, yes, known="", note="", tick=False):
    me = C.require_user()
    c = _asked(code)
    if c is None:
        return C.fail("This link has ended or was already used.")
    if c["person"] == me:
        return C.fail("Nobody can be their own reference. Send the link to somebody who knows you.")
    if not yes:
        c.update(status="declined", confirmed=C.now())
        return C.ok(status="declined")
    if tick is not True:
        return C.fail("Tick the box to say you know this person yourself.")
    if known not in HOW:
        return C.fail("Say how you know each other.")
    if not (me["display_name"] or "").strip():
        return C.fail("Add your first name in Your profile first: a reference has a name.")
    if Trust.paused(me):
        return C.fail("Your account is paused after reports.")
    if app_tables.checks.get(person=c["person"], by=me, kind="reference", status="confirmed") is not None:
        return C.fail("You already gave this person a reference.")
    if len(app_tables.checks.search(by=me, kind="reference", status="confirmed")) >= MAX_GIVEN:
        return C.fail("One person can give up to %d references." % MAX_GIVEN)
    note = Trust.redact(C.text(note, 160))[0]
    if Trust.scan(note) and not Safety.stops(note):
        note = ""
    c.update(status="confirmed", by=me, known=known, note=note, confirmed=C.now())
    return C.ok(status="confirmed")


@anvil.server.callable(require_user=True)
@C.feature("checks")
@tables.in_transaction
def remove_check(check_id):
    """The person can remove any line about themselves, the one who gave it can take it back, an admin can remove it."""
    me = C.require_user()
    c = C.row_by_id(app_tables.checks, check_id)
    if c is None or not (c["person"] == me or (c["by"] is not None and c["by"] == me) or C.is_admin(me)):
        return C.fail("That isn't yours to remove.")
    c.update(status="ended", code=C.token(16))
    return C.ok()


@anvil.server.callable(require_user=True)
@C.feature("checks")
@tables.in_transaction
def admin_met(user_id, note=""):
    me = C.require_admin()
    u = C.row_by_id(app_tables.users, user_id)
    if u is None or u == me:
        return C.fail("Pick somebody else's account.")
    if app_tables.checks.get(person=u, kind="met", status="confirmed") is not None:
        return C.fail("That's already noted.")
    app_tables.checks.add_row(person=u, kind="met", by=me, code=C.token(16), named="", status="confirmed", known="", note=C.text(note, 120),
                              created=C.now(), confirmed=C.now())
    return C.ok()
