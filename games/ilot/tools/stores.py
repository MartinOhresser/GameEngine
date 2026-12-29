"""What is owned, in games/ilot: what the player carries (the prefab `carried`), the stores of everyone (the prefab
`stores`), and the places where one goes into the other, by the shelter and by every cabin; and what comes back by itself:
fish dried on a rack, coconuts that fall again, the sticks the tide leaves.

What is carried answers to the name of its kind (wood, stick, plank...), what is stored to stores_<kind>. At a place of the
stores one press puts down all that keeps, and each kind lies there in a heap of its own, that is looked at to take some:
there is no list to go through. All these places show the same stores, and one that is taken down takes nothing with it.

Numbers and flags others read: food_stored (what of it is eaten), carried_many (how much of what is carried can be put
down), has_stores (something was, once), some_<kind>."""

import tasks
from kit import add, bind, entity, on, press, tag, watch, while_on, xyz
from pieces import AMOUNT, KILOS, VALUE, drawn, flag, found, modelled, number, on_ground, piece, site, spend, stakes, taken

STRONG, WITH_A_BACKPACK = 50, 70    # kilos one can carry
CARRIED = ("wood", "stick", "plank", "stone", "leaf", "rope", "coconut", "fish", "dried", "shell", "spit",
           "coconut_open", "cooked", "shell_cooked")
KEPT = ("wood", "stick", "plank", "stone", "leaf", "rope", "coconut", "dried")      # what the stores take: raw fish does not keep
EATEN = ("coconut", "dried")
TOOLS = ("axe", "pick", "mallet", "rod", "saw")      # one of each at hand, the others in the stores
WEEK = 14                           # what the great fire asks to have put by: a meal a day for two
RACK, DRIES = 5, 20                 # how many fish hang at once, and the seconds each one takes
WORDS = {                           # said here until words_home.py says it
    "do.store": ("Déposer", "Put it all down"),
    **{f"do.takes_{kind}": (f"Prendre {fr}", f"Take {en}") for kind, fr, en in (
        ("wood", "des rondins", "logs"), ("stick", "des bâtons", "sticks"), ("plank", "des planches", "planks"), ("stone", "des pierres", "stones"),
        ("leaf", "des feuilles", "leaves"), ("rope", "de la corde", "rope"), ("coconut", "des noix de coco", "coconuts"),
        ("dried", "du poisson séché", "dried fish"))},
    "do.stick": ("Ramasser le bâton", "Pick up the stick"),
    "gain.stick": ("+{value}  Bâton", "+{value}  Stick"),
    "gain.spit": ("+{value}  Broche", "+{value}  Spit"),
    "do.takes_axe": ("Prendre la hachette", "Take the hatchet"), "do.takes_pick": ("Prendre la pioche", "Take the pick"),
    "do.takes_mallet": ("Prendre le maillet", "Take the mallet"), "do.takes_rod": ("Prendre la canne", "Take the rod"), "do.takes_saw": ("Prendre la scie", "Take the saw"),
    "say.nothing_to_store": ("Je n'ai rien à y mettre.", "I have nothing to put there."),
}
LEFT, ROLLS = (240, 480), (420, 720)     # seconds before the sea leaves another stick, and another stone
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
        *[stock(kind, kind, counts("carried_many") if kind in KEPT else {}, unit_weight=KILOS.get(kind, 0)) for kind in CARRIED],
        *[stock(f"tool_{tool}", tool, floor=1) for tool in TOOLS], stock("backpack", "backpack", max=1)]}


LOADS = {"wood": 1, "stick": 5, "plank": 4, "stone": 4, "leaf": 8, "rope": 2, "coconut": 1, "dried": 1}      # taken at a press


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
        *doors(), *[entity(None, press(f"took_{kind}", "unstocked")) for kind in (*KEPT, *TOOLS)], total("carried_many"), flag("has_stores", "stored"),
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
        # With nothing that keeps, it says so.
        flag("just_stored", "stored", "stores_said"), entity(None, press("stores_put", "stores_told", 4)), entity(None, press("stores_put", "stores_said", 8)),
        entity(None, press("stores_told", "nothing_to_store"), while_on("just_stored", True)),
    ]


