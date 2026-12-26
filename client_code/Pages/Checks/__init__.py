from anvil import *
import anvil.server

from ._anvil_designer import ChecksTemplate
from ... import build, router, sr, state


def checks_html(c):
    """The badge: every fact with who and when, and what nobody checked."""
    e = sr.esc
    rows = "".join('<li><b>%s</b><span>%s</span></li>' % (e(i["text"]), e(", ".join(x for x in (
        ("knows them as: " + i["known"].lower()) if i.get("known") else "", sr.fmt_date(i["at"]) if i.get("at") else "", ('"%s"' % i["note"]) if i.get("note") else "") if x)))
                   for i in c["items"])
    return '<div class="srn-badge"><h3>Checked</h3>%s<h3>Not checked</h3><p>%s</p></div>' % (
        "<ul>%s</ul>" % rows if rows else "<p>Nothing yet.</p>", e(", ".join(c["not_checked"])))


class Checks(ChecksTemplate):
    """References and checks. #checks mine, #checks/ref/<code> give somebody a reference, #checks/<user id> what was
    checked about one neighbour. No identity papers, ever (server_code/Checks.py)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.s = build.Stack(self.body)
        if args and args[0] == "ref":
            return self._give(args[1] if len(args) > 1 else "")
        if args:
            r = build.quiet_call(self.s, "get_checks", args[0])
            if r:
                self.dom_nodes["head_h"].textContent = "What we know about %s" % r["name"]
                self.s.html(checks_html(r["checks"]))
                self.s.html('<p class="srn-p"><a href="%s">Jobs and reviews of %s</a> say more than any badge.</p>' % (router.href("neighbour", args[0]), sr.esc(r["name"])))
            return
        if not state.me():
            self.s.say("A neighbour can vouch for you by name, through a link. The person who runs the board can note that they met you. We never ask for a copy of an identity card, and we store none.")
            return self.s.sign_in()
        self._mine()

    def _mine(self):
        s = self.s
        r = build.quiet_call(s, "get_my_checks")
        if not r:
            return
        s.html(checks_html(r["checks"]))
        s.title("Ask somebody who knows you")
        self.named = s.field("Their first name", limit=40, hint="You get a link to give them. They write how they know you, under their own name.")
        s.button("Make the link", self._ask, "primary", "send")
        for w in r["waiting"]:
            g = s.group("srn-part")
            g.link_box("#checks/ref/" + w["code"], "Waiting for %s. Give them this link:" % w["named"])
            g.quiet("Cancel this one", lambda w=w: self._remove(w["id"]))
        for m in r["mine"]:
            s.quiet("Remove the line from %s" % m["by"], lambda m=m: self._remove(m["id"]))
        for g in r["given"]:
            s.quiet("Take back my reference for %s" % g["person"], lambda g=g: self._remove(g["id"]))
        s.small("We never ask for identity papers. If somebody asks you for a photo of your card or your social insurance number, say no and report them.")

    def _ask(self):
        if state.call("ask_reference", self.named.text or ""):
            self.s.clear()
            self._mine()

    def _remove(self, cid):
        if state.call("remove_check", cid):
            self.s.clear()
            self._mine()

    def _give(self, code):
        s = self.s
        r = build.quiet_call(s, "get_reference", code)
        if not r:
            return
        self.dom_nodes["head_h"].textContent = "Do you know %s?" % r["person"]
        self.dom_nodes["head_p"].textContent = "Your first name and your answer will be shown on their page."
        if r["own"]:
            return s.note("This is your own link. Give it to %s." % r["named"])
        if not state.me():
            return s.sign_in("Sign in to answer")
        self.known = None
        self.how = s.group("srn-plain")
        self._how(r["how"])
        note = s.field("One true sentence (not needed)", limit=160, placeholder="Shovelled my walk for two winters.")
        t = s.tick("I know this person myself, and what I say is true")

        def answer(yes):
            a = state.call("give_reference", code, yes, self.known or "", note.text or "", bool(t.checked))
            if a:
                s.clear()
                s.title("Thank you" if yes else "That's fine")
                s.say("It's on their page now. You can take it back any day here." if yes else "They aren't told why.")
        s.buttons([("Give the reference", lambda: answer(True), "primary", "check"), ("I'd rather not", lambda: answer(False), "", None)])

    def _how(self, how):
        self.how.clear()
        self.how.title("How do you know each other?")

        def pick(k):
            self.known = k
            self._how(how)
        self.how.choices([(h, h, "", None) for h in how], self.known, pick, "srn-tight")
