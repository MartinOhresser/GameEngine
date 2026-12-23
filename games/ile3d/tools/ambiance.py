"""What makes the island of games/ile3d alive, next to its nature (make_island.py): the hours of
its day, the wind, the fire, the fireflies, and what is heard from where. Entities only, placed
from the points make_island.py gives.
"""

from __future__ import annotations

import json
import shutil
import struct
from pathlib import Path

GAME = Path(__file__).resolve().parent.parent

# Taken from the island's own (games/ilot/tools/make_sounds.py), whose levels are already right
# together at volume 1.
SOUNDS = ["surf", "leaves", "crickets", "fire"]

DAY = 14400  # ticks in a day: four minutes
START = 6.3  # the hour the player wakes up at

# The hours: sky (top, horizon, under it: near the top, so that no edge shows from above), light
# (colour, intensity, yaw, elevation), what the sky and the ground give to the shade, how far one
# sees. The sun rises over the sea, to the east (yaw -90), and sets behind the jungle; between two
# lines at the same hour it gives way to the moon, both dark by then.
HOURS = [
    ("night_end", 4.2, 0x080C22, 0x1E284C, 0x0C1230, 0x96B4FF, 0.5, 60, 34, 0x283054, 0x141624, 420),
    ("moonset", 5.0, 0x1A204E, 0x705470, 0x222850, 0x96B4FF, 0.0, 70, 24, 0x3C3A5A, 0x201E2A, 460),
    ("first_light", 5.0, 0x1A204E, 0x705470, 0x222850, 0xFF9678, 0.0, -84, 1, 0x3C3A5A, 0x201E2A, 460),
    ("dawn", 6.3, 0x5064A4, 0xFF968C, 0x5A6498, 0xFF9C78, 0.72, -68, 9, 0x6A5078, 0x502E32, 700),
    ("morning", 8.5, 0x5494D4, 0xD8E2E6, 0x6C9CC8, 0xFFE2BC, 0.72, -50, 32, 0x6A7690, 0x544C44, 900),
    ("noon", 12.5, 0x367CCE, 0xB0D6EA, 0x5490C4, 0xFFF4DC, 0.68, 10, 68, 0x62748C, 0x504C42, 1000),
    ("golden", 17.4, 0x5274B2, 0xFFD08E, 0x6A80A6, 0xFFBC68, 1.0, 66, 18, 0x74687A, 0x524034, 800),
    ("sunset", 19.0, 0x345096, 0xF89270, 0x4A5C90, 0xFF8A52, 0.85, 78, 5, 0x5C5274, 0x3E2E34, 640),
    ("dusk", 20.2, 0x162052, 0x7A5476, 0x202858, 0xFF7850, 0.0, 84, 1, 0x38385C, 0x201E2A, 480),
    ("moonrise", 20.2, 0x162052, 0x7A5476, 0x202858, 0x96B4FF, 0.0, -60, 24, 0x38385C, 0x201E2A, 480),
    ("night", 21.8, 0x080C22, 0x1E284C, 0x0C1230, 0x96B4FF, 0.5, -46, 34, 0x283054, 0x141624, 420),
]
HAZE = 90  # metres before the haze begins


def rgb(colour, prefix=""):
    return {f"{prefix}red": colour >> 16, f"{prefix}green": colour >> 8 & 255, f"{prefix}blue": colour & 255}


def entity(name, **components):
    return {"name": name, "components": {k.replace("__", "."): v for k, v in components.items()}}


def spot(name, at, height, **components):
    """Something that hangs over the ground at `at` (x, z)."""
    return entity(name, transform3d__Position={"x": round(at[0], 2), "z": round(at[1], 2)},
                  terrain3d__OnGround={"offset": height}, **components)


def world():
    """The sky, the sun and the haze, that follow the hour. It comes first in the scene: only the
    oldest sky and sun count, and the hours have theirs."""
    return [
        entity("world", tag__Tag={"tag": "day"}, blend__Blend={"length": 24, "now": START},
               light3d__Sky={"below": True}, light3d__Sun={}, light3d__Fog={"start": HAZE, "sky": True}),
        entity("hours", tween2d__Track={"onto": "day", "field": "blend.Blend.now", "smooth": False, "keys": 2,
                                        "t0": 0, "v0": START, "t1": DAY, "v1": START + 24, "loop": True}),
    ]


def key(of, name, hour, **state):
    return entity(f"{of}_{name}", blend__Key={"of": of, "at": hour}, **state)


def hours():
    return [key("day", name, hour,
                light3d__Sky={"below": True, **rgb(top, "top_"), **rgb(horizon, "horizon_"),
                              **rgb(under, "bottom_")},
                light3d__Sun={"yaw": yaw, "elevation": up, "intensity": loud, **rgb(sun),
                              **rgb(shade, "ambient_"), **rgb(ground, "ground_")},
                light3d__Fog={"start": HAZE, "end": far, "sky": True})
            for name, hour, top, horizon, under, sun, loud, yaw, up, shade, ground, far in HOURS]


