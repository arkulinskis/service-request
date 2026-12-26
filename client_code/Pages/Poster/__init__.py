from anvil import *
import anvil.server
from anvil.js import window

from ._anvil_designer import PosterTemplate
from ... import build, lifetime, router, sr, state

FR = {"sidewalk": "Déneiger les marches", "driveway": "Pelleter l'entrée", "digout": "Dégager une auto", "leaves": "Ramasser les feuilles", "boxes": "Défaire des boîtes",
      "curb": "Sortir les bacs", "furniture": "Déplacer un meuble", "dogwalk": "Promener un chien", "techhelp": "Aide avec le téléphone ou la télé", "mow": "Tondre le gazon"}


class Poster(PosterTemplate):
    """Street poster maker (#poster): name the block, choose up to four jobs and a design, print. The code opens
    #block/<code>, where a neighbour posts a job with the block already filled in. (#flyer stays the flyer for one job.)"""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.s = build.Stack(self.body)
        self.C = sr.catalog()
        self.r = anvil.server.call("get_blocks")
        if self.r.get("ok") is False:
            self.s.note(self.r["error"])
            return
        self.B: dict = {"name": "", "headline": "Need a hand on this block?", "tasks": ["sidewalk", "leaves", "boxes"], "design": "hazard", "area": "", "lat": None, "lng": None}
        mine = [b for b in self.r["blocks"] if b["active"]]
        if args:
            mine = [b for b in mine if b["code"] == args[0]] or mine
        if mine and not (args and args[0] == "new"):
            self.B.update(mine[0])
        self.mine = [b for b in self.r["blocks"] if b["active"]]
        self._draw()

    def _keep(self):
        if hasattr(self, "name"):
            self.B["name"], self.B["headline"] = self.name.text or "", self.head.text or ""

    def _set(self, **kw):
        self._keep()
        self.B.update(kw)
        y = window.scrollY
        self._draw()
        window.scrollTo(0, y)

    def _draw(self):
        s, B = self.s, self.B
        s.clear()
        if len(self.mine) > 1 or (self.mine and not B.get("code")):
            s.choices([(b["code"], b["name"], sr.plural(b["opens"], "scan"), None) for b in self.mine], B.get("code"), lambda k: router.go("poster", k), "srn-tight")
        self.name = s.field("The street or block", B["name"], "No house number: a poster hangs in the street.", limit=40, placeholder="Rue Drolet, near the park")
        s.button("Show the block on the map" if B["lat"] is None else "Block: %s. Move it" % (B["area"] or "on the map"), self._map, "", "pin", big=False)
        self.head = s.field("The big line", B["headline"], limit=60)
        s.title("Jobs on it (up to four)")
        keys = [k for k in FR if k in self.C["by_key"]]
        row = [(k, self.C["by_key"][k]["name"], "", "check" if k in B["tasks"] else None) for k in keys]
        s.choices(row, None, self._task, "srn-tight")
        s.title("Design")
        locked = lifetime.gate_on() and not lifetime.unlocked()
        s.choices([(d["key"], d["name"], "" if d["free"] or not locked else "Print pack", None) for d in self.r["designs"]], B["design"], self._design, "srn-tight")
        if B.get("code"):
            s.buttons([("Print", lambda: window.print(), "primary", "print"), ("Save changes", self._save, "", "check")])
            s.html('<p class="srn-small">%s so far. <a href="%s">See the page behind the code</a>. Ask before you put it up in a shop or a hallway.</p>' % (
                sr.plural(B.get("opens") or 0, "scan"), router.href("block", B["code"])))
            s.buttons([("Another block", lambda: router.go("poster", "new"), "", "plus"), ("Take this one down", self._end, "", None)], big=False)
        else:
            s.button("Make the poster", self._save, "primary", "check")
        self._sheet()

    def _task(self, k):
        t = list(self.B["tasks"])
        if k in t:
            t.remove(k)
        elif len(t) < 4:
            t.append(k)
        else:
            return state.toast("Four jobs fit on a poster.", "error")
        self._set(tasks=t)

    def _design(self, k):
        d = next(x for x in self.r["designs"] if x["key"] == k)
        if not d["free"] and not lifetime.gate("This poster design"):
            return
        self._set(design=k)

    def _map(self):
        p = sr.pick_spot(title="Which block?", ok="This block", pin_label="Block", label=self.B["area"], lat=self.B["lat"], lng=self.B["lng"], text="Roughly is enough. The spot is rounded.")
        if p:
            self._set(lat=p["lat"], lng=p["lng"], area=p["label"])

    def _save(self):
        self._keep()
        B = self.B
        r = state.call("save_block", {k: B[k] for k in ("name", "headline", "tasks", "design", "area", "lat", "lng")}, B.get("id"))
        if r:
            state.toast("Saved" if B.get("id") else "Your poster is ready to print", "ok")
            router.go("poster", r["block"]["code"])

    def _end(self):
        if state.call("end_block", self.B["id"]):
            state.toast("Taken down. The code shows that the poster has ended.", "ok")
            router.go("poster", "new")

    def _sheet(self):
        B, e, n = self.B, sr.esc, self.dom_nodes["sheet"]
        two = B["design"] == "bilingual"
        jobs = "".join("<li>%s%s</li>" % (e(self.C["by_key"][k]["name"]), ("<i>%s</i>" % e(FR.get(k, ""))) if two else "") for k in B["tasks"] if k in self.C["by_key"])
        url = build.full_link("#block/" + B["code"]) if B.get("code") else ""
        n.className = "srn-print srn-d-" + B["design"]
        n.innerHTML = ('<article class="srn-sheet" aria-label="The poster"><p class="srn-sheet-block">%s</p><h2>%s</h2>%s<ul>%s</ul><div class="srn-sheet-code"><div class="srn-qr">%s</div>'
                       '<p><b>Scan it. Say what you need.</b>%s<br>From $20, paid to a neighbour after the work. No fees.</p></div><p class="srn-sheet-url">%s</p></article>') % (
            e(B["name"] or "Your street"), e(B["headline"] or "Need a hand on this block?"), "<h3>Besoin d'un coup de main ?</h3>" if two else "", jobs,
            "" if url else "<span>Your code comes here</span>", "<br><i>Balayez le code et dites ce qu'il vous faut.</i>" if two else "", e(url))
        if url:
            window.SRN.qr(url, ".srn-print")
