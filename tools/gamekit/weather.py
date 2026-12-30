"""The rain that comes at night, and what it does to the light, to the wind and to the ears.

    scene += [*rules(4500, [("roof_built", "may_rain")]), *front(DAYS.night, wind="wind"), *seen(), *thunder("storm_due", "storm_over"),
              *lightning([((150, -70), 95, 2, 0.9)])]

"weather" is a number from 0 to 1: the rain that falls. "front", slower, is all that comes with it, the sky, the wind and the sea, which
begin before the first drop and calm down after the last. The rain falls every night while rain_due is on; rain_comes and rain_stops bring
it at any time. It raises rain_falls (it is there), rain_spent (it has lasted), and turns raining on. It needs the sky of skies.py,
its hours named (named), and the nights of days.py. Made of rules, tween2d, bind, particles3d, sound, camera3d."""

import math
import random

from . import skies
from .entities import VALUE, bind, entity, flag, loop, on, once, press, rgb, tag, track, watch, while_on, xyz

TOWARD, VOLUME = "tween2d.Settle.toward", "sound.Loop.volume"
GATHERS = 0.9                   # hours before the night: the sky darkens, the wind gets up
SLOW = 0.0025                   # how fast, the share of the way each tick
SKY = {                         # hour: what the rain leaves of its light (sun, disc), its clouds, its horizon
    "golden": (0.25, 0, 0x6A7078, 0x8E9498), "sunset": (0.2, 0, 0x565C68, 0x7A7E88), "dusk": (0, 0, 0x343A4C, 0x474D62),
    "moonrise": (0, 0, 0x343A4C, 0x474D62), "night": (0.45, 0, 0x1C2436, 0x263150), "night_end": (0.45, 0, 0x1C2436, 0x263150)}
RGB = (("red", 16), ("green", 8), ("blue", 0))
FAR = 210                       # metres one sees through the rain


# ----------------------------------------------------------------------------------------- when it falls
def rules(lasts, turns, *due, storm=None):
    """When it rains, and for how many ticks. turns: [(action, "may_rain" or "stays_dry")], from what on it rains at night, and from what on
    it does no more; due: entities of the game's own that say so. storm: (flag, over, calms): while this flag is on the rain does not stop by itself; it does
    some time after the action `over`, which raises `calms`."""
    raging, over, calms = storm or (None, None, None)
    return [
        entity("weather", tag("weather"), {"rules.Number": {}, "tween2d.Settle": {"field": VALUE, "toward": 0, "rate": 0.008}}),
        entity(None, on("rain_comes", "weather", TOWARD, 1)), entity(None, on("rain_stops", "weather", TOWARD, 0)),
        flag("rain_due", "may_rain", "stays_dry"), *[entity(None, press(start, end)) for start, end in turns],
        *due,
        entity(None, press("night_comes", "rain_nears", 200), while_on("rain_due")),
        entity(None, press("rain_nears", "rain_comes"), while_on("is_night")),       # (whoever is asleep by then has none)
        entity(None, press("rain_comes", "rain_falls", 200)), entity(None, press("rain_falls", "rain_spent", lasts)),
        *([flag("rain_is_spent", "rain_spent", "rain_comes"), entity(None, press("rain_spent", "rain_stops"), while_on(raging, True)),
           entity(None, press(over, calms, 600)), entity(None, press(calms, "rain_stops"), while_on("rain_is_spent"))] if storm else
          [entity(None, press("rain_spent", "rain_stops"))]),
    ]


# ------------------------------------------------------------------------------------ the sky, the wind
def follows(name, onto, target, calm, wild, source="front", low=0.0, high=1.0):
    """A number that goes from what it is in calm weather to what it is under the rain."""
    return entity(f"{name}_in_the_storm", bind(VALUE, target, source, onto, low=low, high=high, out_low=calm, out_high=wild))


def named(sky):
    """The hours of the sky, each by its name: the rain changes them (a Blend writes them on the sky)."""
    for one in sky:
        if one["name"] in {f"day_{name}" for name in SKY}:
            one["components"] |= tag(one["name"])
    return sky


