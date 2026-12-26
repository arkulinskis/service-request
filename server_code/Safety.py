"""The safety stop list: work that is refused BEFORE it is posted, with a kind reason and where to go instead.

Trust.scan() sends doubtful words to a moderator. This list is stricter and shorter: roofs, high ladders, electricity,
gas, tree cutting, asbestos and a few more never become a small job here, whatever the price. stops(text) looks at a
whole sentence, and first takes out the harmless uses ("the roof of my car", "no ladders", "gas station"), so ordinary
jobs go through. The official registers it links to are the public ones of Québec; the app isn't connected to them.
"""
import re

import anvil.server

from . import common as C

RBQ = {"text": "Check a contractor's licence (Régie du bâtiment du Québec)",
       "url": "https://www.rbq.gouv.qc.ca/vous-etes/citoyen/verifier-la-licence-dun-entrepreneur"}
RBQ_LIST = {"text": "RBQ register of licence holders", "url": "https://www.pes.rbq.gouv.qc.ca/RegistreLicences"}
CMEQ = {"text": "Find a master electrician (CMEQ)", "url": "https://www.cmeq.org/trouver-un-entrepreneur/"}
CMMTQ = {"text": "Master pipe-mechanics of Québec (CMMTQ)", "url": "https://www.cmmtq.org/"}
SIAQ = {"text": "Québec's society of arborists (SIAQ)", "url": "https://siaq.org"}
LADDER_M = 2

# Harmless uses, taken out of the text before the rules look at it.
_CAR = r"(?:car|van|truck|suv|vehicle|auto|camper|minivan|doghouse|dog\s?house|birdhouse|tent|gazebo|shelter|tempo)"
SAFE = [
    r"\b(?:no|not|never|without|don'?t|do not|avoid|nothing)\b(?:\W+\w+){0,3}?\W+(?:the\s+|on\s+|any\s+|tall\s+)*(?:roofs?|rooftop|ladders?|gas|wiring|electrical|electricity|climbing|chainsaw|asbestos)\b(?:\W+(?:work|above|over|climbing|connections?)\b(?:\W*\d+(?:[.,]\d+)?\s*(?:m|metres?|meters?|feet|ft)\b)?)?",
    r"\b(?:the\s+)?roofs?\s+(?:of|on)\s+(?:my|the|our|a|his|her|their|your)?\s*(?:\w+\s+){0,2}?" + _CAR + r"s?\b",
    r"\b" + _CAR + r"(?:'s)?\s+roofs?\b",
    r"\b(?:snow|ice)\s+off\s+(?:my|the|our|a)?\s*" + _CAR + r"(?:'s)?\s+roof\b",
    r"\broofs?\s*(?:box|rack|racks|bars?|bag|carrier)\b",
    r"\bcar\s+brushed\s+off\s*\([^)]*\)",
    r"\b(?:fell|fallen|slid|slides?|came|comes|drops?|dropped)\s+(?:down\s+)?(?:off|from)\s+(?:the|my|our)\s+roof\b",
    r"\bwith\s+(?:the|a)\s+(?:\w+\s+)?roof\b",
    r"\bunder\s+(?:the|my|a|our)\s+roof\b",
    r"\bgas\s*(?:station|bar|cans?|money|tank of|mower|lawn\s?mower|trimmer|snow\s?blower|bbq|barbecue|grill)\b|\b(?:bbq|barbecue|grill)\s+gas\s+tank\b",
    r"\b(?:have|use|using|own|my)\s+(?:a\s+)?gas\b",
    r"\belectric(?:al)?\s+(?:car|vehicle|bike|scooter|mower|lawn\s?mower|snow\s?blower|shovel|trimmer|blanket|kettle|drill|screwdriver|guitar|piano|fan|heater\s+box|wheelchair|chair|toothbrush|tape)s?\b",
    r"\bextension\s+cords?\b",
    r"\b(?:christmas|xmas|holiday|artificial|fake|plastic|cat|sapin)\s+trees?\b",
    r"\b(?:already|that is|that's|which is)\s+(?:cut|down|felled)\b",
    r"\bstep\s?ladder\b(?!\W+(?:\w+\W+){0,4}(?:[3-9]|\d\d)\s*(?:m\b|met))",
]
_HIGH = r"(?:(?:[3-9]|[1-9]\d)(?:[.,]\d+)?\s*(?:m\b|metres?|meters?)|(?:[7-9]|[1-9]\d)\s*(?:feet|foot|ft\b|'))"

