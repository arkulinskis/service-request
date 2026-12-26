# Run by test_server.py (it uses its names): snow seasons, photos that end, family helper, references, circle, trips,
# posters, price guide, simple way and call desk. The address checks look at the raw answer text, not at one field.
import anvil.http

SECRET = "77 rue Tres-Secrete"
PIN = {"lat": 45.5311, "lng": -73.6012}


def raw(name, *args):
    return json.dumps(call(name, *args))


def hides(name, *args):
    t = raw(name, *args)
    assert SECRET not in t and "45.5311" not in t, ("the address leaked", name, t[:300])
    return True


def shot_img():
    import base64
    exif = b"\xff\xe1" + (2 + 12).to_bytes(2, "big") + b"Exif\x00\x00GPS123"
    return "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8" + exif + b"\xff\xe0\x00\x04ab\xff\xda" + b"x" * 60 + b"\xff\xd9").decode()


pia, hugo, dede, stray, kid, neigh = [person("%s@nd.example" % n.lower(), n) for n in
                                      ("Pia Roy", "Hugo Tran", "Dede Moss", "Stray Cat", "Kim Roy", "Nel Dubois")]
noname = person("secret.login@nd.example")
assert M["common"].public_name(noname) == "A neighbour", "a name is never made from an email"
assert "secret" not in raw("get_neighbour", noname.get_id()).lower()


def finished(poster, helper, **kw):
    """A finished job between two people, made directly."""
    n = dt.datetime.now(dt.timezone.utc)
    d = dict(poster=poster, helper=helper, task="sidewalk", title="Clear sidewalk & steps", details="Front steps and the walk, please.", size="small", lat=PIN["lat"],
             lng=PIN["lng"], pub_lat=45.533, pub_lng=-73.603, area="Villeray", address=SECRET, base=25, posted_base=25, bonus=0, bar=80,
             checklist=["Steps clear", "Walk clear"], pay_method="either", status="done", flags=[], photos=[], proof_photos=[], created=n, updated=n, done_at=n,
             offer_count=0, poster_unread=0, helper_unread=0, log=[], is_demo=False, amount_due=25)
    d.update(kw)
    return T.bounties.add_row(**d)


# ---- snow season: same helper, same address
job = finished(pia, hugo)
terms = dict(price=25, depth=5, what="steps", pay_method="etransfer", note="Salt is by the door.")
as_user(pia)
assert [k["helper"] for k in ok(call("get_snow"))["known"]] == ["Hugo T."]
bad(call("season_start", dict(terms, price=19, bounty_id=job.get_id())))
bad(call("season_start", dict(terms, depth=0, bounty_id=job.get_id())))
bad(call("season_start", dict(terms, note="Then shovel the roof", bounty_id=job.get_id())), "stop list")
as_user(stray)
bad(call("season_start", dict(terms, bounty_id=job.get_id())), "not their job")
as_user(pia)
SEASON = ok(call("season_start", dict(terms, bounty_id=job.get_id())))["id"]
bad(call("season_start", dict(terms, bounty_id=job.get_id())), "one season per address and helper")
as_user(hugo)
hides("get_season", SEASON)
assert ok(call("get_snow"))["seasons"][0]["needs"] == "Answer the proposal"
bad(call("visit_start", SEASON), "not on yet")
ok(call("season_answer", SEASON, True))
bad(call("season_answer", SEASON, True), "answered once")
assert SECRET in raw("get_season", SEASON), "the matched helper sees the address"
for who in (stray, admin):
    as_user(who)
    hides("get_season", SEASON)
