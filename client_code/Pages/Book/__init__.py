from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import BookTemplate
from ... import build, lifetime, router, sr

STATE = {"confirmed": "To pay", "paid": "Paid", "settled": "Paid and received", "done": "Photos in", "problem": "Open", "called": "Open", "coming": "Open"}


class Book(BookTemplate):
    """The printable season book (#book/<season>): part of the print pack. The same facts are free on the season's page."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        s = self.s = build.Stack(self.body)
        self.sid = args[0] if args else ""
        if lifetime.gate_on() and not lifetime.unlocked():
            s.say("The season book is one clean page to print or save as a PDF: every visit, who came, when it was clear and when it was paid. Handy for a landlord, a co-op or the family.")
            s.say("It's part of the print pack. All the same facts stay free on the season's page.")
            s.buttons([("See the print pack", lambda: lifetime.offer("The season book"), "primary", "print"), ("Back to the season", lambda: router.go("snow", self.sid), "", None)])
            return
        r = build.quiet_call(s, "get_season_book", self.sid)
        if not r:
            return
        b, e = r["book"], sr.esc
        s.buttons([("Print or save as PDF", lambda: window.print(), "primary", "print"), ("Back to the season", lambda: router.go("snow", self.sid), "", None)])
        rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td class='n'>%s</td></tr>" % (
            sr.fmt_date(x["day"]), e(x["who"]), e(x["reading"] or "-"), sr.fmt_datetime(x["ok"]) or "-", e(STATE.get(x["status"], "")), e(sr.money(x["price"]))) for x in b["rows"])
        self.dom_nodes["sheet"].innerHTML = (
            '<article class="srn-sheet srn-booksheet"><h2>Snow season book</h2><dl class="srn-facts"><dt>What</dt><dd>%s, from %s cm</dd><dt>Where</dt><dd>%s%s</dd><dt>For</dt><dd>%s</dd><dt>By</dt><dd>%s</dd>'
            '<dt>Season</dt><dd>%s to %s</dd></dl><table class="srn-table"><thead><tr><th>Day</th><th>Who came</th><th>Reason noted</th><th>Clear</th><th>Money</th><th class="n">Price</th></tr></thead><tbody>%s</tbody></table>'
            '<p class="srn-total">%s cleared, <b>%s</b></p><p class="srn-small">Written by the two neighbours in Service Request. It is their record, not a receipt from a company.</p></article>') % (
            e(b["what"]), b["depth"], e(b["address"] + ", " if b["address"] else ""), e(b["area"]), e(b["poster"]), e(b["helper"]), sr.fmt_date(b["from"]), sr.fmt_date(b["ends"]), rows,
            sr.plural(len([x for x in b["rows"] if x["status"] in ("confirmed", "paid", "settled")]), "visit"), e(sr.money(b["total"])))
