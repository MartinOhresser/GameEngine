"""What Maelle does for the player, in games/ilot: once a first thing was built for her, one talks to her and chooses wood,
coconuts and palm leaves, fish, or rest. She goes there, works where one sees her, and brings what she got into the stores
of the player, again and again until she is told something else. At night she goes home.

Nothing here is hers alone: a place of work is a jobs.Workplace on the board "camp" (nav2d), a store that is filled has a
jobs.Demand. Whoever comes later works the same way: one more walker, one more place.

Who walks the board is not her but maelle_way, that nobody sees: it finds the way and does the rounds, and she follows it
on her own feet (maelle_spot is where it is, fps3d.WalkTo), so that she climbs, and stops against what is solid, like anyone.
It waits for her when she falls behind.

Flags that the screen reads too: may_task (she may be asked), task_back (she came back once)."""

import json

import land
import make_island as isle
import maelle
from kit import add, bind, both, entity, on, press, tag, there_while, toggle, track, watch, while_on, xyz
from pieces import AMOUNT, flag, on_ground

X, Y, Z = (f"transform3d.Position.{axis}" for axis in "xyz")
FLAT_X, FLAT_Y = "transform2d.Position.x", "transform2d.Position.y"
SPEED, TO, SET = "nav2d.Walker.speed", "fps3d.WalkTo.on", maelle.SET

BOARD = "camp"
WEST, NORTH, COLUMNS, ROWS = 8, -14, 26, 72     # the first cell, and how many of a metre a side
DRY, HIGH, STEEP, WOODED = 0.35, 2.2, 0.5, 0.12  # where one walks: metres over the sea, metres a metre, share of palms
WET, SHORE, SPLASHES = -0.2, 7, 2               # and, from this z on, ankles in the sea at half the pace: round what is built
AHEAD, CREEPS, HURRIES = 1.5, 0.35, 1.9         # how far maelle_way goes ahead, and its pace without her and with her
LOADED = 1.1                                    # metres a second, with what she brings
CLOSE = 0.5                                     # how far maelle_way goes ahead of her then
HER_SIDE = 4.6                                  # metres from the middle of her cabin to where she rests, on the side of the sea
BEFORE = 90 * 60                                # ticks between two things she says as she comes back
STEPS, INSIDE = 4.6, 0.6                        # metres from the middle of her cabin to the foot of its steps, and to where she sleeps

LINES_UP, CLIMBS = 170, 150                     # ticks: the most she takes to stand before them, and to be inside from there

TRADES = ["rest", "wood", "pick", "fish"]
# trade: (what she puts in the stores of everyone (stores.py); her fish she hangs on a rack (stores.dryer), and has none without; how many a round, seconds for each, where she stands, what she looks at, mood)
WORK = {
    "wood": ("wood", 2, 14, (14, 4), (12.9, 4.0), "chops"),
    "pick": ("coconut", 1, 26, (15, 33), (13.75, 33.0), "picks"),
    "fish": ("hung", 1, 40, (24, 31), (34.0, 31.0), "fishes"),
}
STORED = {trade: WORK[trade][0] for trade in ("wood", "pick")}       # what goes into the stores
HANGS = 70                                      # ticks: how long she stands before the rack as she hangs one
LEAVES = 2                                      # that come with each coconut
DEPOT = (18, 12)                                # where she would put things down if there were no roof to put them under (stores.keeping)
LOADS = {"wood": "tas_rondins_a", "pick": "noix_de_coco_b", "fish": "dorade_broche_crue"}      # what one sees her carry
MOODS = ["chops", "picks", "fishes", *(f"carries_{trade}" for trade in LOADS)]
FIRST_HELP = ("her_cabin_built", "rainwater_built", "dryer_built")  # after any of these she may be asked


def mood(name):
    return (maelle.MOODS + MOODS).index(name)


def flat(at):
    return {"transform2d.Position": {"x": at[0], "y": at[1]}}


# ------------------------------------------------------------------------------- where one walks
def grid(name):
    text = (isle.GAME / "grids" / f"{name}.json").read_text(encoding="utf-8")
    return json.loads("\n".join(line for line in text.splitlines() if not line.startswith("//")))["rows"]


def read(rows, x, z, middle=(0, 0)):
    """What a grid of the island, that lies around middle, says there."""
    across, down = (x - middle[0]) / isle.STEP + (len(rows[0]) - 1) / 2, (z - middle[1]) / isle.STEP + (len(rows) - 1) / 2
    i, j = int(across), int(down)
    u, v = across - i, down - j
    return (rows[j][i] * (1 - u) + rows[j][i + 1] * u) * (1 - v) + (rows[j + 1][i] * (1 - u) + rows[j + 1][i + 1] * u) * v


