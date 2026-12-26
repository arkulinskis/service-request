from anvil import *
import anvil.server

from ._anvil_designer import StopsTemplate
from ... import build, router, sr


class Stops(StopsTemplate):
    """The safety stop list (#stops): what is refused before posting, why, and the official registers. With a box to try
    your own sentence (server_code/Safety.py; nothing typed here is kept)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        s = self.s = build.Stack(self.body)
        self.box = s.field("Try your job", "", "Nothing you type here is kept.", limit=300, placeholder="Brush the snow off my car roof")
        self.box.add_event_handler("pressed_enter", lambda **e: self._try())
        s.button("Is it fine?", self._try, "primary", "check")
        self.out = s.group("srn-stops")
        r = anvil.server.call("get_stop_list")
        s.html('<div class="srn-stoplist">%s</div>' % build.stops_html(r["items"]))
        s.html('<p class="srn-small">The links go to the public registers of Québec. We aren\'t connected to them, and we don\'t check licences for you. '
               'This list catches words, not dangers: if a job feels wrong when you get there, don\'t do it. <a href="#rules">All rules</a></p>')

    def _try(self):
        r = anvil.server.call("check_job_text", self.box.text or "")
        self.out.clear()
        if r["stops"]:
            self.out.html(build.stops_html(r["stops"]))
        elif (self.box.text or "").strip():
            self.out.note("Nothing on the stop list. You can post it.")
            self.out.button("Post it", lambda: router.go("simple"), "", "plus", big=False)
