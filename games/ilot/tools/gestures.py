"""What the hands do with what is eaten, drunk and picked up in games/ilot. The moves are those of tools/gamekit/moves.py;
what eating and drinking give back is said in needs.py.

What to plug, in make_game.py: gestures.gestures(), and the tag of each tool of TOOLS."""

import os
import sys

from hands import FOODS, HAND_FOV, MATERIALS, PAGES
from kit import bind, entity, held, tag
from pieces import drawn

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools"))
from gamekit import icons  # noqa: E402
from gamekit.moves import Move, gives_way, lowered, moves, relays  # noqa: E402

WOODEN, DARK, PALE, IRON = 0x9A6236, 0x6B4024, 0xC98F58, 0x5C666E
icons.ICONS["mallet"] = icons.line([(30, 92), (56, 40)], 10, WOODEN) + [
    ([(28, 24), (76, 6), (90, 42), (42, 60)], 0x8A5630), ([(28, 24), (76, 6), (80, 17), (32, 35)], PALE),
    ([(76, 6), (90, 42), (79, 46), (65, 10)], DARK)]
icons.ICONS["pickaxe"] = icons.line([(30, 92), (58, 34)], 10, WOODEN) + icons.line(
    [(10, 46), (30, 24), (58, 16), (80, 26), (92, 48)], 9, IRON) + icons.line([(48, 40), (66, 22)], 12, DARK)
icons.ICONS["rod"] = icons.line([(12, 90), (44, 48), (84, 8)], 6, WOODEN) + icons.line([(12, 90), (28, 69)], 10, DARK) + \
    icons.line([(84, 8), (86, 62)], 2.4, 0x4A5560) + icons.line([(86, 62), (86, 74), (78, 80), (72, 73)], 4, IRON)
icons.ICONS["saw"] = icons.line([(10, 70), (84, 22)], 6, WOODEN) + icons.line([(10, 70), (14, 40), (78, 6), (84, 22)], 5, DARK) + [
    ([(x, y), (x + 9, y - 6), (x + 7, y + 6)], IRON) for x, y in ((18, 66), (32, 57), (46, 48), (60, 39), (72, 31))]
icons.ICONS["gourd"] = [
    (icons.round_shape(46, 66, 28, 26, corners=11), 0xC98A3E), (icons.round_shape(50, 32, 15, 16, corners=9), 0xD79C50),
    ([(20, 60), (30, 44), (46, 42), (40, 88), (26, 82)], 0xE3B06A), ([(66, 46), (74, 66), (64, 86), (52, 91), (58, 60)], 0xA66A2C),
    ([(43, 6), (57, 6), (58, 20), (42, 20)], DARK)] + icons.line([(35, 45), (62, 45)], 5, 0x7A4A24)
icons.ICONS["stick"] = icons.line([(12, 84), (88, 20)], 9, WOODEN) + icons.line([(48, 54), (52, 28)], 6, WOODEN) + icons.line([(14, 80), (86, 19)], 3, PALE)
icons.ICONS["spit"] = icons.line([(8, 40), (92, 40)], 5, WOODEN) + icons.line([(22, 92), (22, 40), (12, 22)], 6, DARK) + icons.line([(22, 40), (32, 22)], 6, DARK) + \
    icons.line([(78, 92), (78, 40), (68, 22)], 6, DARK) + icons.line([(78, 40), (88, 22)], 6, DARK)

# (a frame of wood, a blade of knapped stone, a cord wound tight: nothing of metal)
icons.ICONS["saw"] = [([(10, 70), (90, 70), (90, 80), (10, 80)], 0x9BA2A8)] + [
    ([(12 + 11 * i, 79), (23 + 11 * i, 79), (20 + 11 * i, 92)], 0xD3D8DA) for i in range(7)] + icons.line(
    [(11, 84), (13, 46), (20, 12)], 9, WOODEN) + icons.line([(89, 84), (87, 46), (80, 12)], 9, DARK) + icons.line(
    [(14, 46), (86, 46)], 7, PALE) + icons.line([(18, 18), (82, 18)], 5, 0xD9C08C) + icons.line([(50, 18), (56, 38)], 4, DARK)
icons.ICONS["coconut_open"] = [
    (icons.round_shape(50, 56, 40, 34, corners=11), 0x6B3F24), (icons.round_shape(50, 44, 40, 24, corners=14), 0x8A5630),
    (icons.round_shape(50, 44, 34, 19, corners=14), 0xF7F2E6), (icons.round_shape(50, 47, 23, 11, corners=12), 0xD9E6E2)]