def open_cells(solids):
    """The cells of the board one walks on, away from the palms and from what stands there (x, z, radius), by what they
    cost: the dry sand, then the edge of the sea. The sand is narrow: a cabin or two across it would close the way."""
    heights, palms = grid("heights"), grid("palms")

    def is_open(x, z, low, high):
        at = lambda right, along: read(heights, x + right, z + along, land.CENTRE)
        up, slope = at(0, 0), max(abs(at(0.5, 0) - at(-0.5, 0)), abs(at(0, 0.5) - at(0, -0.5)))
        return low <= up <= high and slope <= STEEP and read(palms, x, z) <= WOODED and all(
            (x - ax) ** 2 + (z - az) ** 2 > (radius + 0.5) ** 2 for ax, az, radius in solids)

    def cells(low, high, first):
        return [[row >= first and is_open(WEST + col, NORTH + row, low, high) for col in range(COLUMNS)] for row in range(ROWS)]

    return {1: cells(DRY, HIGH, 0), SPLASHES: cells(WET, DRY, SHORE - NORTH)}


def regions(cells, cost):
    """These cells as few rectangles."""
    made, going = [], {}
    for row, line in enumerate([*cells, []]):
        runs, start = [], None
        for col, is_open in enumerate([*line, False]):
            if is_open and start is None:
                start = col
            elif not is_open and start is not None:
                runs.append((start, col - start))
                start = None
        for run in [run for run in going if run not in runs]:
            made.append((*run, going.pop(run), row))
        for run in runs:
            going.setdefault(run, row)
    return [{"nav2d.Region": {"grid": BOARD, "col": col, "row": first, "columns": wide, "rows": last - first, "cost": cost}}
            for col, wide, first, last in made]


def board(solids):
    return [
        entity("camp_board", flat((WEST + (COLUMNS - 1) / 2, NORTH + (ROWS - 1) / 2)), {"grid2d.Grid": {
            "id": BOARD, "columns": COLUMNS, "rows": ROWS, "cell_width": 1, "cell_height": 1}}),
        entity(None, {"nav2d.Ground": {"grid": BOARD, "cost": 0}}),
        *[entity(None, one) for cost, cells in open_cells(solids).items() for one in regions(cells, cost)],
    ]


def stands_there(name, side):
    """What the player placed is walked around until it is taken down: a square `side` metres wide, whichever way it is turned."""
    reach, under, placed, down = round(side / 2), f"under_{name}", f"{name}_placed", f"{name}_down"
    moves = [("Position.x", "x"), ("Position.y", "z")]
    return [
        entity(under, tag(under), flat((-500, -500)), {
            "grid2d.GridPos": {"grid": BOARD, "col": -90, "row": -90},
            "nav2d.Cost": {"cost": 0, "columns": 2 * reach + 1, "rows": 2 * reach + 1}}),
        *[entity(None, on(placed, under, f"transform2d.{field}", 0, **{"from": "planner", "from_field": f"build3d.Builder.{own}"}))
          for field, own in moves],
        entity(None, press(placed, f"{under}_1", 1)), entity(None, press(placed, f"{under}_2", 2)),
        *[entity(None, add(f"{under}_1", under, f"transform2d.{field}", -reach)) for field, _ in moves],
        entity(None, on(f"{under}_2", under, "grid2d.GridPos.from_position", 1)),
        *[entity(None, on(down, under, f"transform2d.{field}", -500)) for field, _ in moves],
        entity(None, press(down, f"{under}_2", 1)),
    ]


# ------------------------------------------------------------------------------------- the rounds
def wanted(kind):
    """What a store of the camp wears when others fill it too."""
    return {**flat(DEPOT), "jobs.Demand": {}} if kind in STORED.values() else {}


def places_of_work():
    made = []
    for trade, (kind, many, seconds, stands, _, _) in WORK.items():
        made += [
            entity(f"her_{trade}", tag(f"her_{trade}"), flat(stands), {
                "reserve.Reserve": {"kind": kind, "amount": 0, "max": many},
                "jobs.Workplace": {"trade": trade, "reach": 0.6, "bring": many, "priority": 1},
                "production.Producer": {"recipe": f"by_her_{trade}", "drive": "jobs.Workplace.effort"}}, while_on("she_works")),
            entity(None, {"production.Recipe": {"recipe": f"by_her_{trade}", "work": seconds}}),
            entity(None, {"production.Ingredient": {"recipe": f"by_her_{trade}", "kind": kind, "amount": 1, "makes": True}}),
        ]
    return made