# ------------------------------------------------------------------------------- where it is put down
BASKET = 1.3                        # how far to the front the basket stands
HEAPS = {                           # kind: side, how far to the front, (from how many, model, scale), how it is turned
    "plank": (1, -0.95, ((1, "tas_planches_a", 0.6), (9, "tas_planches_b", 0.6), (25, "tas_planches_c", 0.6)), 90),
    "stone": (1, 0.35, ((1, "tas_pierres_a", 0.7), (12, "tas_pierres_b", 0.6), (30, "tas_pierres_c", 0.5)), 20),
    "wood": (-1, -1.4, ((1, "buches_b", 1.2), (4, "buches_a", 1.2)), 90),
    "leaf": (-1, -0.8, ((1, "fibres_a", 0.9), (8, "fibres_b", 1.2)), 5),
    "stick": (-1, -0.35, ((1, "bois_flotte_b", 0.45), (6, "bois_flotte_c", 0.3)), 4),
    "rope": (-1, 0.12, ((1, "debris_d", 0.7),), 30),
    "coconut": (-1, 0.72, ((1, "panier_b", 0.9),), 50),
    "dried": (-1, 1.35, ((1, "panier_c", 0.9),), 20),
}


def depot(up, half):
    """The parts of a building where the stores are: a basket to put things down in, and the heaps, on both sides of it, half
    metres from its middle. up: the flag that says it stands."""
    part = {"transform3d.Position": {}, "terrain3d.OnGround": {}}

    def use(name, prompt, action, at, radius, *when):
        return entity(name, part, {"transform3d.Attach": xyz(at[0], 0, at[1]), "terrain3d.OnGround": {"offset": 0.25}, "collision3d.Sphere": {"radius": radius},
                                   "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, "range": 3.4}}, while_on(*when), {"transform2d.Disabled": {}})

    made = [
        entity("stores_basket", part, {"transform3d.Attach": {**xyz(half, 0, BASKET), "around": False}, "model3d.Model": {"model": "panier_a", "scale": 1.15},
                                       "transform2d.Hidden": {}, "toggle.ShownBy": {"toggle": up}}),
        use("stores_put", "store", "stores_put", (half, BASKET), 0.42, up)]
    for kind, (side, along, looks, turned) in HEAPS.items():
        for i, (least, model, scale) in enumerate(looks):
            most = looks[i + 1][0] - 0.5 if i + 1 < len(looks) else 1e6
            made.append(entity(f"heap_{kind}_{i + 1}", part, {
                "transform3d.Attach": {**xyz(side * half, 0, along), "around": False, "yaw": turned}, "model3d.Model": {"model": model, "scale": scale},
                "transform2d.Hidden": {}, "bind.ShownWhen": {"source": AMOUNT, "from": f"stores_{kind}", "min": least - 0.5, "max": most,
                                                             "also": "toggle.Toggle.on", "also_from": up}}))
        made.append(use(f"heap_{kind}", f"takes_{kind}", f"takes_{kind}", (side * half, along), 0.5 if kind in ("plank", "stone") else 0.3, up, False, f"some_{kind}"))
    # The spare tools, in a row behind the basket.
    for i, (tool, model) in enumerate(SPARES.items()):
        at = (half + 0.45, BASKET + 0.75 - 0.5 * i)
        made += [entity(f"spare_{tool}", part, {
            "transform3d.Attach": {**xyz(at[0], 0, at[1]), "around": False, "yaw": 80}, "terrain3d.OnGround": {"offset": 0.06, "lean": 1}, "model3d.Model": {"model": model},
            "transform2d.Hidden": {}, "bind.ShownWhen": {"source": AMOUNT, "from": f"stores_{tool}", "min": 0.5, "max": 1e6, "also": "toggle.Toggle.on", "also_from": up}}),
            use(f"spare_{tool}_taken", f"takes_{tool}", f"takes_{tool}", at, 0.25, up, False, f"some_{tool}")]
    return made


SPARES = {"axe": "hachette_pierre", "pick": drawn("pioche", ("hachette_pierre", 1))[0], "mallet": "maillet", "rod": "canne_peche",
          "saw": drawn("scie", ("hachette_pierre", 1))[0]}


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
        use("hang", "hang", "hangs", "rack_free", False, "some_dried", True),
        use("full", "hang", "rack_is_full", "rack_full", False, "some_dried", True),
        use("unhook", "unhook", "unhooks", "some_dried"),
        # Hung, then dry: stocks of this rack alone, as is the wind that dries them.
        *[entity(kind, tag(f"{kind}_here"), {"reserve.Reserve": {"kind": kind, "amount": 0, "max": RACK, "fill": 0}}) for kind in ("hung", "dry")],
        entity("wind_and_sun", {"production.Producer": {"recipe": "drying", "base": 1}}),
        entity("unhooks_all", {"reserve.Transfer": {"from": "dry", "to": "dried"}}, while_on("unhooking"), {"transform2d.Disabled": {}}),
    ], "dryer_built")


