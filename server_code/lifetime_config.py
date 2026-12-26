"""What lifetime access means in THIS app (Lifetime.py is the same in every app; this file is the app's own).

    APP_NAME   shown on the offer and on the Stripe receipt
    FREE       what everyone gets (shown on the offer, so people see what they keep)
    PAID       what the one-time price unlocks (shown on the offer); keep each line short
    PRICE      the one-time price in US dollars
    CAPS       fair-use limits for lifetime buyers per month, e.g. {"scans": 20} (check with Lifetime.within_cap)
    FREE_CAPS  the same limits for free users, e.g. {"scans": 3}
Written by tools/lifetime_rollout.py from APP_MAKER/money/lifetime/plan.json; edit freely afterwards.
"""
APP_NAME = "Service Request"
FREE = [
    "Posting, offers, chat, checks, disputes and payment steps",
    "Snow seasons with every visit, photo and confirmation",
    "Two poster designs and the street flyer",
]
PAID = [
    "Four more poster designs: snow, leaves, extra large, two languages",
    "The season book: every visit and payment, ready to print",
]
PRICE = 5
CAPS = {}
FREE_CAPS = {}
