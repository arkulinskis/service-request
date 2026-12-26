from anvil import *
import anvil.server

from ._anvil_designer import PricesTemplate
from ... import build, router, sr, state


class Prices(PricesTemplate):
    """Price guide (#prices[/<task>]): ranges from finished jobs here once there are enough, else the board's own
    suggestion, always labelled (server_code/Prices.py)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.s = build.Stack(self.body)
        self.C = sr.catalog()
        self.r = anvil.server.call("get_price_guide")
        self.by = {i["key"]: i for i in self.r["items"]}
        self.pick = args[0] if args and args[0] in self.by else "sidewalk"
        self._draw()

    def _draw(self):
        s, r, e = self.s, self.r, sr.esc
        s.clear()
        i = self.by[self.pick]
        box = DropDown(items=[(x["name"], x["key"]) for x in r["items"]], selected_value=self.pick, role=["srn-in", "srn-pickjob"])
        box.set_event_handler("change", lambda **ev: self._choose(box.selected_value))
        s.add(Label(text="Which job?", role=["srn-label"]))
        s.add(box)
        state.set_control_attr(box, "aria-label", "Which job?")
        box_attr = {"small": "Under an hour", "medium": "1 to 3 hours", "large": "Half a day or more"}
        rows = []
        for z in i["sizes"]:
            if z["source"] == "done":
                rows.append('<div><small>%s</small><b>%s</b><span>Between %s and %s in %d finished jobs on this board</span></div>' % (
                    e(box_attr[z["size"]]), e(sr.money(z["mid"])), e(sr.money(z["low"])), e(sr.money(z["high"])), z["jobs"]))
            else:
                rows.append('<div><small>%s</small><b>%s</b><span>Our own suggestion</span></div>' % (e(box_attr[z["size"]]), e(sr.money(z["suggested"]))))
        s.html('<div class="srn-sky">%s</div>' % "".join(rows))
        s.button("Post this job", lambda: router.go("simple", self.pick), "primary", "plus")
        s.html('<p class="srn-small">A price from finished jobs shows up once at least %d of the same kind and size were done, for at least %d different neighbours. Until then you see what we suggest. '
               'It is our idea of a fair price, not a survey. %s counted so far.</p>' % (r["min_jobs"], r["min_people"], sr.plural(r["finished"], "finished job")))
        s.title("All jobs")
        s.html('<table class="srn-table"><thead><tr><th>Job</th><th class="n">Small</th><th class="n">Medium</th><th class="n">Large</th></tr></thead><tbody>%s</tbody></table>' % "".join(
            '<tr><td><a href="%s">%s</a></td>%s</tr>' % (router.href("simple", x["key"]), e(x["name"]), "".join('<td class="n">%s%s</td>' % (
                e(sr.money(z["mid"] if z["source"] == "done" else z["suggested"])), "*" if z["source"] == "done" else "") for z in x["sizes"])) for x in r["items"]))
        s.small("* the middle price of finished jobs here. The others are our suggestions. $20 is the least anybody can offer.")

    def _choose(self, k):
        self.pick = k
        self._draw()
