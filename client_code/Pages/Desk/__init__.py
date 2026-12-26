from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import DeskTemplate
from ... import build, router, sr, state

CONSENT = ("May I write down your first name, your address and what you need, so a neighbour can help? Your address goes only to the helper we pick. "
           "Your first name goes to that helper too. I don't write down your phone number, and the app doesn't record this call.")


class Desk(DeskTemplate):
    """Call desk (#desk): somebody trusted fills in a job while a person is on the phone. The app has no phone line: the
    number shown here is one an admin typed. Nothing is stored before "They said yes" (server_code/Desk.py)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.s = build.Stack(self.body)
        self.C = sr.catalog()
        self.info = anvil.server.call("get_desk")
        self.place: dict = {}
        self.link = None
        self.V = {"task": "sidewalk", "size": "small", "when": "week", "pay_method": "cash"}
        s = self.s
        if self.info["phone"]:
            s.html('<p class="srn-phone"><a href="tel:%s">%s</a><span>%s</span></p>' % (sr.esc(self.info["phone"].replace(" ", "")), sr.esc(self.info["phone"]), sr.esc(self.info["hours"])))
        if not state.me():
            s.say("This page is for the person who picks up the phone: a daughter, a neighbour, a community worker. The caller needs no account, no screen and no email.")
            s.say("You read a short script, fill in five answers, and read the job back. The helper is paid by the caller, at the door.")
            return s.sign_in("Sign in to use the desk")
        self._form()

    def _form(self):
        s = self.s
        fam = self.info["family"]
        if fam:
            s.title("Who is it for?")
            s.choices([("", "Somebody on the phone", "The job is in your name, for them", "chat")] + [(f["id"], f["name"], "In their own account", "users") for f in fam], self.link or "", self._who, "srn-wide")
        s.title("1. Say this first")
        s.html('<blockquote class="srn-script">%s</blockquote>' % sr.esc("Hello, this is %s. " % sr.first((state.me() or {}).get("short")) + CONSENT))
        self.consent = s.tick("They said yes to this")
        s.title("2. What do you need?")
        s.choices([(k, self.C["by_key"][k]["name"], "", None) for k in self.info["simple"]] + [("other", "Something else", "", None)], self.V["task"], lambda k: self._set("task", k), "srn-tight")
        self.note = s.field("In their own words", getattr(self, "_note", ""), "Roofs, high ladders, electricity, gas and trees are refused: say so kindly, and look at the stop list together.", multi=True, limit=500)
        s.choices([("small", "Under an hour", "", None), ("medium", "One to three hours", "", None), ("large", "Half a day", "", None)], self.V["size"], lambda k: self._set("size", k), "srn-tight")
        s.title("3. When?")
        s.choices([("today", "Today", "", None), ("tomorrow", "Tomorrow", "", None), ("week", "This week", "", None)], self.V["when"], lambda k: self._set("when", k), "srn-tight")
        s.title("4. Who and where?")
        self.name = s.field("Their first name", getattr(self, "_name", ""), limit=40)
        if self.link:
            f = next(x for x in self.info["family"] if x["id"] == self.link)
            s.say("At the address %s saved: %s" % (f["name"], (f["place"] or {}).get("address") or "none yet. Suggest one under Family helper."))
            self.place = dict(f["place"] or {})
        else:
            if self.place:
                s.html('<p class="srn-picked">%s</p>' % sr.esc(self.place["area"]))
            s.button("Find the street on the map", self._map, "", "pin", big=False)
            self.addr = s.field("Their street address", self.place.get("address") or "", limit=160)
        s.title("5. How much, and how?")
        t = self.C["by_key"][self.V["task"]]
        self.base = s.field("Dollars", getattr(self, "_base", None) or t["prices"][["small", "medium", "large"].index(self.V["size"])], "The board's own suggestion. At least $%d." % self.C["min_base"], kind="number")
        s.choices([("cash", "Cash at the door", "", "cash"), ("etransfer", "e-Transfer", "", "bank")], self.V["pay_method"], lambda k: self._set("pay_method", k), "srn-tight")
        s.button("Read it back", self._back, "primary", "chat")
        self.out = s.group("srn-now")
        if self.info["admin"]:
            s.quiet("Admin: change the phone number shown", self._phone)

    def _keep(self):
        self._note, self._name, self._ok = self.note.text, self.name.text, self.consent.checked
        if not self.link:
            self.place["address"] = self.addr.text or ""

    def _redraw(self):
        ok, y = self.consent.checked, window.scrollY
        self.s.clear()
        self._form()
        self.consent.checked = ok
        window.scrollTo(0, y)

    def _who(self, key):
        self._keep()
        self.link = key or None
        self.place = {}
        self._redraw()

    def _set(self, k, v):
        self._keep()
        self.V[k] = v
        self._base = None if k in ("task", "size") else self.base.text
        self._redraw()

    def _map(self):
        self._keep()
        p = build.pick_address(self.place)
        if p:
            self.place = p
            self._redraw()

    def _data(self):
        self._keep()
        return dict(self.V, note=self.note.text or "", name=self.name.text or "", base=self.base.text, consent=bool(self.consent.checked), **self.place)

    def _back(self):
        r = anvil.server.call("desk_read_back", self._data())
        o = self.out
        o.clear()
        if r.get("ok") is False:
            found = anvil.server.call("check_job_text", self.note.text or "").get("stops")
            return o.html(build.stops_html(found)) if found else o.note(r["error"], "error")
        o.title("Read this out loud")
        o.html('<ul class="srn-read">%s</ul>' % "".join("<li>%s</li>" % sr.esc(x) for x in r["lines"]))
        o.button("Let the computer read it", lambda: window.SRN.speak(" ".join(r["lines"])), "", "bell", big=False)
        o.say("Is that right? Nothing is saved yet.")
        o.buttons([("They said yes: save it", self._save, "primary", "check"), ("Change something", o.clear, "", None)])
        window.SRN.toView(".srn-now")

    def _save(self):
        r = state.call("desk_save", self._data(), True, self.link)
        if not r:
            return
        state.toast("Saved. It's on the board." if r["status"] == "open" else "Saved. A moderator looks at it first.", "ok")
        self.s.clear()
        self.s.title("Say this before you hang up")
        self.s.html('<blockquote class="srn-script">Thank you. I look for a neighbour now, and I phone you back with their first name and the time. '
                    'You pay them at your door, after the work. Nobody from here will ever ask for your card, a code or money in advance.</blockquote>')
        self.s.buttons([("See the job", lambda: router.go("bounty", r["id"]) if not self.link else router.go("family"), "primary", "arrow"), ("Next call", lambda: router.go("desk"), "", "chat")])

    def _phone(self):
        from ...Dialogs.Ask import Ask
        def run(val):
            parts = (val.get("text") or "").split("|")
            return anvil.server.call("admin_set_desk_phone", parts[0].strip(), parts[1].strip() if len(parts) > 1 else "")
        if alert(Ask(title="Phone number of the desk", text="Shown to everybody on this page. Leave it empty to show none. You may add hours after a bar: 514 555 0100 | weekdays 9 to 5", ok="Save",
                     text_field={"label": "Number", "min": 0, "optional": True, "value": self.info["phone"], "max": 90}, run=run), buttons=[], role="app-dialog", dismissible=True):
            router.go("desk")
