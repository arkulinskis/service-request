# Run by test_server.py (it uses its names). The safety stop list: every sentence of our own catalogue and everyday
# requests must pass; dangerous work must be refused.
S = M["Safety"]
for _t in M["Catalog"].TASKS:
    for _part in [_t["name"], _t["blurb"], _t["tools"], ". ".join([_t["name"], _t["blurb"]] + _t["checklist"])] + _t["checklist"]:
        assert not S.stops(_part), ("our own catalogue is stopped", _t["key"], _part, S.stops(_part))
INNOCENT = """clean the roof of my car|Brush the snow off my car roof|Brush snow off the car's roof and windows|Put the roof box on my van
Shovel the snow that fell off the roof|Drive past the gas station and turn left|I have a gas snowblower you can use|Move an electric bike to the basement
Take the Christmas tree to the curb|Take down the Christmas tree|Pick up branches from the old tree|Rake tree leaves|No ladder needed|never the roof
Do not climb on the roof|Trim the hedge, no ladders above 2 m|Hang pictures with a step ladder|Untangle extension cords|Rake leaves under the maple tree
Carry a gas BBQ to the balcony|Take my mother's old couch to the curb|Water the trees|Wash the windows on the ground floor|Shovel the stairs to the second floor
Move the ladder to the garage|Pick up mouldy leaves|Remove snow around the tree|Plant a small tree|Clear the path to the electric meter
Walk the dog around the trees|Sweep the balcony|Wash my father's car|Take the pills bottle to recycling|The house with the red roof, shovel the steps""".replace("\n", "|").split("|")
for _s in INNOCENT:
    assert not S.stops(_s), ("innocent sentence stopped", _s, S.stops(_s))
DANGEROUS = {"roof": "Clean my roof gutters from the roof|Shovel the roof|Clear the snow off the roof of the house|Remove snow from the garage roof|Replace the shingles|Brush the car, then shovel the roof",
             "ladder": "Clean the gutters|Wash second floor windows|Need a ladder about 6 m high|Use a 24 ft ladder|Climb an extension ladder",
             "electric": "Replace a light fixture|Fix the wiring|Install a ceiling fan|I need an electrician",
             "gas": "Connect the gas stove|Refill the propane", "plumbing": "Fix my toilet|Replace the kitchen faucet",
             "tree": "Cut down a tree|Cut the big old maple tree|Trim the tree branches over the house|Take down my tree|Bring your chainsaw",
             "asbestos": "Remove asbestos tiles", "structure": "Clean the chimney|Knock down a wall", "care": "Give my mother her medication|Babysit my kids while you rake"}
for _k, _l in DANGEROUS.items():
    for _s in _l.split("|"):
        assert _k in [x["key"] for x in S.stops(_s)], ("dangerous sentence missed", _k, _s, S.stops(_s))
assert all(x["links"] or x["instead"] for x in S.public_list())
print("  stop list: %d innocent sentences pass, every dangerous one is refused" % len(INNOCENT))
