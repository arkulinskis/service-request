from anvil import *
import anvil.server

from ._anvil_designer import BlockTemplate
from ... import build, router, sr, state


class Block(BlockTemplate):
    """The page behind a street poster (#block/<code>, public): post a job on this block in a few questions, or do one."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        s = self.s = build.Stack(self.body)
        code = args[0] if args else ""
        r = build.quiet_call(s, "get_block", code)
        if not r:
            s.button("See the board", lambda: router.go("board"), "primary", "search")
            return
        b, C = r["block"], sr.catalog()
        router.set_title(b["name"])
        self.dom_nodes["head_h"].textContent = b["headline"]
        self.dom_nodes["head_p"].textContent = "%s, %s" % (b["name"], b["area"])
        s.title("I need something done")
        s.choices([(k, C["by_key"][k]["name"], "from %s" % sr.money(C["by_key"][k]["prices"][0]), sr.cat(C["by_key"][k]["cat"])["icon"]) for k in b["tasks"] if k in C["by_key"]] +
                  [("other", "Something else", "", "sparkle")], None, lambda k: router.go("simple", k, code))
        s.small("You say what, when and how much. Neighbours offer, you pick one. Only that person sees your address.")
        s.title("I can help")
        if r["jobs"]:
            s.html("".join('<a class="srn-line" href="%s"><span class="srn-line-t"><b>%s</b><span>%s · %s</span></span><span class="srn-line-r"><b>%s</b></span></a>' % (
                router.href("bounty", j["id"]), sr.esc(j["title"]), sr.esc(j["area"]), sr.esc(sr.when(j)), sr.esc(sr.money(j["base"]))) for j in r["jobs"]))
        else:
            s.say("No open job around here right now.")
        s.button("See the whole board", lambda: router.go("board"), "", "search", big=False)
