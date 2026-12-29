"""Someone who works at a post: they walk there, do the work where one sees them, and bring what comes of it to the common stock, again
and again until they are told something else; the post is closed at night, or when there is no room left.

    scene += board("yard", west=-10, north=-10, columns=20, rows=20, cells={1: open_cells})
    scene += post("kiln_post", "baker", "brick", many=2, seconds=8, at=(4, 3), grid="yard")
    scene += led_by("baker", grid="yard", at=(0, 0), trade="baker") + [{"name": "baker", "prefab": "baker"}]
    prefabs += [body("baker", "baker_model")]
    scene += moves("baker", rests="idle", walks="walk", works="knead", carries="carry")
    prefabs += [GOODS.stores(wears=lambda kind: (wanted((0, -3)),))]        # what is brought is wanted there

Who walks the board is not the one that is seen but their way (<name>_way): it finds the way and does the rounds, and they follow it on
their own feet (<name>_spot is where it is, fps3d.WalkTo), so that they climb, and stop against what is solid, like anyone. It waits for
them when they fall behind. The board is flat: its x is that of the world, its y the z of the world, in metres. Made of the modules nav2d,
jobs, production, grid2d, fps3d and collision3d. See docs/GAMEKIT.md."""

from .entities import VALUE, add, bind, entity, on, press, tag, xyz
from .stocks import FLAT

WORLD = ("transform3d.Position.x", "transform3d.Position.z")
SPEED = "nav2d.Walker.speed"


def flat(at):
    """Where something is on the board."""
    return {"transform2d.Position": {"x": at[0], "y": at[1]}}


# ------------------------------------------------------------------------------- where one walks
def regions(cells, cost, grid):
    """These cells (rows of True and False) as few rectangles, that cost so much to walk on."""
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
    return [{"nav2d.Region": {"grid": grid, "col": col, "row": first, "columns": wide, "rows": last - first, "cost": cost}}
            for col, wide, first, last in made]


def board(grid, west, north, columns, rows, cells):
    """The ground where they walk, in cells of a metre a side, the first one at (west, north). cells: {cost: rows of True and False}, those
    one walks on; nobody goes anywhere else."""
    return [
        entity(f"{grid}_board", flat((west + (columns - 1) / 2, north + (rows - 1) / 2)), {"grid2d.Grid": {
            "id": grid, "columns": columns, "rows": rows, "cell_width": 1, "cell_height": 1}}),
        entity(None, {"nav2d.Ground": {"grid": grid, "cost": 0}}),
        *[entity(None, one) for cost, own in cells.items() for one in regions(own, cost, grid)],
    ]


def stands_there(name, side, grid, planner="planner"):
    """What the player placed (<name>_placed, by the build3d.Builder tagged planner) is walked around until it is taken down
    (<name>_down): a square `side` metres wide, whichever way it is turned."""
    reach, under, placed, down = round(side / 2), f"under_{name}", f"{name}_placed", f"{name}_down"
    moves = [("Position.x", "x"), ("Position.y", "z")]
    return [
        entity(under, tag(under), flat((-500, -500)), {
            "grid2d.GridPos": {"grid": grid, "col": -90, "row": -90},
            "nav2d.Cost": {"cost": 0, "columns": 2 * reach + 1, "rows": 2 * reach + 1}}),
        *[entity(None, on(placed, under, f"transform2d.{field}", 0, **{"from": planner, "from_field": f"build3d.Builder.{own}"}))
          for field, own in moves],
        entity(None, press(placed, f"{under}_1", 1)), entity(None, press(placed, f"{under}_2", 2)),
        *[entity(None, add(f"{under}_1", under, f"transform2d.{field}", -reach)) for field, _ in moves],
        entity(None, on(f"{under}_2", under, "grid2d.GridPos.from_position", 1)),
        *[entity(None, on(down, under, f"transform2d.{field}", -500)) for field, _ in moves],
        entity(None, press(down, f"{under}_2", 1)),
    ]


# ------------------------------------------------------------------------------------ the work
def wanted(at):
    """What a stock wears when workers fill it: they bring there what it is a stock of."""
    return {**flat(at), "jobs.Demand": {}}


