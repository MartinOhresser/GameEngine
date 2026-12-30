"""The scene "bakery" of gestes3d: dough is put in an oven and taken back as bread, cloth is hung on a line and taken down once it
is dry. It is the proof of tools/gamekit/racks.py, and its shortest example: an oven has places of its own, that only turn what
they hold while it is lit (Places); a line fills up, dries one piece after the other, and is emptied at once (Rack)."""
from gamekit.entities import AMOUNT, bind, entity, flag, held, on, on_ground, on_screen, rect, rgb, tag, text, there_while, xyz
from gamekit.holding import Holding
from gamekit.racks import Places, Rack, Turned
from gamekit.stocks import Stocks
from quarry import ground, scenario as told

WEIGHTS = {"dough": 1, "bread": 1, "wet_cloth": 1, "dry_cloth": 1}
GOODS, HOLDING = Stocks(WEIGHTS, carrier="tray"), Holding("eye", "player", "tray")
LOOKS = {"dough": ("dough", 1), "bread": ("bread", 1), "wet_cloth": ("cloth_a", 0.9), "dry_cloth": ("cloth_b", 0.9)}
OVEN, LINE = (0, -2), (3, -2)

BAKING = Places(GOODS, runs="oven_lit", gone="oven_down", starts="bakes", take="take_bread", kinds={
    "dough": Turned("bread", 4, LOOKS["dough"], LOOKS["bread"], (226, 170, 110), [(0.28, 90, 0.86, 0), (0.28, 270, 0.86, 40)], "bake")})
DRYING = Rack("line", 3, "hung_wet", "hung_dry", takes="wet_cloth", gives="dry_cloth", seconds=3)


def box(name, at, size, colour, solid=False, *more):
    sizes = dict(zip(("width", "height", "depth"), size))
    return entity(name, {"transform3d.Position": {}, "transform3d.Attach": xyz(*at), "mesh3d.Box": sizes, "mesh3d.Material": rgb(colour)},
                  {"collision3d.Box": sizes, "collision3d.Solid": {}} if solid else {}, *more)


def prefabs():
    unseen = {"transform2d.Hidden": {}}
    oven = [box("hearth", (0, 0.4, 0), (1.3, 0.8, 0.8), 0x8C7F74, True), box("back", (0, 1.1, -0.45), (1.3, 0.7, 0.12), 0x7A6E64),
            box("embers", (0, 0.42, 0.44), (0.7, 0.3, 0.03), 0xFF8A3C, False, there_while("oven_lit"), unseen), *BAKING.looks()]
    line = [*[box(f"post_{side}", (x, 0.95, 0), (0.09, 1.9, 0.09), 0x5C4430, True) for side, x in (("left", -1.1), ("right", 1.1))],
            box("cord", (0, 1.8, 0), (2.2, 0.02, 0.02), 0xD8CCB0),
            *DRYING.shown(("wet", "cloth_a"), ("dry", "cloth_b"), DRYING.along(0.6, 1.8)), *DRYING.parts((0, 1.1, 0), "hang", "take_cloth")]
    return [GOODS.carried(20), *[{"schema_version": 1, "name": name, "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, **tag(name), "build3d.Site": {"stages": 1, "stage": 1, "built": True},
        "build3d.Salvage": {"work": 1, "action": f"{name}_down"}}, "parts": parts}
                                 for name, parts in (("oven", oven), ("line", line))]]


def found(name, kind, x, z):
    model, scale = LOOKS[kind]
    lies = {"transform3d.Rotation": {"pitch": 90}} if kind == "wet_cloth" else {}
    return entity(name, on_ground((x, z), 0.04), lies, {"model3d.Model": {"model": model, "scale": scale}, "collision3d.Sphere": {"radius": 0.4}, "interact3d.Usable": {
        "prompt": "do.pick_up", "action": f"got_{kind}", "vanish": True, **GOODS.taken(kind)}})


def entities():
    counted = lambda i, kind: entity(None, on_screen(0, 0, 24, 24 + 30 * i), text(f"hud.{kind}", 22, pivot=(0, 0)), bind(AMOUNT, "text2d.Text.value", kind, copy=True))
    return [
        *ground(), entity("hands", tag("hands"), {"phase.Phase": {"current": "empty"}}), {"name": "tray", "prefab": "tray"},
        *HOLDING.carries(WEIGHTS), *HOLDING.choosing({kind: f"carries_{kind}" for kind in WEIGHTS}, uses="act"),
        *[entity(f"{kind}_in_hand", held(kind), {
            "model3d.Model": {"model": "hand_open_a"}, "model3d.InView": {"x": 0.16, "y": -0.2, "z": -0.6, "yaw": 6, "pitch": 4, "roll": 0, "fov": 50},
            "model3d.Held": {"model": model, "scale": 0.4, "socket": "palm"}}) for kind, (model, _) in LOOKS.items()],
        flag("oven_lit", "lights", "smothers", on=True), *BAKING.rules(OVEN), *DRYING.rules(None, "line_down"), *DRYING.gives_back(GOODS, "line_down", kept=()),
        # One key takes both apart: what was on them comes back in hand.
        *[entity(None, on("takes_apart", name, "build3d.Salvage.effort", 1)) for name in ("oven", "line")], *DRYING.recipe(),
        *[{"name": name, "prefab": name, "components": {"transform3d.Position": xyz(x, 0, z)}} for name, (x, z) in (("oven", OVEN), ("line", LINE))],
        *[found(f"dough_{i + 1}", "dough", x, z) for i, (x, z) in enumerate(((0, 4.4), (0.1, 3.4), (0, 2.6)))],
        *[found(f"cloth_{i + 1}", "wet_cloth", 0, z) for i, z in enumerate((1.8, 1))],
        entity(None, on_screen(0, 0, 130, 86), rect(236, 144, 0x101A22, 120)), *[counted(i, kind) for i, kind in enumerate(WEIGHTS)],
        entity("prompt", on_screen(0.5, 0.58), text("do.pick_up", 28, alpha=0), {"interact3d.Prompt": {}}),
        entity("point", on_screen(0.5, 0.5), rect(4, 4, 0xFFFFFF, 170)),
        entity(None, on_screen(0.5, 1, 0, -28), rect(1130, 34, 0x101A22, 120)), entity(None, on_screen(0.5, 1, 0, -28), text("help.bakery", 20, alpha=190)),
    ]