def rounds(home):
    """Who does the rounds, and where it rests; she walks behind."""
    follows = ("she_enters", True, "house_over", True)
    return [
        entity("maelle_way", tag("maelle_way"), flat(home), {
            "nav2d.Walker": {"grid": BOARD, "speed": HURRIES}, "jobs.Worker": {"trade": "rest", "capacity": 5}}),
        entity("her_place", tag("her_place"), flat(home), {"jobs.Workplace": {"reach": 0.6}}, while_on("she_works", True, "she_turns_in", True)),
        *places_of_work(),
        # Where it is, she goes; and it waits for her.
        *[entity(None, bind(flat_axis, axis, "maelle_way", "maelle_spot", copy=True, rests=True), while_on(*follows))
          for flat_axis, axis in ((FLAT_X, X), (FLAT_Y, Z))],
        entity(None, bind("collision3d.Sensor.inside", SPEED, "maelle_spot", "maelle_way", out_low=CREEPS, out_high=HURRIES, rests=True),
               while_on("held_still", True, "she_hangs", True)),
        # Spoken to, she stops.
        entity(None, on("hold_still", "maelle", TO, 0), while_on("she_is_home")),
        entity(None, on("let_go", "maelle", TO, 1), while_on("she_is_home")),
        entity(None, press("hold_still", "way_waits", 2)), entity(None, on("way_waits", "maelle_way", SPEED, 0), while_on("held_still")),
        flag("she_is_home", "home_told"),
        # She has a cabin: it is there that she rests from then on, on the side of the sea.
        *[entity(None, on("her_cabin_built", "her_place", f"transform2d.Position.{field}", 0,
                          **{"from": "her_cabin", "from_field": f"transform3d.Position.{own}"})) for field, own in (("x", "x"), ("y", "z"))],
        entity(None, press("her_cabin_built", "she_comes_to_see", 1)), entity(None, add("she_comes_to_see", "her_place", FLAT_X, HER_SIDE)),
        entity(None, press("she_comes_to_see", "she_moves", 1)),
        *[entity(None, on("she_moves", "maelle_way", f"jobs.Worker.{field}", 0), while_on("she_works", True)) for field in ("state", "place")],
    ]


def spot():
    """What maelle_spot wears: it notices her when she is close enough behind."""
    return {"terrain3d.OnGround": {"offset": maelle.TALL / 2}, "collision3d.Sphere": {"radius": AHEAD}, "collision3d.Sensor": {}}