def drying():
    """What goes with each of them."""
    return [
        number("on_rack"), entity(None, spend("hangs", "fish", 1, "hung_one")), entity(None, add("hung_one", "hung_here", AMOUNT, 1)),
        entity(None, add("hung_one", "on_rack", VALUE, 1)),
        # Free until it is full; what is dry comes down first.
        flag("rack_free", "rack_opens", "rack_fills"), flag("rack_full", "rack_fills", "rack_opens"),
        entity(None, press("dryer_built", "rack_opens", 30)), entity(None, press("unhooked", "rack_opens", 1)),
        entity(None, watch("on_rack", VALUE, "rack_fills", RACK, once=False)),
        flag("some_dried", "fish_dries", "unhooked"), entity(None, watch("dry_here", AMOUNT, "fish_dries", 1, once=False)),
        # Taken down, all at once.
        flag("unhooking", "unhooks", "unhooked"), entity(None, press("unhooks", "unhooked", 3)),
        entity(None, on("unhooked", "on_rack", VALUE, 0, **{"from": "hung_here", "from_field": AMOUNT})),
        entity(None, press("unhooked", "first_dried", 30)),
    ]


def dries():
    """How long it takes, the same for all of them."""
    return [entity("drying", {"production.Recipe": {"recipe": "drying", "work": DRIES}}),
            entity(None, {"production.Ingredient": {"recipe": "drying", "kind": "hung", "amount": 1}}),
            entity(None, {"production.Ingredient": {"recipe": "drying", "kind": "dry", "amount": 1, "makes": True}})]


# ---------------------------------------------------------------------- what comes back by itself
def coconut():
    return {"schema_version": 1, "name": "coconut", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"offset": 0, "lean": 1},
        "model3d.Model": {"model": "noix_de_coco_a", "scale": 1.2}, "collision3d.Sphere": {"radius": 0.5},
        "interact3d.Usable": {"prompt": "do.take_coconut", "action": "got_coconut", "vanish": True, **taken("coconut")},
        **bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=1.2, out_high=1.38)}, "parts": []}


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
        name: fields for name, fields in found(None, f"caillou_{letter}", "stone", (0, 0), scale=1.7)["components"].items()}, "parts": []} for letter in "abc"]


def comes_back(nuts, shore, stones):
    """Coconuts under the palms, sticks and stones along the shore, some time after they were taken; none where something was built."""
    return [
        *[entity(f"stone_{i + 1}", on_ground(at), {
            "transform3d.Rotation": {"yaw": 80 * i % 360}, "build3d.Covered": {"margin": 0.4}, "renew.Spot": {
                "barred": "build3d.Covered.over",
                "prefab": f"pebble_{'abc'[i % 3]}", "after": ROLLS[0], "after_high": ROLLS[1], "source": "walker", "away": DROPS}})
          for i, at in enumerate(stones)],
        *[entity(f"coconut_{i + 1}", on_ground(at), {
            "transform3d.Rotation": {"yaw": 60 * i}, "build3d.Covered": {"margin": 0.6}, "renew.Spot": {
                "barred": "build3d.Covered.over",
                "prefab": "coconut", "after": FALLS[0], "after_high": FALLS[1], "source": "walker", "away": DROPS}})
          for i, at in enumerate(nuts)],
        *[entity(f"driftwood_{i + 1}", on_ground(at), {
            "transform3d.Rotation": {"yaw": 47 * i % 360}, "build3d.Covered": {"margin": 0.4}, "renew.Spot": {
                "barred": "build3d.Covered.over",
                "prefab": f"stick_{i % len(STICKS) + 1}", "after": LEFT[0], "after_high": LEFT[1], "source": "walker", "away": DROPS}})
          for i, at in enumerate(shore)],
    ]


def prefabs():
    return [carried(), stores(), coconut(), *sticks(), *stones()]


def everything(nuts, shore, stones):
    return [*kept(), *dries(), *comes_back(nuts, shore, stones)]
