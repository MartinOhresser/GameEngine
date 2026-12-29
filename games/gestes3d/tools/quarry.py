"""The scene "quarry" of gestes3d: a stonecutter's yard, made of nothing but tools/gamekit. An axe is made step by step before
one's eyes out of what was picked up, one carries by weight and throws what is in hand, everything is put by in a shed where it is
seen, and a mason at a post fills that shed.

It is the proof that these parts serve another game than the one they were first made for, and the shortest example of each."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools"))
from gamekit import workers  # noqa: E402
from gamekit.crafting import Crafting, Held, Hands, InHand, Join, Raise, Shape, Tie, effects, pose  # noqa: E402
from gamekit.entities import (AMOUNT, bind, entity, goes, held, on, on_ground, on_screen, press, rect, rgb, tag, text, track,  # noqa: E402
                              xyz)
from gamekit.holding import AT_REST, Holding, edges, pressed_or_held, swung, wear  # noqa: E402
from gamekit.recipes import recipe  # noqa: E402
from gamekit.stocks import Stocks, depot, keeping, pile  # noqa: E402

GRID = "quarry"
WEIGHTS, STRONG = {"stone": 4, "wood": 6}, 20
GOODS, HOLDING = Stocks(WEIGHTS), Holding("eye", "player", "carried")
MODELS = {"stone": ("pebble", 3.2), "wood": ("driftwood", 0.62)}        # as they lie on the ground
HANDS_FULL = ["empty", "stone", "wood", "axe"]          # what is in hand, one thing at a time

# ------------------------------------------------------------------------------------ the axe
SIZE = 0.67
AXE = Crafting("axe_made", "make_axe", [
    Shape([Held("pebble", 2.0), Held("pebble", 1.7), Held("hatchet_head", 1.0)], Held("pebble", 0.8), strikes=4),
    Join(InHand("hatchet_haft", SIZE), "hatchet", SIZE, "hatchet_untied", meets=pose(0.02, 0.042, -0.637, 20, 78, -90)),
    Tie(Held("pebble", 0.3), turns=2), Raise(pose(**AT_REST))],
    Hands(scale=SIZE, raised=pose(0.03, 0.035, -0.53, pitch=22), struck=pose(-0.01, -0.09, -0.56, pitch=-8)))


def making():
    """C makes it, with two stones and a piece of wood on oneself: taken at the end only, and given up by the same key."""
    return [
        entity("book", {"recipes.Book": {"book": "book", "category": "tools", "open_action": "make", "craft": "makes", "stop": "making_stops"}}),
        entity(None, press("make", "makes", 2)), {"name": "make_axe", "prefab": "make_axe"},
        *effects([AXE], AXE.hands, {"strikes": ("knap_1", 2, 1), "joins": ("knock_1", 1, 0.8)}, 62),
        # Both hands are at work meanwhile; then the axe is in the right one.
        entity(None, goes(AXE.started, HANDS_FULL, "empty")), entity(None, goes("axe_ready", HANDS_FULL, "axe")),
    ]


# ------------------------------------------------------------------------------- held and carried
def in_hand():
    shown = {"stone": ("across", 1.3), "wood": ("palm", 0.22)}
    return [
        entity("hands", tag("hands"), {"phase.Phase": {"current": "empty"}}),
        {"name": "carried", "prefab": "carried"}, *GOODS.at_hand(["axe"]), *HOLDING.carries(WEIGHTS),
        *HOLDING.choosing({"axe": "has_axe", "stone": "carries_stone", "wood": "carries_wood"}, uses="act"),
        *swung("arm", "axe", "axe", "hatchet", "axe_head", "struck", "glanced", delay=0.22, pause=0.6),
        *edges("axe_head", "axe", {"stone": 2, None: 0.5}), *wear({"axe": ("chip", 12, ["axe"])}),
        *[entity(f"{kind}_in_hand", held(kind), {
            "model3d.Model": {"model": "hand_open_a"}, "model3d.InView": {"x": 0.16, "y": -0.2, "z": -0.6, "yaw": 6, "pitch": 4, "roll": 0, "fov": 50},
            "model3d.Held": {"model": MODELS[kind][0], "scale": scale, "socket": socket}}) for kind, (socket, scale) in shown.items()],
        # F throws one of what is in hand, and all of it when it is held down.
        pressed_or_held("thrower", "throws", "drop_one", "drop_all"), *HOLDING.leaves({f"dropped_{kind}": (0.25, -0.3, 0.7) for kind in WEIGHTS}),
        *HOLDING.drops(WEIGHTS, done="thrown"),
    ]


def found(kind, x, z, yaw=0):
    """One of a kind, on the ground from the start."""
    model, scale = MODELS[kind]
    return entity(None, on_ground((x, z), 0.02), {
        "transform3d.Rotation": {"yaw": yaw}, "model3d.Model": {"model": model, "scale": scale}, "collision3d.Sphere": {"radius": 0.4},
        "interact3d.Usable": {"prompt": "do.pick_up", "action": f"got_{kind}", "vanish": True, **GOODS.taken(kind)}})


# ------------------------------------------------------------------------------- the shed, the mason
SHED = (0, -4)
PLACES = {"floor": 0, "stone": (-0.9, 0, 0, 0), "wood": (0.9, 0, 0, 90), "down": ((0, 0.03, 0.9), (3.4, 0.08, 1.4))}
HEAPS = {"stone": pile((1, "pebble", 4), (4, "pebble", 6), (10, "pebble", 9)), "wood": pile((1, "driftwood", 0.7), (4, "driftwood", 1.1))}


def shed():
    """Four posts and a roof, over what is put by."""
    def box(name, at, size, colour, solid=True):
        return entity(name, {
            "transform3d.Position": {}, "transform3d.Attach": xyz(*at), "mesh3d.Box": dict(zip(("width", "height", "depth"), size)), "mesh3d.Material": rgb(colour),
            **({"collision3d.Box": dict(zip(("width", "height", "depth"), size)), "collision3d.Solid": {}} if solid else {})})

    posts = [box(f"post_{i + 1}", (x, 1.2, z), (0.16, 2.4, 0.16), 0x5C4430) for i, (x, z) in enumerate([(-1.8, -1), (1.8, -1), (-1.8, 1.7), (1.8, 1.7)])]
    return {"schema_version": 1, "name": "shed", "components": {"transform3d.Position": {}, "transform3d.Rotation": {}}, "parts": [
        *posts, box("roof", (0, 2.5, 0.35), (4.2, 0.14, 3.4), 0x866444), box("back", (0, 1.1, -1), (3.6, 2.2, 0.1), 0x74573C),
        *depot("shed", PLACES, HEAPS, {"stone": 0.42, "wood": 0.42}, (0, 2.4))]}


FACE = (7.2, -2.5)      # the rock the mason cuts
def yard():
    """Where the mason walks: everywhere but through the shed; the post is before the rock, two stones a round."""
    west, north, side = -10, -12, 22
    inside = lambda x, z: abs(x - SHED[0]) < 2.6 and -5.8 < z < -1.8 or (x - FACE[0]) ** 2 + (z - FACE[1]) ** 2 < 1.1
    cells = [[not inside(west + col, north + row) for col in range(side)] for row in range(side)]
    return [
        {"name": "stores", "prefab": "stores"}, *GOODS.doors({"stone": 1, "wood": 1}), *GOODS.some(WEIGHTS),
        *keeping("shed", 1, demands=["stores_stone"]), {"name": "shed", "prefab": "shed", "components": {"transform3d.Position": xyz(SHED[0], 0, SHED[1])}},
        *workers.board(GRID, west, north, side, side, {1: cells}),
        *workers.post("cutting", "mason", "stone", 2, 4, (FACE[0] - 1.2, FACE[1])), *workers.led_by("mason", GRID, (4, 1), "mason"),
        {"name": "mason", "prefab": "mason", "components": {"transform3d.Position": xyz(4, 0.9, 1)}},
        *workers.moves("mason", rests="repos", walks="marche", works="frapper", carries="porter", load=("pebble", "charge", None),
                       tool=("stone_axe", "main_droite", "grip"), hits="mason_strikes"),
        entity("mason_heard", on_ground(FACE, 0.6), {"sound.Sound": {"sound": "knap_1", "action": "mason_strikes", "variants": 2, "volume": 0.6},
                                                     "sound3d.Source": {"full": 3, "reach": 30}}),
    ]


def ground():
    return [
        entity("ground", {"transform3d.Position": {}, "collision3d.Solid": {}, "terrain3d.Terrain": {"width": 60, "depth": 60, "cell": 1}}),
        entity("grass", {"terrain3d.Layer": {"order": 0, **rgb(0xA8A08C), "red2": 150, "green2": 142, "blue2": 124, "patch": 4, "share": 0.4, "vary": 0.1}}),
        entity("sky", {"light3d.Sky": {**rgb(0x6C9CCB, "top_"), **rgb(0xE6DCC8, "horizon_")},
                       "light3d.Sun": {"yaw": 40, "elevation": 48, **rgb(0xFFF0D8), **rgb(0x868E9C, "ambient_")}}),
    ]


def screen():
    """What one carries, what is put by, and what was refused."""
    counted = lambda name, source, x, y: entity(None, on_screen(0, 0, x, y), text(name, 22, pivot=(0, 0)), bind(AMOUNT, "text2d.Text.value", source, copy=True))
    said = lambda name, action: [entity(f"say_{name}", tag(f"say_{name}"), on_screen(0.5, 0.36), text(f"say.{name}", 30, alpha=0)),
                                 entity(None, track(f"say_{name}", "text2d.Text.alpha", action, [(0, 0), (6, 255), (80, 255), (110, 0)]))]
    return [
        entity(None, on_screen(0, 0, 130, 86), rect(236, 144, 0x101A22, 120)),
        counted("hud.stone", "stone", 24, 24), counted("hud.wood", "wood", 24, 54),
        counted("hud.stored_stone", "stores_stone", 24, 90), counted("hud.stored_wood", "stores_wood", 24, 120),
        entity("prompt", on_screen(0.5, 0.58), text("do.pick_up", 28, alpha=0), {"interact3d.Prompt": {}}),
        entity("point", on_screen(0.5, 0.5), rect(4, 4, 0xFFFFFF, 170)),
        entity(None, on_screen(0.5, 1, 0, -28), rect(1130, 34, 0x101A22, 120)), entity(None, on_screen(0.5, 1, 0, -28), text("help.quarry", 20, alpha=190)),
        *said("too_heavy", "too_loaded"), *said("lacks", "book_refused"),
    ]


def prefabs():
    return [
        {"schema_version": 1, "name": "make_axe", **recipe("make_axe", "tools", needs=[("stone", 2, 0), ("wood", 1, 0)], state=1, gives="axe", closes=True,
                                                           ticks=AXE.ticks, started=AXE.started, stopped="making_stopped", action="axe_ready")},
        GOODS.carried(STRONG, tools=["axe"]), GOODS.stores(wears=lambda kind: (workers.wanted((0, 0)),) if kind == "stone" else ()), shed(),
        workers.body("mason", "maelle"),
        *[HOLDING.dropped(f"dropped_{kind}", kind, *model, 0.4, GOODS.taken(kind)) for kind, model in MODELS.items()]]


def entities():
    lying = [found("stone", 0, 4.4), found("stone", 0.1, 3.4, 50), found("wood", 0, 2.4, 80), found("stone", 0.05, 1.4, 120), found("wood", 0, 0.4, 100)]
    return ground() + in_hand() + making() + yard() + lying + screen() + [{"name": "rock_1", "prefab": "rock", "components": {"transform3d.Position": xyz(*[-6, 0, -2])}}]


SOUNDS = ["knap_1", "knap_2", "knock_1"]
BINDINGS = {"make": {"key:c": 1}, "throws": {"key:f": 1}, "previous_tool": {"mouse:wheel": -1}}
TEXTS = {
    "fr": {"help.quarry": "E : ramasser, ranger, reprendre   C : tailler une hache (2 pierres, 1 bois)   Tab : autre objet   F : jeter   Clic : frapper",
           "do.pick_up": "Ramasser", "do.store": "Tout ranger", "do.takes_stone": "Prendre une pierre", "do.takes_wood": "Prendre du bois",
           "hud.stored_stone": "Abri, pierre : {value}", "hud.stored_wood": "Abri, bois : {value}", "say.too_heavy": "Trop lourd.", "say.lacks": "Il manque de quoi la faire."},
    "en": {"help.quarry": "E: pick up, put by, take back   C: cut an axe (2 stones, 1 wood)   Tab: next thing   F: throw   Click: strike",
           "do.pick_up": "Pick up", "do.store": "Put everything by", "do.takes_stone": "Take a stone", "do.takes_wood": "Take wood",
           "hud.stored_stone": "Shed, stone: {value}", "hud.stored_wood": "Shed, wood: {value}", "say.too_heavy": "Too heavy.", "say.lacks": "Something is missing for it."},
}


# ---------------------------------------------------------------------------------- the scenarios
def scenario(name, comment, ticks, inputs, expect):
    """inputs: (from which tick, the action, up to which one, value); what is pressed for a moment is let go 3 ticks later."""
    steps = []
    for start, action, *more in inputs:
        end, value = more[0] if more else start + 3, more[1] if len(more) > 1 else 1
        steps += [{"tick": start, "action": action, "value": value}, {"tick": end, "action": action, "value": 0}]
    return {"schema_version": 1, "name": name, "description": comment, "scene": "quarry", "ticks": ticks,
            "inputs": sorted(steps, key=lambda one: one["tick"]),
            "expect": [{"at": at, "check": check} if at else check for at, check in expect]}


def scenarios():
    walk, picks = (20, "move_y", 84, -0.5), lambda upto: [(tick, "use") for tick in range(24, upto, 8)]
    has = lambda name, many: f"{name}.reserve.Reserve.amount == {many}"
    ready = 120 + AXE.ticks + 6
    return [
        scenario("quarry_makes_an_axe", "Two stones and a piece of wood are picked up, then the axe is made in several steps: what it takes goes at the end "
                 "only, and the axe is in the hand.", ready + 20, [walk, *picks(90), (120, "make")], [
                     (118, has("carried_stone", 2)), (118, has("carried_wood", 1)), (118, "hands.phase.Phase.current == 6"),
                     (200, "make_axe.recipes.Recipe.elapsed > 60"), (ready - 30, has("carried_stone", 2)),
                     (None, has("carried_stone", 0)), (None, has("carried_wood", 0)), (None, has("carried_tool_axe", 1)), (None, "hands.phase.Phase.current == 2"),
                     (None, "holds_axe.toggle.Toggle.on == true")]),
        scenario("quarry_gives_up_an_axe", "Given up on the way, an axe takes nothing.", 330, [walk, *picks(90), (120, "make"), (240, "making_stops")], [
            (230, "make_axe.recipes.Recipe.elapsed > 60"), (None, "make_axe.recipes.Recipe.elapsed == 0"), (None, has("carried_stone", 2)),
            (None, has("carried_wood", 1)), (None, has("carried_tool_axe", 0))]),
        scenario("quarry_carries_and_puts_by", "One carries no more than one's strength: the last stone stays where it is. What is in hand is thrown, one of it, then "
                 "all of it; the rest is put by in the shed.", 580, [
                     (20, "move_y", 150, -0.5), *picks(150), (152, "next_tool"), (160, "throws"), (200, "throws", 240), (330, "move_y", 350, -1), (440, "move_y", 455, -1),
                     (520, "use")], [
                         (120, has("carried_stone", 2)), (120, has("carried_wood", 2)), (150, "carried.reserve.Load.free == 0"), (150, has("carried_stone", 2)),
                         (156, "hands.phase.Phase.current == 7"), (190, has("carried_stone", 1)), (280, has("carried_stone", 0)), (280, "hands.phase.Phase.current == 8"),
                         (None, has("carried_wood", 0)), (None, has("stores_stores_wood", 2)), (None, "hands.phase.Phase.current == 6")]),
        scenario("quarry_mason_works", "The mason walks to the post, cuts two stones there, brings them to the shed, and goes back.", 1080, [], [
            (100, "mason_way.jobs.Worker.state == 1"), (300, "mason_way.jobs.Worker.state == 2"), (300, "mason.transform3d.Position.x > 5"),
            (700, "mason_way.jobs.Worker.state == 4"), (700, has("stores_stores_stone", 0)), (900, has("stores_stores_stone", 2)),
            (None, "mason.transform3d.Position.x > 5"), (None, "mason_way.jobs.Worker.state == 2")]),
    ]