def front(night, wind=None, sea=None, surf=None, sounds=True):
    """The sky darkens, one sees less far, and all that follows. night: the hour it comes, before which the front gathers. wind, sea: the tags
    of the wind3d.Wind and of the water3d.Water, from what is a breeze and a calm sea; surf: the loops of the waves, by calm and by rough
    weather. (Its sounds: wind, palms.)"""
    made = [
        entity("front", tag("front"), {"rules.Number": {}, "tween2d.Settle": {"field": VALUE, "toward": 0, "rate": SLOW}}),
        entity(None, watch("turn", VALUE, "front_nears", night - GATHERS, night, once=False)),
        entity(None, press("front_nears", "front_comes"), while_on("rain_due")),
        entity(None, press("rain_comes", "front_comes")), entity(None, on("front_comes", "front", TOWARD, 1)),
        entity(None, on("rain_stops", "front", TOWARD, 0)), entity(None, press("rests", "front_passes", 110)),
        entity(None, press("stays_dry", "front_passes"), while_on("raining", True)),
        entity(None, on("front_passes", "front", TOWARD, 0)),
        follows("clouds", "day", "light3d.Sky.clouds", skies.CLOUDS, 1), follows("mist", "day", "light3d.Fog.start", skies.HAZE, 12),
        *([follows("wind", wind, "wind3d.Wind.speed", 0.6, 2.6), follows("gusts", wind, "wind3d.Wind.gust", 1.4, 6)] if wind else []),
        *[follows(f"{name}_of_the_light", "day", f"postfx.Effects.{name}", dry, wet) for name, dry, wet in (
            ("tint_red", 255, 196), ("tint_green", 255, 214), ("tint_blue", 255, 232), ("saturation", skies.FILM["saturation"], 0.74))],
    ]
    if sea:
        made += [follows("swell", sea, "water3d.Water.swell", 0.35, 0.85), follows("ripple", sea, "water3d.Water.ripple", 0.5, 1),
                 follows("foam", sea, "water3d.Water.foam", 0.45, 1.0)]
    if surf:
        made += [follows("surf", surf[0], VOLUME, 1, 0.25), follows("breakers", surf[1], VOLUME, 0, 1, low=0.25)]
    if sounds:
        made += [loop("heard_wind", "wind", 0, 1.0), loop("heard_palms", "palms", 0, 1.0),
                 follows("wind_heard", "heard_wind", VOLUME, 0.25, 1.5), follows("palms_heard", "heard_palms", VOLUME, 0, 1.2, low=0.1)]
    return made + darkened()


def darkened():
    """What the front leaves of the light of each hour that it may meet (SKY)."""
    hours, made = {name: (sun, horizon, sees, light) for name, _, _, horizon, _, light, sun, _, _, _, _, sees in skies.HOURS}, []
    for name, (sun, disc, cloud, horizon) in SKY.items():
        key, (was, sky, sees, light) = f"day_{name}", hours[name]
        moon = name.startswith(("moon", "night"))
        slides = [("light3d.Fog.end", sees, FAR), *([("light3d.Sun.intensity", was, was * sun)] if was else []), ("light3d.Sun.disc", skies.MOON if moon else 1, disc)]
        for part, a, b in (("cloud", skies.CLOUD[name], cloud), ("horizon", sky, horizon)):
            slides += [(f"light3d.Sky.{part}_{colour}", a >> shift & 255, b >> shift & 255) for colour, shift in RGB]
        # (its glow behind the clouds would stay red)
        slides += [(f"light3d.Sun.{colour}", light >> shift & 255, 0x707888 >> shift & 255) for colour, shift in RGB if not moon]
        made += [follows(f"{key}_{field.rsplit('.', 1)[1]}", key, field, calm, wild) for field, calm, wild in slides]
    return made