RULES = [
    ("roof", "Work on a roof", r"\broofs?\b|\brooftop|\broofing\b|\broofer|\bshingles?\b|\btoiture\b",
     "Falls from roofs are the kind of accident a small job is never worth. Snow, gutters and repairs up there are for a licensed roofer with a harness.",
     [RBQ, RBQ_LIST], "From the ground, a neighbour can clear the snow that has already come down."),
    ("ladder", "Work on a high ladder",
     r"\bladders?\b[^.!?\n]{0,60}" + _HIGH + r"|" + _HIGH + r"[^.!?\n]{0,30}\bladders?\b|\b(?:extension|tall|high|long)\s+ladders?\b"
     r"|\b(?:second|2nd|third|3rd|fourth|top)[\s-]*(?:floor|storey|story)\s+(?:windows?|gutters?|walls?|siding)\b|\b(?:clean|clear|empty|unclog|fix)\w*\b[^.!?\n]{0,25}\bgutters?\b|\bscaffold",
     "Nobody climbs higher than %d m for a small job here." % LADDER_M,
     [RBQ], "Windows and hedges you can reach from the ground are fine: pick \"Wash ground-floor windows\" or \"Trim hedges\"."),
    ("electric", "Electrical work",
     r"\belectrician|\belectrical\b|\brewir\w+|\bwiring\b|\b(?:breaker|fuse|electric)\s*(?:box|panel)\b|\b(?:install|replace|change|fix|repair|move|add)\w*\b[^.!?\n]{0,30}\b(?:light\s+(?:fixture|switch)|chandelier|ceiling\s+(?:fan|light)|outlets?|sockets?|baseboard\s+heater|thermostat|ev\s+charger)\b|\bélectricien",
     "In Québec, electrical installation work belongs to a licensed master electrician. It protects the people in the house, and the insurance.",
     [CMEQ, RBQ], "Changing a light bulb you can reach, or plugging a lamp in, is fine."),
    ("gas", "Gas, propane and heating",
     r"\bgas\s+(?:line|leak|pipe|hook\s?up|stove|range|furnace|heater|connection|fireplace|dryer)|\b(?:smell|connect|disconnect)\w*\b[^.!?\n]{0,20}\bgas\b|\bpropane\b|\bfurnaces?\b|\bboiler\b",
     "Gas and heating equipment needs a licensed contractor. If you smell gas now, go outside first, then call 911 or your gas company from there.",
     [CMMTQ, RBQ], None),
    ("plumbing", "Plumbing", r"\bplumb(?:ing|er)\b|\bsewer\b|\bwater\s+heater\b|\b(?:install|replace|fix|repair)\w*\b[^.!?\n]{0,25}\b(?:toilet|faucet|tap|sink|shower|burst\s+pipe|pipes?)\b",
     "Plumbing in a building is for a licensed pipe-mechanic: a small leak behind a wall can cost far more than the job.",
     [CMMTQ, RBQ], None),
    ("tree", "Cutting trees",
     r"\bchain\s?saws?\b|\btree\s+(?:felling|removal|cutting)\b|\bstump\s+(?:removal|grind\w*)|\b(?:cut|cutting|chop|fell|take|bring|remove|saw|prune|trim)\w*\b(?:\W+down)?\W+(?:(?!around|near|under|beside|by|from|off|next|snow|leaves|grass|hedges?|lights|to)\w+\W+){0,5}?trees?\b(?!\s*(?:leaves|branches\s+on\s+the\s+ground|bag))",
     "Trees fall where they want, and a city permit is usually needed first. This is work for an arborist.",
     [SIAQ], "Picking up branches that are already on the ground, or trimming a hedge from the ground, is fine."),
    ("asbestos", "Asbestos, mould and dangerous waste",
     r"\basbestos\b|\bvermiculite\b|\bamiante\b|\bmou?ld\s+(?:removal|remediation)|\b(?:remove|clean|scrub)\w*\b[^.!?\n]{0,20}\bblack\s+mou?ld\b|\bsyringes?\b|\bbiohazard|\blead\s+paint\b|\bpesticides?\b|\bexterminat",
     "Dust and chemicals like these make people ill years later. They need trained workers and special disposal.",
     [RBQ], "Old paint and batteries can go to an éco-centre: call your city first to ask how."),
    ("structure", "Building and structural work", r"\bload[\s-]bearing\b|\b(?:knock|take|tear)\s+down\s+(?:a|the|my|our)\s+(?:\w+\s+)?wall\b|\bfoundation\s+(?:crack|repair|work)|\bchimney\b|\bdemoli(?:sh|tion)\b",
     "Walls, chimneys and foundations hold the house up. In Québec this is for a contractor with an RBQ licence.", [RBQ, RBQ_LIST], None),
    ("care", "Caring for people, medicine and rides",
     r"\bbaby\s?sit|\bnanny\b|\bchild\s?care\b|\b(?:give|bring|administer)\w*\b[^.!?\n]{0,25}\b(?:medication|medicine|pills|insulin|injections?)\b|\b(?:bathe|wash|dress|lift)\b\s+(?:my|our|the)\s+(?:mother|father|mom|dad|grandmother|grandfather|husband|wife)\b(?!')",
     "People are not small jobs: care needs someone trained and known to you.",
     [{"text": "211: community help near you", "url": "https://www.211qc.ca/en"}], "Shovelling, errands with prepaid orders and yard work are fine."),
]
_RULES = [(k, t, re.compile(p, re.I), why, links, instead) for k, t, p, why, links, instead in RULES]
_SAFE = [re.compile(p, re.I) for p in SAFE]


def harmless_out(text):
    """The text without its harmless uses of dangerous words ("the roof of my car")."""
    t = " ".join(str(text or "")[:4000].replace("’", "'").split())
    for p in _SAFE:
        t = p.sub(" ~ ", t)
    return t


def stops(text):
    """The reasons this work is refused (empty = go ahead). `say` is the sentence the page shows."""
    t = harmless_out(text)
    out = []
    for key, title, pattern, why, links, instead in _RULES:
        hit = pattern.search(t)
        if hit:
            out.append({"key": key, "title": title, "why": why, "links": links, "instead": instead or "", "word": hit.group(0)[:60],
                        "say": "%s isn't a job for the board. %s" % (title, why)})
    return out


def public_list():
    return [{"key": k, "title": t, "why": why, "links": links, "instead": instead or ""} for k, t, _, why, links, instead in RULES]


@anvil.server.callable
def check_job_text(text):
    """The page asks while somebody is still writing. Nothing is stored."""
    if C.rate_limited("stopcheck", 120, 3600):
        return C.ok(stops=[])
    return C.ok(stops=stops(C.text(text, 2000, multiline=True)))


@anvil.server.callable
def get_stop_list():
    return {"items": public_list(), "ladder": LADDER_M}