as_user(None)
assert denied("get_season", SEASON)
# the deputy: a link, the poster's yes, and the address only while a visit is theirs
as_user(hugo)
dcode = ok(call("season_deputy", SEASON, "link"))["code"]
as_user(None)
hides("get_season_invite", dcode)
as_user(dede)
hides("get_season_invite", dcode)
ok(call("season_join", dcode))
bad(call("season_join", dcode), "once")
hides("get_season", SEASON)
bad(call("season_deputy", SEASON, "yes"), "only the poster decides")
as_user(hugo)
vis = ok(call("visit_start", SEASON, {"text": "Forecast: 6 cm tonight", "kind": "forecast"}))["id"]
bad(call("visit_start", SEASON), "one open visit per snowfall")
as_user(pia)
bad(call("visit_start", SEASON), "one open visit per snowfall, whoever taps")
ok(call("season_deputy", SEASON, "yes"))
as_user(dede)
hides("get_season", SEASON)
as_user(hugo)
bad(call("visit_step", vis, "ok"), "the helper can't confirm their own work")
bad(call("visit_step", vis, "done"), "needs a photo")
ok(call("visit_step", vis, "cant"))
as_user(dede)
assert SECRET in raw("get_season", SEASON), "the visit is the deputy's now"
ok(call("visit_step", vis, "coming", "in 20 minutes"))
ok(call("add_shot", "visit", vis, "before", shot_img(), shot_img()))
r = ok(call("add_shot", "visit", vis, "after", shot_img(), shot_img()))
as_user(stray)
bad(call("add_shot", "visit", vis, "after", shot_img(), shot_img()), "not theirs")
bad(call("visit_step", vis, "coming"), "not theirs")
as_user(dede)
ok(call("visit_step", vis, "done"))
as_user(pia)
g = ok(call("get_season", SEASON))["season"]
assert g["live"]["status"] == "done" and len(g["live"]["shots"]["before"]) == 1 and "payout" not in g["live"]
bad(call("season_end_now", SEASON), "a visit is waiting")
bad(call("visit_step", vis, "problem", "no"), "say why")
ok(call("visit_step", vis, "ok"))
bad(call("visit_step", vis, "ok"), "one confirmation per storm")
as_user(dede)
hides("get_season", SEASON)
as_user(pia)
ok(call("visit_step", vis, "paid", "ref 1234"))
as_user(dede)
ok(call("visit_step", vis, "got"))
as_user(pia)
g = ok(call("get_season", SEASON))["season"]
assert g["total"] == 25 and g["count"] == 1 and g["visits"][0]["who"] == "Dede M."
# 48 hours without an answer count as a yes; an unpaid visit older than 3 days stops the next call
v2 = ok(call("visit_start", SEASON))["id"]
as_user(hugo)
ok(call("add_shot", "visit", v2, "after", shot_img(), shot_img()))
ok(call("visit_step", v2, "done"))
vrow = T.visits.get_by_id(v2)
vrow["updated"] = now - dt.timedelta(hours=50)
ok(call("get_season", SEASON))
assert vrow["status"] == "confirmed" and vrow["times"]["ok"]["by"].startswith("48")
vrow["times"] = dict(vrow["times"], ok={"at": (now - dt.timedelta(days=4)).isoformat(), "by": "x"})
as_user(pia)
assert "pay the last visit" in bad(call("visit_start", SEASON))["error"]
ok(call("visit_step", v2, "paid"))
book = ok(call("get_season_book", SEASON))["book"]
assert book["total"] == 50 and len(book["rows"]) == 2
as_user(dede)
bad(call("get_season_book", SEASON), "not the deputy's")
# a link for a neighbour the poster knows from the street
as_user(pia)
r = ok(call("season_start", dict(terms, price=30, what="drive", address=SECRET, area="Villeray", **PIN)))
as_user(noname)
bad(call("season_join", r["code"]), "a name first")
as_user(stray)
hides("get_season_invite", r["code"])
ok(call("season_join", r["code"]))
hides("get_season", r["id"])
hides("get_snow")
bad(call("season_answer", r["id"], True), "the poster decides")
as_user(pia)
ok(call("season_answer", r["id"], False))
as_user(stray)
hides("get_season", r["id"])
bad(call("season_join", r["code"]), "the old link ended")
as_user(hugo)
ok(call("season_end_now", SEASON, "Moving away"))
hides("get_season", SEASON)
as_user(dede)
hides("get_season", SEASON)

