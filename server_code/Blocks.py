"""Street poster maker: one poster for one block. Its code opens a page where a neighbour can post a job right there
(#block/<code>), and shows the open jobs around. The poster and the page carry a street or block name somebody typed, an
area and a rounded spot: never a house number, a name or a phone number.
Two designs are free (the board's own look and a plain one that saves ink); the rest belong to the print pack.
"""
import re

import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables

from . import common as C
from . import Catalog, Lifetime, Safety, Trust

DESIGNS = [{"key": "hazard", "name": "Board yellow", "free": True}, {"key": "plain", "name": "Plain, saves ink", "free": True},
           {"key": "snow", "name": "Snow day", "free": False}, {"key": "leaves", "name": "Leaf season", "free": False},
           {"key": "big", "name": "Extra large print", "free": False}, {"key": "bilingual", "name": "Français + English", "free": False}]
FREE = [d["key"] for d in DESIGNS if d["free"]]
MAX_BLOCKS = 5


def _view(b, own=False):
    out = {"code": b["code"], "name": b["name"], "area": b["area"], "headline": b["headline"], "tasks": list(b["tasks"] or []),
           "design": b["design"], "lat": b["lat"], "lng": b["lng"]}
    if own:
        out.update(id=b.get_id(), opens=b["opens"] or 0, active=bool(b["active"]))
    return out


@anvil.server.callable(require_user=True)
@C.feature("blocks")
def get_blocks():
    me = C.require_user()
    return C.ok(blocks=[_view(b, True) for b in app_tables.blocks.search(tables.order_by("created", ascending=False), owner=me)],
                designs=DESIGNS, max=MAX_BLOCKS, unlocked=Lifetime.unlocked(me))


@anvil.server.callable(require_user=True)
@C.feature("blocks")
@tables.in_transaction
def save_block(data, block_id=None):
    me = C.require_user()
    if not isinstance(data, dict):
        return C.fail("Something was missing. Please try again.")
    name = C.text(data.get("name"), 40)
    if len(name) < 3:
        return C.fail("Name the street or the block, like \"Rue Drolet, near the park\".")
    if re.search(r"\b\d{3,5}\b|\b\d{1,2}\s*[,-]?\s+[A-Za-zÀ-ÿ]", name):  # "12e avenue" and "5th Avenue" are fine
        return C.fail("Leave the house number out: a poster hangs in the street for everybody to read.")
    headline = C.text(data.get("headline"), 60) or "Need a hand on this block?"
    words = name + " " + headline
    if Trust.redact(words)[1]:
        return C.fail("No phone numbers, emails or links on the poster: the code does that.")
    if Trust.scan(words) or Safety.stops(words):
        return C.fail("Those words can't go on a poster here. See Rules & safety.")
    lat, lng = C.number(data.get("lat")), C.number(data.get("lng"))
    if lat is None or lng is None or not (41 <= lat <= 84 and -142 <= lng <= -52):
        return C.fail("Show the block on the map.")
    tasks = [t for t in (data.get("tasks") or []) if Catalog.task(t)][:4] or ["sidewalk", "leaves", "boxes"]
    design = data.get("design") if data.get("design") in [d["key"] for d in DESIGNS] else "hazard"
    if design not in FREE and not Lifetime.unlocked(me):
        return C.fail(Lifetime.LOCKED_MESSAGE)
    fields: dict = dict(name=name, headline=headline, area=C.text(data.get("area"), 60), lat=round(lat, 3), lng=round(lng, 3), tasks=tasks, design=design)
    if block_id:
        b = C.row_by_id(app_tables.blocks, block_id)
        if b is None or b["owner"] != me:
            return C.fail("That poster isn't yours.")
        b.update(**fields)
    else:
        if len([x for x in app_tables.blocks.search(owner=me) if x["active"]]) >= MAX_BLOCKS:
            return C.fail("You have %d posters up. Take one down first." % MAX_BLOCKS)
        b = app_tables.blocks.add_row(code=C.token(8), owner=me, opens=0, active=True, created=C.now(), **fields)
    return C.ok(block=_view(b, True))


@anvil.server.callable(require_user=True)
@C.feature("blocks")
@tables.in_transaction
def end_block(block_id):
    me = C.require_user()
    b = C.row_by_id(app_tables.blocks, block_id)
    if b is None or b["owner"] != me:
        return C.fail("That poster isn't yours.")
    b["active"] = False
    return C.ok()


@anvil.server.callable
@C.feature("blocks")
def get_block(code):
    """The page behind the poster's code (public): the block, and the open jobs within about a kilometre."""
    from . import Bounties
    b = app_tables.blocks.get(code=code) if isinstance(code, str) and 6 <= len(code) <= 20 else None
    if b is None or not b["active"]:
        return C.fail("This poster has been taken down. The board is still open.")
    me = C.me()
    if (me is None or me != b["owner"]) and not C.rate_limited("block_" + b["code"], 1, 3600):
        _opened(b)
    jobs = [Bounties.card(x, me, (b["lat"], b["lng"])) for x in app_tables.bounties.search(tables.order_by("created", ascending=False), status="open")
            if not Bounties.hidden_from(x, me)]
    jobs = sorted([j for j in jobs if j["dist"] is not None and j["dist"] <= 1.5], key=lambda j: j["dist"])[:6]
    return C.ok(block=_view(b), jobs=jobs)


@tables.in_transaction
def _opened(b):
    b["opens"] = (b["opens"] or 0) + 1
