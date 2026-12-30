"""The notebook of recipes, in games/ilot: a notebook found on the beach, and what is made from it (tools/gamekit/recipes.py
draws it, the module recipes keeps it).

It is a book of recipes, not a list of what is to be done: nothing is ticked, and all of it is made as many times as one
likes. A thing one carries is made at once, wherever one stands, of what is carried (MADE); its action, <name>_made, says so.
What is built costs nothing there, its price is only told: `plans_<name>` makes one of its plans the only one, one chooses the
place, and brings things to the site in as many trips as it takes; then the mallet builds. The boat of the wreck is mended
where it lies (IN_PLACE). The great fire has a page of its own, open from the day Maelle is ashore: it hides nothing of what it
takes.

Flags that the screen reads too: has_book, book_at_hand (the hands are free to open it), book_calls (something in it has
not been seen yet)."""

import beginning
from copies import MANY
import crafts
import ending
import settle
import stores
from gamekit import recipes
from kit import bind, entity, on, press, tag, toggle, watch, while_on
from pieces import flag, on_ground
from sketches import SKETCHES

BOOK = "craft"
CATEGORIES = [("tools", "book.tools"), ("buildings", "book.buildings"), ("useful", "book.useful"), ("age", "book.age")]
COSTS = {
    "axe": {"stone": 2, "stick": 1, "rope": 1}, "pick": {"big_stone": 1, "stone": 2, "stick": 1, "rope": 1}, "mallet": {"stick": 1, "wood": 1, "rope": 1},
    "rod": {"stick": 1, "rope": 3}, "saw": {"big_stone": 1, "stone": 2, "stick": 2, "rope": 1}, "backpack": {"rope": 6},
    "rope": {"leaf": 4}, "gourd": {"coconut": 1, "rope": 1}, "spit": {"stick": 3},
    "fire": {"stick": 4}, "shelter": {"stick": 10, "leaf": 12}, "bench": {"wood": 4, "stone": 2},
    "cabin": {"plank": 40, "wood": 6, "leaf": 20, "rope": 4}, **settle.TAKES, "house": ending.HOUSE, "beacon": ending.BEACON, "boat": beginning.BOAT,
}
# name: its category, the recipe that opens it, the action that does (either is enough)
RECIPES = {
    "axe": ("tools", None, None), "pick": ("tools", "axe", None), "mallet": ("tools", "axe", None), "rod": ("tools", "axe", None),
    "saw": ("tools", "mallet", None), "gourd": ("tools", "rope", None),
    "shelter": ("buildings", "axe", None), "bench": ("buildings", "mallet", None), "cabin": ("buildings", None, "bench_built"),
    "house": ("buildings", None, "welcomed"),
    "fire": ("useful", "axe", None), "rope": ("useful", None, None), "backpack": ("useful", "rope", None),
    "spit": ("useful", None, "lights"),
    "boat": ("useful", None, "boat_seen"),      # it lies by the wreck
    "dryer": ("useful", None, "home_told"), "rainwater": ("useful", "rope", None),
    "beacon": ("age", None, "home_told"),
}
MADE = {**{tool: tool for tool in stores.TOOLS}, "rope": "rope", "backpack": "backpack", "gourd": None}        # made at once: what it gives
ONCE = ["backpack"]                 # one is enough, and it is kept
IN_PLACE = ["boat"]
ADDED = {"spit": "hearth"}           # what is built onto something that stands already, and the kind of place it goes on (build3d.Mount)
PLANS = [name for name in RECIPES if name not in (*MADE, *IN_PLACE, *ADDED)]
FOOD = {"beacon": stores.WEEK}      # that must be in the stores, and stays there
# The page of the great work of the age (gamekit.recipes): what it takes, what must be in the stores, its site.
AGE = {"category": "age", "takes": COSTS["beacon"], "holds": ["food"], "why": "aim.0.food", "kept": "aim.kept", "stock": "stores_{}", "site": "beacon", "begun": "beacon_sited"}
MOST = max(len(cost) + (name in FOOD) for name, cost in COSTS.items())       # lines of the longest recipe

