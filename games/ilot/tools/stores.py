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
from gamekit import stocks
from gamekit.racks import Rack
from gamekit.stocks import one_by_one, pile, stock
from kit import bind, counts, entity, on, press, total, watch, while_on
from pieces import AMOUNT, GOODS, VALUE, drawn, flag, found, in_stage, modelled, piece, site, stakes, taken

STRONG, WITH_A_BACKPACK = 50, 70    # kilos one can carry
CARRIED = ("wood", "stick", "plank", "stone", "big_stone", "leaf", "rope", "coconut", "fish", "dried", "shell",
           "coconut_open", "cooked", "shell_cooked")
KEPT = ("wood", "stick", "plank", "stone", "big_stone", "leaf", "rope", "coconut", "dried")      # what the stores take: raw fish does not keep
EATEN = ("coconut", "dried")
SPOILS = ("fish", "shell", "coconut_open", "cooked", "shell_cooked")        # food that is eaten soon, or lost
TOOLS = ("axe", "pick", "mallet", "rod", "saw")      # one of each at hand, the others in the stores
WEEK = 14                           # what the great fire asks to have put by: a meal a day for two
RACK, DRIES = 5, 10                 # how many fish hang at once, and the seconds each one takes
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
def carried():
    """All that is on the player, no more than so many kilos of it; and their tools, that weigh nothing."""
    return GOODS.carried(STRONG, CARRIED, TOOLS, sums={"carried_many": KEPT, "carried_fresh": SPOILS}, more=[stock("backpack", "backpack", max=1)])


LOADS = {"wood": 1, "stick": 5, "plank": 4, "stone": 4, "big_stone": 1, "leaf": 8, "rope": 2, "coconut": 1, "dried": 1}      # taken at a press


def stores():
    """All that is put by; everything that keeps goes in at a press, and each kind comes out through a door of its own (GOODS.doors)."""
    return GOODS.stores(KEPT, TOOLS, wears=lambda kind: (tasks.wanted(kind), counts("food_stored") if kind in EATEN else {}))


def kept():
    return [
        {"name": "carried", "prefab": "carried"}, {"name": "stores", "prefab": "stores"},
        *GOODS.doors({kind: LOADS.get(kind, 1) for kind in (*KEPT, *TOOLS)}), *[entity(None, press(f"took_{kind}", "unstocked")) for kind in (*KEPT, *TOOLS)], total("carried_many"), total("carried_fresh"), flag("has_stores", "stored"),
        entity(None, on("backpack_made", "carried", "reserve.Load.max", WITH_A_BACKPACK)),
        # What is put by to eat, as a number, and as the stock that a recipe asks for.
        total("food_stored"),
        stock("food", "food", {"stats.Value": {"field": AMOUNT, "stat": "food_stored"}}),
        # A tool is there while there is one at hand: it may break, and be made again.
        *GOODS.at_hand(TOOLS), *GOODS.some((*KEPT, *TOOLS)),
        # Food that does not keep stays on whoever carries it, and it is said; with nothing else to put down either.
        flag("has_fresh", "fresh_held", "fresh_gone"), entity(None, watch("carried_fresh", VALUE, "fresh_held", 0.5, once=False)),
        entity(None, watch("carried_fresh", VALUE, "fresh_gone", -1, 0.49, once=False)), entity(None, press("stores_put", "not_kept", 6), while_on("has_fresh")),
        flag("just_stored", "stored", "stores_said"), entity(None, press("stores_put", "stores_told", 4)), entity(None, press("stores_put", "stores_said", 8)),
        entity(None, press("stores_told", "nothing_to_store"), while_on("just_stored", True, "has_fresh", True)),
    ]


# ------------------------------------------------------------------------------- where it is put down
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
    """What goes with each of them: whether the stores are in it. stands: the components that say when they may be."""
    return stocks.keeping(name, RANKS[name], *stands, demands=[f"stores_{kind}" for kind in tasks.STORED.values()])