MODELS = ["dough", "bread", "cloth_a", "cloth_b"]
BINDINGS = {"lights": {"key:l": 1}, "smothers": {"key:k": 1}, "takes_apart": {"key:x": 1}}
TEXTS = {
    "fr": {"help.bakery": "E : prendre, poser   Tab : changer ce qu'on tient   K : éteindre le four   L : le rallumer   X : tout démonter", "do.bake": "Mettre au four", "do.take_bread": "Prendre le pain",
           "do.hang": "Étendre le linge", "do.take_cloth": "Prendre le linge sec", "hud.dough": "Pâte : {value}", "hud.bread": "Pain : {value}",
           "hud.wet_cloth": "Linge mouillé : {value}", "hud.dry_cloth": "Linge sec : {value}"},
    "en": {"help.bakery": "E: take, put   Tab: change what is held   K: put the oven out   L: light it again   X: take all apart", "do.bake": "Put in the oven", "do.take_bread": "Take the bread",
           "do.hang": "Hang the cloth", "do.take_cloth": "Take the dry cloth", "hud.dough": "Dough: {value}", "hud.bread": "Bread: {value}",
           "hud.wet_cloth": "Wet cloth: {value}", "hud.dry_cloth": "Dry cloth: {value}"},
}


# ---------------------------------------------------------------------------------- the scenarios
def scenario(*args):
    return {**told(*args), "scene": "bakery"}


def scenarios():
    picks = [(20, "move_y", 100, -0.5), *[(tick, "use") for tick in range(24, 104, 8)]]
    has = lambda kind, many: f"tray_{kind}.reserve.Reserve.amount == {many}"
    number = lambda name, many: f"{name}.rules.Number.value == {many}"
    # Up to the oven, or beside it to the line; what is held first is the dough, then the cloth.
    goes = lambda *more: [*picks, (110, "next_tool"), *more]
    return [
        scenario("bakery_bakes", "Two rounds of dough are put in the oven, one at each of its places, and the third stays in the hand. Put out, the oven bakes nothing; lit "
                 "again, it does, and the bread is taken back one at a time.", 720, [
                     *goes((112, "move_y", 230, -1)), (240, "use"), (255, "use"), (270, "use"), (300, "smothers"), (420, "lights"), (670, "use"), (690, "use")], [
                         (108, has("dough", 3)), (108, has("wet_cloth", 2)), (250, number("dough_laid", 1)), (295, number("dough_laid", 2)), (295, has("dough", 1)),
                         (310, "left_dough_1.reserve.Reserve.amount > 2.5"), (415, "left_dough_1.reserve.Reserve.amount > 2.5"), (415, number("all_done", 0)),
                         (660, number("all_done", 2)), (660, has("bread", 0)), (680, has("bread", 1)), (None, has("bread", 2)), (None, number("dough_laid", 0))]),
        scenario("bakery_dries", "Two wet cloths are hung on the line, dry one after the other, and come down together.", 720, [
            *goes((120, "next_tool"), (112, "move_x", 156, 1), (180, "move_y", 232, -1)), (270, "use"), (285, "use"), (700, "use")], [
                (280, number("on_line", 1)), (300, number("on_line", 2)), (300, has("wet_cloth", 0)), (300, "line_done.reserve.Reserve.amount == 0"),
                (480, "line_done.reserve.Reserve.amount == 1"), (680, "line_done.reserve.Reserve.amount == 2"), (None, has("dry_cloth", 2)), (None, number("on_line", 0))]),
        scenario("bakery_is_taken_apart", "The oven and the line are taken apart with something on them: it all comes back in hand, as it was, dough or bread, wet or dry.", 760, [
            *goes((112, "move_y", 230, -1)), (240, "use"), (255, "use"), (270, "smothers"), (275, "next_tool"), (280, "move_y", 300, 1), (305, "move_x", 349, 1),
            (390, "use"), (405, "use"), (590, "takes_apart")], [
                (580, number("dough_laid", 2)), (580, has("dough", 1)), (580, number("on_line", 2)), (580, has("wet_cloth", 0)), (580, "line_done.reserve.Reserve.amount == 1"),
                (None, has("dough", 3)), (None, has("bread", 0)), (None, has("wet_cloth", 1)), (None, has("dry_cloth", 1)), (None, number("dough_laid", 0)), (None, number("on_line", 0)),
                (None, "line_left_wet_cloth.reserve.Reserve.amount == 0")]),
    ]