# ------------------------------------------------------------------------------------ seen and heard
def seen(who="walker", sounds=True):
    """What falls around who looks, less under a roof (goes_in, goes_out_of); what it does to the ground, to the leaves, and what still
    drips. (Its sounds: rain, rain_roof, drips.)"""
    white = {**rgb(0xC4D4EC), **rgb(0xC4D4EC, "end_")}
    around = [entity(f"{what}_{axis}", bind(f"transform3d.Position.{axis}", f"transform3d.Position.{axis}", who, what, copy=True))
              for what in ("rain", "gale") for axis in "xyz"]
    outside = while_on("indoors", True)
    side = 4.5
    patter = []
    for i in range(9):
        name, off = f"patter_{i + 1}", {"x": side * (i % 3 - 1), "z": side * (i // 3 - 1)}
        patter += [
            entity(name, tag(name), {"transform3d.Position": {}, "terrain3d.OnGround": {"offset": 0.02}, "particles3d.Emitter": {
                "rate": 0, "lifetime": 0.2, "lifetime_spread": 0.05, "speed": 1.1, "speed_spread": 0.5, "spread": 110, "gravity": 9,
                "area_x": side, "area_z": side, "size": 0.022, "end_size": 0.012, "appear": 0.01, "vanish": 0.3, "shape": 0,
                "glow": 0.5, "glow_end": 0.4, "opacity": 0.7, "opacity_end": 0.4, "max": 60, **white}}, outside),
            follows(name, name, "particles3d.Emitter.rate", 0, 60, "weather", low=0.5),
            *[entity(f"{name}_{axis}", bind(f"transform3d.Position.{axis}", f"transform3d.Position.{axis}", who, name,
                                            low=-1000, high=1000, out_low=off[axis] - 1000, out_high=off[axis] + 1000)) for axis in "xz"]]
    return [
        flag("raining", "rain_falls", "rain_stops"), flag("indoors", "goes_in", "goes_out_of"),
        entity("rain", tag("rain"), {"transform3d.Position": {}, "particles3d.Emitter": {
            "rate": 0, "lifetime": 0.56, "lifetime_spread": 0.06, "speed": 14, "speed_spread": 2, "yaw": 80, "pitch": -80, "spread": 5,
            "wind": 0.6, "area_x": 18, "area_y": 3, "area_z": 18, "offset_y": 7, "size": 0.01, "end_size": 0.01, "size_spread": 0.3,
            "stretch": 0.05, "appear": 0.01, "vanish": 0.01, "shape": 2, "max": 1500, "opacity": 0.5, "opacity_end": 0.5,
            "glow": 0.5, "glow_end": 0.5, **white}}, outside),
        follows("drops", "rain", "particles3d.Emitter.rate", 0, 2400, "weather", low=0.5),
        # Leaves torn off, that cross the view.
        entity("gale", tag("gale"), {"transform3d.Position": {}, "particles3d.Emitter": {
            "rate": 0, "lifetime": 3, "speed": 5, "speed_spread": 2, "yaw": 80, "pitch": -4, "spread": 24, "wander": 5, "wind": 1.5, "gravity": 0.4,
            "area_x": 20, "area_y": 4, "area_z": 24, "offset_x": 9, "offset_y": 1.8, "size": 0.11, "end_size": 0.11, "size_spread": 0.5,
            "shape": 3, "spin": 420, "max": 40, **rgb(0x5E7A34), **rgb(0x86783C, "end_")}}, outside),
        follows("torn_leaves", "gale", "particles3d.Emitter.rate", 0, 9, low=0.5),
        *around, *patter,
        *(heard() if sounds else []),
    ]


def heard():
    return [
        *[loop(f"heard_rain_{where}", sound, 0, 0.6, while_on("indoors", where == "outside"))
          for where, sound in (("outside", "rain"), ("inside", "rain_roof"))],
        follows("noise_outside", "heard_rain_outside", VOLUME, 0, 1, "weather", low=0.4),
        follows("noise_inside", "heard_rain_inside", VOLUME, 0, 1, "weather", low=0.4),
        # Once it is over, the leaves drip for a while, and a far thunder goes away.
        flag("dripping", "rain_stops", "dripped"), entity(None, press("rain_stops", "dripped", 2400)),
        loop("heard_drips", "drips", 1, 4, while_on("dripping", False, "raining", True)),
    ]


def thunder(due, over):
    """Far away, as a storm comes (due: the flag that says so), and as it goes (over: the action)."""
    return [
        once("thunder_3", "front_nears_heard", 1, 0.5), once("thunder_3", "rolls_away", 1, 0.45, 0.9),
        entity(None, press("front_comes", "front_nears_heard", 700), while_on(due)), entity(None, press(over, "rolls_away", 900)),
    ]


def lightning(bolts):
    """Bolts far away, each on bolt_<n>: everything lights up, then the thunder comes, sooner from the nearer ones. bolts: where each
    falls and how long its thunder takes: ((x, z), ticks, thunder_<kind>, volume)."""
    made = [
        entity("flash", tag("flash"), {"rules.Number": {}},
               track(None, VALUE, "flashes", [(0, 0), (2, 1), (6, 0.25), (9, 0.85), (13, 0.3), (40, 0)], smooth=False)),
        entity("flash_lights", bind(VALUE, "postfx.Effects.exposure", "flash", "day", out_low=skies.FILM["exposure"], out_high=2.6)),
    ]
    for i, ((x, z), wait, kind, volume) in enumerate(bolts, 1):
        made += [entity(None, press(f"bolt_{i}", "flashes")), entity(None, press(f"bolt_{i}", f"thunders_{i}", wait)),
                 once(f"thunder_{kind}", f"thunders_{i}", 1, volume),
                 flag(f"bolt_falls_{i}", f"bolt_{i}", f"bolt_over_{i}"), entity(None, press(f"bolt_{i}", f"bolt_over_{i}", 24)),
                 entity(None, {"camera3d.Shake": {"action": f"thunders_{i}", "amount": 0.25 if kind == 1 else 0.1}})]
        dice, at, height = random.Random(i), (0.0, 0.0), 0.0
        while height < 95:
            tall = dice.uniform(6, 13)
            to = (at[0] + dice.uniform(-5, 5), at[1] + dice.uniform(-5, 5))
            for width, length, off in ((0.45, 1.0, None), *(((0.16, 0.8, dice.uniform(-60, 60)),) if dice.random() < 0.4 else ())):
                aside, deep = to[0] - at[0], to[1] - at[1]
                lean = math.degrees(math.atan2(math.hypot(aside, deep), tall))
                long = math.hypot(tall, aside, deep) * length * 1.04
                made.append(entity(None, {
                    "transform3d.Position": xyz(x + (at[0] + to[0]) / 2, height + tall / 2, z + (at[1] + to[1]) / 2),
                    "transform3d.Rotation": {"yaw": round(math.degrees(math.atan2(aside, deep)) + (off or 0), 1), "pitch": round(lean + abs(off or 0) / 2, 1)},
                    "mesh3d.Box": {"width": width, "height": round(long, 2), "depth": width},
                    "mesh3d.Material": {**rgb(0xE6EEFF), "glow": 9}, "transform2d.Hidden": {},
                    "bind.ShownWhen": {"source": VALUE, "from": "flash", "min": 0.5, "max": 2, "also": "toggle.Toggle.on",
                                       "also_from": f"bolt_falls_{i}", "also_min": 1, "also_max": 1}}))
            at, height = to, height + tall
    return made
