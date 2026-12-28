"""The notebook of recipes, in games/ilot: a notebook found on the beach, and what is made from it (tools/gamekit/recipes.py
draws it, the module recipes keeps it).

A tool is made at once, wherever one stands: its action (axe_made, mallet_made, rod_made) says it is there. A building is
asked for with all it takes, which is kept: `plans_<name>` makes its plan the only one, one chooses the place, and the site
takes its due under the mallet; it counts as made once it stands. The boat of the wreck is mended where it lies: there is no
place to choose, its hull is a site from then on (IN_PLACE).

Flags that the screen reads too: has_book, book_at_hand (the hands are free to open it), book_calls (something in it has
not been seen yet)."""

import bag
import beginning
import ending
import settle
from gamekit import recipes
from kit import bind, entity, on, press, tag, toggle, watch, while_on
from pieces import flag, on_ground
from sketches import SKETCHES

BOOK = "craft"
CATEGORIES = [("tools", "book.tools"), ("buildings", "book.buildings"), ("useful", "book.useful")]
COSTS = {
    "axe": {"wood": 1, "stone": 2}, "mallet": {"wood": 2, "stone": 1}, "rod": {"wood": 1, "rope": 1},
    "shelter": {"wood": 4, "leaf": 6}, "cabin": {"wood": 10, "leaf": 4}, **settle.TAKES, "house": ending.HOUSE,
    "beacon": {"wood": ending.BEACON_WOOD}, "fire": {"wood": 2}, "spit": {"wood": 2}, "gourd": {"coconut": 1, "rope": 1}, "boat": beginning.BOAT,
}
# name: its category, the recipe that opens it, the action that does (either is enough)
RECIPES = {
    "axe": ("tools", None, None), "mallet": ("tools", "axe", "axe_made"), "rod": ("tools", "mallet", "mallet_made"), "gourd": ("tools", None, "lights"),
    "shelter": ("buildings", "mallet", "mallet_made"), "cabin": ("buildings", "shelter", None),
    "cabin_two": ("buildings", None, "home_told"), "house": ("buildings", None, "welcomed"),
    "fire": ("useful", "axe", "axe_made"), "spit": ("useful", None, "lights"),
    "boat": ("useful", None, "boat_seen"),      # it lies by the wreck
    "dryer": ("useful", None, "home_told"), "rainwater": ("useful", None, "home_told"), "beacon": ("useful", None, "all_settled"),
}
TOOLS = [name for name, (category, *_) in RECIPES.items() if category == "tools" or name == "spit"]      # made at once
DONE = {"fire": "fire_placed"}      # one lays it: there is nothing to build
UNDONE = {"fire": "fire_down"}      # what takes it away again: the notebook then has it to make once more
IN_PLACE = ["boat"]
PLANS = [name for name in RECIPES if name not in (*TOOLS, *IN_PLACE)]
MOST = max(len(cost) for cost in COSTS.values())       # lines of the longest recipe

WORDS = {
    "book.tools": ("Outils", "Tools"), "book.buildings": ("Bâtiments", "Buildings"), "book.useful": ("Utilitaires", "Useful things"),
    "make.axe": ("Hachette de pierre", "Stone hatchet"),
    "make.axe.line": ("Un caillou pointu au bout d'un bâton. Il fallait y penser.", "A sharp stone on a stick. Somebody had to think of it."),
    "make.mallet": ("Maillet", "Mallet"),
    "make.mallet.line": ("Pour enfoncer, redresser et convaincre.", "To drive in, straighten out and persuade."),
    "make.rod": ("Canne à pêche", "Fishing rod"), "make.rod.line": ("La patience n'est pas fournie.", "Patience not included."),
    "make.gourd": ("Gourde", "Gourd"), "make.gourd.line": ("Une noix de coco qui a trouvé sa vocation.", "A coconut that found its calling."),
    "make.spit": ("Broche", "Spit"),
    "make.spit.line": ("Au-dessus du feu. Le poisson n'a plus d'excuse.", "Over the fire. The fish has run out of excuses."),
    "plan.fire": ("Feu de camp", "Campfire"),
    "plan.fire.words": ("Du bois, deux bâtons, et beaucoup de frottement.", "Wood, two sticks, and a lot of rubbing."),
    "plan.boat": ("Barque de l'épave", "The wreck's boat"),
    "plan.boat.words": ("Des planches, une corde, et l'espoir que ça flotte.", "Planks, a rope, and the hope that it floats."),
    "say.spit_made": ("Une broche, au-dessus du feu", "A spit, over the fire"),
    "do.undo_fire": ("Démonter le feu", "Take the fire apart"),
    "do.take_book": ("Ramasser le carnet", "Pick up the notebook"), "say.got_book": ("Un carnet", "A notebook"),
    "say.mallet_made": ("Maillet", "Mallet"), "say.learnt": ("Une page de plus dans le carnet", "One more page in the notebook"),
    "say.no_mallet": ("Sans maillet, rien ne tiendra", "Without a mallet, nothing will hold"),
    "say.site_waits": ("Son chantier attend déjà", "Its site is waiting already"),
}
assert set(SKETCHES) == set(RECIPES) == set(COSTS)


# ----------------------------------------------------------------------------------- the recipes
def prefabs(things):
    """One prefab a recipe. things: the pictures of what they take, in the order of their atlas."""
    made = []
    for order, (name, (category, after, unlock)) in enumerate(RECIPES.items()):
        tool = name in TOOLS
        words = f"make.{name}" if tool else f"plan.{name}"
        made.append({"schema_version": 1, "name": f"make_{name}", **recipes.recipe(
            f"make_{name}", category, [(kind, many, things.index(kind), not tool) for kind, many in COSTS[name].items()],
            words, f"{words}.line" if tool else f"{words}.words", list(SKETCHES).index(name), order, BOOK,
            0 if after or unlock else 1, f"make_{after}" if after else None, unlock,
            left=1, **({"action": f"{name}_made"} if tool else {
                "action": f"plans_{name}", "closes": True, "done_by": DONE.get(name, f"{name}_built")}))})
    return made