_STEAM = [shape for x in (34, 52, 70) for shape in icons.line([(x, 22), (x + 5, 14), (x - 2, 8), (x + 3, 1)], 3.5, 0xF4EFE6)]
icons.ICONS["shell_cooked"] = [([(x, 24 + 0.76 * y) for x, y in points], colour) for points, colour in (
    ([(50, 86), (12, 52), (20, 28), (38, 16), (62, 16), (80, 28), (88, 52)], 0xD98F5A), ([(50, 86), (12, 52), (20, 28)], 0xF0B27C),
    ([(50, 86), (38, 16), (62, 16)], 0xC0733F), ([(50, 86), (62, 16), (80, 28)], 0xE5A06B), ([(50, 86), (80, 28), (88, 52)], 0xA65F33),
    ([(38, 80), (62, 80), (56, 92), (44, 92)], 0xA65F33))] + _STEAM


# What the open hand holds of each thing: (model, scale). (Of an opened nut, one half: two do not fit beside the thumb.)
HELD = {
    "wood": ("rondin", 0.33), "stick": ("baton", 0.36), "stone": ("caillou_a", 1.2), "big_stone": ("grosse_pierre_a", 0.67), "leaf": ("feuilles", 0.8), "plank": ("planche", 0.75),
    "rope": ("corde", 0.5), "fish": ("poisson_cru", 0.65), "cooked_fish": ("poisson_grille", 0.65), "cooked": ("poisson_grille", 0.65),
    "dried": ("poisson_seche", 0.75), "shell": ("coquillage_b", 0.9), "shell_cooked": ("coquillage_cuit", 0.9),
    "coconut": ("noix_de_coco_a", 0.5), "coconut_open": ("coco_moitie", 0.5),
}
# What is round and small enough stands in the hollow of the hand; all the rest lies on a flat one, its thumb aside: no finger goes
# through what is held (measured model by model, both hands).
CUPPED = {"coco_moitie", "gourde"}
TURNED = {"coco_moitie"}  # held by its grip in the right hand: it is not the same on the side of the thumb
# Where the right hand, the one of the tools, rests with what is chosen: above what is carried, so that it is all seen.
REST = {"x": 0.26, "y": -0.18, "z": -0.58, "yaw": 0, "pitch": 14, "roll": 0, "fov": 50}
GOURD = 0.6       # its size in the hand
IN_HAND = ["gourd", *FOODS, *MATERIALS]


def resting():
    """The thing chosen, seen in the right hand for as long as it is the one held."""
    def shown(name, model, scale):
        return entity(f"held_{name}", tag(f"held_{name}"), held(name), {"model3d.InView": dict(REST), "model3d.Model": {"model": "hand_open_a" if model in CUPPED else "main_porte_a"}},
                      {"model3d.Held": {"model": model, "socket": "cup" if model in CUPPED else "palm", "scale": scale, "shown": True, **({"grip": "grip"} if model in TURNED else {})}})

    return [shown("gourd", "gourde", GOURD)] + [shown(kind, *HELD[kind]) for kind in (*FOODS, *MATERIALS)]


# ------------------------------------------------------------------------------------ the gestures
GONE = dict(x=-0.3, y=-0.85, z=-0.5)
EATS = {"eats": "cooked_fish", "ate_dried": "dried", "eats_shell": "shell_cooked", "ate_shell_raw": "shell", "ate_raw": "fish"}
PICKS = {f"got_{kind}": kind for kind in ("stone", "big_stone", "wood", "stick", "leaf", "plank", "shell", "rope", "coconut",
                                        "coconut_open", "fish", "cooked", "shell_cooked", "dried")}


def _hand(actions):
    """What the hand holds, by the action that says so, and the size of each."""
    return {"holds": {action: HELD[kind][0] for action, kind in actions.items()},
            "scale": {HELD[kind][0]: HELD[kind][1] for kind in actions.values()}}


# What is held is eaten, drunk and thrown by the hand that holds it, the right one: each of these moves starts where that thing rests,
# so that nothing jumps, and all that hand may hold is out of view meanwhile (gives_way). The poses are those of games/gestes3d.
AT_REST = {axis: REST[axis] for axis in ("x", "y", "z", "yaw", "pitch", "roll")}
LEFT_IT = dict(x=0.3, y=-0.85, z=-0.5)