# --------------------------------------------------------------------------------- what one sees
def gestures():
    def clip(name, animation, **more):
        return entity(None, {"animation3d.Clip": {"set": name, "animation": animation, "fade": 0.3, **more}})

    hand = {"socket": "main_droite", "grip": "grip"}
    looks = ("she_is_at_it", True)
    made = [
        clip("chops", "frapper", hold="hachette_pierre", action="her_blow", **hand), clip("picks", "cueillir"),
        clip("fishes", "pecher", hold="canne_peche", **hand), *[clip(f"carries_{trade}", "porter", hold=model, socket="charge") for trade, model in LOADS.items()],
        *[clip(name, "marche", priority=1, field=maelle.MOVING, min=0.25) for name in MOODS if not name.startswith("carries")],
        # Never played: a mood that may hold something is one that lets go of what it does not hold.
        clip("stands", "porter", hold=LOADS["wood"], socket="charge", priority=-1),
        # She turns to whoever comes, and to her work while she is at it.
        entity("maelle_looks", tag("maelle_looks"), {"transform3d.Position": {}}),
        *[entity(None, bind(axis, axis, "walker", "maelle_looks", copy=True, rests=True), while_on(*looks)) for axis in (X, Y, Z)],
        flag("she_is_at_it", "she_is_there", "she_leaves_it"),
    ]
    for trade, (_, _, _, _, (x, z), does) in WORK.items():
        working = "jobs.Workplace.working"
        made += [
            entity(None, watch(f"her_{trade}", working, f"works_{trade}", 1, once=False), while_on("she_is_home")),
            entity(None, watch(f"her_{trade}", working, f"leaves_{trade}", -1, 0, once=False), while_on("she_is_home")),
            entity(None, press(f"works_{trade}", "she_is_there")), entity(None, press(f"leaves_{trade}", "she_leaves_it")),
            entity(f"last_{trade}", tag(f"last_{trade}"), toggle(f"works_{trade}", group="her_last")),      # (what she carries is of that)
            entity(None, on("she_carries", "maelle_model", SET, mood(f"carries_{trade}")), while_on(f"last_{trade}")),
            entity(None, press(f"works_{trade}", f"faces_{trade}", 3)),
            entity(None, on(f"faces_{trade}", "maelle_looks", X, x)), entity(None, on(f"faces_{trade}", "maelle_looks", Z, z)),
            entity(None, on(f"works_{trade}", "maelle_model", SET, mood(does))),
        ]
    carry = "jobs.Worker.carry"
    return made + [
        entity(None, on("she_leaves_it", "maelle_model", SET, mood("stands"))),
        entity(None, watch("maelle_way", carry, "she_lifts", 0.01, once=False), while_on("she_is_home")),
        entity(None, watch("maelle_way", carry, "she_puts_down", -1, 0, once=False), while_on("she_is_home")),
        entity(None, press("she_lifts", "she_carries", 3)),
        entity(None, on("she_puts_down", "maelle_model", SET, mood("stands"))),
        entity(None, on("she_carries", "maelle", "fps3d.Walk.speed", LOADED)),
        entity(None, on("she_puts_down", "maelle", "fps3d.Walk.speed", maelle.WALKS)),
        # Loaded, she is right behind her way: what she brings counts as she gets there, not before.
        entity(None, on("she_carries", "maelle_spot", "collision3d.Sphere.radius", CLOSE)),
        entity(None, on("she_puts_down", "maelle_spot", "collision3d.Sphere.radius", AHEAD)),
    ]


def props():
    """The trunk she cuts up, and the low palm she picks from."""
    says = lambda action: {"strike3d.Sturdy": {"material": "frame", "strength": 0, "hit_action": action}}
    trunk, low = WORK["wood"][4], WORK["pick"][4]
    return [
        entity("her_trunk", on_ground((trunk[0] - 0.4, trunk[1]), -0.03), {
            "transform3d.Rotation": {"yaw": 82}, "model3d.Model": {"model": "palmier_tronc_couche", "scale": 0.5},
            "collision3d.Capsule": {"radius": 0.3, "height": 1.0}, "collision3d.Solid": {}}, says("too_big")),
        entity("her_blows", on_ground(trunk, 0.4), {
            "sound.Sound": {"sound": "axe_1", "action": "her_blow", "variants": 4, "volume": 0.8, "pitch_spread": 0.05},
            "sound3d.Source": {"full": 3, "reach": 40}}),
        entity("her_palm", on_ground(low, -0.05), {
            "transform3d.Rotation": {"yaw": 60}, "model3d.Model": {"model": "palmier_jeune_a", "scale": 0.68},
            "collision3d.Capsule": {"radius": 0.2, "height": 2.0}, "collision3d.Solid": {}}, says("too_thin")),
    ]


def solids(start, at):
    """What stands on the beach from the first day, (x, z, how wide)."""
    from ending import rocks    # (it needs the moods of this file first)

    def places(entities, name):
        return [one["components"]["transform3d.Position"] for one in entities if (one.get("name") or "").startswith(name)]

    return [*[(rock["x"], rock["z"], 0.9) for rock in places(isle.camp(start), "boulder_")],
            *[(rock["x"], rock["z"], 0.7) for rock in places(rocks(start), "rock_")], (start[0] - 3.9, start[1] - 22, 0.6),
            (WORK["wood"][4][0] - 0.4, WORK["wood"][4][1], 0.4), (*WORK["pick"][4], 0.4)]


