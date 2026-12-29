"""What is owned, in games/ilot: what the player carries (the prefab `carried`), the stores of everyone (the prefab
`stores`), and the place where one goes into the other, inside the best building one lives in; and what comes back by itself:
fish dried on a rack, coconuts that fall again, the sticks the tide leaves.

What is carried answers to the name of its kind (wood, stick, plank...), what is stored to stores_<kind>. Inside, one press
puts down all that keeps, and each kind lies along the walls in a heap of its own, that is looked at to take some: there is no
list to go through. There is one such place at a time: the house of stone, else a cabin of the player's, else a shelter, the
first built of its kind (PLACES). Better is built, or that one is taken down, and all of it is in the next one.

Numbers and flags others read: food_stored (what of it is eaten), carried_many (how much of what is carried can be put
down), has_stores (something was, once), some_<kind>."""

import tasks
from kit import add, bind, entity, on, press, tag, watch, while_on, xyz
from pieces import AMOUNT, KILOS, VALUE, drawn, flag, found, in_stage, modelled, number, on_ground, piece, site, spend, stakes, taken

STRONG, WITH_A_BACKPACK = 50, 70    # kilos one can carry
CARRIED = ("wood", "stick", "plank", "stone", "big_stone", "leaf", "rope", "coconut", "fish", "dried", "shell",
           "coconut_open", "cooked", "shell_cooked")
KEPT = ("wood", "stick", "plank", "stone", "big_stone", "leaf", "rope", "coconut", "dried")      # what the stores take: raw fish does not keep
EATEN = ("coconut", "dried")
SPOILS = ("fish", "shell", "coconut_open", "cooked", "shell_cooked")        # food that is eaten soon, or lost
TOOLS = ("axe", "pick", "mallet", "rod", "saw")      # one of each at hand, the others in the stores
WEEK = 14                           # what the great fire asks to have put by: a meal a day for two
GAINED = "reserve.Reserve.gained"
RACK, DRIES = 5, 20                 # how many fish hang at once, and the seconds each one takes
WORDS = {                           # said here until words_home.py says it
    "do.store": ("Déposer", "Put it all down"),
    **{f"do.takes_{kind}": (f"Prendre {fr}", f"Take {en}") for kind, fr, en in (
        ("wood", "des rondins", "logs"), ("stick", "des bâtons", "sticks"), ("plank", "des planches", "planks"), ("stone", "des pierres", "stones"),
        ("big_stone", "une grosse pierre", "a big stone"),
        ("leaf", "des feuilles", "leaves"), ("rope", "de la corde", "rope"), ("coconut", "des noix de coco", "coconuts"),
        ("dried", "du poisson séché", "dried fish"))},
    "do.stick": ("Ramasser le bâton", "Pick up the stick"),
    "do.big_stone": ("Ramasser la grosse pierre", "Pick up the big stone"), "gain.big_stone": ("+{value}  Grosse pierre", "+{value}  Big stone"),
    "do.fallen_leaf": ("Ramasser les feuilles", "Pick up the leaves"),
    "gain.stick": ("+{value}  Bâton", "+{value}  Stick"),
    "do.takes_axe": ("Prendre la hachette", "Take the hatchet"), "do.takes_pick": ("Prendre la pioche", "Take the pick"),
    "do.takes_mallet": ("Prendre le maillet", "Take the mallet"), "do.takes_rod": ("Prendre la canne", "Take the rod"), "do.takes_saw": ("Prendre la scie", "Take the saw"),
    "say.not_kept": ("Ce ne sont pas des aliments qui sont stockables sur le long terme.", "This is not food that can be stored for the long term."),
    "say.nothing_to_store": ("Je n'ai rien à y mettre.", "I have nothing to put there."),
}
LEFT, ROLLS = (240, 480), (420, 720)     # seconds before the sea leaves another stick, and another stone
BLOWN, IN_A_LEAF = (180, 360), 2         # the same for the leaves the wind brings down, and how many lie together
HEAVY = (480, 780)                       # the same for a stone it takes both arms to carry
FALLS, DROPS = (240, 420), 14       # the same for a coconut that falls, and how far one has to be, in metres