def _held_like(kind):
    """The hand and the way resting() holds it."""
    model = HELD[kind][0] if kind in HELD else "gourde"
    return {"socket": "cup" if model in CUPPED else "palm", **({"grip": "grip"} if model in TURNED else {})}


EATEN = Move("hand_eats", "hand_brings_food", "main_porte_a", [
    (0, AT_REST), (16, dict(x=0.1, y=-0.14, z=-0.5, pitch=10)),
    (28, dict(x=0.02, y=-0.12, z=-0.36, pitch=26)), (38, dict(x=0.05, y=-0.14, z=-0.46, pitch=12)),
    (50, dict(x=0.02, y=-0.12, z=-0.36, pitch=26)), (60, dict(x=0.06, y=-0.15, z=-0.46, pitch=8)), (80, dict(LEFT_IT, pitch=0))],
    held=(0, 52), cues={26: "bites", 48: "bites"}, socket="palm", **_hand(EATS))
DRUNK = Move("hand_drinks", "drank_water", "hand_open_a", [
    (0, AT_REST), (18, dict(x=0.08, y=-0.16, z=-0.5, pitch=26)), (32, dict(x=0.02, y=-0.17, z=-0.42, pitch=74)),
    (44, dict(y=-0.18, pitch=66)), (56, dict(y=-0.15, pitch=88)), (84, dict(LEFT_IT, pitch=0))], holds="gourde", scale=GOURD, cues={30: "gulps"},
    **_held_like("gourd"))
NUT = Move("hand_nut", "drank_nut", "hand_open_a", [
    (0, AT_REST), (18, dict(x=0.08, y=-0.14, z=-0.5, pitch=14)), (32, dict(x=0.02, y=-0.11, z=-0.38, pitch=48)),
    (58, dict(y=-0.09, pitch=60)), (84, dict(LEFT_IT, pitch=0))], cues={30: "gulps"}, **_held_like("coconut_open"), **_hand({"drank_nut": "coconut_open"}))
# (what is thrown has left the hand already: it falls in the world, hands.dropped)
THROWS = Move("hand_throws", "throws", "main_porte_a", [
    (0, AT_REST), (5, dict(x=0.2, y=-0.11, z=-0.74, pitch=-6)), (13, dict(y=-0.2, pitch=-14)), (26, dict(LEFT_IT, z=-0.6, pitch=0))])
# The left hand picks up, whatever the right one holds, which stays where it is; and it drinks where there is water, from its hollow.
PICKED = Move("hand_picks", "hand_picks_up", "main_porte_b", [
    (0, dict(GONE, yaw=0, pitch=-20, roll=0)), (12, dict(x=-0.1, y=-0.31, z=-0.8, pitch=-34)),
    (28, dict(x=-0.1, y=-0.13, z=-0.54, pitch=12)), (36, dict(x=-0.11, y=-0.14, z=-0.52)), (54, dict(GONE, pitch=20))],
    socket="palm", held=(13, 54), **_hand(PICKS))
SCOOPS = Move("hand_scoops", "hand_scoops_up", "hand_open_b", [
    (0, dict(GONE, yaw=0, pitch=-20, roll=0)), (14, dict(x=-0.08, y=-0.3, z=-0.7, pitch=-24)), (22, dict(x=-0.07, y=-0.27, z=-0.62, pitch=4)),
    (38, dict(x=-0.02, y=-0.14, z=-0.4, pitch=30)), (56, dict(y=-0.12, pitch=58)), (80, dict(GONE, pitch=0))])
FEEDS, LEFT = [EATEN, DRUNK, NUT], [PICKED, SCOOPS]
MOVES = [*FEEDS, THROWS, *LEFT]
# The notebook one builds from lies on the left hand too, with what is drawn on it: it goes down while that hand is at something.
NOTEBOOK = [(name, "model3d.InView.y") for name in ("notebook", *(f"notebook_{place}" for place in PAGES))]