def post(name, trade, kind, many, seconds, at, *when, recipe=None):
    """A place of work: whoever has this trade makes `many` of a kind there, so many seconds each, then brings them to a stock that
    wants some (wanted). when: the components that say when it is open."""
    recipe = recipe or name
    return [
        entity(name, tag(name), flat(at), {
            "reserve.Reserve": {"kind": kind, "amount": 0, "max": many},
            "jobs.Workplace": {"trade": trade, "reach": 0.6, "bring": many, "priority": 1},
            "production.Producer": {"recipe": recipe, "drive": "jobs.Workplace.effort"}}, *when),
        entity(None, {"production.Recipe": {"recipe": recipe, "work": seconds}}),
        entity(None, {"production.Ingredient": {"recipe": recipe, "kind": kind, "amount": 1, "makes": True}}),
    ]


def way(name, grid, at, trade, speed=1.9, capacity=5):
    """Who does the rounds, that nobody sees."""
    return entity(name, tag(name), flat(at), {"nav2d.Walker": {"grid": grid, "speed": speed}, "jobs.Worker": {"trade": trade, "capacity": capacity}})


def spot(tall, ahead=1.5):
    """What the spot of a worker wears: it is on the ground, and notices them when they are close enough behind."""
    return {"terrain3d.OnGround": {"offset": tall / 2}, "collision3d.Sphere": {"radius": ahead}, "collision3d.Sensor": {}}


def leads(way, spot, *when):
    """The spot is where the way is."""
    return [entity(None, bind(flat_axis, axis, way, spot, copy=True, rests=True), *when) for flat_axis, axis in zip(FLAT, WORLD)]


def waits_for(way, spot, *when, creeps=0.35, hurries=1.9):
    """The way hardly goes on while nobody is close behind its spot, and goes ahead of them when they are."""
    return entity(None, bind("collision3d.Sensor.inside", SPEED, spot, way, out_low=creeps, out_high=hurries, rests=True), *when)


def led_by(name, grid, at, trade, tall=1.7, *when):
    """Both, for the simplest of workers: <name>_way does the rounds from there, <name>_spot is where it is; the one that is
    seen has a fps3d.WalkTo whose target is that spot."""
    way_of, spot_of = f"{name}_way", f"{name}_spot"
    return [way(way_of, grid, at, trade), entity(spot_of, tag(spot_of), {"transform3d.Position": {"x": at[0], "y": tall / 2, "z": at[1]}}, spot(tall)),
            *leads(way_of, spot_of, *when), waits_for(way_of, spot_of, *when)]


# ------------------------------------------------------------------------------------ who is seen
AT_WORK, DELIVERS = 2, 4        # jobs.Worker.state


def body(name, model, tall=1.7, pace=1.6, wide=0.3):
    """The prefab of the one that is seen: they walk to their spot (led_by), and their model, at their feet, turns to where they go."""
    return {"schema_version": 1, "name": name, "components": {
        **tag(name), "transform3d.Position": {}, "transform3d.Rotation": {}, "transform3d.Velocity": {},
        "collision3d.Capsule": {"radius": wide, "height": tall}, "collision3d.Contacts": {},
        "fps3d.Walk": {"speed": pace, "acceleration": 6, "braking": 9, "jump_height": 0}, "fps3d.WalkTo": {"target": f"{name}_spot", "stop": 0.3},
        "animation3d.Heading": {"turn": 260, "yaw": 180}}, "parts": [
        entity(f"{name}_seen", tag(f"{name}_seen"), {
            "transform3d.Position": {}, "transform3d.Attach": {**xyz(0, -tall / 2, 0), "yaw": 180}, "model3d.Model": {"model": model},
            "animation3d.Animator": {"set": name}, "rules.Number": {}})]}


def moves(name, rests, walks, works, carries, load=None, tool=None, hits=None):
    """What one sees them do, from what their way does: they stand, walk, work at their post, and carry what they bring. Each is an
    animation of the model; load, tool: what they carry and work with, (model, its socket on them, its own one or None); hits: raised
    each time the animation of the work comes to its moment."""
    def holding(what):
        return {"hold": what[0], "socket": what[1], **({"grip": what[2]} if what[2] else {})} if what else {}

    clip = lambda animation, **more: entity(None, {"animation3d.Clip": {"set": name, "animation": animation, "fade": 0.3, **more}})
    moving, does = "animation3d.Animator.moving", lambda state: {"field": VALUE, "min": state, "max": state}
    return [
        entity(None, bind("jobs.Worker.state", VALUE, f"{name}_way", f"{name}_seen", copy=True)),
        clip(rests), clip(walks, priority=1, field=moving, min=0.25),
        clip(works, priority=2, **does(AT_WORK), and_field=moving, and_max=0.25, **holding(tool), **({"action": hits} if hits else {})),
        clip(carries, priority=3, **does(DELIVERS), **holding(load)),
    ]