# ---- photos: hidden data removed, links that end, an end date
p = T.shots.search(visit=T.visits.get_by_id(vis), side="after")[0]
assert b"GPS" not in p["image"].get_bytes() and p["image"].get_bytes()[:2] == b"\xff\xd8", "place data is taken out"
SH = M["Shots"]
u = SH.link(p, SH.secret())[len("/shot?t="):]
assert SH.shot(t=u).status == 200
assert SH.shot(t=u[:-1] + ("0" if u[-1] != "0" else "1")).status == 404 and SH.shot(t=None).status == 404
old = p["key"] + ".%d.f" % (now.timestamp() - 5)
assert SH.shot(t=old + "." + SH._sign(old, SH.secret())).status == 404, "an old link has ended"
p["ends"] = now - dt.timedelta(minutes=1)
assert SH.shot(t=u).status == 404, "the end date closes the photo even with a fresh link"
SH.sweep()
assert T.shots.get(key=u.split(".")[0]) is None, "erased at the next visit"
run = finished(pia, hugo, status="assigned", assigned_at=now)
as_user(hugo)
ok(call("add_shot", "bounty", run.get_id(), "before", shot_img(), shot_img()))
ok(call("add_shot", "bounty", run.get_id(), "after", shot_img(), shot_img()))
assert "/shot?t=" in raw("get_bounty", run.get_id())
as_user(stray)
assert "/shot?t=" not in raw("get_bounty", run.get_id()) and hides("get_bounty", run.get_id())
as_user(hugo)
ok(call("submit_proof", run.get_id(), [True, True], "", [], "cash"), "the after photo is proof")

# ---- weather: forecast and measurement stay apart, and the maker of the data is named
F = {"features": [{"geometry": {"coordinates": [-73.6, 45.5]}, "properties": {"name": {"en": "Montréal"}, "lastUpdated": "x", "url": {"en": "https://weather.gc.ca/x"},
     "forecastGroup": {"timestamp": {"en": "4:00 PM"}, "forecasts": [
         {"period": {"textForecastName": {"en": "Tonight"}}, "textSummary": {"en": "Snow."}, "precipitation": {"accumulation": {"name": {"en": "snow"}, "amount": {"value": {"en": 5}}}}},
         {"period": {"textForecastName": {"en": "Saturday"}}, "textSummary": {"en": "Sun."}}]}}}]}
G = {"features": [{"geometry": {"coordinates": [-73.58, 45.5, 70]}, "properties": {"stn_nam-value": "MCTAVISH", "date_tm-value": "2026-12-26T14:00:00Z", "snw_dpth": -1}}]}
anvil.http.REPLIES["https://api.weather.gc.ca/collections/citypage"] = F
anvil.http.REPLIES["https://api.weather.gc.ca/collections/swob"] = G
as_user(None)
rep = ok(call("get_snow_report", 45.5311, -73.6012))["report"]
assert rep["forecast"]["cm"] == 5 and rep["measured"]["cm"] == 0 and "Environment and Climate Change Canada" in rep["source"]["text"]
assert not any("45.5311" in c["url"] for c in anvil.http.CALLS), "only a rounded place leaves the app"
anvil.http.REPLIES.clear()
assert ok(call("get_snow_report", 45.5311, -73.6012))["report"]["forecast"]["cm"] == 5, "kept for half an hour"
assert ok(call("get_snow_report", 49.1, -68.2))["report"]["problem"], "their service is down: said plainly"

# ---- family helper
as_user(kid)
r = ok(call("family_invite", "child", "daughter"))
LINK = r["id"]
bad(call("family_accept", r["code"], True), "not for yourself")
bad(call("family_do", LINK, "jobs"), "not agreed yet")
as_user(None)
assert ok(call("get_family_invite", r["code"]))["invite"]["from"] == "Kim R."
as_user(pia)
bad(call("family_accept", r["code"], False), "tick")
ok(call("family_accept", r["code"], True))
simple = dict(task="leaves", size="small", base=30, when="week", pay_method="cash")
as_user(kid)
assert "address" in bad(call("simple_job", simple, LINK))["error"], "no address saved yet"
assert ok(call("family_place", LINK, dict(PIN, address="1 rue du Voleur", area="Elsewhere")))["waiting"]
bad(call("simple_job", simple, LINK), "a suggested address doesn't count")
as_user(pia)
ok(call("family_place_answer", LINK, False))
ok(call("family_place", LINK, dict(PIN, address=SECRET, area="Villeray")))
as_user(kid)
pid = ok(call("simple_job", dict(simple, address="1 rue du Voleur"), LINK))["id"]
pj = row(pid)
assert pj["poster"] == pia and pj["address"] == SECRET, "always the parent's own address"
assert "Kim R., family helper" in pj["log"][0]["text"], "the story says who acted"
bad(call("simple_job", dict(simple, base=100), LINK), "above the limit")
as_user(hugo)
ok(call("make_offer", pid, "I can come on Saturday", "", 40))
as_user(kid)
gj = ok(call("family_do", LINK, "job", [pid]))["bounty"]
assert "messages" not in gj and "payout" not in gj
for a in ("paid", "mark_paid", "send_message", "end", None):
    bad(call("family_do", LINK, a, []), "not on the list")