def _right():
    """How high the right hand is with each thing it may hold: [(tag, field, value at rest)]."""
    import hands

    ends = [(f"{tool}_y", made) for tool, made in (("axe", hands.hatchet()), ("pickaxe", hands.pickaxe()), ("mallet", hands.mallet()), ("saw", saw()))]
    ends.append(("rod_hand_lifts", hands.fishing()))
    return [(f"held_{name}", "model3d.InView.y", REST["y"]) for name in IN_HAND] + [
        (name, f"bind.Bind.{end}", next(one for one in made if one.get("name") == name)["components"]["bind.Bind"][end])
        for name, made in ends for end in ("out_low", "out_high")]


# (what the shell and the cooked fish are heard with is already said where they are eaten)
SOUNDS = (("bites", "eat_1", 3), ("gulps", "drink_1", 2))


# The saw: held across the view, and while it cuts laid over the log, its blade away from the eye. (field, at rest, at work)
SAW = (("x", 0.38, 0.15), ("y", -0.27, -0.07), ("z", -0.72, -0.66), ("yaw", 34, -20), ("pitch", -24, 16), ("roll", 8, 0))
STROKE, BACK = 0.8, 0.5      # the seconds of a stroke, and how far back it starts
THROUGH = 0.34               # how far the blade goes


def saw():
    """The saw in the right hand, drawn back and pushed through while the button is held: each stroke that bites is `sawn`.
    It cuts a log laid on the workbench (story.sawing), and nothing else."""
    model, scale = drawn("scie_vue", ("scie", 1.0))
    # How far it is from its rest to its work, then the hand that follows it, and the stroke on top.
    leans = [entity("saw_leans", tag("saw_leans"), {"rules.Number": {}, "tween2d.Settle": {"field": "rules.Number.value", "rate": 0.2}},
                    bind("strike3d.Swing.busy", "tween2d.Settle.toward", "saw_arm"))]
    parts = {field: entity(f"saw_{field}", bind("rules.Number.value", f"model3d.InView.{field}", "saw_leans", "saw", out_low=rest, out_high=work))
             for field, rest, work in SAW}
    parts["stroke"] = entity("saw_stroke", held("saw"), bind("strike3d.Swing.swing", "model3d.InView.z", "saw_arm", "saw", low=-BACK, high=1,
                                                             out_low=SAW[2][2] + THROUGH / 3, out_high=SAW[2][2] - 2 * THROUGH / 3, rests=True))
    return [
        entity("saw_arm", tag("saw_arm"), held("saw"), {
            "transform3d.Position": {}, "fps3d.Carried": {"eye": "eye", "x": 0, "y": 0, "z": 0},
            "strike3d.Swing": {"action": "act", "tool": "saw_edge", "range": 2.8, "swing_action": "saw_moves", "delay": 0.42, "rest": STROKE, "stop": 0,
                               "windup": BACK, "bonus": 0, "hit_action": "sawn", "glance_action": "saw_slips", "miss_action": "saw_slips"}}),
        entity("saw", tag("saw"), held("saw"), {
            "model3d.Model": {"model": model, "scale": round(0.67 * scale, 3)},
            "model3d.InView": {**{field: rest for field, rest, _ in SAW}, "fov": HAND_FOV},
            "tween2d.Settle": {"field": "model3d.InView.fov", "toward": HAND_FOV, "rate": 0.16}}),
        *leans, *parts.values(),
        *[entity(None, tag("saw_edge"), {"strike3d.Edge": edge}, held("saw")) for edge in ({"material": "sawn_log", "power": 1}, {"power": 0})],
    ]


TOOLS = NOTEBOOK + [(name, field) for name, field, _ in _right()]     # (make_game.py gives them their tags)


def gestures():
    return saw() + resting() + moves(MOVES) + lowered(NOTEBOOK, LEFT) + gives_way(_right(), [*FEEDS, THROWS], name="right_hand_at_it") + [
        # (nothing is thrown while one eats or drinks: hands.dropping)
        entity("right_feeds", tag("right_feeds"), {"toggle.Toggle": {"turn_on": "hand_feeds", "off": "hand_fed"}})] + relays(
        ["hand_brings_food", "drank_water", "drank_nut"], "hand_feeds") + relays([move.done for move in FEEDS], "hand_fed") + relays(
        list(EATS), "hand_brings_food") + relays(list(PICKS), "hand_picks_up") + relays(["drinks", "drinks_spring"], "hand_scoops_up") + [
        entity(f"heard_{action}", {"sound.Sound": {"sound": sound, "action": action, "variants": many, "pitch_spread": 0.05}})
        for action, sound, many in SOUNDS]