WORDS = {
    "book.tools": ("Outils", "Tools"), "book.buildings": ("Bâtiments", "Buildings"), "book.useful": ("Utilitaires", "Useful things"),
    "book.age": ("Le grand feu", "The great fire"),
    "make.pick": ("Pioche", "Pick"), "make.pick.line": ("La pierre n'a qu'à bien se tenir.", "Stones had better behave."),
    "make.rope": ("Corde", "Rope"), "make.rope.line": ("Des feuilles qui ont décidé de se serrer les coudes.", "Leaves that decided to stick together."),
    "plan.bench": ("Établi", "Workbench"), "plan.bench.words": ("Un rondin y entre, trois planches en sortent.", "One log goes in, three planks come out."),
    "say.pick_made": ("Pioche", "Pick"), "say.rope_made": ("Une corde", "A rope"), "say.bench_built": ("Un établi", "A workbench"),
    "make.axe": ("Hachette de pierre", "Stone hatchet"),
    "make.axe.line": ("Un caillou pointu au bout d'un bâton. Il fallait y penser.", "A sharp stone on a stick. Somebody had to think of it."),
    "make.mallet": ("Maillet", "Mallet"),
    "make.mallet.line": ("Pour enfoncer, redresser et convaincre.", "To drive in, straighten out and persuade."),
    "make.rod": ("Canne à pêche", "Fishing rod"), "make.rod.line": ("La patience n'est pas fournie.", "Patience not included."),
    "make.saw": ("Scie", "Saw"), "make.saw.line": ("Des dents de pierre. Le rondin rira moins que moi.", "Teeth of stone. The log will laugh less than I do."),
    "make.backpack": ("Sac à dos", "Backpack"), "make.backpack.line": ("Des cordes nouées entre elles. Mes bras disent merci.", "Ropes tied to one another. My arms say thanks."),
    "say.saw_made": ("Scie", "Saw"), "say.backpack_made": ("Un sac à dos : je porte bien plus", "A backpack: I can carry far more"),
    "plan.fire": ("Feu de camp", "Campfire"),
    "plan.fire.words": ("Du bois, deux bâtons, et beaucoup de frottement.", "Wood, two sticks, and a lot of rubbing."),
    "plan.boat": ("Barque de l'épave", "The wreck's boat"),
    "plan.boat.words": ("Des planches, une corde, et l'espoir que ça flotte.", "Planks, a rope, and the hope that it floats."),
    "do.take_book": ("Ramasser le carnet", "Pick up the notebook"), "say.got_book": ("Un carnet", "A notebook"),
    "say.mallet_made": ("Maillet", "Mallet"), "say.learnt": ("Une page de plus dans le carnet", "One more page in the notebook"),
    "say.no_mallet": ("Sans maillet, rien ne tiendra", "Without a mallet, nothing will hold"),
    "say.no_more": ("Il y en a bien assez comme ça", "There are quite enough of those"),
    "say.site_waits": ("Son chantier attend déjà", "Its site is waiting already"),
}
assert set(SKETCHES) >= set(RECIPES) == set(COSTS)


# ----------------------------------------------------------------------------------- the recipes
def prefabs(things):
    """One prefab a recipe. things: the pictures of what they take, in the order of their atlas."""
    made = []
    kinds = lambda name: [(kind, many, things.index(kind), *([] if name in MADE else ["later"])) for kind, many in COSTS[name].items()] + (
        [("food", FOOD[name], things.index("dried"), "later")] if name in FOOD else [])
    for order, (name, (category, after, unlock)) in enumerate(RECIPES.items()):
        tool = name in MADE
        words = "aim.0" if category == "age" else f"make.{name}" if tool else f"plan.{name}"      # (the great work of the first age)
        made.append({"schema_version": 1, "name": f"make_{name}", **recipes.recipe(
            f"make_{name}", category, kinds(name), words, f"{words}.line" if tool else f"{words}.words", list(SKETCHES).index(name), order, BOOK,
            0 if after or unlock else 1, f"make_{after}" if after else None, unlock,
            **({"left": 1} if name in ONCE else {}), **(crafts.recipe(name) if name in crafts.MADE else {}),
            **({"action": f"{name}_made", **({"gives": MADE[name]} if MADE[name] else {})} if tool else {"action": f"plans_{name}", "closes": True}))})
    return made


def screen(kit, hud):
    """The notebook, open on two pages, and the box of what is followed. Before kit.pause, and before hud.save_art."""
    made = recipes.screen(kit, CATEGORIES, BOOK, places=6, lines=MOST, atlas="hud_thing",
                          blocked=("pause",), corner=False, found="book_at_hand", paper=hud, sketches="hud_sketch", ticks=False, work=AGE)
    for one in made:
        name, parts = one.get("name"), one["components"]
        # The rest of the screen is put away under it, and comes back as it does after a pause.
        if name == f"{BOOK}_book_rules":
            parts["recipes.Book"].update(opened_action="hud_off", closed_action="resume", stop=crafts.STOPS)
        elif name == f"{BOOK}_book":
            parts["toggle.Toggle"]["off"] = "resume"
    return made + [{"name": f"make_{name}", "prefab": f"make_{name}"} for name in RECIPES]


