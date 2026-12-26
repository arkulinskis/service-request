from anvil import *
import anvil.js
import anvil.server
from anvil.js import window

from ._anvil_designer import SnowTemplate
from ... import build, router, sr, state

VISIT = {"called": "Asked to come", "coming": "On the way", "done": "Photos are in", "problem": "Not finished yet", "confirmed": "To pay",
         "paid": "Paid", "settled": "Paid and received", "off": "Not needed", "cant": "Couldn't come"}
FREE_HELP = "https://montreal.ca/en/how-to/apply-assistance-snow-removal"


class Snow(SnowTemplate):
    """Snow season mode. #snow my seasons, #snow/new[/<bounty>] a new one, #snow/<id> one season with its visits,
    #snow/join/<code> somebody opens a link (helper or deputy). The rules are in server_code/Snow.py."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.s = build.Stack(self.body)
        self.args = list(args)
        self.reading: dict = {}
        self._yard = None
        first = self.args[0] if self.args else ""
        self.dom_nodes["scene"].hidden = first in ("new", "join")
        if first == "join":
            self._join(self.args[1] if len(self.args) > 1 else "")
        elif not state.me():
            self._guest()
        elif first == "new":
            self._new(self.args[1] if len(self.args) > 1 else "")
        elif first:
            self._season(first)
        else:
            self._list()

    def after_open(self):
        node = self.dom_nodes["scene"]
        if not node.hidden:
            window.SRN.yard(node, sr.js(self._scene()))

    def _scene(self):
        R = self.reading
        return {"cm": R.get("cm") or R.get("asked") or 0, "clear": bool(R.get("clear")), "label": "" if R.get("cm") or not R.get("asked") else "CALLED"}

    def _head(self, title, text):
        self.dom_nodes["head_h"].textContent = title
        self.dom_nodes["head_p"].textContent = text

    # ------------------------------------------------------------------ the sky
    def _weather(self, s, lat=None, lng=None, depth=None):
        r = anvil.server.call("get_snow_report", lat, lng)
        rep = (r or {}).get("report") or {}
        f, m, e = rep.get("forecast"), rep.get("measured"), sr.esc
        rows, reading = [], None
        if f:
            cm = f.get("cm") or 0
            names = " and ".join(p["name"].lower() for p in f["periods"][:2] if p.get("name"))
            line = "%s cm of snow expected" % ("%g" % cm) if cm else "No snow amount in the forecast"
            rows.append('<div><small>Forecast</small><b>%s</b><span>%s, for %s</span></div>' % (e(line), e(f["place"]), e(names)))
            self.reading["cm"] = cm
            if cm:
                reading = {"kind": "forecast", "text": "Forecast for %s: %g cm" % (f["place"], cm)}
        if m:
            rows.append('<div><small>Measured now</small><b>%s cm on the ground</b><span>%s station, about %s km away</span></div>' % (
                m["cm"], e(m["station"]), int(round(m["km"]))))
            self.reading["cm"] = max(self.reading.get("cm") or 0, m["cm"])
        if rows:
            s.html('<div class="srn-sky">%s</div>' % "".join(rows))
        if rep.get("problem"):
            s.note(rep["problem"])
        if depth is not None and f and (f.get("cm") or 0) >= depth:
            s.note("The forecast reaches your %d cm. It is a forecast: look outside before you call." % depth)
        src = rep.get("source") or {}
        if src:
            s.html('<p class="srn-small">%s (<a href="%s" target="_blank" rel="noopener">licence</a>). A forecast can be wrong, and your street isn\'t the weather station. '
                   'This page looks at the weather only when you open it. It doesn\'t watch the sky by itself.</p>' % (e(src["text"]), e(src["licence"])))
        return reading

    # ------------------------------------------------------------------ signed out
    def _guest(self):
        s = self.s
        s.html('<ol class="srn-steps"><li><b>Agree once.</b> The same neighbour, the same steps, from how many centimetres, how much per visit.</li>'
               '<li><b>It snows.</b> One of you taps "It\'s snowing". No phoning around.</li>'
               '<li><b>It\'s clear.</b> They send a photo. You say "It\'s clear", and only then you owe that one visit.</li></ol>')
        s.sign_in("Sign in")
        s.rule()
        s.title("Tonight in Montréal")
        self._weather(s)
        self._city(s)

    def _city(self, s):
        s.html('<p class="srn-small">The City of Montréal has a <a href="%s" target="_blank" rel="noopener">free snow-removal service</a> for some seniors and people '
               'with reduced mobility. Places are limited and each borough has its own rules, so ask there first.</p>' % FREE_HELP)

    # ------------------------------------------------------------------ my seasons
    def _list(self):
        s = self.s
        r = build.quiet_call(s, "get_snow")
        if not r:
            return
        for x in r["seasons"]:
            s.html(self._season_row(x))
        if not r["seasons"]:
            s.title("Keep one good neighbour for the whole winter")
            s.say("You agree once on the depth and the price. After each snowfall there is one photo and one yes. You never pay in advance.")
        s.buttons([("Start a snow season", lambda: router.go("snow", "new"), "primary" if not [x for x in r["seasons"] if x["needs"]] else "", "snow")])
        s.rule()
        s.title("Tonight")
        spot = (state.me() or {}).get("spot") or {}
        self._weather(s, spot.get("lat"), spot.get("lng"))
        self._city(s)

    def _season_row(self, x):
        e = sr.esc
        who = {"poster": "with " + x["helper"] if x["helper"] else "waiting for a helper", "helper": "for " + x["poster"],
               "deputy": "deputy for " + x["helper"]}.get(x["role"], "")
        st = {"proposed": "Proposed", "asked": "Asked", "active": "On", "ended": "Ended", "declined": "Declined"}[x["status"]]
        return ('<a class="srn-line" href="%s"><span class="srn-line-t"><b>%s</b><span>%s · %s</span></span><span class="srn-line-r">%s<b>%s</b></span></a>' % (
            router.href("snow", x["id"]), e(x["what"]), e(who), e(x["area"]),
            '<em class="srn-need">%s</em>' % e(x["needs"]) if x["needs"] else '<em>%s</em>' % st, e(sr.money(x["price"]))))

    # ------------------------------------------------------------------ a new season
    def _new(self, bounty_id=""):
        s = self.s
        self._head("A new snow season", "Four short questions.")
        r = build.quiet_call(s, "get_snow")
        if not r:
            return
        self.N: dict = {"bounty_id": bounty_id or None, "what": "steps", "depth": 5, "price": None, "pay_method": "either", "ends": r["ends"], "place": {}}
        self.R = r
        self._draw_new()

    def _set(self, **kw):
        y = window.scrollY
        for name, box in self._boxes().items():
            self.N[name] = box.text
        self.N.update(kw)
        if "what" in kw:
            self.N["price"] = None
        self._draw_new()
        window.scrollTo(0, y)

    def _boxes(self):
        return {k: v for k, v in (("price", getattr(self, "price_box", None)), ("note", getattr(self, "note_box", None))) if v is not None}

    def _draw_new(self):
        s, N, R = self.s, self.N, self.R
        s.clear()
        s.title("1. Who clears it?")
        items = [(k["bounty"], k["helper"], "%s, %s" % (k["title"], k["address"]), "user") for k in R["known"]]
        items.append(("link", "A neighbour I know", "You get a link to give them", "send"))
        picked = N["bounty_id"] or ("link" if N["place"] else None)
        s.choices(items, picked, self._who, "srn-wide")
        if not R["known"]:
            s.small("Helpers from your finished jobs show up here. If you don't know anybody yet, post one snow job first and keep the person who does it well.")
        if N["place"]:
            s.html('<p class="srn-picked"><b>%s</b><br>%s</p>' % (sr.esc(N["place"].get("address") or "No street address yet"), sr.esc(N["place"].get("area") or "")))
            self.addr_box = s.field("Street address", N["place"].get("address") or "", "Only your helper sees it, after both of you said yes.", placeholder="1234 rue Drolet")
        s.title("2. What should be clear?")
        s.choices([(k, v, "", "snow" if k != "car" else "route") for k, v in R["whats"].items()], N["what"], lambda k: self._set(what=k))
        s.title("3. From how much snow?")
        s.choices([(d, "%d cm" % d, t, None) for d, t in ((2, "any real snow"), (5, "a normal snowfall"), (10, "a big one"), (15, "only storms"))], N["depth"], lambda k: self._set(depth=k))
        s.title("4. How much for each visit?")
        self.price_box = s.field("Dollars per visit", N["price"] or R["suggest"][N["what"]],
                                 "Our own suggestion for a medium job. From $%d to $%d. You pay after each visit, never for the season." % (R["min"], R["max"]), kind="number")
        s.choices([("cash", "Cash", "", "cash"), ("etransfer", "e-Transfer", "", "bank"), ("either", "Either", "", "wallet")], N["pay_method"], lambda k: self._set(pay_method=k))
        self.note_box = s.field("Anything to know? (not needed)", N.get("note") or "", multi=True, limit=400, placeholder="The shovel is behind the door. Salt is in the blue pail.")
        s.small("The season ends on %s. Either of you can end it any day before." % sr.fmt_date(N["ends"], {"day": "numeric", "month": "long", "year": "numeric"}))
        s.button("Propose the season", self._propose, "primary", "check")

    def _who(self, key):
        if key != "link":
            return self._set(bounty_id=key, place={})
        p = build.pick_address(self.N["place"])
        if p:
            self._set(bounty_id=None, place=p)

    def _propose(self):
        N = self.N
        data = {k: N[k] for k in ("bounty_id", "what", "depth", "pay_method", "ends")}
        data.update(price=self.price_box.text, note=self.note_box.text or "")
        if not N["bounty_id"]:
            if not N["place"]:
                return state.toast("Say who clears it first.", "error")
            data.update(N["place"], address=self.addr_box.text or "")
        r = state.call("season_start", data)
        if r:
            state.toast("Proposed", "ok")
            router.go("snow", r["id"])

    # ------------------------------------------------------------------ the link
    def _join(self, code):
        s = self.s
        self._head("Your neighbour asks", "One address for the winter, paid after each visit.")
        r = build.quiet_call(s, "get_season_invite", code)
        if not r:
            return s.button("See the board", lambda: router.go("board"))
        if r.get("yours"):
            return router.go("snow", r["yours"])
        i = r["invite"]
        what = "Step in when %s can't come" % i["helper"] if i["deputy"] else i["what"]
        s.html('<dl class="srn-facts"><dt>For</dt><dd>%s, in %s</dd><dt>What</dt><dd>%s</dd><dt>From</dt><dd>%s cm of snow</dd><dt>Pay</dt><dd>%s per visit, %s</dd><dt>Until</dt><dd>%s</dd></dl>' % (
            sr.esc(i["poster"]), sr.esc(i["area"]), sr.esc(what), i["depth"], sr.esc(sr.money(i["price"])), sr.esc(sr.PAY.get(i["pay"], "").lower()),
            sr.fmt_date(i["ends"], {"day": "numeric", "month": "long"})))
        s.small("%s says yes or no first. You see the street address after that." % i["poster"])
        if not state.me():
            return s.sign_in("Sign in to say yes")
        s.button("I'd like to do it", lambda: self._do_join(code), "primary", "hand")

    def _do_join(self, code):
        r = state.call("season_join", code)
        if r:
            state.toast("Sent. They say yes or no next.", "ok")
            router.go("snow", r["id"])

    # ------------------------------------------------------------------ one season
    def _season(self, sid):
        self.sid = sid
        r = build.quiet_call(self.s, "get_season", sid)
        if not r:
            self.dom_nodes["scene"].hidden = True
            return self.s.button("My snow seasons", lambda: router.go("snow"))
        self._draw_season(r["season"])

    def _again(self):
        y = window.scrollY
        self.s.clear()
        self._season(self.sid)
        window.SRN.yard(self.dom_nodes["scene"], sr.js(self._scene()))
        window.scrollTo(0, y)

    def _do(self, msg, fn, *args):
        r = state.call(fn, *args)
        if r is None:
            return self._again() if fn == "visit_step" else None
        if msg:
            state.toast(msg, "ok")
        self._again()
        return r

    def _step(self, v, step, msg="", ask=None):
        """One tap for a visit. ask = (question, placeholder, at least n letters)."""
        if ask is None:
            return self._do(msg, "visit_step", v["id"], step)
        from ...Dialogs.Ask import Ask
        done = alert(Ask(title=ask[0], ok="Send", text_field={"label": ask[1], "min": ask[2], "max": 200, "optional": not ask[2]},
                         run=lambda val: anvil.server.call("visit_step", v["id"], step, val.get("text") or "")), buttons=[], role="app-dialog", dismissible=True)
        if done:
            if msg:
                state.toast(msg, "ok")
            self._again()

    def _draw_season(self, d):
        s, r, e = self.s, d["role"], sr.esc
        other = d["helper"] if r == "poster" else d["poster"]
        self._head(d["what"], {"poster": "With %s" % (d["helper"] or "a neighbour you choose"), "helper": "For %s" % d["poster"],
                               "deputy": "You are the deputy of %s" % d["helper"]}.get(r, "") + ", from %d cm, %s per visit." % (d["depth"], sr.money(d["price"])))
        v, active = d.get("live"), d["status"] == "active"
        # ---- agreeing
        if d["status"] == "proposed":
            if r == "helper":
                s.say("%s asks if you'd like to clear the snow this winter. You get the street address when you say yes." % d["poster"])
                s.buttons([("Yes, I'll do it", lambda: self._do("The season is on", "season_answer", d["id"], True), "primary", "check"),
                           ("No thank you", lambda: self._do("", "season_answer", d["id"], False), "", None)])
            elif d.get("code"):
                s.link_box("#snow/join/" + d["code"], "Give this link to your neighbour. They see the area, the depth and the price, never your address.")
            else:
                s.say("Waiting for %s to say yes. They see it under Snow the next time they open the app." % other)
        elif d["status"] == "asked":
            if r == "poster":
                s.title("%s would like to do it" % d["helper"])
                s.html('<p class="srn-p"><a href="%s">Look at their page</a> first if you don\'t know them. If you say yes, they see your address.</p>' % router.href("neighbour", d["helper_id"]))
                s.buttons([("Yes, %s" % sr.first(d["helper"]), lambda: self._do("The season is on", "season_answer", d["id"], True), "primary", "check"),
                           ("No, somebody else", lambda: self._do("There's a new link", "season_answer", d["id"], False), "", None)])
            else:
                s.say("You said you'd like to. %s decides now." % d["poster"])
        elif not active:
            s.note("This season has ended.")
        # ---- the storm
        if active:
            self.reading["clear"] = bool(v and v["status"] == "done") or (not v and bool(d["visits"]) and d["visits"][0]["status"] in ("confirmed", "paid", "settled"))
            self.reading["asked"] = d["depth"] if v else 0   # a storm is on: the yard is white, its sign shows no number
            if v:
                self._visit(d, v)
            elif r in ("poster", "helper"):
                reading = self._weather(s, d["round"][0], d["round"][1], d["depth"])
                if r == "poster":
                    s.button("It's snowing, please come", lambda: self._do("%s is asked" % other, "visit_start", d["id"], reading), "primary", "snow")
                    s.small("%s sees it when they open the app. If it's urgent, phone them too." % other)
                else:
                    s.button("It's snowing, I'm coming", lambda: self._do("%s knows" % other, "visit_start", d["id"], reading), "primary", "snow")
            else:
                s.say("Nothing to do now. You're asked when %s can't come." % d["helper"])
        self._owed(d)
        if d.get("place") and r != "poster":
            s.html('<p class="srn-picked"><small>Address, only for you</small><br><b>%s</b><br><a target="_blank" rel="noopener" href="https://www.google.com/maps/dir/?api=1&destination=%s,%s">Directions</a>%s</p>' % (
                e(d["place"]["address"]), d["place"]["lat"], d["place"]["lng"], ("<br>" + e(d["note"])) if d.get("note") else ""))
        if active:
            self._deputy(d)
        self._book(d)
        if r in ("poster", "helper") and d["status"] in ("proposed", "asked", "active"):
            s.quiet("End this season", lambda: self._end(d))
        if r in ("poster", "helper") and d.get("helper_id"):
            s.quiet("Something is wrong: ask a moderator", lambda: sr.report("this snow season", user=d["poster_id"] if r == "helper" else d["helper_id"]))

    def _visit(self, d, v):
        s, r, st = self.s, d["role"], v["status"]
        first = sr.first(v["who"])
        g = s.group("srn-now")
        g.html('<ol class="srn-track">%s</ol>' % "".join('<li class="%s">%s</li>' % ("on" if on else "", t) for t, on in (
            ("Asked", True), ("On the way", st != "called"), ("Photos", st == "done"), ("Clear", False))))
        if v.get("reading"):
            g.small(v["reading"]["text"])
        if v["yours"]:
            if st == "called":
                g.title("Can you come?")
                g.buttons([("I'm coming", lambda: self._step(v, "coming", "They know"), "primary", "check"),
                           ("Not this time", lambda: self._step(v, "cant"), "", None)])
            else:
                g.title("Finish the snow, then send photos" if st == "coming" else "Still missing: %s" % v["note"])
                self._pair(g, "visit", v)
                g.photos("Before", lambda f, t: anvil.server.call_s("add_shot", "visit", v["id"], "before", f, t), self._again)
                g.photos("After", lambda f, t: anvil.server.call_s("add_shot", "visit", v["id"], "after", f, t), self._again)
                g.small("Stand in the same place for both. A photo's hidden data (place, phone) is removed on your phone, and photos are erased after 60 days.")
                g.buttons([("It's done", lambda: self._step(v, "done", "Sent"), "primary", "send"), ("I can't come after all", lambda: self._step(v, "cant"), "", None)])
            return
        if r == "poster":
            if st in ("called", "coming"):
                g.title("%s is asked" % first if st == "called" else "%s is on the way" % first)
                g.button("No need today", lambda: self._step(v, "off", "Called off"), "")
            else:
                g.title("%s says it's clear" % first if st == "done" else "%s was told what is missing" % first)
                self._pair(g, "visit", v)
                g.buttons([("It's clear, thank you", lambda: self._step(v, "ok", "Thank you!"), "primary", "check")] +
                          ([("Something is missing", lambda: self._step(v, "problem", "Sent", ("What is still missing?", "In a few words", 10)), "", None)] if st == "done" else []))
                g.small("One yes for this snowfall. You owe %s after it. Without an answer the photos count after 48 hours." % sr.money(v["price"]))
        else:
            g.title("%s: %s" % (v["who"], VISIT[st].lower()))

    def _pair(self, g, kind, v):
        sh = v.get("shots") or {}
        if sh.get("before") or sh.get("after"):
            g.html(window.SRN.pair(sr.js({"shots": sh, "api": str(anvil.server.get_api_origin()).rstrip("/")})))

    def _owed(self, d):
        s, r = self.s, d["role"]
        for v in d["visits"]:
            if v["status"] == "confirmed" and r == "poster":
                g = s.group("srn-pay")
                g.title("Pay %s %s" % (sr.first(v["who"]), sr.money(v["price"])))
                g.say(("In cash, or by e-Transfer to %s." % v["payout"]) if v.get("payout") and d["pay"] != "cash" else "In cash, straight to them.")
                g.button("I've paid", lambda v=v: self._step(v, "paid", "Noted", ("How did you pay?", "Cash, or the bank's reference number", 0)), "primary", "check")
            elif v["status"] in ("confirmed", "paid") and v["yours"]:
                g = s.group("srn-pay")
                g.title("%s for %s" % (sr.money(v["price"]), sr.fmt_date(v["day"])))
                g.say("They say it's paid. Look in your bank app, never at a link in an email." if v["status"] == "paid" else "It's clear, and this is owed to you.")
                g.button("I got it", lambda v=v: self._step(v, "got", "Done"), "primary" if v["status"] == "paid" else "", "check")

    def _deputy(self, d):
        s, r, dep = self.s, d["role"], d.get("deputy")
        if dep and not dep["ok"] and r == "poster":
            g = s.group("srn-now")
            g.title("%s could step in when %s can't come" % (dep["name"], sr.first(d["helper"])))
            g.say("They would see your address only on the days they come.")
            g.buttons([("Fine with me", lambda: self._do("Good", "season_deputy", d["id"], "yes"), "primary", "check"), ("No", lambda: self._do("", "season_deputy", d["id"], "no"), "", None)])
        elif dep:
            s.say("Deputy: %s%s" % (dep["name"], "" if dep["ok"] else " (waiting for %s's yes)" % sr.first(d["poster"])))
            s.quiet("Remove the deputy", lambda: self._do("", "season_deputy", d["id"], "remove"))
        elif r == "helper":
            if d.get("deputy_code"):
                s.link_box("#snow/join/" + d["deputy_code"], "Give this link to a friend who can step in. %s says yes to them first." % sr.first(d["poster"]))
            else:
                s.button("Name a deputy for the days I can't", lambda: self._do("", "season_deputy", d["id"], "link"), "", "users", big=False)

    def _book(self, d):
        s = self.s
        rows = [v for v in d["visits"] if v["status"] not in ("off",)]
        if rows:
            s.title("This winter: %s, %s" % (sr.plural(d["count"], "visit"), sr.money(d["total"])))
            s.html('<table class="srn-table"><tbody>%s</tbody></table>' % "".join(
                "<tr><td><b>%s</b></td><td>%s</td><td>%s</td><td class='n'>%s</td></tr>" % (sr.fmt_date(v["day"], {"day": "numeric", "month": "short"}), sr.esc(v["who"]),
                                                                                         sr.esc(VISIT[v["status"]]), sr.esc(sr.money(v["price"])) if v["status"] != "cant" else "") for v in rows))
            last = next((v for v in rows if (v.get("shots") or {}).get("after")), None)
            if last and not d.get("live"):
                self._pair(s, "visit", last)
            if d["role"] in ("poster", "helper"):
                s.button("Print the season book", lambda: router.go("book", d["id"]), "", "print", big=False)
        if d.get("log"):
            s.html('<details class="srn-log"><summary>Everything that happened</summary><ul>%s</ul></details>' % "".join(
                "<li><time>%s</time> %s</li>" % (sr.fmt_datetime(x["at"]), sr.esc(x["text"])) for x in reversed(d["log"])))

    def _end(self, d):
        from ...Dialogs.Ask import Ask
        if alert(Ask(title="End this season?", text="Nothing more is owed for the rest of the winter. Visits already done still are.", ok="End it", danger=True,
                     text_field={"label": "A word for them", "min": 0, "optional": True, "max": 200},
                     run=lambda val: anvil.server.call("season_end_now", d["id"], val.get("text") or "")), buttons=[], role="app-dialog", dismissible=True):
            self._again()