# ----------------------------------------------------------------------------- carried, and stored
def counts(stat):
    """A stock that counts in a sum of several."""
    return {"stats.Modifier": {"stat": stat}, **bind(AMOUNT, "stats.Modifier.add", copy=True)}


def stock(name, kind, *more, **fields):
    return entity(name, tag(name), {"reserve.Reserve": {"kind": kind, "amount": 0, "max": 9999, "fill": 0, **fields}}, *more)


def carried():
    """All that is on the player, no more than so many kilos of it; and their tools, that weigh nothing."""
    return {"schema_version": 1, "name": "carried", "components": {
        **tag("carried"), "reserve.Load": {"max": STRONG, "step": 1, "refused_action": "too_loaded"}}, "parts": [
        *[stock(kind, kind, counts("carried_many") if kind in KEPT else counts("carried_fresh") if kind in SPOILS else {}, unit_weight=KILOS.get(kind, 0)) for kind in CARRIED],
        *[stock(f"tool_{tool}", tool, floor=1) for tool in TOOLS], stock("backpack", "backpack", max=1)]}


LOADS = {"wood": 1, "stick": 5, "plank": 4, "stone": 4, "big_stone": 1, "leaf": 8, "rope": 2, "coconut": 1, "dried": 1}      # taken at a press


def stores():
    """All that is put by; everything that keeps goes in at a press, and each kind comes out through a door of its own (doors)."""
    return {"schema_version": 1, "name": "stores", "components": {
        **tag("stores"), "reserve.Stash": {"put": "stores_put", "put_action": "stored", "carrier": "carried"}}, "parts": [
        *[stock(f"stores_{kind}", kind, tasks.wanted(kind), counts("food_stored") if kind in EATEN else {}) for kind in KEPT],
        *[stock(f"stores_{tool}", tool) for tool in TOOLS]]}


def doors():
    return [entity(f"door_{kind}", {"reserve.Stash": {
        "store": "stores", "carrier": "carried", "kind": kind, "take_amount": LOADS.get(kind, 1), "take": f"takes_{kind}", "take_action": f"took_{kind}"}})
        for kind in (*KEPT, *TOOLS)]


def total(name):
    return entity(name, tag(name), {"rules.Number": {}, "stats.Value": {"field": VALUE, "stat": name}})


def kept():
    return [
        {"name": "carried", "prefab": "carried"}, {"name": "stores", "prefab": "stores"},
        *doors(), *[entity(None, press(f"took_{kind}", "unstocked")) for kind in (*KEPT, *TOOLS)], total("carried_many"), total("carried_fresh"), flag("has_stores", "stored"),
        entity(None, on("backpack_made", "carried", "reserve.Load.max", WITH_A_BACKPACK)),
        # What is put by to eat, as a number, and as the stock that a recipe asks for.
        entity("food_stored", tag("food_stored"), {"rules.Number": {}, "stats.Value": {"field": VALUE, "stat": "food_stored"}}),
        stock("food", "food", {"stats.Value": {"field": AMOUNT, "stat": "food_stored"}}),
        # A tool is there while there is one at hand: it may break, and be made again.
        *[one for tool in TOOLS for one in (
            flag(f"has_{tool}", f"{tool}_held", f"{tool}_gone"), entity(None, watch(f"tool_{tool}", AMOUNT, f"{tool}_held", 0.5, once=False)),
            entity(None, watch(f"tool_{tool}", AMOUNT, f"{tool}_gone", -1, 0.49, once=False)))],
        *[one for kind in (*KEPT, *TOOLS) for one in (
            flag(f"some_{kind}", f"{kind}_in", f"{kind}_out"), entity(None, watch(f"stores_{kind}", AMOUNT, f"{kind}_in", 0.5, once=False)),
            entity(None, watch(f"stores_{kind}", AMOUNT, f"{kind}_out", -1, 0.49, once=False)))],
        # Food that does not keep stays on whoever carries it, and it is said; with nothing else to put down either.
        flag("has_fresh", "fresh_held", "fresh_gone"), entity(None, watch("carried_fresh", VALUE, "fresh_held", 0.5, once=False)),
        entity(None, watch("carried_fresh", VALUE, "fresh_gone", -1, 0.49, once=False)), entity(None, press("stores_put", "not_kept", 6), while_on("has_fresh")),
        flag("just_stored", "stored", "stores_said"), entity(None, press("stores_put", "stores_told", 4)), entity(None, press("stores_put", "stores_said", 8)),
        entity(None, press("stores_told", "nothing_to_store"), while_on("just_stored", True, "has_fresh", True)),
    ]