# -------------------------------------------------------------------------------------- the story
def found(at, crate):
    """Where the sea left it: against a crate, before the wreck, its cover to the sun that rises."""
    return [entity("notebook_crate", on_ground(crate, -0.08), {
        "transform3d.Rotation": {"yaw": 42}, "model3d.Model": {"model": "debris_a"},
        "collision3d.Box": {"width": 0.9, "height": 1.16, "depth": 0.9}, "collision3d.Solid": {}}),      # (half of it under the ground)
        entity("notebook_ashore", on_ground(at, 0.17), {
        "transform3d.Rotation": {"yaw": 36, "pitch": 62}, "model3d.Model": {"model": "carnet", "scale": 1.7},
        "collision3d.Sphere": {"radius": 0.7},
        "interact3d.Usable": {"prompt": "do.take_book", "action": "got_book", "vanish": True}},
        bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=1.7, out_high=1.95))]


def at_hand():
    """It opens when one is free to read: not while someone speaks, nor at the oars, nor with a line out, nor while a
    tool is being made."""
    from hands import PHASES
    MAKING = PHASES.index("making")
    phase = ("hands", "phase.Phase.current")
    return [
        flag("has_book", "got_book"), flag("hands_busy", "hands_taken", "hands_free"), flag("book_at_hand", "book_here", "book_away"),
        *[entity(None, watch(*phase, "hands_taken", one, one, once=False)) for one in (3, 5, MAKING)],
        *[entity(None, watch(*phase, "hands_free", low, high, once=False)) for low, high in ((0, 2), (4, 4), (6, MAKING - 1))],
        *[entity(None, press(start, "book_away")) for start in ("hold_still", "hands_taken")],
        entity(None, press("got_book", "book_here")),
        entity(None, press("let_go", "book_here"), while_on("has_book", False, "hands_busy", True)),
        entity(None, press("hands_free", "book_here"), while_on("has_book", False, "held_still", True)),
        # What is new in it is told until it is opened.
        entity("book_calls", tag("book_calls"), toggle("calls_book", "open_book")),
        entity(None, press("got_book", "calls_book", 60)), entity(None, press("book_learnt", "calls_book", 90)),
    ]


def placed(name):
    """What goes with the plan of one of them (story.families): chosen, placed where the player wants, free again once what was
    built there is taken down."""
    return [
        entity(f"chosen_{name}", tag(f"chosen_{name}"), toggle(f"picks_{name}", group="plans")),
        entity(None, watch(f"plan_{name}", "build3d.Plan.left", f"{name}_placed", 0, 0, once=False)),
        flag(f"{name}_sited", f"{name}_placed", f"{name}_down"), entity(None, on(f"{name}_down", f"plan_{name}", "build3d.Plan.left", 1)),
        entity(None, press(f"picks_{name}", "to_place", 2)),
        {"name": f"plan_{name}", "prefab": f"plan_{name}"},
    ]


def plans():
    """One plan at a time: that of the recipe chosen last, the first of its plans that has no site yet."""
    made = []
    for name in IN_PLACE:
        made += [flag(f"{name}_sited", f"{name}_begun"), entity(None, press(f"plans_{name}", f"{name}_begun", 2), while_on(f"{name}_sited", True)),
                 entity(None, press(f"plans_{name}", "site_waits"), while_on(f"{name}_sited"))]
    for name in PLANS:
        many, asks = MANY.get(name, 0), f"plans_{name}"
        for own in [f"_{number + 1}" for number in range(many)] or [""]:
            then = f"asks_{name}{own}"
            made += [entity(None, press(asks, f"picks_{name}{own}"), while_on(f"{name}_sited{own}", True)), entity(None, press(asks, then), while_on(f"{name}_sited{own}"))]
            asks = then
        made.append(entity(None, press(asks, "no_more" if many else "site_waits")))
    # What is built onto another has one plan for them all: it says by itself where it may go.
    for name in ADDED:
        made += [entity(f"chosen_{name}", tag(f"chosen_{name}"), toggle(f"picks_{name}", group="plans")), entity(None, press(f"plans_{name}", f"picks_{name}")),
                 entity(None, press(f"picks_{name}", "to_place", 2)), {"name": f"plan_{name}", "prefab": f"plan_{name}"},
                 entity(None, press("placed", f"{name}_placed"), while_on(f"chosen_{name}"))]
    # What is begun is told by its site: the box in the corner goes.
    return made + [one for name in RECIPES if name not in MADE for one in (
        entity(f"follows_{name}", tag(f"follows_{name}"), {"toggle.Toggle": {}}, bind("recipes.Recipe.followed", "toggle.Toggle.on", f"make_{name}", copy=True)),
        entity(None, press(f"{name}_begun" if name in IN_PLACE else f"{name}_placed", "book_unfollow"), while_on(f"follows_{name}")))]


def everything(at, crate):
    return [*found(at, crate), *at_hand(), *plans()]
