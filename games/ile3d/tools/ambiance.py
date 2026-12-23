"""What makes the island of games/ile3d alive, next to its nature (make_island.py): the hours of
its day, the wind, the fire, the fireflies, and what is heard from where. Entities only, placed
from the points make_island.py gives.
"""

from __future__ import annotations

import json
import shutil
import struct
import sys
from pathlib import Path

GAME = Path(__file__).resolve().parent.parent

# Taken from the island's own (games/ilot/tools/make_sounds.py), whose levels are already right
# together at volume 1.
SOUNDS = ["surf", "leaves", "crickets", "fire"]

DAY = 14400  # ticks in a day: four minutes
START = 6.3  # the hour the player wakes up at

# The hours: sky (top, horizon, under it: near the top, so that no edge shows from above), light
# (colour, intensity, yaw, elevation), what the sky and the ground give to the shade, how far one
# sees. The sun rises over the sea, to the east (yaw -90), and sets over it too, past the point to
# the north: behind the hill it would leave the beach in the shade from four o'clock. Between two
# lines at the same hour it gives way to the moon, both dark by then; the moon stays low over the sea,
# where it lays its light. They are set for the film image
# (FILM): the sand of noon stays short of white, and the night is light enough to build by.
HOURS = [
    ("night_end", 4.2, 0x101A40, 0x34487C, 0x18244E, 0x90B0FF, 0.95, -62, 19, 0x5468A6, 0x343E66, 460),
    ("moonset", 5.0, 0x262E68, 0x7E648A, 0x2E3868, 0x90B0FF, 0.0, -70, 12, 0x7074A0, 0x48465E, 480),
    ("first_light", 5.0, 0x262E68, 0x7E648A, 0x2E3868, 0xFF9678, 0.0, -100, 2, 0x7074A0, 0x48465E, 480),
    ("dawn", 6.3, 0x4C74B4, 0xF4A69C, 0x6480AE, 0xFFB08C, 1.4, -98, 11, 0x8C88B0, 0x6E5858, 800),
    ("sunrise", 7.4, 0x4A84C8, 0xF6CDB0, 0x6E9AC4, 0xFFD0A4, 1.35, -90, 21, 0x8490B0, 0x6A5E56, 900),
    ("morning", 8.8, 0x3E86D0, 0xD4E6EC, 0x6C9CC8, 0xFFE4C0, 1.05, -78, 38, 0x788EAC, 0x645B50, 1000),
    ("noon", 12.5, 0x2F7ACE, 0xB4DCEE, 0x5490C4, 0xFFF0D4, 0.85, -48, 64, 0x728AA8, 0x625C50, 1100),
    ("golden", 16.8, 0x4A78BC, 0xFFD69A, 0x7088AC, 0xFFC478, 1.4, -32, 24, 0x827C9A, 0x6A564A, 900),
    ("sunset", 19.0, 0x38559C, 0xFA9A78, 0x52649A, 0xFF9058, 1.5, -24, 7, 0x7E7298, 0x5E484C, 700),
    ("dusk", 20.2, 0x202C6A, 0x8A6288, 0x2C366C, 0xFF7850, 0.0, -22, 1, 0x6E70A0, 0x444058, 500),
    ("moonrise", 20.2, 0x202C6A, 0x8A6288, 0x2C366C, 0x90B0FF, 0.0, -40, 12, 0x6E70A0, 0x444058, 500),
    ("night", 21.8, 0x101A40, 0x34487C, 0x18244E, 0x90B0FF, 0.95, -46, 21, 0x5468A6, 0x343E66, 460),
]
# The clouds take no light of their own accord: their colour at each hour.
CLOUD = {"night_end": 0x263258, "moonset": 0x5A4A74, "first_light": 0x5A4A74, "dawn": 0xFFB6A4, "sunrise": 0xFFDCC4,
         "morning": 0xFAF4EC, "noon": 0xF6F6F4, "golden": 0xFFDCAE, "sunset": 0xFF9E80, "dusk": 0x6E4E78,
         "moonrise": 0x6E4E78, "night": 0x263258}
CLOUDS = 0.45
MOON = 0.24  # how bright its disc is, for 1 of the sun's
FILM = {"film": True, "exposure": 0.8, "bloom": 0.35, "vignette": 0.3, "grain": 0.02, "saturation": 1.08,
        "contrast": 1.05, "gain_red": 1.03, "gain_blue": 0.96}
HAZE = 90  # metres before the haze begins


def rgb(colour, prefix=""):
    return {f"{prefix}red": colour >> 16, f"{prefix}green": colour >> 8 & 255, f"{prefix}blue": colour & 255}


def entity(name, **components):
    return {"name": name, "components": {k.replace("__", "."): v for k, v in components.items()}}


def spot(name, at, height, **components):
    """Something that hangs over the ground at `at` (x, z)."""
    return entity(name, transform3d__Position={"x": round(at[0], 2), "z": round(at[1], 2)},
                  terrain3d__OnGround={"offset": height}, **components)