# ------------------------------------------------------------------------------- where it is put down
def pile(*looks):
    """One heap, that grows: (from how many, model, scale), each in the place of the one before."""
    return [(least, looks[i + 1][0] - 0.5 if i + 1 < len(looks) else 1e6, model, scale, (0, 0, 0), {}) for i, (least, model, scale) in enumerate(looks)]


def one_by_one(model, scale, places, **turned):
    """Things that are told apart, one more at each of these counts: {how many: where it lies}."""
    return [(least, 1e6, model, scale, at, {**turned, **({"yaw": turned.get("yaw", 0) + 77 * i} if not turned else {})}) for i, (least, at) in enumerate(places.items())]


HEAPS = {       # (from how many, up to how many, model, scale, where in the heap, how it is turned)
    "plank": pile((1, "tas_planches_a", 0.6), (9, "tas_planches_b", 0.6), (25, "tas_planches_c", 0.6)),
    "wood": pile((1, "buches_b", 1.2), (3, "tas_rondins_a", 0.85), (8, "tas_rondins_b", 0.85), (20, "tas_rondins_c", 0.85)),
    "stone": pile((1, "tas_pierres_a", 0.55), (10, "tas_pierres_b", 0.5), (28, "tas_pierres_c", 0.42)),
    "big_stone": pile((1, "grosse_pierre_a", 0.9), (2, "tas_grosses_pierres_a", 0.85), (4, "tas_grosses_pierres_b", 0.8), (7, "tas_grosses_pierres_c", 0.72)),
    "leaf": pile((1, "tas_feuilles_a", 0.6), (10, "tas_feuilles_b", 0.5), (30, "tas_feuilles_c", 0.48)),
    "stick": pile((1, "tas_batons_a", 0.7), (8, "tas_batons_b", 0.7), (24, "tas_batons_c", 0.7)),
    "rope": one_by_one("corde", 0.9, {1: (0, 0, 0), 3: (0.05, 0.09, 0.02), 7: (-0.02, 0.18, 0), 13: (0.02, 0.27, 0.03)}),
    "coconut": one_by_one("noix_de_coco_a", 0.8, {1: (0, 0, 0), 2: (0.24, 0, 0.04), 3: (0.1, 0, 0.23), 5: (0.11, 0.17, 0.09), 7: (-0.13, 0, 0.21), 10: (0.33, 0, 0.25)}),
    "dried": one_by_one("dorade_broche_doree", 0.5, {least: (0, 0, 0.11 * i) for i, least in enumerate((1, 2, 4, 7, 10, 14))}, yaw=0, roll=90),
}
WIDE = {"plank": 0.5, "wood": 0.42, "stone": 0.36, "big_stone": 0.34, "leaf": 0.36, "stick": 0.34, "rope": 0.24, "coconut": 0.34, "dried": 0.32}      # to the eye
# Where they are in what one lives in: against its walls, the bed and the way in left free. floor: how high it is (None: on the
# sand); each heap: across, how high over it, how far to the front, how it is turned; hangs: the spare tools, in a row along a wall
# from the first place, so far from one to the next; rod: where that one stands; down: the middle and the size of what one looks at to put down.
PLACES = {
    "shelter": {
        "floor": None, "plank": (1.2, 0, -0.45, 90), "wood": (-1.25, 0, -0.75, 90), "stone": (-1.2, 0, 0.2, 20), "big_stone": (1.2, 0, 0.28, 0), "leaf": (-0.55, 0, -1.05, 5),
        "stick": (0.2, 0, -1.1, 4), "rope": (0.62, 0, -0.38, 30), "coconut": (0.62, 0, -0.95, 0), "dried": (0.72, 1.54, 1.06, 90),
        "hangs": (-1.45, 0.98, 1.06, 0.24, 0), "rod": (1.62, 0, 0.98, 0), "down": ((0, 0, -0.2), (3.3, 0.12, 2.5))},
    "cabin": {
        "floor": 0.7, "plank": (1.55, 0, -0.75, 90), "wood": (1.6, 0, 0.5, 90), "stone": (1.58, 0, 1.2, 20), "big_stone": (0.98, 0, 1.2, 0), "leaf": (0.7, 0, -1.25, 5),
        "stick": (-0.2, 0, -1.4, 0), "rope": (-0.95, 0, 1.4, 30), "coconut": (-1.65, 0, 1.15, 0), "dried": (-1.88, 1.2, 0.72, 0),
        "hangs": (-0.4, 1.2, -1.58, 0.34, 0), "rod": (1.8, 0, -1.5, 0), "down": ((0.62, 0, 0), (2.7, 0.12, 3.3))},
    "house": {
        "floor": 0.08, "plank": (-1.45, 0, -1.3, 0), "wood": (-0.3, 0, -1.3, 0), "stone": (-1.72, 0, 1.2, 20), "big_stone": (1.2, 0, 1.15, 0), "leaf": (0.5, 0, -1.25, 5),
        "stick": (0.2, 0, 1.45, 0), "rope": (1.05, 0.8, 1.22, 30), "coconut": (1.4, 0.8, 1.12, 0), "dried": (-2.08, 1.25, 0.8, 0),
        "hangs": (-1.7, 1.15, -1.6, 0.34, 0), "rod": (0.92, 0, -1.55, 0), "down": ((-0.4, 0, 0), (3.4, 0.12, 3.2))},
}


