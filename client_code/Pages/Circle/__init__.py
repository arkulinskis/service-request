from anvil import *
import anvil.server

from ._anvil_designer import CircleTemplate
from ... import build, router, sr, state


class Circle(CircleTemplate):
    """Trusted circle (#circle): the helpers you'd have back, the jobs offered to you first, and leaving a circle.
    The first offer itself is set when posting (#post) or with "Book again" on a finished job."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.s = build.Stack(self.body)
        self._draw()

    def _do(self, msg, fn, *args):
        r = state.call(fn, *args)
        if r:
            state.toast(msg, "ok")
            self.s.clear()
            self._draw()

    def _draw(self):
        s = self.s
        r = build.quiet_call(s, "get_circle")
        if not r:
            return
        if r["asked"]:
            s.title("You're asked first")
            for a in r["asked"]:
                g = s.group("srn-part")
                g.html('<p class="srn-p"><b>%s</b> for %s in %s, %s. Yours to answer until %s.</p>' % (
                    sr.esc(a["title"]), sr.esc(a["poster"]["name"]), sr.esc(a["area"]), sr.esc(sr.money(a["base"])), sr.fmt_datetime(a["until"])))
                g.buttons([("Look and offer", lambda a=a: router.go("bounty", a["id"]), "primary", "hand"), ("Not this time", lambda a=a: self._do("That's fine. No mark, nobody minds.", "first_no", a["id"]), "", None)], big=False)
        s.title("Your circle")
        for c in r["circle"]:
            g = s.group("srn-part")
            g.html('<p class="srn-p"><b><a href="%s">%s</a></b> %s</p>' % (router.href("neighbour", c["user"]), sr.esc(c["name"]), sr.esc(c["area"])))
            g.quiet("Take %s out" % sr.first(c["name"]), lambda c=c: self._do("Taken out", "circle_remove", c["id"]))
        if not r["circle"]:
            s.say("Nobody yet. After a job goes well, add the person here.")
        else:
            s.say("When you post a job, choose to offer it to your circle first for 2, 12 or 24 hours. After that it goes on the board by itself.")
            s.button("Post a job", lambda: router.go("post"), "primary", "plus")
        if r["could"]:
            s.title("They finished a job for you")
            for c in r["could"]:
                s.button("Add %s (%s)" % (c["name"], c["job"]), lambda c=c: self._do("%s is in your circle" % c["name"], "circle_add", c["id"]), "", "plus", big=False)
        if r["inside"]:
            s.title("Circles you're in")
            s.small("They ask you first. You can say no each time, or leave. It never shows on your record.")
            for c in r["inside"]:
                s.quiet("Leave %s's circle" % c["name"], lambda c=c: self._do("You left", "circle_remove", c["id"]))