bad(call("family_cap", LINK, 200), "only the parent")
ok(call("family_do", LINK, "pick", [gj["offers_list"][0]["id"]]))
as_user(pia)
fam = ok(call("get_family"))["links"][0]
assert any("Posted a job" in x["text"] for x in fam["log"]) and any("Picked a helper" in x["text"] for x in fam["log"]), "the parent sees everything"
ok(call("family_end", LINK))
as_user(kid)
bad(call("family_do", LINK, "job", [pid]), "ended")
hides("get_family")
hides("get_bounty", pid)
as_user(stray)
hides("get_bounty", pid)
bad(call("family_do", LINK, "job", [pid]))
# the parent makes the link: their own yes comes last
as_user(pia)
r = ok(call("family_invite", "parent", "son"))
as_user(kid)
assert ok(call("family_accept", r["code"], True))["status"] == "asked"
bad(call("family_do", r["id"], "jobs"), "waiting for the parent")
bad(call("family_answer", r["id"], True, True), "not the parent")
as_user(pia)
ok(call("family_answer", r["id"], True, True))
assert M["common"].actor() is None

# ---- references and checks
as_user(hugo)
rc = ok(call("ask_reference", "Nel"))["code"]
bad(call("give_reference", rc, True, "Friend", "", True), "not your own")
as_user(neigh)
bad(call("give_reference", rc, True, "Friend", "", False), "tick")
ok(call("give_reference", rc, True, "Neighbour", "Shovelled my walk for two winters", True))
bad(call("give_reference", rc, True, "Neighbour", "", True), "used once")
as_user(None)
ck = ok(call("get_checks", hugo.get_id()))["checks"]
assert ck["items"][-1]["text"] == "Reference from Nel D." and ck["items"][-1]["at"] and "Identity papers" in ck["not_checked"]
assert "safe" not in json.dumps(ck).lower() and "verified" not in json.dumps(ck).lower()
as_user(stray)
assert denied("admin_met", hugo.get_id())
as_user(admin)
ok(call("admin_met", hugo.get_id(), "Coffee on Jarry"))
assert M["Checks"].short(hugo) == "1 reference, met by the board's admin"

# ---- trusted circle: first offer, then the board; a no leaves no mark
for x in T.bounties.search(poster=pia):
    if x["status"] in ("open", "assigned", "submitted"):
        x["status"] = "done"
        x["done_at"] = now
as_user(pia)
bad(call("circle_add", stray.get_id()), "only helpers who worked for you")
ok(call("circle_add", hugo.get_id()))
first = ok(call("post_bounty", bdata(first_hours=2)))["id"]
as_user(stray)
assert first not in raw("get_board") and call("get_bounty", first).get("gone") and first not in raw("get_trips")
bad(call("make_offer", first, "I would like to do this"), "not on the board yet")
as_user(None)
assert first not in raw("get_board")
as_user(hugo)
assert [a["id"] for a in ok(call("get_circle"))["asked"]] == [first]
before = dict(hugo["stats"] or {})
assert ok(call("first_no", first))["open"] is True
assert dict(hugo["stats"] or {}) == before, "no mark"
as_user(stray)
assert first in raw("get_board"), "everybody asked said no: the board"
row(first)["extra"] = dict(row(first)["extra"], first={"ids": [hugo.get_id()], "no": [], "until": (now - dt.timedelta(minutes=1)).isoformat()})
assert first in raw("get_board"), "the time is over: the board"
as_user(pia)
again = ok(call("book_again", job.get_id()))["id"]
assert row(again)["address"] == SECRET and M["Bounties"].first_offer(row(again))["ids"] == [hugo.get_id()]
as_user(stray)
hides("get_bounty", again)
as_user(pia)
ok(call("open_to_all", again))
as_user(stray)
hides("get_bounty", again)
as_user(hugo)
ok(call("circle_remove", ok(call("get_circle"))["inside"][0]["id"]))
as_user(pia)
bad(call("circle_add", hugo.get_id()), "a helper who left isn't put back")