def sky(now=START, **more):
    """The light of the island at every hour, starting at the hour `now`: sky, clouds, sun, shadows, haze and
    film. Every game set on the island takes it as it is, and moves blend.Blend.now of "world" (`more`: the
    components that do). It comes first in the scene: only the oldest sky and sun count, and the hours have theirs."""
    return [
        entity("world", tag__Tag={"tag": "day"}, blend__Blend={"length": 24, "now": now},
               light3d__Sky={"below": True, "clouds": CLOUDS}, light3d__Sun={"disc": 1, "shadows": True},
               light3d__Fog={"start": HAZE, "sky": True}, postfx__Effects=dict(FILM), **more),
        *hours(),
    ]


def passing():
    """The hours go by on their own: a day in DAY ticks."""
    return entity("hours", tween2d__Track={"onto": "day", "field": "blend.Blend.now", "smooth": False, "keys": 2,
                                           "t0": 0, "v0": START, "t1": DAY, "v1": START + 24, "loop": True})


def key(of, name, hour, **state):
    return entity(f"{of}_{name}", blend__Key={"of": of, "at": hour}, **state)


def hours():
    return [key("day", name, hour,
                light3d__Sky={"below": True, "clouds": CLOUDS, **rgb(CLOUD[name], "cloud_"), **rgb(top, "top_"),
                              **rgb(horizon, "horizon_"), **rgb(under, "bottom_")},
                light3d__Sun={"yaw": yaw, "elevation": up, "intensity": loud, "shadows": True,
                              "disc": MOON if sun == 0x90B0FF else 1, **rgb(sun), **rgb(shade, "ambient_"),
                              **rgb(ground, "ground_")},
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


def blaze(wide, tall):
    """A wood fire: flames over a hearth `wide` metres across, about `tall` metres high, as {part: (metres above the
    ground, its particles3d.Emitter)}. Orange tongues that lean together and thin out, a brighter heart inside them,
    embers, and a smoke one sees through."""
    life = 0.55 + 0.16 * tall
    rise = tall / life

    def part(height, first, last, **fields):
        return height, {**rgb(first), **rgb(last, "end_"), **fields}

    # (The wind hardly moves the flames: they stay over their wood; the smoke and the sparks tell where it blows.)
    flame = {"shape": 5, "spin": 160, "appear": 0.25, "vanish": 0.75, "wind": 0.1, "reach": 250, "vary": 0.12}
    return {
        "flames": part(0.12 * tall, 0xFF8A22, 0xD02A08, **flame, rate=round(46 / life), lifetime=round(life, 2),
                       lifetime_spread=round(0.3 * life, 2), speed=round(0.75 * rise, 2),
                       speed_spread=round(0.2 * rise, 2), spread=14, area_x=wide, area_z=wide, gather=0.75,
                       size=round(0.4 * tall, 2), end_size=round(0.13 * tall, 2), size_spread=0.4,
                       stretch=round(0.1 * life, 3), opacity=0.8, opacity_end=0.15, glow=1.7, glow_end=1.1),
        "flames_heart": part(0.1 * tall, 0xFFD66A, 0xFF8A20, **flame, rate=round(16 / life),
                      lifetime=round(0.7 * life, 2), lifetime_spread=round(0.2 * life, 2), speed=round(0.55 * rise, 2),
                      speed_spread=round(0.15 * rise, 2), spread=8, area_x=round(0.55 * wide, 2),
                      area_z=round(0.55 * wide, 2), gather=1.6, size=round(0.26 * tall, 2),
                      end_size=round(0.1 * tall, 2), stretch=round(0.08 * life, 3), opacity=0.95, opacity_end=0.3,
                      glow=2.6, glow_end=1.6),
        "sparks": part(0.4 * tall, 0xFFD678, 0xD6360A, rate=round(5 + 6 * tall), lifetime=round(1.4 + 0.5 * tall, 2),
                       lifetime_spread=0.8, speed=round(1.1 + 0.6 * tall, 2), speed_spread=0.7, spread=34,
                       area_x=round(0.5 * wide, 2), area_z=round(0.5 * wide, 2), size=0.026, end_size=0.012,
                       stretch=0.02, glow=2.2, glow_end=1, wind=0.9, wander=4, reach=90),
        "smoke": part(0.95 * tall, 0x7A7070, 0xA8A0A2, shape=4, rate=20, lifetime=round(3.6 + 0.7 * tall, 2),
                      lifetime_spread=1, speed=round(0.8 + 0.3 * tall, 2), speed_spread=0.2, spread=10,
                      area_x=round(0.3 * wide, 2), area_z=round(0.3 * wide, 2), size=round(0.45 * wide, 2),
                      end_size=round(1.0 + 1.1 * wide, 2), size_spread=0.35, appear=0.2, vanish=0.2, opacity=0.13,
                      opacity_end=0.0, wind=0.45, wander=0.2, vary=0.06, max=160, reach=250),
    }


def fire(at):
    """The hearth's fire, and a light that reaches further at night."""
    follows, keys = by_the_hour("fire_light", lambda night: {
        "light3d__PointLight": {"radius": 9 + 4 * night, "intensity": 1.0 + 2.0 * night}})
    return [
        *[spot(name, at, round(height, 2), particles3d__Emitter=fields)
          for name, (height, fields) in blaze(0.55, 1.3).items()],
        spot("fire_light", at, 1.0, light3d__PointLight={**rgb(0xFF9444), "flicker": 0.25}, **follows), *keys,
    ]


def indoors(tag, radius=6.0):
    """The daylight that finds its way into a closed room, which the shadows leave almost black: what a light hung in
    the middle of the room wears, and the keys of its hours, for the scene. By night, a little of the moon."""
    return by_the_hour(tag, lambda night: {"light3d__PointLight": {
        **rgb(0x90B0FF if night else 0xFFECD0), "radius": radius, "intensity": 1.0 if night else 1.8}})


def fireflies(at):
    follows, keys = by_the_hour("fireflies", lambda night: {"particles3d__Emitter": {"rate": 9 * night}})
    return [spot("fireflies", at, 1.2, particles3d__Emitter={
        **rgb(0xCEFF78), **rgb(0xCEFF78, "end_"), "lifetime": 7, "lifetime_spread": 2, "speed": 0.15,
        "speed_spread": 0.1, "spread": 360, "area_x": 9, "area_y": 1.6, "area_z": 26, "size": 0.05,
        "end_size": 0.05, "glow": 1, "glow_end": 1, "blink": 0.35, "wander": 0.6, "max": 80, "reach": 60},
        **follows), *keys]


def heard(at_fire, shore, jungle):
    """The sea along its shore, the leaves and the insects of the jungle, the fire: each fades into
    the next as the player walks. The jungle carries as far as the camp."""
    follows, keys = by_the_hour("crickets", lambda night: {
        "sound__Loop": {"sound": "crickets", "volume": night}})

    def loop(name, at, volume, source, **more):
        return spot("heard_" + name, at, 0.5, sound__Loop={"sound": name, "volume": volume, "fade": 1.5},
                    sound3d__Source=source, **more)

    return [
        loop("surf", shore, 1.0, {"full": 3, "reach": 60, "half_x": 12, "half_z": 120, "width": 0.6}),
        loop("leaves", jungle, 1.0, {"full": 2, "reach": 70, "falloff": 1, "half_x": 40, "half_y": 8,
                                      "half_z": 120, "width": 0.6}),
        loop("crickets", jungle, 0.0, {"full": 2, "reach": 70, "falloff": 1, "half_x": 40, "half_y": 8,
                                       "half_z": 120, "width": 0.8}, **follows),
        *keys,
        loop("fire", at_fire, 1.0, {"full": 1.5, "reach": 18}),
    ]


def ambiance(at_fire, shore, jungle):
    """Everything but sky(): at_fire is the hearth, shore a point of the water's edge before the
    camp, jungle one well inside the trees behind it."""
    return [
        # The breeze comes from the sea.
        entity("wind", wind3d__Wind={"yaw": 80, "speed": 0.6, "gust": 1.4, "gust_period": 8}),
        passing(), *fire(at_fire), *fireflies((jungle[0] + 44, jungle[1])),
        *heard(at_fire, (shore[0] + 12, shore[1]), jungle),
        entity("limit", particles3d__Budget={"max": 400}),
    ]


def burning(path, gone=("eteint", "flammes")):
    """Empties the nodes of a fire's model that a burning fire does not show: its cold ashes, and its
    still flames, which the particles of blaze() replace. A fire one lights keeps its ashes: gone=("flammes",)."""
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    scene = json.loads(data[20:20 + size])
    for node in scene["nodes"]:
        if node.get("name") in gone:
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


def strays(path):
    """What in the light of a scene is not that of sky(): one line for each component that differs."""
    lines = Path(path).read_text(encoding="utf-8").split("\n")
    scene = json.loads("\n".join(line for line in lines if not line.lstrip().startswith("//")))
    found = {one.get("name"): one["components"] for one in scene["entities"] if "components" in one}
    light = ("light3d.Sky", "light3d.Sun", "light3d.Fog", "postfx.Effects", "blend.Key")
    ours = {one["name"]: one["components"] for one in sky()}
    lines = [f"{name}: {part}" for name, parts in ours.items() for part in light
             if parts.get(part) != found.get(name, {}).get(part)]
    more = [name for name, parts in found.items() if name not in ours
            and (set(light[:4]) & set(parts) or parts.get("blend.Key", {}).get("of") == "day")]
    return lines + [f"{name}: not one of sky()" for name in more]


if __name__ == "__main__":
    # With scenes: says what in their light is not ours. Without: writes the sounds.
    for scene_path in sys.argv[1:]:
        print(scene_path, *(strays(scene_path) or ["the light of sky(), to the number"]), sep="\n  ")
    if len(sys.argv) == 1:
        make_sounds()
    sys.exit(any(strays(scene_path) for scene_path in sys.argv[1:]))