BEFORE = {"shelter": (0, 3.4), "cabin": (0, 4.6), "house": (-0.6, 4.4)}      # where Maelle puts down what she brings: at its door
RANKS = {"shelter": 1, "cabin": 2, "house": 3}


def keeping(name, *stands):
    """What goes with each of them: whether the stores are in it. stands: the components that say when they may be. The best that
    stands has them, the first built among equals (checkpoint.Spot)."""
    spot, keeps, comes = f"{name}_spot", f"{name}_keeps", f"{name}_takes_stores"
    return [
        entity(spot, tag(spot), {"checkpoint.Spot": {"rank": RANKS[name], "group": "stores"}}, *stands),
        entity(keeps, tag(keeps), {"toggle.Toggle": {}}, bind("checkpoint.Spot.best", "toggle.Toggle.on", spot, copy=True)),
        # Who brings something goes there from then on.
        entity(None, watch(keeps, "toggle.Toggle.on", comes, 1, once=False)),
        *[entity(None, on(comes, f"stores_{kind}", field, 0, **{"from": f"{name}_door", "from_field": field}))
          for kind in tasks.STORED.values() for field in (tasks.FLAT_X, tasks.FLAT_Y)],
    ]


def depot(name):
    """The parts of a building one lives in that are for the stores: what one looks at to put things down, and the heaps along
    its walls. All of it is there while the stores are in that one (<name>_keeps), and nowhere else."""
    places, keeps = PLACES[name], f"{name}_keeps"
    floor = places["floor"]
    lies = (lambda up: {"terrain3d.OnGround": {"offset": round(up, 3)}}) if floor is None else (lambda up: {})
    part, unseen = {"transform3d.Position": {}}, {"transform2d.Hidden": {}}

    def at(x, up, z, **turned):
        return {"transform3d.Attach": {**xyz(round(x, 3), round((floor or 0) + up, 3), round(z, 3)), **({"around": False} if turned else {}), **turned}, **lies(up)}

    def use(called, prompt, action, where, shape, *when):
        return entity(called, part, where, shape, {"interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, "range": 3.4}}, while_on(*when))

    def shown(kind, least, most):
        return {**unseen, "bind.ShownWhen": {"source": AMOUNT, "from": f"stores_{kind}", "min": least - 0.5, "max": most, "also": "toggle.Toggle.on", "also_from": keeps}}

    middle, size = places["down"]
    x, z = BEFORE[name]
    door = entity(f"{name}_door", tag(f"{name}_door"), part, {"transform3d.Attach": xyz(x, 0.9, z), "transform3d.ToPlane": {}}, tasks.flat((0, 0)))
    made = [door, use("stores_put", "store", "stores_put", at(*middle), {"collision3d.Box": dict(zip(("width", "height", "depth"), size))}, keeps)]
    for kind, looks in HEAPS.items():
        x, up, z, yaw = places[kind]
        for i, (least, most, model, scale, (dx, dy, dz), turned) in enumerate(looks):
            dx, dz = (dz, dx) if kind == "dried" and yaw else (dx, dz)      # (in a row along what they hang from)
            made.append(entity(f"heap_{kind}_{i + 1}", part, at(x + dx, up + dy, z + dz, **{**turned, "yaw": yaw + turned.get("yaw", 0)}),
                               {"model3d.Model": {"model": model, "scale": scale}}, shown(kind, least, most)))
        middle = (x, up + 0.15, z) if kind != "dried" else (x + (0.28 if yaw else 0), up, z + (0 if yaw else 0.28))
        made.append(use(f"heap_{kind}", f"takes_{kind}", f"takes_{kind}", at(*middle), {"collision3d.Sphere": {"radius": WIDE[kind]}}, keeps, False, f"some_{kind}"))
    x, up, z, apart, yaw = places["hangs"]
    for i, (tool, model) in enumerate(SPARES.items()):
        i += 0.6 if tool == "saw" else 0        # (it is wide)
        where = places["rod"][:3] if tool == "rod" else (x, up, z + i * apart) if yaw else (x + i * apart, up, z)
        made += [entity(f"spare_{tool}", part, at(*where, yaw=yaw), {"model3d.Model": {"model": model}}, shown(tool, 1, 1e6)),
                 use(f"spare_{tool}_taken", f"takes_{tool}", f"takes_{tool}", at(where[0], where[1] + (0.9 if tool == "rod" else 0.3), where[2]),
                     {"collision3d.Sphere": {"radius": 0.25 if tool == "rod" else 0.16}}, keeps, False, f"some_{tool}")]
    return made


SPARES = {"axe": "hachette_pierre", "pick": drawn("pioche", ("hachette_pierre", 1))[0], "mallet": "maillet",
          "saw": drawn("scie", ("hachette_pierre", 1))[0], "rod": "canne_peche"}


# ------------------------------------------------------------------------------------- the dryer
def dryer():
    """Two trestles and three poles: a fish is hung there, and taken down once it is dry. It keeps its own count of them."""
    part = {"transform3d.Position": {}}

    def use(name, prompt, action, *when):
        return entity(name, part, {
            "transform3d.Attach": xyz(0, 1.1, 0), "collision3d.Sphere": {"radius": 1.0},
            "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, "range": 4}}, while_on(*when))

    def seen(model, number, *more):
        """One fish at each place, while the number of them reaches it."""
        return [entity(f"{model}_{i + 1}", part, {
            "transform3d.Attach": {**xyz(0.36 * (i - (RACK - 1) / 2), 1.58, 0), "around": False, "roll": 90},
            "model3d.Model": {"model": f"dorade_broche_{model}", "scale": 0.95},
            "bind.ShownWhen": {**number, "min": i + 1, **({"also": AMOUNT, "also_from": "dry_here", "also_min": 0, "also_max": i}
                                                          if more else {})}, "transform2d.Hidden": {}}) for i in range(RACK)]

    return site("dryer", (3.0, 1.8), 2, 4, [{"stick": 8}, {"rope": 2}], [
        *stakes(1.3, 0.7), modelled("poles", "bois_flotte_a", 1, 1),
        entity("rack", part, {
            "transform3d.Attach": {}, "model3d.Model": {"model": "sechoir_poisson"}, "model3d.Switch": {"part": "poissons"},
            "build3d.InStage": {"first": 2}, "transform2d.Hidden": {}, "transform2d.Disabled": {}}),
        # As many as were hung, golden once they are dry.
        *seen("crue", {"source": VALUE, "from": "on_rack"}, "not dry"), *seen("doree", {"source": AMOUNT, "from": "dry_here"}),
        piece("trestles", 2, None, (0, 0.8, 0), **{
            "collision3d.Box": {"width": 2.4, "height": 1.6, "depth": 0.5}, "collision3d.Solid": {}}),
        # In a site that is not built yet, nothing can be hung: the flags wait for it.
        use("hang", "hang", "hangs", "rack_free", False, "rack_dried", True),
        use("full", "hang", "rack_is_full", "rack_full", False, "rack_dried", True),
        use("unhook", "unhook", "unhooks", "rack_dried"),
        # Hung, then dry: stocks of this rack alone, as is the wind that dries them.
        entity("dry", tag("dry_here"), {"reserve.Reserve": {"kind": "dry", "amount": 0, "max": RACK, "fill": 0}}),
        # Maelle hangs hers there too (tasks.WORK), from right before it, while there is room and once it is built.
        entity("hung", part, tag("hung_here"), {
            "reserve.Reserve": {"kind": "hung", "amount": 0, "max": 0, "fill": 0}, "jobs.Demand": {},
            "transform3d.Attach": xyz(0, 0.9, 0.9), "transform3d.ToPlane": {}}, tasks.flat((0, 0))),
        entity("room", bind(AMOUNT, "reserve.Reserve.max", "dry_here", "hung_here", high=RACK, out_low=RACK, out_high=0, rests=True), in_stage(2)),
        entity("wind_and_sun", {"production.Producer": {"recipe": "drying", "base": 1}}),
        entity("unhooks_all", {"reserve.Transfer": {"from": "dry", "to": "dried"}}, while_on("unhooking"), {"transform2d.Disabled": {}}),
    ], "dryer_built")


def drying():
    """What goes with each of them."""
    return [
        number("on_rack"), entity(None, spend("hangs", "fish", 1, "hung_one")), entity(None, add("hung_one", "hung_here", AMOUNT, 1)),
        entity(None, add("hung_one", "on_rack", VALUE, 1)),
        # One that Maelle brought (gained: what is given, not what is hung by hand).
        entity(None, watch("hung_here", GAINED, "she_hung_one", 1, once=False)), entity(None, on("she_hung_one", "hung_here", GAINED, 0)),
        entity(None, add("she_hung_one", "on_rack", VALUE, 1)), entity(None, press("she_hung_one", "puts_fish")),
        *[entity(None, on("she_hung_one", "maelle_looks", axis, 0, **{"from": "hung_here", "from_field": axis})) for axis in (tasks.X, tasks.Z)],
        # Free until it is full; what is dry comes down first.
        flag("rack_free", "rack_opens", "rack_fills"), flag("rack_full", "rack_fills", "rack_opens"),
        entity(None, press("dryer_built", "rack_opens", 30)), entity(None, press("unhooked", "rack_opens", 1)),
        entity(None, watch("on_rack", VALUE, "rack_fills", RACK, once=False)),
        entity("rack_dried", tag("rack_dried"), {"toggle.Toggle": {}}, bind(AMOUNT, "toggle.Toggle.on", "dry_here")), entity(None, watch("dry_here", AMOUNT, "fish_dries", 1, once=False)),
        # Taken down, all at once.
        flag("unhooking", "unhooks", "unhooked"), entity(None, press("unhooks", "unhooked", 3)),
        entity(None, on("unhooked", "on_rack", VALUE, 0, **{"from": "hung_here", "from_field": AMOUNT})),
        entity(None, press("unhooked", "rack_counts", 1)),      # (what was too heavy to be taken stays)
        entity(None, {"rules.OnAction": {"action": "rack_counts", "source": "on_rack", "field": VALUE, "add": True, "from": "dry_here", "from_field": AMOUNT}}),
        entity(None, press("unhooked", "first_dried", 30)),
        # Taken down itself, it has no place left, and nothing on it.
        entity(None, press("dryer_down", "rack_fills")), entity(None, on("dryer_down", "on_rack", VALUE, 0)),
        entity(None, on("dryer_down", "rack_dried", "toggle.Toggle.on", 0)),
    ]


def dries():
    """How long it takes, the same for all of them."""
    return [entity("drying", {"production.Recipe": {"recipe": "drying", "work": DRIES}}),
            entity(None, {"production.Ingredient": {"recipe": "drying", "kind": "hung", "amount": 1}}),
            entity(None, {"production.Ingredient": {"recipe": "drying", "kind": "dry", "amount": 1, "makes": True}})]


# ---------------------------------------------------------------------- what comes back by itself
STICKS = [drawn("baton", (f"bois_flotte_{letter}", scale)) for letter, scale in (("b", 0.7), ("d", 0.4), ("a", 0.45))]


def sticks():
    """The small wood the sea leaves: what one makes of it is held in one hand."""
    return [{"schema_version": 1, "name": f"stick_{i + 1}", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"offset": 0, "lean": 1},
        "model3d.Model": {"model": model, "scale": scale}, "collision3d.Sphere": {"radius": 0.55},
        "interact3d.Usable": {"prompt": "do.stick", "action": "got_stick", "vanish": True, **taken("stick")},
        **bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=scale, out_high=round(scale * 1.15, 3))}, "parts": []}
        for i, (model, scale) in enumerate(STICKS)]


def stones():
    """Those that fit in the hand: without them nothing is made again, so the sea rolls others up."""
    return [{"schema_version": 1, "name": f"pebble_{letter}", "components": {
        name: fields for name, fields in found(None, f"caillou_{letter}", "stone", (0, 0), scale=1.7)["components"].items()}, "parts": []} for letter in "abc"] + [
        {"schema_version": 1, "name": f"big_stone_{letter}", "components": dict(found(None, f"grosse_pierre_{letter}", "big_stone", (0, 0))["components"]), "parts": []} for letter in "ab"]


def leaves():
    """What the wind took from the palms, to be picked up by hand: enough for a first rope before there is anything to cut with."""
    blown = found(None, "feuilles", "leaf", (0, 0), scale=1.7)["components"]
    blown["interact3d.Usable"] |= {"prompt": "do.fallen_leaf", **taken("leaf", IN_A_LEAF)}
    return [{"schema_version": 1, "name": "fallen_leaf", "components": dict(blown), "parts": []}]


def comes_back(nuts, shore, stones, fallen, heavy):
    """Coconuts and leaves under the palms, sticks and stones along the shore, big stones by the rocks, some time after they were taken; none where something was built."""
    return [
        *[entity(f"stone_{i + 1}", on_ground(at), {
            "transform3d.Rotation": {"yaw": 80 * i % 360}, "build3d.Covered": {"margin": 0.4}, "renew.Spot": {
                "barred": "build3d.Covered.over",
                "prefab": f"pebble_{'abc'[i % 3]}", "after": ROLLS[0], "after_high": ROLLS[1], "source": "walker", "away": DROPS}})
          for i, at in enumerate(stones)],
        *[entity(f"{name}_{i + 1}", on_ground(at), {
            "transform3d.Rotation": {"yaw": 67 * i % 360}, "build3d.Covered": {"margin": 0.4}, "renew.Spot": {
                "barred": "build3d.Covered.over",
                "prefab": prefab[i % len(prefab)], "after": low, "after_high": high, "source": "walker", "away": DROPS}})
          for name, prefab, (low, high), spots in (("leaf", ["fallen_leaf"], BLOWN, fallen), ("big_stone", ["big_stone_a", "big_stone_b"], HEAVY, heavy)) for i, at in enumerate(spots)],
        *[entity(f"coconut_{i + 1}", on_ground(at), {
            "transform3d.Rotation": {"yaw": 60 * i}, "build3d.Covered": {"margin": 0.6}, "renew.Spot": {
                "barred": "build3d.Covered.over",
                "prefab": "coconut", "spent": "strike3d.Sturdy.broken", "after": FALLS[0], "after_high": FALLS[1], "source": "walker", "away": DROPS}})
          for i, at in enumerate(nuts)],
        *[entity(f"driftwood_{i + 1}", on_ground(at), {
            "transform3d.Rotation": {"yaw": 47 * i % 360}, "build3d.Covered": {"margin": 0.4}, "renew.Spot": {
                "barred": "build3d.Covered.over",
                "prefab": f"stick_{i % len(STICKS) + 1}", "after": LEFT[0], "after_high": LEFT[1], "source": "walker", "away": DROPS}})
          for i, at in enumerate(shore)],
    ]


def prefabs():
    return [carried(), stores(), *sticks(), *stones(), *leaves()]


def everything(*lying):
    """lying: where each kind of thing that comes back does (comes_back)."""
    return [*kept(), *dries(), *comes_back(*lying)]
