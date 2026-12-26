"""Price guide: what a job costs here. Two sources, always named:
  done        finished jobs on this board (real ones, not the demo), once there are MIN_JOBS of a kind and size from at
              least MIN_PEOPLE different posters in the last two years: lowest, middle and highest
  suggestion  otherwise the board's own suggested price for a small, medium and large job. It is our idea, not a survey.
"""
import datetime as dt

import anvil.server
from anvil.tables import app_tables

from . import common as C
from . import Catalog

MIN_JOBS, MIN_PEOPLE = 5, 3


def _done():
    since = C.now() - dt.timedelta(days=730)
    out = {}
    for b in app_tables.bounties.search(status="done"):
        if b["is_demo"] or b["done_at"] is None or b["done_at"] < since or not b["amount_due"]:
            continue
        key = (b["task"], b["size"] or "medium")
        out.setdefault(key, []).append((float(b["amount_due"]), b["poster"].get_id() if b["poster"] is not None else ""))
    return out


def _range(rows):
    if len(rows) < MIN_JOBS or len({p for _, p in rows}) < MIN_PEOPLE:
        return None
    v = sorted(x for x, _ in rows)
    mid = v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2
    return {"low": v[0], "mid": round(mid, 2), "high": v[-1], "jobs": len(v)}


@anvil.server.callable
def get_price_guide():
    done = _done()
    items = []
    for t in Catalog.TASKS:
        if t["key"] == "other":
            continue
        sizes = []
        for i, s in enumerate(Catalog.SIZES):
            r = _range(done.get((t["key"], s["key"]), []))
            sizes.append(dict(r or {}, size=s["key"], suggested=t["prices"][i], source="done" if r else "suggestion"))
        items.append({"key": t["key"], "name": t["name"], "cat": t["cat"], "sizes": sizes})
    return {"items": items, "min_jobs": MIN_JOBS, "min_people": MIN_PEOPLE, "finished": sum(len(v) for v in done.values())}
