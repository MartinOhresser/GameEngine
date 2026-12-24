"""The top of the hill of games/ilot: a trail one guesses, worn by whatever grazes up there, from the spring to a bare rock
from which the whole island is seen, and a smoke in the north. It is never asked for: nothing on the screen speaks of it,
and what is thought there (words_home.py) is thought once.

Flag: summit_seen, on for good once the player has been up there; it is kept with the play."""

import math

import water
from kit import entity, press, rgb, xyz
from pieces import flag, on_ground

TOP = (-42.0, -21.0)                # the highest ground of the island, 59 metres over the sea
# From just under the spring, by the ground that climbs the least: around the south of the hill, then up its long back.
TRAIL = [(-8.0, 35.0), (-14.0, 39.5), (-21.5, 41.6), (-28.0, 43.3), (-35.0, 44.8), (-42.0, 46.6), (-50.0, 47.0),
         (-57.0, 46.0), (-61.5, 42.5), (-60.0, 36.0), (-57.0, 27.0), (-53.0, 18.5), (-49.0, 10.0), (-46.0, 2.0), (-43.8, -6.0), (-42.5, -14.0)]
KNOLL = 5.0                         # how much higher the top is made, metres
BROW = [((-26.0, -12.0), 15), ((-24.0, 2.0), 12), ((-20.0, -24.0), 12)]
TREES = ("forest", "forest_steep", "hill_palms", "hill_palms_steep")
# What one walks to, then a few smaller ones: where, model, scale, yaw. The first stops who walks.
ROCKS = [((-45.2, -22.6), "rocher_grand_a", 1.5, 60), ((-46.6, -20.6), "rocher_c", 1.5, 10),
         ((-43.6, -24.6), "rocher_b", 1.2, 200), ((-37.6, -17.6), "rocher_d", 1.1, 90)]
SMOKE = (-130.0, -330.0)            # out at sea, beyond the reef, where the hill hides it from the bay
WORN = 0x9EB8BB                     # what the colours of the earth are multiplied by: dull, not orange, next to the grass
EARTH = ("chemin_a", "chemin_b", "chemin_c")


def along(points, step):
    """Points every `step` metres along a line, each with the way it goes there, degrees (x, z, yaw)."""
    made, left = [], 0.0
    for (ax, az), (bx, bz) in zip(points, points[1:]):
        length = math.hypot(bx - ax, bz - az)
        while left < length:
            made.append((ax + (bx - ax) * left / length, az + (bz - az) * left / length,
                         math.degrees(math.atan2(bx - ax, bz - az))))
            left += step
        left -= length
    return made


def trail():
    """Nothing tall grows on it, and the earth is bare here and there."""
    made = [entity(None, {"transform3d.Position": xyz(x, 0, z), "scatter3d.Clearing": {"radius": 2.4}})
            for x, z, _ in along([water.WAY[-1], *TRAIL, TOP], 2.4)]
    made += [entity(f"trail_{i + 1}", {"transform3d.Position": xyz(x, 0, z)}) for i, (x, z) in enumerate((*TRAIL, TOP))]
    for i, (x, z, yaw) in enumerate(along(TRAIL, 3.1)):
        if i % 5 == 3:              # it is lost for a while, then found again
            continue
        aside = 0.35 * math.sin(i * 2.4)
        made.append(entity(None, on_ground((x + aside, z - aside), -0.02, lean=1), {
            "transform3d.Rotation": {"yaw": round(yaw + 14 * math.sin(i * 1.7), 1)},
            "model3d.Model": {"model": EARTH[i % 3], "scale": round(0.8 + 0.2 * math.sin(i * 3.1), 2), **rgb(WORN)}}))
    return made


def top():
    """A bald knoll that looks over the trees, with a rock on it."""
    def bare(at, radius, *tall):
        return [entity(None, {"transform3d.Position": xyz(at[0], 0, at[1]), "scatter3d.Clearing": {
            "radius": radius, **({"scatter": one} if one else {})}}) for one in tall or [None]]

    rock = {"collision3d.Sphere": {"radius": 1.5}, "collision3d.Solid": {}}
    return [
        entity("knoll", {"transform3d.Position": xyz(TOP[0], 0, TOP[1]), "terrain3d.Shape": {
            "length_x": 30, "length_z": 34, "height": KNOLL, "flat": 0.12}}),
        *bare(TOP, 12), *bare(TOP, 19, *TREES),
        # Down the steep side, for the bay and the wreck to be seen from up there.
        *[one for at, radius in BROW for one in bare(at, radius, *TREES)],
        *[entity("summit_rock" if i == 0 else None, on_ground(at, -0.3 * scale, lean=0.3), {
            "transform3d.Rotation": {"yaw": yaw}, "model3d.Model": {"model": model, "scale": scale, **rgb(0xB4AAA2)}},
            rock if i == 0 else {}) for i, (at, model, scale, yaw) in enumerate(ROCKS)],
        entity("summit", on_ground(TOP, 1.0), {
            "collision3d.Sphere": {"radius": 5}, "collision3d.Sensor": {"action": "on_the_summit"}}),
        flag("summit_seen", "on_the_summit"),
        entity(None, press("on_the_summit", "summit_reached", 50)),
    ]


def smoke():
    """A grey thread over a few rocks lost at sea, too far for one to say who lit it."""
    x, z = SMOKE
    return [
        *[entity(None, {"transform3d.Position": xyz(x + dx, y, z + dz), "transform3d.Rotation": {"yaw": yaw},
                        "model3d.Model": {"model": model, "scale": scale, **rgb(0xB4AAA2)}})
          for dx, y, dz, yaw, model, scale in (
              (0, -1.5, 0, 20, "rocher_grand_b", 6), (-11, -1.2, 4, 130, "rocher_grand_c", 4.5),
              (9, -1, -3, 250, "rocher_grand_a", 3))],
        entity(None, {"transform3d.Position": xyz(x, 7.6, z), "mesh3d.Sphere": {"radius": 1.5},     # its fire, at night
                      "mesh3d.Material": {**rgb(0xFF9A48), "glow": 14}}),
        entity("smoke_north", {"transform3d.Position": xyz(x, 7.5, z), "particles3d.Emitter": {
            "rate": 2.6, "lifetime": 26, "lifetime_spread": 4, "speed": 2.6, "speed_spread": 0.4, "spread": 6, "wind": 0.04,
            "size": 3, "end_size": 15, "size_spread": 0.35, "appear": 0.04, "vanish": 0.55, "shape": 4, "opacity": 0.9,
            "opacity_end": 0.35, **rgb(0x3A3638), **rgb(0x7C7674, "end_"), "max": 90}})]


def everything():
    return [*trail(), *top(), *smoke()]