def screen(kit, hud):
    """The notebook, open on two pages, and the box of what is followed. Before kit.pause, and before hud.save_art."""
    made = recipes.screen(kit, CATEGORIES, BOOK, places=6, lines=MOST, atlas="hud_thing",
                          blocked=("pause",), corner=False, found="book_at_hand", paper=hud, sketches="hud_sketch")
    for one in made:
        name, parts = one.get("name"), one["components"]
        # The rest of the screen is put away under it, and comes back as it does after a pause.
        if name == f"{BOOK}_book_rules":
            parts["recipes.Book"].update(opened_action="hud_off", closed_action="resume")
        elif name == f"{BOOK}_book":
            parts["toggle.Toggle"]["off"] = "resume"
    return made + [{"name": f"make_{name}", "prefab": f"make_{name}"} for name in RECIPES]


# -------------------------------------------------------------------------------------- the story
def found(at, crate):
    """Where the sea left it: against a crate, before the wreck, its cover to the sun that rises."""
    return [entity("notebook_crate", on_ground(crate, -0.08), {
        "transform3d.Rotation": {"yaw": 42}, "model3d.Model": {"model": "debris_a"},
        "collision3d.Box": {"width": 0.9, "height": 0.65, "depth": 0.9}, "collision3d.Solid": {}}),
        entity("notebook_ashore", on_ground(at, 0.17), {
        "transform3d.Rotation": {"yaw": 36, "pitch": 62}, "model3d.Model": {"model": "carnet", "scale": 1.7},
        "collision3d.Sphere": {"radius": 0.7},
        "interact3d.Usable": {"prompt": "do.take_book", "action": "got_book", "vanish": True}},
        bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=1.7, out_high=1.95))]


def at_hand():
    """It opens when one is free to read: not while someone speaks, nor at the oars, nor with a line out."""
    phase = ("hands", "phase.Phase.current")
    return [
        flag("has_book", "got_book"), flag("hands_busy", "hands_taken", "hands_free"), flag("book_at_hand", "book_here", "book_away"),
        *[entity(None, watch(*phase, "hands_taken", one, one, once=False)) for one in (3, 5)],
        *[entity(None, watch(*phase, "hands_free", low, high, once=False)) for low, high in ((0, 2), (4, 4), (6, 6))],
        *[entity(None, press(start, "book_away")) for start in ("hold_still", "hands_taken")],
        entity(None, press("got_book", "book_here")),
        entity(None, press("let_go", "book_here"), while_on("has_book", False, "hands_busy", True)),
        entity(None, press("hands_free", "book_here"), while_on("has_book", False, "held_still", True)),
        # Opened from the bag, it stops the game before the hands hear that the bag is closed: they take their tool back all the same.
        flag("hands_in_bag", "bag_is_open", "hands_out_of_bag"),
        entity(None, watch(*phase, "hands_out_of_bag", 0, bag.PHASES.index(bag.BAG) - 1, once=False)),
        entity(None, bind("rules.Number.value", phase[1], "bag_hands", phase[0], copy=True, rests=True), while_on("hands_in_bag", False, bag.BAG, True)),
        # What is new in it is told until it is opened.
        entity("book_calls", tag("book_calls"), toggle("calls_book", "open_book")),
        entity(None, press("got_book", "calls_book", 60)), entity(None, press("book_learnt", "calls_book", 90)),
    ]


def plans():
    """One plan at a time: that of the recipe chosen last. Placed, its site waits: the notebook has no other."""
    made = []
    for name in IN_PLACE:
        made += [
            flag(f"{name}_sited", f"{name}_begun"),
            entity(None, press(f"plans_{name}", f"{name}_begun", 2), while_on(f"{name}_sited", True)),
            entity(None, press(f"plans_{name}", "site_waits"), while_on(f"{name}_sited")),
            *followed(name, f"{name}_begun"),
        ]
    for name in PLANS:
        made += [
            entity(f"chosen_{name}", tag(f"chosen_{name}"), toggle(f"plans_{name}", group="plans")),
            entity(None, watch(f"plan_{name}", "build3d.Plan.left", f"{name}_placed", 0, 0, once=name not in UNDONE)),
            flag(f"{name}_sited", f"{name}_placed", UNDONE.get(name)),
            *([entity(None, on(UNDONE[name], *one)) for one in (
                (f"plan_{name}", "build3d.Plan.left", 1), (f"make_{name}", "recipes.Recipe.left", 1), (f"make_{name}", "recipes.Recipe.state", 1))]
              if name in UNDONE else []),
            entity(None, press(f"plans_{name}", "to_place", 2), while_on(f"{name}_sited", True)),
            entity(None, press(f"plans_{name}", "site_waits"), while_on(f"{name}_sited")),
            *followed(name, f"{name}_placed"),
        ]
    return made


def followed(name, begun):
    """What is begun is told by its site: the box in the corner goes."""
    return [entity(f"follows_{name}", tag(f"follows_{name}"), {"toggle.Toggle": {}},
                   bind("recipes.Recipe.followed", "toggle.Toggle.on", f"make_{name}", copy=True)),
            entity(None, press(begun, "book_unfollow"), while_on(f"follows_{name}"))]


def everything(at, crate):
    return [*found(at, crate), *at_hand(), *plans()]
