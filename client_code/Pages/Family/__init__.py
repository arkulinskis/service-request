from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import FamilyTemplate
from ... import build, router, sr, state


class Family(FamilyTemplate):
    """Family helper. #family my links (both sides), #family/join/<code> the other person agrees, #family/for/<id> what a
    helper sees and does for the parent. Rules and limits: server_code/Family.py."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.s = build.Stack(self.body)
        self.args = list(args)
        if args and args[0] == "join":
            self._join(args[1] if len(args) > 1 else "")
        elif not state.me():
            self.s.html('<ul class="srn-read"><li>A daughter or a son can post the job, look at the offers and check the photos.</li>'
                        '<li>The person being helped says yes first, sees every step, and can end it with one tap.</li>'
                        '<li>Money goes straight from them to the neighbour. A family helper never touches it.</li></ul>')
            self.s.sign_in()
        elif args and args[0] == "for" and len(args) > 1:
            self._for(args[1])
        else:
            self._list()

    def _call(self, fn, *args):
        r = state.call(fn, *args)
        if r:
            self.s.clear()
            self._list()
        return r

    # ------------------------------------------------------------------ my links
    def _list(self):
        s = self.s
        r = build.quiet_call(s, "get_family")
        if not r:
            return
        for x in r["links"]:
            self._link(x, r)
        s.title("Add somebody" if r["links"] else "Who helps whom?")
        if not r["named"]:
            s.html('<p class="srn-p">First, <a href="#profile">add your first name</a>, so they know who is asking.</p>')
        s.choices([("parent", "I'd like help", "Somebody looks after my jobs with me", "home"), ("child", "I help somebody", "My mother, my uncle, my neighbour", "users")], None, self._make, "srn-wide")

    def _make(self, side):
        from ...Dialogs.Ask import Ask
        box: dict = {}

        def run(val):
            box["r"] = anvil.server.call("family_invite", side, val.get("text") or "")
            return box["r"]
        if alert(Ask(title="Who are they to you?", ok="Make the link", text_field={"label": "Daughter, son, neighbour", "min": 0, "max": 40, "optional": True}, run=run), buttons=[], role="app-dialog", dismissible=True):
            self.s.clear()
            self._list()

    def _link(self, x, r):
        s, name, parent = self.s, x["other"] or "somebody", x["side"] == "parent"
        g = s.group("srn-part")
        if x["status"] == "invited":
            g.title("Waiting for the other person")
            g.link_box("#family/join/" + x["code"], "Open this on their phone, or send it to them. " + ("You say the last yes when you see their name." if parent else "It works only after they agree."))
            return g.quiet("Cancel this link", lambda: self._call("family_end", x["id"]))
        if x["status"] == "asked":
            if not parent:
                g.title("Waiting for %s to say yes" % name)
                return g.quiet("Cancel", lambda: self._call("family_end", x["id"]))
            g.title("%s would like to help you" % name)
            g.say("They could post jobs at your saved address, pick a helper up to %s, and check the work. They can't pay, change your address or read your chats." % sr.money(x["cap"]))
            t = g.tick("Yes, I know %s and I want this" % name)
            return g.buttons([("I agree", lambda: self._call("family_answer", x["id"], True, bool(t.checked)), "primary", "check"), ("No", lambda: self._call("family_answer", x["id"], False), "", None)])
        if x["status"] == "ended":
            return g.small("Family help with %s ended on %s." % (name, sr.fmt_date(x["ended"])))
        g.title(("%s helps you" if parent else "You help %s") % name)
        if not parent:
            g.button("Open %s's jobs" % sr.first(name), lambda: router.go("family", "for", x["id"]), "primary", "clipboard")
        p = x.get("place")
        g.html('<p class="srn-p"><b>Address for jobs:</b> %s</p>' % sr.esc(p["address"] + ", " + p["area"] if p else "none yet"))
        if x.get("new_place"):
            np = x["new_place"]
            if parent:
                g.note("%s suggests another address: %s, %s" % (name, np["address"], np["area"]))
                g.buttons([("That's right", lambda: self._call("family_place_answer", x["id"], True), "primary", "check"), ("No, keep mine", lambda: self._call("family_place_answer", x["id"], False), "", None)])
            else:
                g.small("You suggested %s. It counts when %s says yes." % (np["address"], name))
        g.button("Change the address" if parent and p else "Save the address" if parent else "Suggest an address", lambda: self._place(x), "", "pin", big=False)
        if parent:
            g.say("Limit: %s for one job, %d jobs a week." % (sr.money(x["cap"]), r["posts"]))
            g.button("Change the limit", lambda: self._cap(x, r), "", "edit", big=False)
        if x["log"]:
            g.html('<details class="srn-log" %s><summary>What was done, and by whom</summary><ul>%s</ul></details>' % ("open" if parent else "", "".join(
                "<li><time>%s</time> <b>%s</b> %s</li>" % (sr.fmt_datetime(l["at"]), sr.esc(l["who"]), sr.esc(l["text"])) for l in x["log"])))
        g.quiet("End the family help now", lambda: self._call("family_end", x["id"]))

    def _place(self, x):
        p = build.pick_address(x.get("place"))
        if not p:
            return
        from ...Dialogs.Ask import Ask
        if alert(Ask(title="The street address", text=p["area"], ok="Save", text_field={"label": "Number and street", "min": 5, "max": 160, "value": p["address"]},
                     run=lambda v: anvil.server.call("family_place", x["id"], dict(p, address=v["text"]))), buttons=[], role="app-dialog", dismissible=True):
            self.s.clear()
            self._list()

    def _cap(self, x, r):
        from ...Dialogs.Ask import Ask
        if alert(Ask(title="Limit for one job", ok="Save", numbers=[{"label": "Dollars", "min": 20, "max": r["cap_max"], "value": x["cap"]}],
                     run=lambda v: anvil.server.call("family_cap", x["id"], v["n1"])), buttons=[], role="app-dialog", dismissible=True):
            self.s.clear()
            self._list()

    # ------------------------------------------------------------------ the other person agrees
    def _join(self, code):
        s = self.s
        r = build.quiet_call(s, "get_family_invite", code)
        if not r:
            return
        i = r["invite"]
        parent = i["you"] == "parent"
        self.dom_nodes["head_h"].textContent = "%s would like to help you" % i["from"] if parent else "%s asks for your help" % i["from"]
        self.dom_nodes["head_p"].textContent = "Read this first. You can end it any day, with one tap."
        if i["own"]:
            return s.note("This is your own link. The other person opens it, signed in as themselves.")
        s.html('<ul class="srn-read"><li>%s</li><li>%s</li><li>%s</li></ul>' % (
            ("They can post small jobs at the address you save, pick a helper up to %s and check the photos." if parent else "You can post small jobs at their address, pick a helper up to %s and check the photos.") % sr.money(i["cap"]),
            "They can never pay, change your address or read your chats." if parent else "You can't pay for them, change their address or read their chats.",
            "Every step is written down, and you see it." if parent else "They see everything you do here."))
        if not state.me():
            return s.sign_in("Sign in to answer")
        t = s.tick("Yes, I know %s and I agree" % i["from"])

        def go():
            a = state.call("family_accept", code, bool(t.checked))
            if a:
                state.toast("Agreed" if a["status"] == "active" else "Sent. They say the last yes.", "ok")
                router.go("family")
        s.button("I agree", go, "primary", "check")

    # ------------------------------------------------------------------ helping
    def _do(self, link, action, *args):
        return anvil.server.call("family_do", link, action, list(args))

    def _for(self, link):
        s = self.s
        self.link = link
        fam = anvil.server.call("get_family")
        x = next((l for l in fam.get("links") or [] if l["id"] == link and l["status"] == "active"), None)
        if x is None:
            s.note("This family help has ended.")
            return s.button("Family helper", lambda: router.go("family"))
        name = sr.first(x["other"])
        self.dom_nodes["head_h"].textContent = "%s's jobs" % name
        self.dom_nodes["head_p"].textContent = "%s sees everything you do here. They pay the helper themselves." % name
        if x.get("place"):
            s.button("Post a job for %s" % name, lambda: self._post(x), "primary", "plus")
        else:
            s.note("%s hasn't saved an address yet. Suggest one, and they say yes." % name)
        jobs = self._do(link, "jobs").get("jobs") or []
        for j in [j for j in jobs if j["status"] in sr.LIVE][:10]:
            self._job(x, j)
        snow = self._do(link, "snow")
        for q in [q for q in snow.get("seasons") or [] if q["status"] == "active" and q["role"] == "poster"]:
            g = s.group("srn-part")
            g.title("%s with %s" % (q["what"], q["helper"]))
            v = (self._do(link, "season", q["id"]).get("season") or {}).get("live")
            if v is None:
                g.button("It's snowing, please come", lambda q=q: self._after(self._do(link, "come", q["id"])), "", "snow")
            elif v["status"] == "done":
                g.html(window.SRN.pair(sr.js({"shots": v["shots"], "api": str(anvil.server.get_api_origin()).rstrip("/")})))
                g.button("It's clear", lambda v=v: self._after(self._do(link, "step", v["id"], "ok")), "primary", "check")
            else:
                g.say("%s: %s" % (v["who"], {"called": "asked to come", "coming": "on the way"}.get(v["status"], "finishing up")))
        if not [j for j in jobs if j["status"] in sr.LIVE]:
            s.say("No job is running now.")

    def _after(self, r, msg="Done"):
        if r.get("ok") is False:
            state.toast(r["error"], "error")
            return
        state.toast(msg, "ok")
        self.s.clear()
        self._for(self.link)

    def _job(self, x, j):
        g = self.s.group("srn-part")
        g.title(j["title"])
        g.say("%s · %s" % (sr.STATUS.get(j["status"], j["status"]), sr.money(j["base"])))
        if j["status"] == "open" and j["offers"]:
            b = self._do(self.link, "job", j["id"]).get("bounty") or {}
            for o in [o for o in b.get("offers_list") or [] if o["status"] == "pending"]:
                rec = o["helper"]["record"]
                g.html('<p class="srn-p"><b><a href="%s">%s</a></b>, %s, %s jobs done%s<br>"%s"</p>' % (
                    router.href("neighbour", o["helper"]["id"]), sr.esc(o["helper"]["name"]), sr.esc(sr.money(o["ask"])), rec.get("jobs") or 0,
                    (", " + sr.esc(o["checks"])) if o.get("checks") else "", sr.esc(o["message"])))
                g.button("Pick %s" % sr.first(o["helper"]["name"]), lambda o=o: self._after(self._do(self.link, "pick", o["id"]), "Picked"), "", "check", big=False)
        elif j["status"] == "submitted":
            b = self._do(self.link, "job", j["id"]).get("bounty") or {}
            g.html('<div class="sr-photos">%s</div>' % "".join('<img src="%s" alt="Photo of the finished job">' % sr.photo(k, True) for k in (b.get("proof") or {}).get("photos") or []))
            if (b.get("shots") or {}).get("after"):
                g.html(window.SRN.pair(sr.js({"shots": b["shots"], "api": str(anvil.server.get_api_origin()).rstrip("/")})))
            ticks = [g.tick(c, True) for c in b.get("checklist") or []]
            note = g.field("What was missing? (only if something isn't ticked)", limit=300)
            g.button("Check the work", lambda: self._after(self._do(self.link, "check", j["id"], [bool(t.checked) for t in ticks], note.text or ""), "Checked"), "primary", "check")
        elif j["status"] == "validated":
            g.say("%s pays the helper now, and says so in their own account." % sr.first(x["other"]))

    def _post(self, x):
        self.s.clear()
        s, C = self.s, sr.catalog()
        s.title("What is needed?")
        V = {"task": "sidewalk", "size": "small", "when": "week", "pay_method": "cash"}
        from ..Simple import NAMES
        task = DropDown(items=[(C["by_key"][k]["name"], k) for k in NAMES if k in C["by_key"]], selected_value="sidewalk", role=["srn-in"])
        when = DropDown(items=[("Any day this week", "week"), ("Today", "today"), ("Tomorrow", "tomorrow")], role=["srn-in"])
        for c, label in ((task, "Job"), (when, "When")):
            s.add(c)
            state.set_control_attr(c, "aria-label", label)
        price = s.field("Dollars", 20, "Up to %s for one job." % sr.money(x["cap"]), kind="number")
        note = s.field("Anything to know?", multi=True, limit=400)

        def go():
            r = anvil.server.call("simple_job", dict(V, task=task.selected_value, when=when.selected_value, base=price.text, note=note.text or ""), x["id"])
            self._after(r, "Posted at %s" % x["place"]["address"])
        s.buttons([("Post it", go, "primary", "check"), ("Back", lambda: router.go("family", "for", x["id"]), "", None)])
