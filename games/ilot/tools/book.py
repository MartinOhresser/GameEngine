"""The notebook of recipes, in games/ilot: a notebook found on the beach, and what is made from it (tools/gamekit/recipes.py
draws it, the module recipes keeps it).

A tool is made at once, wherever one stands: its action (axe_made, mallet_made, rod_made) says it is there. A building is
asked for with all it takes, which is kept: `plans_<name>` makes its plan the only one, one chooses the place, and the site
takes its due under the mallet; it counts as made once it stands.

Flags that the screen reads too: has_book, book_at_hand (the hands are free to open it), book_calls (something in it has
not been seen yet)."""

import ending
import settle
from gamekit import icons, recipes
from kit import bind, entity, press, tag, toggle, watch, while_on
from pieces import flag, on_ground

BOOK = "craft"
CATEGORIES = [("tools", "book.tools"), ("buildings", "book.buildings"), ("useful", "book.useful")]
COSTS = {
    "axe": {"wood": 1, "stone": 2}, "mallet": {"wood": 2, "stone": 1}, "rod": {"wood": 1, "rope": 1},
    "shelter": {"wood": 4, "leaf": 6}, "cabin": {"wood": 10, "leaf": 4}, **settle.TAKES, "house": ending.HOUSE,
    "beacon": {"wood": ending.BEACON_WOOD},
}
# name: its category, the recipe that opens it, the action that does (either is enough)
RECIPES = {
    "axe": ("tools", None, None), "mallet": ("tools", "axe", "axe_made"), "rod": ("tools", "mallet", "mallet_made"),
    "shelter": ("buildings", "mallet", "mallet_made"), "cabin": ("buildings", "shelter", None),
    "cabin_two": ("buildings", None, "home_told"), "house": ("buildings", None, "welcomed"),
    "dryer": ("useful", None, "home_told"), "rainwater": ("useful", None, "home_told"), "beacon": ("useful", None, "all_settled"),
}
TOOLS = [name for name, (category, *_) in RECIPES.items() if category == "tools"]
PLANS = [name for name in RECIPES if name not in TOOLS]
MOST = max(len(cost) for cost in COSTS.values())       # lines of the longest recipe

WORDS = {
    "book.tools": ("Outils", "Tools"), "book.buildings": ("Bâtiments", "Buildings"), "book.useful": ("Utilitaires", "Useful things"),
    "make.axe": ("Hachette de pierre", "Stone hatchet"),
    "make.axe.line": ("Un caillou pointu au bout d'un bâton. Il fallait y penser.", "A sharp stone on a stick. Somebody had to think of it."),
    "make.mallet": ("Maillet", "Mallet"),
    "make.mallet.line": ("Pour enfoncer, redresser et convaincre.", "To drive in, straighten out and persuade."),
    "make.rod": ("Canne à pêche", "Fishing rod"), "make.rod.line": ("La patience n'est pas fournie.", "Patience not included."),
    "do.take_book": ("Ramasser le carnet", "Pick up the notebook"), "say.got_book": ("Un carnet", "A notebook"),
    "say.mallet_made": ("Maillet", "Mallet"), "say.learnt": ("Une page de plus dans le carnet", "One more page in the notebook"),
    "say.no_mallet": ("Sans maillet, rien ne tiendra", "Without a mallet, nothing will hold"),
    "say.site_waits": ("Son chantier attend déjà", "Its site is waiting already"),
}


# ---------------------------------------------------------------------------------- the pictures
def _cabin(wall, roof, door=0x3A2010):
    return [([(14, 46), (86, 46), (86, 86), (14, 86)], wall), ([(50, 10), (94, 48), (6, 48)], roof),
            ([(42, 58), (60, 58), (60, 86), (42, 86)], door)]


