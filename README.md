# Service Request

A neighbourhood bounty board. People post small paid jobs that need no degree (raking leaves, shovelling snow, hauling junk,
moving furniture, walking a dog: 40 kinds), from $20. Neighbours nearby send offers; the poster picks one, the helper does the
job and sends photo proof, the poster ticks a quality checklist, and pays the helper directly in **cash or by Interac
e-Transfer** (no money moves through the app: that's regulated in Canada). An optional **quality bonus** is paid when the
checklist score reaches the bar the poster set (e.g. $20 + $10 at 80%). Built on [Anvil](https://anvil.works), Montréal first.

- **App repo:** github.com/arkulinskis/service-request (branch `master`). Anvil pulls `master`.
- **Live:** https://servicerequest.arkvital.com
- **Design:** "hi-vis bounty board": safety-vest yellow `#ffd400` on near-black, warm paper `#f4f2ec`, Archivo Black + Archivo,
  thick outlines, hard offset shadows, hazard stripes, tear-off price tags, rubber-stamp statuses. Light and dark.

## What it does

**For everyone (no account needed):**
- **Landing** (`#landing`): a small snowed-in yard in 3D you can clear yourself, the snow season, the ways to post, the quality
  bonus, what protects you, all 40 tasks, FAQ, videos.
- **Bounty board** (`#board`, the home page): open bounties as TaskRabbit-style cards + a map of price-tag pins; search, category
  chips (incl. "In season"), sort (newest, highest, closest, soonest), distance, payment method, "quality bonus only".
  Sorted from your saved area, your location, or Montréal.
- **Bounty page** (`#bounty/<id>`): details, photos, the checklist with each item's weight, an approximate circle on the map,
  the poster's record (rating, "pays within 2 days: 8/8", bonuses paid), safety tips, report.
- **Neighbour pages** (`#neighbour/<id>`): first name + initial, area, record as helper and poster, badges, skills, reviews.
- **Rules & safety** (`#rules`): paying, quality & bonus, six scams, what's not allowed, privacy, disputes & strikes, all 40
  tasks with suggested prices.

**Snow season and nine more (2026-12-26):**
- **Snow season** (`#snow`): one helper, one address, a depth and a price per visit. "It's snowing" starts a visit, the helper sends before and
  after photos, the poster says "It's clear" once, and only that visit is owed. A deputy steps in at the same price. Forecast and measured
  depth come from Environment and Climate Change Canada (open data licence, linked on the page) when somebody opens the page. Nothing
  watches the sky by itself.
- **The simple way** (`#simple`): six questions, one per screen, large. **Call desk** (`#desk`): fill in a job during a phone call, read it
  back, save after a yes. A phone number shows only if an admin sets one.
- **Family helper** (`#family`): the parent agrees, sees a log, sets a limit per job, ends it with one tap. No paying, chats or address change.
- **References and checks** (`#checks`): what was checked, by whom, when, and what was not. No identity papers.
- **Price guide** (`#prices`): ranges from finished jobs here once 5 jobs from 3 posters exist, otherwise our own suggestion, labelled.
- **Before and after photos** on jobs and visits: location data removed, only the two people and a moderator, 60 days.
- **Trusted circle** (`#circle`) and "Book again": your helpers are asked first for 2, 12 or 24 hours. A no leaves no mark.
- **Street posters** (`#poster`, `#block/<code>`): one poster per block, its code opens posting there.
- **One street, one trip** (`#trips`): offers on several near jobs at once; each poster answers alone.
- **What we never post** (`#stops`): roofs, high ladders, wiring, gas, trees, asbestos are refused before posting, with the official registers.
- **Price:** everything above is free. $5 once unlocks four more poster designs and the printable season book (`lifetime_config.py`).

**For members:**
- **Post a bounty** (`#post`, `#post/<task>`): 5 steps: task (40, searchable) → details, size, date, photos → map pin + private
  street address → bounty (min $20, suggested by task and size), optional quality bonus and bar, editable checklist, cash /
  e-Transfer / either → review with three promises. Live preview of the board card.
- **Offers:** message, when, and an optional counter-offer (up to double). The poster compares offers (rating, jobs, bonuses
  won, drop-outs, skills) and picks one; the others are declined. Raise the bounty while open. Cancel (a reason is needed once
  booked; it counts as a late cancel).
- **Booked:** the helper sees the street address + directions; private chat; the helper can back out (counts as a drop-out; the
  bounty goes back on the board and the other offers come back).
- **Proof:** the helper ticks the checklist, adds 1-6 photos (shrunk on the phone), a note, and how to be paid (cash, or
  e-Transfer to their email, remembered in their profile).
- **Validation:** the poster ticks the checklist with a live quality meter ("80% → you'll owe $30"); unticked items need a
  reason. Not checked in 48 h → validated with the helper's own checklist.
- **Payment:** the poster sees the amount, the breakdown and (only now) the helper's e-Transfer email with a copy button,
  then marks it paid with the bank reference. The helper confirms; unquestioned for 7 days → closed.
- **Job day** (2026-11-20): on a booked job the helper taps "On my way" and "I'm here"; the poster sees a Booked / On the
  way / Arrived track with times. Once the job day has passed (no date: 24 h after booking) with no "I'm here", the poster
  can put the bounty back on the board ("They didn't show"): it counts as a drop-out and a no-show for the helper.
- **Change the deal** (2026-11-20): while booked, either side proposes a new bounty and/or up to 3 extra checklist items
  with what changed; the other accepts (bounty + checklist update) or declines; the proposer can withdraw it.
- **Fake e-Transfer guard:** before the helper confirms an e-Transfer, four red flags (bank app, no links/QR, no card
  numbers, Autodeposit).
- **Street flyer** (`#flyer`, `#flyer/<id>`, public): a printable hi-vis flyer for an open bounty (task, area, date,
  price tag, QR code, 8 tear-off tabs) or the general "Need a hand? Want to earn?" flyer (Board > Flyer). Area only,
  never the address or a name. QR by qrcode-generator (theme/assets/qrcode.js, loaded on first use).
- **Disputes:** either side can freeze the job for a moderator (not paid, no-show, unfair score, poor work).
- **Blind reviews** (stars + tags + text) once done. **Badges** (Leaf legend, Snow warrior, Prompt payer, Fair grader…).
- **My jobs** (`#jobs`): To do / Posted / Doing / Offers sent, with what needs you ("Check the work", "Pay $30").
- **Ledger** (`#ledger`): earned, coming to you, paid, owed; every amount with method and reference; CSV export.
- **Profile:** helper bio, skills, e-Transfer email, open to jobs, your area.

**Abuse protections** (server_code/Trust.py): scam / unsafe-work text scanner → moderator review queue; phone numbers, emails
and links hidden in public text; fuzzed public location (200-450 m) and address only for the matched helper; e-Transfer email
only after validation; new-account limits (2 live bounties, 2 active jobs); pay within 3 days or posting is blocked; strikes
(3 = paused); 3 reports pull a bounty; blind reviews, each neighbour counted once in a rating; amounts $20-$500, bonus ≤ bounty.

**For admins** (`#admin`; your admin email (App Secret `admin_emails`) becomes an admin on first sign-in):
- **Overview:** queue, disputes, reports, open / under way / payment pending / done, $ settled.
- **Review queue:** flagged bounties with the reasons; approve or reject (with a note to the poster).
- **Trust & safety:** settle disputes (owed full / base only / payment confirmed / nothing owed, optional strike, note), uphold
  or dismiss reports, edit strikes and pause accounts.
- **Bounties:** every bounty by status; remove.
- **Feedback inbox, Users, Demo data** (15 Montréal neighbours, 18 open bounties with offers, finished jobs with reviews, 2
  flagged posts, a report, a dispute).

## Setting it up in Anvil (once)

1. In the Anvil editor: **Create app → Clone from GitHub**, and paste `https://github.com/arkulinskis/service-request`.
2. **Users** service: email + password and "Continue with Google", sign-up allowed (already set in `anvil.yaml`; check it).
3. Open the app in the editor. If it shows a **Schema Mismatch** alert, choose **"The schema of the source code is correct"** so Anvil creates the tables.
4. **Run** it and sign up with **your admin email** (App Secret `admin_emails`) straight away (that account becomes the admin).
5. **Publish** (Publish → public URL, or your own domain).

<!-- libraries:start -->
## Libraries and outside services

What this project uses besides its own code. Generated by `APP_MAKER/tools/libraries.py`; to change it, edit `APP_MAKER/libraries/catalog.py` and re-run the script.

| Name | How it gets in | Used here for |
|---|---|---|
| [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) | Loaded from a CDN | Makes QR codes from a piece of text or a link. |
| [Leaflet](https://leafletjs.com) 1.9.4 | Loaded from a CDN | A light, simple interactive map: pan, zoom, pins and pop-ups. |
| [Nominatim](https://nominatim.org) | Outside web service | OpenStreetMap's address search: turns an address into a map position, and back. |
| [OpenStreetMap tiles](https://operations.osmfoundation.org/policies/tiles/) | Outside web service | The free map pictures behind the Leaflet maps. |
| [YouTube embeds](https://developers.google.com/youtube/player_parameters) | Outside web service | Plays a YouTube video inside the page (the privacy-friendlier youtube-nocookie address). |
| [Google Fonts](https://fonts.google.com) | Loaded from a CDN | Archivo, Archivo Black |

**Built into the browser:** Canvas 2D, Geolocation, localStorage, Clipboard, File downloads (Blob).

**Anvil platform:** Anvil, Anvil Data Tables, Anvil JS bridge (anvil.js), Anvil Secrets, Anvil Users, Anvil Email, Anvil Google service, Anvil HTTP, Anvil timezones (anvil.tz).

**Build and test tools (not shipped):** axe-core, Node.js, Headless Chrome (DevTools Protocol), PyYAML.

<!-- libraries:end -->

## Working on it

Native Anvil Forms since November 2026 (branch `forms`): this folder *is* the Anvil app. `APP_MAP.md` is the code map.

```
python tools/check.py                            # Anvil's validator, JS syntax, asset hashes, server tests -> ALL CHECKS PASSED
python -I tools/ui_test.py                       # the real app in the Anvil App Server (Docker) + headless Chrome: tools/ui/smoke.js
python tools/assets.py                           # after changing anything in theme/assets (cache-busting hashes, icons.css)
git push origin forms                            # deploy (Anvil pulls the branch it runs)
```

## Project layout

```
client_code/    startup.py (who is signed in, Privacy & Terms, router), router.py (#page/arg addresses), state.py, auth.py,
                sr.py (catalogue, money, the quality rule, tags/stamps/stars, spot picker, report), legal.py
                Layouts/Shell (header, menus, footer, phone tab bar), Pages/ (Landing, Board, Bounty, Post, Jobs, Ledger,
                Neighbour, Rules, Profile, Auth, Admin), Items/ (list rows), Dialogs/ (Ask, Report, SpotPicker, Zoom),
                Components/ (Map = Leaflet, Uploader = photo shrink + upload)
server_code/    Catalog (40 tasks), Bounties (board, posting, timers), Work (offers → payment, chat, reviews, jobs, ledger),
                Trust (scanner, limits, strikes, reports, moderation), People (profiles, badges), Photos, DemoData, DemoArt,
                common, Accounts, Feedback, Admin, legal_server
theme/assets/   app.css (tokens + brand + pages + Anvil roles), sr-engine.js (maps, place search, photo shrinking, confetti,
                the landing map), app-kit.js (theme, storage, icon table), icons.css (generated), legal-kit.js, icons
tools/          check.py, assets.py, build_icons.py, make_icons.py, ui_test.py + ui/smoke.js, live/drive.mjs, testing/
```

## Later: real payments

`Work.mark_paid` / `Work.confirm_received` are the only places money changes state, and every amount owed is in the
`bounties` table (`amount_due`, `paid_method`, `paid_ref`, dates). A licensed payment partner (a payment processor offering
Interac Request Money, or a marketplace service like Stripe Connect) can plug in there as a third `paid_method`.
