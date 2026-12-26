"""Building a page in Python, top to bottom: big text, one clear action, few boxes. Used by the snow, simple, desk,
family, circle, trips, checks, posters, prices and stop-list pages, whose content depends on where somebody is.

    s = Stack(self.body)              a LinearPanel in the page's template
    s.title("Tonight"); s.say("..."); s.note("..."); s.html("<b>..</b>")      text (html: escape values with sr.esc)
    s.button("Clear, thank you", self._ok, "primary", "check")                 one button
    s.buttons([("Yes", fn, "primary", "check"), ("No", fn2, "", None)])        a row
    s.choices([(key, label, small text, icon)], picked, fn)                    big tiles, fn(key)
    box = s.field("Your street address", value, hint="...")                    a labelled TextBox (multi=True: TextArea)
    s.link_box("#snow/join/abc", "Send this link to ...")                      a link to copy, with its QR code
    s.photos(label, send)                                                      add a photo; send(full, thumb) -> reply
"""
import anvil
from anvil import Button, CheckBox, HtmlTemplate, Label, LinearPanel, TextArea, TextBox
import anvil.server
from anvil.js import window

from . import router, sr, state


def full_link(target):
    return window.location.origin + window.location.pathname + target


def sign_in_then(target=None, page="signup"):
    router.remember_after(target or window.location.hash)
    window.location.hash = "#auth/" + page if page else "#auth"


class Stack(object):
    def __init__(self, panel):
        self.panel = panel

    def clear(self):
        self.panel.clear()

    def add(self, c):
        self.panel.add_component(c)
        return c

    # ---- text
    def title(self, text, level=2, role="srn-h"):
        c = self.add(Label(text=text, role=[role]))
        state.heading(c, level)
        return c

    def say(self, text, role="srn-p"):
        return self.add(Label(text=text, role=[role]))

    def small(self, text):
        return self.say(text, "srn-small")

    def note(self, text, kind="note"):
        c = self.add(Label(text=text, role=["msg-" + kind]))
        return c

    def html(self, html, cls=""):
        return self.add(HtmlTemplate(html='<div class="srn-html %s">%s</div>' % (cls, html)))

    def rule(self):
        return self.html('<div class="srn-rule" aria-hidden="true"></div>')

    def group(self, role="srn-group"):
        """A part of the page of its own (another Stack)."""
        p = LinearPanel(role=["srn-stack", role])
        self.add(p)
        return Stack(p)

    # ---- actions
    def _btn(self, text, fn, kind="", icon=None, big=True):
        role = ["btn", "srn-btn"] + (["btn-" + kind] if kind else []) + (["btn-lg"] if big else []) + (["ic-" + icon] if icon else [])
        b = Button(text=text, role=role)

        def click(**event_args):
            b.enabled = False
            try:
                fn()
            finally:
                b.enabled = True
        b.add_event_handler("click", click)
        return b

    def button(self, text, fn, kind="", icon=None, big=True):
        return self.add(self._btn(text, fn, kind, icon, big))

    def buttons(self, items, big=True):
        row = anvil.FlowPanel(role=["srn-row"])
        for text, fn, kind, icon in items:
            row.add_component(self._btn(text, fn, kind, icon, big))
        return self.add(row)

    def quiet(self, text, fn):
        """A small text button for the rare thing (end, remove, report)."""
        b = Button(text=text, role=["link-btn", "srn-quiet"])
        b.add_event_handler("click", lambda **e: fn())
        return self.add(b)

    def choices(self, items, picked, fn, cols=""):
        row = anvil.FlowPanel(role=["srn-tiles"] + ([cols] if cols else []))
        for key, label, sub, icon in items:
            on = key == picked
            b = Button(text=label + ("\n" + sub if sub else ""), role=["srn-tile"] + (["srn-on"] if on else []) + (["ic-" + icon] if icon else []))
            b.add_event_handler("click", lambda key=key, **e: fn(key))
            row.add_component(b)
            state.set_control_attr(b, "aria-pressed", "true" if on else "false")
        return self.add(row)

    # ---- asking
    def field(self, label, value="", hint="", multi=False, limit=160, kind=None, placeholder=""):
        c = TextArea(text=value, placeholder=placeholder, role=["srn-in"]) if multi else TextBox(text=value, placeholder=placeholder, role=["srn-in"])
        if kind and not multi:
            setattr(c, "type", kind)
        self.add(Label(text=label, role=["srn-label"]))
        self.add(c)
        state.set_control_attr(c, "aria-label", label)
        state.set_control_attr(c, "maxlength", limit)
        if hint:
            self.small(hint)
        return c

    def tick(self, text, on=False):
        return self.add(CheckBox(text=text, checked=on, role=["srn-check"]))

    def link_box(self, target, text):
        """A link for somebody else: read it, copy it, or let them scan it. Nothing is sent by the app."""
        url = full_link(target)
        self.say(text)
        self.html('<div class="srn-link"><div class="srn-qr" role="img" aria-label="QR code of the link"></div><b>%s</b></div>' % sr.esc(url))
        window.SRN.qr(url)
        self.button("Copy the link", lambda: sr.copy(url, "Link"), "primary", "copy")

    def photos(self, label, send, done=None):
        from .Components.Uploader import Uploader
        u = Uploader()
        u.sender = send
        u.setup(3, label)
        u.on_done = done
        return self.add(u)

    def sign_in(self, text="Sign in to go on"):
        self.buttons([(text, lambda: sign_in_then(page=""), "primary", "user"), ("I'm new here", sign_in_then, "", "plus")])


def quiet_call(stack, fn, *args):
    """A read whose expected problem is shown on the page itself. Returns the reply or None."""
    r = anvil.server.call(fn, *args)
    if isinstance(r, dict) and r.get("ok") is False:
        stack.note(r.get("error") or "That didn't work.")
        return None
    return r


def pick_address(current=None):
    """The map pin plus the street address, in two plain steps. Returns {lat, lng, area, address} or None."""
    current = current or {}
    spot = (state.me() or {}).get("spot") or {}
    p = sr.pick_spot(title="Where is it?", ok="That's the place", pin_label="Here", text="Search the street, or tap the map. Neighbours see only the area.",
                     label=current.get("area") or "", lat=current.get("lat") or spot.get("lat"), lng=current.get("lng") or spot.get("lng"))
    if not p:
        return None
    return {"lat": p["lat"], "lng": p["lng"], "area": p["label"], "address": current.get("address") or p.get("street") or ""}


def stops_html(stops):
    """The kind refusal: why, what is fine instead, and the official registers."""
    out = []
    for x in stops:
        links = "".join('<li><a href="%s" target="_blank" rel="noopener">%s</a></li>' % (sr.esc(a["url"]), sr.esc(a["text"])) for a in x["links"])
        out.append('<div class="srn-stop"><h3>%s: not for the board</h3><p>%s</p>%s<ul>%s</ul></div>' % (
            sr.esc(x["title"]), sr.esc(x["why"]), ("<p><b>What is fine:</b> %s</p>" % sr.esc(x["instead"])) if x["instead"] else "", links))
    return "".join(out)