_HANDLE = icons.line([(30, 88), (64, 30)], 10, 0xA8713F)
_POSTS = [*icons.line([(20, 88), (26, 26)], 6, 0x8A5C34), *icons.line([(80, 88), (74, 26)], 6, 0x8A5C34)]
PICTURES = {        # one a recipe, in the order of the atlas
    "axe": icons.ICONS["hatchet"],
    "mallet": _HANDLE + [([(40, 20), (62, 4), (92, 40), (70, 56)], 0x97683C), ([(40, 20), (62, 4), (68, 12), (46, 28)], 0xC08A54)],
    "rod": icons.line([(18, 88), (78, 14)], 7, 0xC99A62) + icons.line([(78, 14), (80, 68)], 3, 0xEDE6D6) + icons.ring(73, 70, 7, 3, 0xC6CDD2),
    "shelter": [([(50, 12), (94, 78), (6, 78)], 0x6FA84E), ([(50, 12), (62, 78), (6, 78)], 0x86BC5C), ([(50, 44), (66, 78), (34, 78)], 0x2A3B2A)],
    "cabin": _cabin(0xA8713F, 0x6FA84E),
    "cabin_two": _cabin(0xD6B98A, 0x6FA84E) + icons.line([(16, 60), (40, 60)], 2, 0x8A5C34) + icons.line([(62, 60), (84, 60)], 2, 0x8A5C34)
                 + icons.line([(16, 73), (40, 73)], 2, 0x8A5C34) + icons.line([(62, 73), (84, 73)], 2, 0x8A5C34),
    "house": [([(68, 8), (80, 8), (80, 40), (68, 32)], 0x8E8A86)] + _cabin(0xBDB3A6, 0x7C5230)
             + icons.line([(16, 60), (40, 60)], 2, 0x7E766C) + icons.line([(62, 60), (84, 60)], 2, 0x7E766C)
             + icons.line([(16, 73), (40, 73)], 2, 0x7E766C) + icons.line([(62, 73), (84, 73)], 2, 0x7E766C),
    "dryer": _POSTS + icons.line([(16, 28), (84, 28)], 5, 0xB07C46) + [shape for x in (34, 50, 66) for shape in (
        ([(x, 30), (x + 6, 46), (x, 64), (x - 6, 46)], 0xE3AE70), ([(x, 62), (x + 6, 72), (x - 6, 72)], 0xA66A38))],
    "rainwater": _POSTS + [([(18, 24), (82, 24), (58, 54), (42, 54)], 0xF1E8D0), ([(18, 24), (50, 24), (50, 54), (42, 54)], 0xD9CDAE),
                           ([(38, 60), (62, 60), (60, 90), (40, 90)], 0x97683C), ([(40, 62), (60, 62), (59, 68), (41, 68)], 0x4FA3D8)],
    "beacon": [*icons.line([(20, 92), (58, 50)], 8, 0x8A5C34), *icons.line([(80, 92), (42, 50)], 8, 0x7C5230), *icons.ICONS["fire"]],
}
assert set(PICTURES) == set(RECIPES) == set(COSTS)


# ----------------------------------------------------------------------------------- the recipes
def prefabs(things):
    """One prefab a recipe. things: the pictures of what they take, in the order of their atlas."""
    made = []
    for order, (name, (category, after, unlock)) in enumerate(RECIPES.items()):
        tool = name in TOOLS
        words = f"make.{name}" if tool else f"plan.{name}"
        made.append({"schema_version": 1, "name": f"make_{name}", **recipes.recipe(
            f"make_{name}", category, [(kind, many, things.index(kind), not tool) for kind, many in COSTS[name].items()],
            words, f"{words}.line" if tool else f"{words}.words", list(PICTURES).index(name), order, BOOK,
            0 if after or unlock else 1, f"make_{after}" if after else None, unlock,
            left=1, **({"action": f"{name}_made"} if tool else {
                "action": f"plans_{name}", "closes": True, "done_by": f"{name}_built"}))})
    return made


def screen(kit):
    """The page of the notebook and the box of what is followed. Before kit.pause."""
    kit._drawn["recipes"] = [icons.draw(shapes, 96) for shapes in PICTURES.values()]
    made = recipes.screen(kit, CATEGORIES, BOOK, places=4, lines=MOST, atlas="recipes", things="hud_thing",
                          blocked=("pause",), corner=False, found="book_at_hand")
    for one in made:
        name, parts = one.get("name"), one["components"]
        # The rest of the screen is put away under it, and comes back as it does after a pause.
        if name == f"{BOOK}_book_rules":
            parts["recipes.Book"].update(opened_action="hud_off", closed_action="resume")
        elif name == f"{BOOK}_book":
            parts["toggle.Toggle"]["off"] = "resume"
        # Beside a fourth line, not over it.
        elif name in (f"{BOOK}_book_all", f"{BOOK}_book_spent"):
            parts["transform2d.Anchor"].update(offset_x=250, offset_y=150)
    return made + [{"name": f"make_{name}", "prefab": f"make_{name}"} for name in RECIPES]


# -------------------------------------------------------------------------------------- the story
def found(at):
    """Where the sea left it, on the way to the wreck."""
    return [entity("notebook_ashore", on_ground(at, 0.04, lean=1), {
        "transform3d.Rotation": {"yaw": 28}, "model3d.Model": {"model": "carnet", "scale": 1.7},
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
        # What is new in it is told until it is opened.
        entity("book_calls", tag("book_calls"), toggle("calls_book", "open_book")),
        entity(None, press("got_book", "calls_book", 60)), entity(None, press("book_learnt", "calls_book", 90)),
    ]


def plans():
    """One plan at a time: that of the recipe chosen last. Placed, its site waits: the notebook has no other."""
    made = []
    for name in PLANS:
        made += [
            entity(f"chosen_{name}", tag(f"chosen_{name}"), toggle(f"plans_{name}", group="plans")),
            entity(None, watch(f"plan_{name}", "build3d.Plan.left", f"{name}_placed", 0, 0)), flag(f"{name}_sited", f"{name}_placed"),
            entity(None, press(f"plans_{name}", "to_place", 2), while_on(f"{name}_sited", True)),
            entity(None, press(f"plans_{name}", "site_waits"), while_on(f"{name}_sited")),
            # What is placed is told by its site: the box in the corner goes.
            entity(f"follows_{name}", tag(f"follows_{name}"), {"toggle.Toggle": {}},
                   bind("recipes.Recipe.followed", "toggle.Toggle.on", f"make_{name}", copy=True)),
            entity(None, press(f"{name}_placed", "book_unfollow"), while_on(f"follows_{name}")),
        ]
    return made


def everything(at):
    return [*found(at), *at_hand(), *plans()]