# ----------------------------------------------------------------------------- what she is told
def asked():
    """She may be asked once something was built for her; a task is kept until another is given."""
    told = [f"task_{trade}" for trade in WORK]
    return [
        flag("may_task", "may_help"), *[entity(None, press(built, "may_help"), while_on("she_is_home")) for built in FIRST_HELP],
        # What was already there when she came ashore counts as well.
        entity(None, watch("she_is_home", "toggle.Toggle.on", "she_settled", 1)),
        *[entity(None, press("she_settled", "may_help", 4), while_on(stands)) for stands in ("has_rainwater", "has_dryer")],
        entity(None, press("rainwater_built", "rain_for_two", 2), while_on("she_is_home")),      # (what she says of it)
        entity(None, watch("may_task", "toggle.Toggle.on", "first_help", 1)), entity(None, press("first_help", "begin_tasks", 420)),
        *[entity(None, on(f"task_{trade}", "maelle_way", "jobs.Worker.trade", i)) for i, trade in enumerate(TRADES)],
        *[entity(None, press(action, "task_given")) for action in told],
        flag("tasked", "task_given", "task_rest"), flag("just_asked", "task_given", "tells_task"),
        entity(None, press("talked", "tells_task"), while_on("just_asked")),
        # By day she is at it; at night, or told to rest, she goes home, what she carries put down first.
        flag("she_works", "she_sets_off", "she_goes_home"),
        entity(None, press("tells_task", "she_sets_off"), while_on("is_night", True)),
        entity(None, press("she_sets_off", "task_begun", 240)),
        entity(None, press("morning_comes", "she_sets_off", 150), while_on("tasked")),
        *[entity(None, press(when, "she_goes_home")) for when in ("night_comes", "task_rest")],
    ]


def fish_rests():
    """No rack with a place left on it, no fishing: she goes home until there is one again (rack_free: one of them has)."""
    on_or_off = "toggle.Toggle.on"
    return [
        *[flag(f"told_{trade}", f"task_{trade}", group="told") for trade in TRADES], *both("fish_waits", "told_fish", "rack_free", True),
        entity(None, watch("fish_waits", on_or_off, "fish_stops", 1, once=False)), entity(None, watch("fish_waits", on_or_off, "fish_again", -1, 0, once=False)),
        entity(None, press("fish_stops", "she_goes_home"), while_on("she_works")),
        entity(None, press("she_sets_off", "looks_at_racks", 5)), entity(None, press("looks_at_racks", "she_goes_home"), while_on("fish_waits")),
        entity(None, press("fish_again", "she_sets_off", 30), while_on("told_fish", False, "is_night", True)),
        entity(None, press("fish_stops", "brings_full", 300), while_on("in_earshot", False, "has_dryer")),
    ]


def hangs_fish():
    """At the rack, she stops a moment and reaches for its poles."""
    return [
        flag("she_hangs", "puts_fish", "she_hung"), entity(None, press("puts_fish", "she_hung", HANGS)),
        entity(None, press("puts_fish", "she_reaches", 4)), entity(None, on("she_reaches", "maelle_way", SPEED, 0)),
        entity(None, on("she_reaches", "maelle_model", SET, mood("picks"))), entity(None, press("she_reaches", "she_is_there")),
        entity(None, press("she_hung", "she_leaves_it")),
    ]


def brought():
    """What she puts down, and what she says of it to who is near, not each time."""
    coming = "jobs.Demand.coming"
    made = [
        entity("earshot", tag("earshot"), {
            "transform3d.Position": {}, "transform3d.Rotation": {},
            "animation3d.Heading": {"turn": 0, "toward": "walker", "within": 14}}),
        *[entity(None, bind(axis, axis, "maelle", "earshot", copy=True)) for axis in (X, Y, Z)],
        entity("in_earshot", tag("in_earshot"), {"toggle.Toggle": {}}, bind("animation3d.Heading.near", "toggle.Toggle.on", "earshot")),
        *hangs_fish(),
        flag("she_said", "she_says", "she_may_say"), entity(None, press("she_says", "she_may_say", BEFORE)),
        flag("task_back", "task_over"), entity(None, press("task_over", "task_done", 20), while_on("in_earshot", True)),
        # Night came before she had anything.
        flag("she_is_loaded", "she_lifts", "she_puts_down"),
        entity(None, press("night_comes", "comes_empty"), while_on("she_works", False, "she_is_loaded", True)),
        entity(None, press("comes_empty", "brings_nothing", 90), while_on("in_earshot")),
    ]
    for trade, kind in STORED.items():
        made += [
            entity(None, watch(f"stores_{kind}", coming, f"{trade}_on_its_way", 0.01, once=False)),
            entity(None, watch(f"stores_{kind}", coming, f"{trade}_arrives", -1, 0, once=False)),
            flag(f"{trade}_comes", f"{trade}_on_its_way", f"puts_{trade}"),
            entity(None, press(f"{trade}_arrives", f"puts_{trade}"), while_on(f"{trade}_comes")),
        ]
    for trade in WORK:      # (puts_fish comes from the rack she hangs it on: stores.drying)
        made += [
            entity(None, press(f"puts_{trade}", "task_over")),
            entity(None, press(f"puts_{trade}", f"brings_{trade}", 20), while_on("in_earshot", False, "she_said", True)),
            entity(None, press(f"brings_{trade}", "she_says")),
        ]
    return [*made, entity(None, add("puts_pick", "stores_leaf", AMOUNT, LEAVES))]