# ---- one street, one trip
p1, p2, p3 = [person("trip%d@nd.example" % i, "Trip Poster%d" % i) for i in (1, 2, 3)]
tj = [finished(p, None, status="open", title="Trip job number %d" % i, done_at=None, amount_due=None) for i, p in enumerate((p1, p2, p3), 1)]
ids = [x.get_id() for x in tj]
as_user(stray)
hides("get_trips", PIN["lat"], PIN["lng"])
grp = next(x for x in ok(call("get_trips", 45.53, -73.60))["groups"] if ids[0] in [j["id"] for j in x["jobs"]])
assert len(grp["jobs"]) >= 2
bad(call("offer_trip", ids[:1], "I could do all of them on Saturday"))
assert ok(call("offer_trip", ids, "I could do all of them on Saturday", "Saturday"))["sent"] == 3
as_user(p1)
mine = ok(call("get_bounty", ids[0]))["bounty"]["offers_list"][0]
assert mine["trip"] == 3 and "number 2" not in raw("get_bounty", ids[0]) and ids[1] not in raw("get_bounty", ids[0]), "nobody sees the others"
ok(call("accept_offer", mine["id"]))
as_user(stray)
hides("get_bounty", ids[1])
assert SECRET in raw("get_bounty", ids[0])
for pp, jid in ((p2, ids[1]), (p3, ids[2])):
    as_user(pp)
    ok(call("accept_offer", ok(call("get_bounty", jid))["bounty"]["offers_list"][0]["id"]), "a trip counts as one job")
as_user(stray)
assert ok(call("get_trips"))["trips"][0]["yes"] == 75

# ---- street posters
as_user(pia)
blk = dict(name="Rue Drolet, near the park", area="Villeray", tasks=["sidewalk"], **PIN)
bad(call("save_block", dict(blk, name="7712 rue Drolet")), "no house number")
bad(call("save_block", dict(blk, headline="Call 514 555 0199")), "no phone")
B = ok(call("save_block", blk))["block"]
as_user(None)
pub = ok(call("get_block", B["code"]))
assert "Pia" not in json.dumps(pub["block"]) and hides("get_block", B["code"])
assert T.blocks.get(code=B["code"])["opens"] == 1
as_user(stray)
bad(call("end_block", B["id"]))
as_user(pia)
ok(call("end_block", B["id"]))
bad(call("get_block", B["code"]))

# ---- price guide: ours until there are enough finished jobs from enough people
as_user(None)
side = lambda: next(i for i in call("get_price_guide")["items"] if i["key"] == "bins")["sizes"][0]
assert side()["source"] == "suggestion" and "jobs" not in side()
for i, (pp, amt) in enumerate([(p1, 20), (p1, 22), (p2, 25), (p2, 30), (p3, 40)]):
    assert side()["source"] == "suggestion"
    finished(pp, hugo, task="bins", amount_due=amt)
assert side() == {"low": 20, "mid": 25, "high": 40, "jobs": 5, "size": "small", "suggested": 20, "source": "done"}

# ---- call desk: read back without saving, saved only after a yes
as_user(neigh)
d = dict(simple, name="Mado", consent=True, address=SECRET, area="Villeray", note="The rake is behind the shed", **PIN)
count = len(T.bounties.search())
bad(call("desk_read_back", dict(d, consent=False)), "consent first")
lines = ok(call("desk_read_back", d))["lines"]
assert any("Mado" in x for x in lines) and len(T.bounties.search()) == count, "nothing is stored"
bad(call("desk_save", d, False))
bad(call("desk_save", dict(d, note="and shovel the roof"), True), "stop list")
assert len(T.bounties.search()) == count
did = ok(call("desk_save", d, True))["id"]
as_user(stray)
assert "Mado" not in raw("get_bounty", did) and hides("get_bounty", did)
assert ok(call("get_desk"))["phone"] == ""
assert denied("admin_set_desk_phone", "514 555 0100")
as_user(admin)
bad(call("admin_set_desk_phone", "call me"))
ok(call("admin_set_desk_phone", "514 555 0100", "Weekdays 9 to 5"))
as_user(None)
assert ok(call("get_desk"))["phone"] == "514 555 0100"

print("  ten ideas: ok")
