from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import SimpleTemplate
from ... import build, router, sr, state

NAMES = {"sidewalk": "Clear snow from my steps", "driveway": "Shovel my driveway", "digout": "Dig out my car", "leaves": "Rake leaves", "curb": "Take the bins out",
         "furniture": "Move something heavy", "dropoff": "Drop something off", "techhelp": "Help with my phone or TV", "dogwalk": "Walk my dog"}


class Simple(SimpleTemplate):
    """The simple way to post a job (#simple[/<task>][/<block code>]): one question per screen, large, read aloud on
    request. A guest answers everything first and joins at the end; the answers wait in this browser."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.s = build.Stack(self.body)
        self.C = sr.catalog()
        self.D: dict = {"task": None, "size": "medium", "when": "week", "note": "", "place": {}, "base": None, "pay_method": "cash"}
        self.at = 0
        task = args[0] if args else ""
        if task == "resume":
            self.D.update(sr.stored("simple", {}) or {})
            self.at = 5 if self.D.get("task") and self.D.get("place") else 0
        elif task in self.C["by_key"]:
            self.D["task"] = task
            self.at = 1
        self.code = args[1] if len(args) > 1 else ""
        if self.code:
            r = anvil.server.call("get_block", self.code)
            if r.get("ok") is not False:
                b = r["block"]
                self.D["place"] = {"lat": b["lat"], "lng": b["lng"], "area": b["area"], "address": "", "from_block": b["name"]}
        self._draw()

    def _go(self, to):
        self.at = to
        self._draw()
        window.scrollTo(0, 0)
        window.SRN.focusHead()

    def _draw(self):
        s, n = self.s, self.dom_nodes
        s.clear()
        q = ["What do you need?", "How big is the job?", "When?", "Where?", "How much will you pay?", "Is this right?"]
        n["head_h"].textContent = q[self.at]
        n["head_p"].textContent = "Question %d of 6" % (self.at + 1)
        [self._what, self._size, self._when, self._where, self._price, self._check][self.at]()
        if self.at:
            s.quiet("Go back one question", lambda: self._go(self.at - 1))
        s.html('<p class="srn-small">Prefer more choices? <a href="#post">Use the full form</a>.</p>')

    def _pick(self, key, value, to):
        self.D[key] = value
        if key in ("task", "size"):
            self.D["base"] = None
        self._go(to)

    def _what(self):
        keys = [k for k in NAMES if k in self.C["by_key"]]
        month = window.Date().getMonth() + 1
        keys.sort(key=lambda k: 0 if month in self.C["by_key"][k]["months"] and len(self.C["by_key"][k]["months"]) < 12 else (1 if len(self.C["by_key"][k]["months"]) == 12 else 2))
        self.s.choices([(k, NAMES[k], "", sr.cat(self.C["by_key"][k]["cat"])["icon"]) for k in keys] + [("other", "Something else", "", "sparkle")], self.D["task"],
                       lambda k: self._pick("task", k, 1))
        self.s.html('<p class="srn-small">Roofs, high ladders, electricity, gas and trees need a professional. <a href="#stops">See who to call</a>.</p>')

    def _size(self):
        self.s.choices([("small", "Small", "under an hour", None), ("medium", "Medium", "one to three hours", None), ("large", "Large", "half a day", None)], self.D["size"],
                       lambda k: self._pick("size", k, 2), "srn-wide")

    def _when(self):
        self.s.choices([("today", "Today", "", None), ("tomorrow", "Tomorrow", "", None), ("week", "Any day this week", "", None)], self.D["when"], lambda k: self._pick("when", k, 3), "srn-wide")

    def _where(self):
        s, p = self.s, self.D["place"]
        if p.get("from_block"):
            s.note("From the poster on %s. Move the pin to your door." % p["from_block"])
        if p:
            s.html('<p class="srn-picked"><b>%s</b></p>' % sr.esc(p.get("area") or ""))
        s.button("Show it on the map" if not p else "Move the pin", self._map, "primary" if not p or p.get("from_block") else "", "pin")
        if p:
            self.addr = s.field("Your street address", p.get("address") or "", "Only the one helper you pick will see it.", placeholder="1234 rue Drolet, apt 2")
            s.button("Next", self._where_ok, "" if p.get("from_block") else "primary", "arrow")

    def _map(self):
        p = build.pick_address(dict(self.D["place"], address=self.addr.text if self.D["place"] else ""))
        if p:
            self.D["place"] = p
            self._draw()

    def _where_ok(self):
        self.D["place"]["address"] = (self.addr.text or "").strip()
        if len(self.D["place"]["address"]) < 5:
            return state.toast("Write the street address too.", "error")
        self._go(4)

    def _suggest(self):
        t = self.C["by_key"][self.D["task"]]
        return t["prices"][["small", "medium", "large"].index(self.D["size"])]

    def _price(self):
        s = self.s
        base = self.D["base"] or self._suggest()
        self.D["base"] = base
        s.html('<p class="srn-price" aria-live="polite">%s</p>' % sr.esc(sr.money(base)))
        s.buttons([("Less", lambda: self._more(-5), "", None), ("More", lambda: self._more(5), "", None)])
        s.html('<p class="srn-small">%s is this board\'s own suggestion for this job. <a href="#prices">How prices work</a></p>' % sr.esc(sr.money(self._suggest())))
        s.choices([("cash", "Cash", "", "cash"), ("etransfer", "e-Transfer", "", "bank"), ("either", "Either is fine", "", "wallet")], self.D["pay_method"], self._pay)
        s.button("Next", lambda: self._go(5), "primary", "arrow")

    def _pay(self, k):
        self.D["pay_method"] = k
        self._draw()

    def _more(self, by):
        self.D["base"] = max(self.C["min_base"], min(200, self.D["base"] + by))
        self._draw()

    def _lines(self):
        D, t = self.D, self.C["by_key"][self.D["task"]]
        return [NAMES.get(D["task"], t["name"]) + ". " + {"small": "A small job.", "medium": "A medium job.", "large": "A large job."}[D["size"]],
                {"today": "Today.", "tomorrow": "Tomorrow.", "week": "Any day this week."}[D["when"]],
                "At %s. Only your helper sees this address." % (D["place"].get("address") or D["place"].get("area") or "your place"),
                "You pay %s after the work is done, %s." % (sr.money(D["base"] or self._suggest()), {"cash": "in cash", "etransfer": "by e-Transfer", "either": "in cash or by e-Transfer"}[D["pay_method"]])]

    def _check(self):
        s = self.s
        lines = self._lines()
        s.html('<ul class="srn-read">%s</ul>' % "".join("<li>%s</li>" % sr.esc(x) for x in lines))
        s.button("Read it to me", lambda: window.SRN.speak(" ".join(lines)), "", "bell", big=False)
        need = self.D["task"] == "other"
        self.note = s.field("What should be done?" if need else "Anything else they should know? (not needed)", self.D["note"], multi=True, limit=500, placeholder="The shovel is by the door.")
        self.stop_at = s.group("srn-stops")
        if state.me():
            s.button("Yes, post it", self._post, "primary", "check")
            s.small("Then neighbours offer, and you pick one. It's free, and you can cancel.")
        else:
            s.button("Yes. Join free and post it", self._join, "primary", "check")
            s.small("Your answers stay on this device until you've joined.")

    def _join(self):
        self.D["note"] = self.note.text or ""
        sr.store("simple", self.D)
        build.sign_in_then("#simple/resume")

    def _post(self):
        D = self.D
        D["note"] = self.note.text or ""
        r = anvil.server.call("simple_job", dict({k: D[k] for k in ("task", "size", "when", "note", "base", "pay_method")}, **D["place"]))
        if r.get("ok") is False:
            self.stop_at.clear()
            found = anvil.server.call("check_job_text", D["note"]).get("stops") if D["note"] else None
            if found:
                self.stop_at.html(build.stops_html(found))
            else:
                self.stop_at.note(r["error"], "error")
            return
        sr.store("simple", None)
        state.toast("Posted. Neighbours can see it now." if r["status"] == "open" else "Sent. A moderator looks at it first.", "ok")
        router.go("bounty", r["id"])
