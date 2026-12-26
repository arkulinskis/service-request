"""Tonight's snow, from Environment and Climate Change Canada's open data (GeoMet, no key).

Licence: "Environment and Climate Change Canada Data Services End-use Licence", which allows commercial use and asks for
the credit line in SOURCE. (Not Open-Meteo: its free service is for non-commercial use.)
Two different things, never mixed: `forecast` = what the service expects to fall (cm, for a named period), `measured` =
what an automatic station reports lying on the ground now. Only a rounded place (0.1 degree) leaves the app.
The app has no timer: this runs when somebody opens a page, and one answer is kept for 30 minutes.
"""
import datetime as dt

import anvil.http
import anvil.server

from . import common as C

API = "https://api.weather.gc.ca/collections/"
KEEP_MINUTES = 30
SOURCE = {"text": "Data Source: Environment and Climate Change Canada",
          "licence": "https://github.com/ECCC-MSC/open-data/blob/master/docs/licence/readme_en.md",
          "forecast": "https://weather.gc.ca/", "help": "https://eccc-msc.github.io/open-data/"}


def _get(collection, query):
    return anvil.http.request(API + collection + "/items?f=json&" + query, json=True, timeout=8)


def _en(v):
    return (v or {}).get("en") if isinstance(v, dict) else v


def _forecast(lat, lng):
    d = _get("citypageweather-realtime", "bbox=%.2f,%.2f,%.2f,%.2f&limit=12" % (lng - .5, lat - .35, lng + .5, lat + .35))
    best = None
    for f in d.get("features") or []:
        c = (f.get("geometry") or {}).get("coordinates") or [None, None]
        km = C.km(lat, lng, c[1], c[0])
        if km is not None and (best is None or km < best[0]):
            best = (km, f.get("properties") or {})
    if best is None:
        return None
    p = best[1]
    group = p.get("forecastGroup") or {}
    periods = []
    for x in (group.get("forecasts") or [])[:3]:
        acc = (x.get("precipitation") or {}).get("accumulation") or {}
        cm = None
        if "snow" in str(_en(acc.get("name")) or "").lower():
            cm = C.number(_en((acc.get("amount") or {}).get("value")))
        per = x.get("period") or {}
        periods.append({"name": C.text(_en(per.get("textForecastName")) or _en(per.get("value")), 40), "cm": cm,
                        "text": C.text(_en(x.get("textSummary")), 260)})
    return {"place": C.text(_en(p.get("name")), 60), "issued": C.text(_en(group.get("timestamp")) or p.get("lastUpdated"), 40),
            "link": C.text(_en(p.get("url")), 200), "periods": periods,
            "cm": sum(x["cm"] or 0 for x in periods[:2])}


def _measured(lat, lng):
    d = _get("swob-realtime", "bbox=%.2f,%.2f,%.2f,%.2f&limit=60&sortby=-date_tm-value" % (lng - .45, lat - .3, lng + .45, lat + .3))
    best = None
    for f in d.get("features") or []:
        p = f.get("properties") or {}
        depth = None
        for key in ("snw_dpth", "avg_snw_dpth_pst5mts"):
            depth = C.number(p.get(key), depth) if depth is None else depth
        if depth is None or depth > 400:
            continue
        c = (f.get("geometry") or {}).get("coordinates") or [None, None]
        km = C.km(lat, lng, c[1], c[0])
        if km is not None and (best is None or km < best["km"]):
            best = {"station": C.text(p.get("stn_nam-value"), 60).title(), "cm": max(0, int(round(depth))),
                    "at": C.text(p.get("date_tm-value"), 40), "km": round(km, 1)}
    return best


def report(lat, lng):
    lat, lng = round(lat, 1), round(lng, 1)
    key = "snow_%s_%s" % (lat, lng)
    old = C.get_setting(key)
    if old and old.get("got") and C.now() - dt.datetime.fromisoformat(old["got"]) < dt.timedelta(minutes=KEEP_MINUTES):
        return old
    out = {"got": C.iso(C.now()), "forecast": None, "measured": None, "source": SOURCE, "problem": ""}
    failed = []
    for name, fn in (("forecast", _forecast), ("measured", _measured)):
        try:
            out[name] = fn(lat, lng)
        except Exception as e:  # their service or the network: say so on the page, and let people decide for themselves
            print("Weather.%s failed: %r" % (name, e))
            failed.append(name)
    if failed:
        out["problem"] = "Environment Canada didn't answer just now, so look out of the window and decide yourselves."
        return out  # not kept: the next visit asks again
    C.set_setting(key, out)
    return out


@anvil.server.callable
def get_snow_report(lat=None, lng=None):
    """Forecast and measured depth near a point in Canada (Montréal when none is given)."""
    lat, lng = C.number(lat, 45.51), C.number(lng, -73.59)
    if not (41 <= lat <= 84 and -142 <= lng <= -52):
        lat, lng = 45.51, -73.59
    if C.rate_limited("weather", 60, 3600):
        return C.fail("That's a lot of weather in one hour. Try again a bit later.")
    return C.ok(report=report(lat, lng))