def depot(name):
    """The parts of a building one lives in that are for the stores."""
    return stocks.depot(name, PLACES[name], HEAPS, WIDE, BEFORE[name], SPARES, hung=("dried",), apart={"saw": 0.6})     # (the saw is wide)


SPARES = {"axe": "hachette_pierre", "pick": drawn("pioche", ("hachette_pierre", 1))[0], "mallet": "maillet",
          "saw": drawn("scie", ("hachette_pierre", 1))[0], "rod": "canne_peche"}


# ------------------------------------------------------------------------------------- the dryer
DRYING = Rack("rack", RACK, "hung", "dry", takes="fish", gives="dried", seconds=DRIES, recipe="drying", words={
    "puts": "hangs", "put": "hung_one", "brought": "she_hung_one", "dries": "fish_dries", "takes": "unhooks", "taking": "unhooking", "taken": "unhooked",
    "refused": "rack_is_full", "raw_here": "hung_here", "done_here": "dry_here", "ready": "rack_dried"})


def dryer():
    """Two trestles and three poles: a fish is hung there, and taken down once it is dry. It keeps its own count of them."""
    shown = DRYING.shown(("crue", "dorade_broche_crue"), ("doree", "dorade_broche_doree"), DRYING.along(0.36, 1.58, roll=90), 0.95)
    return site("dryer", (3.0, 1.8), 2, 4, [{"stick": 8}, {"rope": 2}], [
        *stakes(1.3, 0.7), modelled("poles", "bois_flotte_a", 1, 1),
        entity("rack", {"transform3d.Position": {}, "transform3d.Attach": {}, "model3d.Model": {"model": "sechoir_poisson"}, "model3d.Switch": {"part": "poissons"},
                        "build3d.InStage": {"first": 2}, "transform2d.Hidden": {}, "transform2d.Disabled": {}}),
        # As many as were hung, golden once they are dry.
        *shown, piece("trestles", 2, None, (0, 0.8, 0), **{
            "collision3d.Box": {"width": 2.4, "height": 1.6, "depth": 0.5}, "collision3d.Solid": {}}),
        # Maelle hangs hers there too (tasks.WORK), from right before it, while there is room and once it is built.
        *DRYING.parts((0, 1.1, 0), "hang", "unhook", brings=(0, 0.9, 0.9), wears=(tasks.flat((0, 0)),), stands=in_stage(2)),
    ], "dryer_built", whole=(3.0, 4, 2.3))      # (what one looks at to hang a fish sticks out in front of it)


def drying():
    """What goes with each of them."""
    return DRYING.rules("dryer_built", "dryer_down", brought=[
        entity(None, press("she_hung_one", "puts_fish")),
        *[entity(None, on("she_hung_one", "maelle_looks", axis, 0, **{"from": "hung_here", "from_field": axis})) for axis in (tasks.X, tasks.Z)],
    ], taken=[entity(None, press("unhooked", "first_dried", 30))]) + DRYING.gives_back(GOODS, "dryer_down", KEPT)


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
    again = lambda name, spots, prefabs, after, **more: stocks.comes_back(name, spots, prefabs, after, "walker", DROPS, **more)
    return [
        *again("stone", stones, [f"pebble_{letter}" for letter in "abc"], ROLLS, turned=80),
        *again("leaf", fallen, ["fallen_leaf"], BLOWN), *again("big_stone", heavy, ["big_stone_a", "big_stone_b"], HEAVY),
        *again("coconut", nuts, ["coconut"], FALLS, margin=0.6, turned=60, spent="strike3d.Sturdy.broken"),
        *again("driftwood", shore, [f"stick_{i + 1}" for i in range(len(STICKS))], LEFT, turned=47),
    ]


def prefabs():
    return [carried(), stores(), *sticks(), *stones(), *leaves()]


def everything(*lying):
    """lying: where each kind of thing that comes back does (comes_back)."""
    return [*kept(), *DRYING.recipe(), *comes_back(*lying)]