def by_the_hour(tag, state):
    """The components that make an entity follow the hour, and its keys: state(0) by day, state(1)
    by night."""
    follows = {"tag__Tag": {"tag": tag},
               "blend__Blend": {"source": "day", "field": "blend.Blend.now", "length": 24}}
    asleep = {"transform2d__Disabled": {}, "transform2d__Hidden": {}}
    return follows, [key(tag, name, hour, **state(night), **asleep)
                     for name, hour, night in (("rests", 6.0, 0), ("wanes", 18.0, 0), ("wakes", 20.5, 1),
                                               ("lasts", 4.5, 1))]


def fire(at):
    """Flames, sparks, a thin smoke, and a light that reaches further at night."""
    follows, keys = by_the_hour("fire_light", lambda night: {
        "light3d__PointLight": {"radius": 9 + 4 * night, "intensity": 0.9 + 1.3 * night}})

    def lets_out(name, height, first, last, **fields):
        return spot(name, at, height, particles3d__Emitter={**rgb(first), **rgb(last, "end_"), **fields})

    return [
        lets_out("flames", 0.2, 0xFFBE54, 0xDE3A0E, rate=50, lifetime=0.6, lifetime_spread=0.2, speed=1.5,
                 speed_spread=0.5, spread=16, area_x=0.35, area_z=0.35, size=0.13, end_size=0.03, appear=0.2,
                 vanish=0.8, stretch=0.2, glow=1, glow_end=1, wind=0.8, vary=0.15, reach=140),
        lets_out("sparks", 0.4, 0xFFD678, 0xD6360A, rate=7, lifetime=1.8, lifetime_spread=0.8, speed=1.7,
                 speed_spread=0.7, spread=34, size=0.026, end_size=0.012, stretch=0.02, glow=1, glow_end=0.8,
                 wind=0.9, wander=4, reach=70),
        lets_out("smoke", 1.0, 0x8E8688, 0xB4ACAE, shape=4, rate=20, lifetime=3.2, lifetime_spread=1, speed=0.9,
                 speed_spread=0.15, spread=7, area_x=0.06, area_z=0.06, size=0.05, end_size=0.2, size_spread=0.4,
                 appear=0.3, vanish=0.6, wind=0.45, wander=0.15, vary=0.05, stretch=0.32, max=80, reach=250),
        spot("fire_light", at, 1.0, light3d__PointLight={**rgb(0xFF8A3A), "flicker": 0.25}, **follows), *keys,
    ]


def fireflies(at):
    follows, keys = by_the_hour("fireflies", lambda night: {"particles3d__Emitter": {"rate": 9 * night}})
    return [spot("fireflies", at, 1.2, particles3d__Emitter={
        **rgb(0xCEFF78), **rgb(0xCEFF78, "end_"), "lifetime": 7, "lifetime_spread": 2, "speed": 0.15,
        "speed_spread": 0.1, "spread": 360, "area_x": 9, "area_y": 1.6, "area_z": 26, "size": 0.05,
        "end_size": 0.05, "glow": 1, "glow_end": 1, "blink": 0.35, "wander": 0.6, "max": 80, "reach": 60},
        **follows), *keys]


def heard(at_fire, shore, jungle):
    """The sea along its shore, the leaves and the insects of the jungle, the fire: each fades into
    the next as the player walks."""
    follows, keys = by_the_hour("crickets", lambda night: {
        "sound__Loop": {"sound": "crickets", "volume": night}})

    def loop(name, at, volume, source, **more):
        return spot("heard_" + name, at, 0.5, sound__Loop={"sound": name, "volume": volume, "fade": 1.5},
                    sound3d__Source=source, **more)

    return [
        loop("surf", shore, 1.0, {"full": 3, "reach": 60, "half_x": 12, "half_z": 120, "width": 0.6}),
        loop("leaves", jungle, 1.0, {"full": 2, "reach": 45, "half_x": 40, "half_y": 8, "half_z": 120,
                                      "width": 0.6}),
        loop("crickets", jungle, 0.0, {"full": 2, "reach": 35, "half_x": 40, "half_y": 8, "half_z": 120,
                                       "width": 0.8}, **follows),
        *keys,
        loop("fire", at_fire, 1.0, {"full": 1.5, "reach": 18}),
    ]


def ambiance(at_fire, shore, jungle):
    """Everything but world(): at_fire is the hearth, shore a point of the water's edge before the
    camp, jungle one well inside the trees behind it."""
    return [
        # The breeze comes from the sea.
        entity("wind", wind3d__Wind={"yaw": 80, "speed": 0.6, "gust": 1.4, "gust_period": 8}),
        *hours(), *fire(at_fire), *fireflies((jungle[0] + 44, jungle[1])),
        *heard(at_fire, (shore[0] + 12, shore[1]), jungle),
        entity("limit", particles3d__Budget={"max": 400}),
    ]


def burning(path):
    """Empties the nodes of the hearth's model that a burning fire does not show: its cold ashes,
    and its still flames, which the particles replace."""
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    scene = json.loads(data[20:20 + size])
    for node in scene["nodes"]:
        if node.get("name") in ("eteint", "flammes"):
            node.pop("mesh", None)
    text = json.dumps(scene, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    rest = data[20 + size:]
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(rest))
                     + struct.pack("<I4s", len(text), b"JSON") + text + rest)


def make_sounds():
    for name in SOUNDS:
        shutil.copyfile(GAME.parent / "ilot" / "sounds" / f"{name}.wav",
                        GAME / "sounds" / f"{name}.wav")


if __name__ == "__main__":
    make_sounds()
