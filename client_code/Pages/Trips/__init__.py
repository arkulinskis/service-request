from anvil import *
import anvil.server

from ._anvil_designer import TripsTemplate
from ... import build, router, sr, state


class Trips(TripsTemplate):
    """One street, one trip (#trips): small jobs near each other, one message, one ordinary offer per neighbour. Every
    poster answers alone; nobody learns whose the other jobs are (server_code/Trips.py)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.s = build.Stack(self.body)
        sr.catalog()
        self.r = anvil.server.call("get_trips")
        self.on: dict = {}
        self.group = None
        self._draw()

    def _draw(self):
        s, r, e = self.s, self.r, sr.esc
        s.clear()
        for t in r["trips"][:3]:
            g = s.group("srn-part")
            g.title("Your trip%s" % ((": " + t["when"]) if t["when"] else ""))
            g.html('<table class="srn-table"><tbody>%s</tbody></table>' % "".join('<tr><td><a href="%s">%s</a></td><td>%s</td><td class="n">%s</td></tr>' % (
                router.href("bounty", j["id"]), e(j["title"]), e(j["answer"]), e(sr.money(j["ask"]))) for j in t["jobs"]))
            g.say("%s agreed so far." % sr.money(t["yes"]))
        if not r["groups"]:
            s.say("No two open jobs are close together right now. Look again when the board is fuller, or after the next snowfall.")
            return s.button("See all jobs", lambda: router.go("board"), "primary", "search")
        for i, grp in enumerate(r["groups"][:6]):
            g = s.group("srn-part")
            g.title("%s: %s, %s" % (grp["area"], sr.plural(len(grp["jobs"]), "job"), sr.money(grp["total"])))
            open_it = self.group == i
            g.html('<ul class="srn-jobs">%s</ul>' % "".join('<li><span>%s<br><small>%s · %s</small></span><b>%s</b></li>' % (
                e(j["title"]), e(sr.when(j)), e(sr.PAY.get(j["pay"], "")), e(sr.money(j["base"]))) for j in grp["jobs"]) if not open_it else "")
            if not open_it:
                g.button("Plan this trip", lambda i=i: self._open(i), "primary" if i == 0 and self.group is None else "", "route", big=False)
                continue
            ticks = [(j, g.tick("%s, %s" % (j["title"], sr.money(j["base"])), True)) for j in grp["jobs"]]
            if not state.me():
                g.sign_in("Sign in to offer")
                continue
            msg = g.field("One message for all of them", "", "Each neighbour reads it on their own job, with \"part of a trip\" beside it. They don't see the other addresses or names.", multi=True, limit=400,
                          placeholder="Hi! I'm shovelling on your street on Saturday morning and can do yours too.")
            when = g.field("When?", "", limit=80, placeholder="Saturday, 9 to 12")
            g.button("Send the offers", lambda t=ticks, m=msg, w=when: self._send(t, m, w), "primary", "send")
        s.small("Pins on the board are moved a little on purpose, so \"near\" means within about a kilometre.")

    def _open(self, i):
        self.group = i
        self._draw()

    def _send(self, ticks, msg, when):
        ids = [j["id"] for j, t in ticks if t.checked]
        r = state.call("offer_trip", ids, msg.text or "", when.text or "")
        if r:
            state.toast("%s sent. Each neighbour answers on their own." % sr.plural(r["sent"], "offer"), "ok")
            if r["problems"]:
                state.toast(r["problems"][0], "error")
            router.go("trips")
