"""What THIS app sells one at a time (Items.py is the same in every app; this file is the app's own).

PRODUCTS = {code: {...}}:
    name         shown on the offer and on Stripe       price     USD, once
    description  one short line for the offer            per_ref   True: bought for one thing (a book, a job)
    days         lasts this many days (boosts)           kind      "unlock" (default) or "support" (unlocks nothing)
    capture      "manual" (held for review) / "automatic"; default manual from $10, automatic below
    guest        True: no account needed (supporter buttons in apps without sign-in)
Written by tools/payments_rollout.py; edit freely afterwards.
"""
APP_NAME = "Service Request"
PRODUCTS = {
    "boost": {"name": "Feature this job for 7 days", "price": 3, "per_ref": True, "days": 7,
              "description": "Your job is pinned to the top of the board with a Featured tag for 7 days."},
}
# Posting and taking jobs stay free. Server: Bounties.get_board sorts Items.active_refs("boost") first.
