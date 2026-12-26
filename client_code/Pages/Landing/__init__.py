from anvil import *
from anvil.js import window

from ._anvil_designer import LandingTemplate
from ... import sr, state

YT_VIDEO = "m69yABTW8A0"
# The step-by-step how-to video (APP_MAKER/youtube/watch_both.py), the second frame in the Watch section.
YT_HOWTO = "S0pFpqtUcvM"


class Landing(LandingTemplate):
    """What visitors see first (also #landing = "About" for members): a small snowed-in yard you can clear yourself (3D,
    theme/assets/sr-nd.js, with buttons that do the same), the snow season, the ways to post, what protects you, the
    40 tasks, FAQ and the videos."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        me = state.me()
        self.guest_cta.visible = not me
        self.member_cta.visible = bool(me)
        self.wall_panel.items = [{"t": t, "member": bool(me)} for t in sr.catalog()["tasks"]]
        self.dom_nodes["yt_cover"].addEventListener("click", self._play)
        self.dom_nodes["yt_cover_howto"].addEventListener("click", self._play_howto)

    def after_open(self):
        window.SRN.yard(self.dom_nodes["yard"], sr.js({"landing": True}))

    def job_click(self, event):
        window.SRN.job(event.currentTarget.getAttribute("data-srn-job"))

    def go_click(self, event):
        window.SRN.go()

    def _play(self, event):
        """Swap the video's cover for YouTube's player (privacy-enhanced); nothing loads from YouTube before this click."""
        self.dom_nodes["yt_frame"].innerHTML = (
            '<iframe src="https://www.youtube-nocookie.com/embed/' + YT_VIDEO + '?autoplay=1&rel=0&playsinline=1" '
            'title="Service Request video" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen '
            'referrerpolicy="strict-origin-when-cross-origin"></iframe>')


    def _play_howto(self, event):
        """Swap the how-to video's cover for YouTube's player (privacy-enhanced); nothing loads from YouTube before this click."""
        self.dom_nodes["yt_frame_howto"].innerHTML = (
            '<iframe src="https://www.youtube-nocookie.com/embed/' + YT_HOWTO + '?autoplay=1&rel=0&playsinline=1" '
            'title="Service Request how-to video" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen '
            'referrerpolicy="strict-origin-when-cross-origin"></iframe>')