# -------------------------------------------------------------------------------------- the night
def her_cabin():
    """The cabin that is hers, as she knows it (settle.her_cabin puts it where that one stands): the foot of its steps, where she
    goes for the night, and the place inside, straight ahead."""
    return {"schema_version": 1, "name": "her_cabin", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, **tag("her_cabin")}, "parts": [
        entity("her_door", {"transform3d.Position": {}, "transform3d.Attach": xyz(0, 0.9, STEPS), "transform3d.ToPlane": {}},
               flat((0, 0)), tag("her_door"), {"jobs.Workplace": {"reach": 0.6}}, while_on("she_turns_in")),
        entity("her_room", {"transform3d.Position": {}, "transform3d.Attach": xyz(0, 0.9, INSIDE)}, tag("her_room"))]}


def nights():
    """She goes into her cabin for the night, once it stands; before, and for the great fire, she stays outside."""
    alpha = "model3d.Model.opacity"
    return [
        flag("she_turns_in", "turns_in", "morning_comes"),
        entity(None, press("night_comes", "turns_in", 2), while_on("has_cabin_two", False, "has_beacon", True)),
        entity(None, press("night_comes", "turns_in", 2), while_on("basile_home", False, "house_over", True)),
        # The house stands: she leaves what she does, or her bed, and is with the others from then on.
        flag("house_over", "house_gathers"), entity(None, press("house_gathers", "she_goes_home")),
        entity(None, on("house_gathers", "maelle_model", alpha, 1)),
        # The last steps, up to the door, are hers alone.
        flag("she_enters", "she_is_at_door", "morning_comes"),
        entity(None, watch("her_door", "jobs.Workplace.working", "she_is_at_door", 1, once=False), while_on("she_turns_in")),
        # First right before the steps, for the way in between the rails is narrow; then straight in.
        # There, she climbs at once; should something keep her from it, she climbs from where she is.
        entity(None, press("she_is_at_door", "she_faces_it", 3)), flag("she_lines_up", "she_takes_aim", "she_climbs"),
        entity(None, press("she_faces_it", "she_takes_aim", 4)),
        entity(None, watch("maelle", "fps3d.WalkTo.arrived", "she_climbs", 1, once=False), while_on("she_lines_up")),
        entity(None, press("she_is_at_door", "she_waited", LINES_UP)), entity(None, press("she_waited", "she_climbs"), while_on("she_lines_up")),
        entity(None, press("she_climbs", "she_steps_in"), while_on("she_enters")),
        *[entity(None, on(action, "maelle_spot", axis, 0, **{"from": place, "from_field": axis}))
          for action, place in (("she_faces_it", "her_door"), ("she_steps_in", "her_room")) for axis in (X, Z)],
        *[entity(None, on(action, "maelle", f"fps3d.WalkTo.{field}", value)) for field, near, usual in (("stop", 0.1, 0.3), ("slack", 0, 0.5))
          for action, value in (("she_faces_it", near), ("she_steps_in", usual), ("morning_comes", usual))],
        # Who sleeps may bring the morning before she is in: she then stays out, and is seen.
        entity(None, press("she_steps_in", "she_may_fade", CLIMBS)), entity(None, press("she_may_fade", "she_fades"), while_on("she_enters")),
        entity(None, press("she_fades", "she_may_be_in", 40)), entity(None, press("she_may_be_in", "she_is_inside"), while_on("she_enters")),
        entity(None, press("morning_comes", "she_is_seen", 50)), entity(None, on("she_is_seen", "maelle_model", alpha, 1)),
        flag("she_is_in", "she_is_inside", "morning_comes"),
        entity(None, track("maelle_model", alpha, "she_fades", [(0, 1), (40, 0)])),
        entity(None, track("maelle_model", alpha, "morning_comes", [(0, 0), (40, 1)]), while_on("she_is_in")),
    ]


def everything(start, at, home):
    built = [("beacon", 4.2), ("house", 6.2)]      # (what may be built several times: story.families)
    return [
        *board(solids(start, at)), *rounds(home), *gestures(), *props(), *asked(), *fish_rests(), *brought(), *nights(),
        *[one for name, side in built for one in stands_there(name, side)],
    ]
