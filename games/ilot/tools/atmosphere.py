"""What is heard and what moves in games/ilot, over what the story does: the ground under the feet, the birds, the
storm that gathers, breaks and clears, the spring and the pot, the wreck that comes apart, the works that go up.

The light of every hour is games/ile3d/tools/ambiance.py's; when it rains is days.py's (rain_comes, rain_falls,
rain_stops); how loud a sound is at volume 1 is make_sounds.py's.

For who adds something to the age:
    piece.site() calls works(): each stage of a site raises "<name>_up_<stage>", its dust and its sound, chosen from
    what the stage is made of (stones_set, leaves_laid, sail_flap, beam_set).
    ROOMS: the closed rooms, by the start of the tag of their air ("<name>_air"): it rains on their roof, one walks
    there on boards."""

import math
import random

import ambiance
from kit import bind, entity, on, press, rgb, tag, there_while, toggle, track, watch, while_on, xyz

VALUE, VOLUME = "rules.Number.value", "sound.Loop.volume"
Y = "transform3d.Position.y"
ROOMS = ("house",)     # (and every cabin: room)


def flag(name, turned_on, off=None, **more):
    return entity(name, tag(name), toggle(turned_on, off, **more))


def on_ground(at, height=0.0):
    return {"transform3d.Position": xyz(at[0], 0, at[1]), "terrain3d.OnGround": {"offset": height}}


def once(sound, action, many=1, volume=1.0, pitch=1.0, spread=0.05, *placed, name=None):
    """A sound when an action comes."""
    return entity(name, {"sound.Sound": {
        "sound": sound, "action": action, "volume": volume, **({"variants": many} if many > 1 else {}),
        **({"pitch": pitch} if pitch != 1 else {}), **({"pitch_spread": spread} if spread else {})}}, *placed)


def loop(name, sound, volume=1.0, fade=1.5, *more):
    return entity(name, tag(name), {"sound.Loop": {"sound": sound, "volume": volume, "fade": fade}}, *more)


def again(sound, every, many=1, volume=1.0, first=1.0, pitch=1.0, spread=0.06, **more):
    """A sound that comes again and again while its own volume is not nothing."""
    return {"sound.Repeat": {"sound": sound, "variants": many, "field": "sound.Repeat.volume", "low": 0.02, "every": every,
                             "first": first, "volume": volume, "pitch": pitch, "pitch_spread": spread, **more}}


def from_there(full, reach, **more):
    return {"sound3d.Source": {"full": full, "reach": reach, **more}}


# ----------------------------------------------------------------------------------- under the feet
WADES, GRASS = 0.8, 4.3     # how high the middle of the walker is as they step into the water, and onto the grass


def steps():
    """Sand, grass, water or boards: each foot sounds as what it lands on."""
    def foot(sound, volume, *when):
        return entity(f"footsteps_{sound}", {"sound.OnChange": {
            "sound": f"step_{sound}_1", "variants": 5, "source": "walker", "volume": volume, "field": "fps3d.Walk.stride",
            "every": 2.1, "at": 1.05, "pitch_spread": 0.06}}, while_on(*when))

    def between(name, enters, leaves, low, high, slack):
        return [flag(name, enters, leaves), entity(None, watch("walker", Y, enters, low, high, once=False)),
                *[entity(None, watch("walker", Y, leaves, *out, once=False)) for out in (
                    [(high + slack, 1e6)] if low < -100 else [(-1e6, low - slack)])]]

    return [
        *between("wades", "steps_in", "steps_out", -1e6, WADES, 0.06), *between("on_grass", "to_grass", "off_grass", GRASS, 1e6, 0.2),
        flag("on_sand", "to_sand", "off_sand", on=True),
        *[entity(None, press(start, end)) for start, end in (
            ("steps_in", "off_sand"), ("steps_out", "to_sand"), ("to_grass", "off_sand"), ("off_grass", "to_sand"))],
        *[one for name in ROOMS for one in room(name)],
        foot("sand", 0.8, "on_sand", False, "indoors", True), foot("grass", 0.9, "on_grass", False, "indoors", True),
        foot("water", 0.8, "wades"), foot("wood", 0.8, "indoors"),
        # Whoever wades leaves rings on the water.
        entity("wading", tag("wading"), {"transform3d.Position": {}, "water3d.Wake": {
            "width": 0.9, "step": 0.5, "life": 1.8, "grow": 0.5, "strength": 0.6, "full_speed": 1.5, "offset_y": -0.9, "touch": 0.4}},
            while_on("wades", False, "rowing", True)),
        *[entity(f"wading_{axis}", bind(f"transform3d.Position.{axis}", f"transform3d.Position.{axis}", "walker", "wading", copy=True))
          for axis in "xyz"],
        *[once("step_water_1", action, 5, 1.0) for action in ("ashore", "steps_in")],
    ]


def room(name):
    """What tells that one walks indoors there."""
    return [entity(None, watch(f"{name}_air", "collision3d.Sensor.inside", action, low, high, once=False))
            for action, low, high in (("goes_in", 1, 1e6), ("goes_out_of", 0, 0))]


def steps_of(who, pitch=1.12):
    """Those of Maelle or of Basile, a part of them."""
    return entity(f"steps_of_{who}", {"transform3d.Position": {}, "transform3d.Attach": xyz(0, -0.8, 0), "sound.OnChange": {
        "sound": "step_sand_1", "variants": 5, "source": who, "field": "fps3d.Walk.stride", "every": 1.5, "at": 0.7,
        "pitch": pitch, "pitch_spread": 0.06}}, from_there(2, 20))


# --------------------------------------------------------------------------------------- the birds
# Each gull on a circle of its own: where its middle is from that of the bay (x, z), how wide, how high, the ticks it takes (below 0: the
# other way round), where it starts (degrees), how far it rises and sinks. The first one is the one that is heard.
GULLS = [((-4, 8), 22, 11, 1300, 200, 2.5), ((26, 34), 32, 20, -1900, 130, 4), ((-16, 22), 19, 24, 1250, 250, 3), ((4, -30), 17, 13, -1100, 60, 2)]
FLIGHT = "gull_flight"          # their set of animations: a few beats, then they glide


def gull(number):
    """A gull that turns on its circle, leaning into it, a little higher then a little lower."""
    _, far, up, ticks, start, rises = GULLS[number]
    left = ticks > 0
    return {"schema_version": 1, "name": f"gull_{number + 1}", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {"yaw": start},
        "tween2d.Track": {"field": "transform3d.Rotation.yaw", "smooth": False, "keys": 2, "t0": 0, "v0": start,
                          "t1": abs(ticks), "v1": start + (360 if left else -360), "loop": True}},
        "parts": [entity(f"gull_{number + 1}_bird", tag(f"gull_{number + 1}_bird"), {
            "transform3d.Position": {},
            "transform3d.Attach": {**xyz(0, up, far), "around": False, "yaw": 90 if left else -90, "roll": -16 if left else 16},
            "tween2d.Track": {"field": "transform3d.Attach.y", "keys": 3, "t0": 0, "v0": up, "t1": 700 + 90 * number, "v1": up + rises,
                              "t2": 1500 + 130 * number, "v2": up, "loop": True},
            "model3d.Model": {"model": "mouette_vol", "scale": 2.3}, "animation3d.Animator": {"set": FLIGHT, "speed": 0.92 + 0.07 * number}})]}


def flock(bay):
    """The gulls over the bay; the cries come from the first of them, wherever it is."""
    return [
        *[{"name": f"gull_{n + 1}", "prefab": f"gull_{n + 1}", "components": {"transform3d.Position": xyz(bay[0] + one[0][0], 0, bay[1] + one[0][1])}}
          for n, one in enumerate(GULLS)],
        entity(None, {"animation3d.Clip": {"set": FLIGHT, "animation": "voler", "scatter": True}}),
        *[entity(f"gulls_heard_{axis}", bind(f"transform3d.Position.{axis}", f"transform3d.Position.{axis}", "gull_1_bird", "heard_gulls", copy=True))
          for axis in "xyz"],
    ]


def birds(gulls, jungle):
    """Gulls over the bay by day; doves in the trees; at night, one bird that calls from far off."""
    made = []
    for name, at, up, sound, many, every, first, loud, reach, by_day in (
            ("gulls", gulls, 18, "gull_1", 4, 23, 6, 0.9, 110, True), ("gulls_far", (gulls[0] + 40, gulls[1] + 60), 20, "gull_1", 4, 41, 15, 0.7, 130, True),
            ("doves", jungle, 9, "bird_dove_1", 3, 37, 11, 0.8, 120, True), ("night_bird", jungle, 9, "bird_night_1", 3, 19, 8, 0.9, 120, False)):
        follows, keys = ambiance.by_the_hour(f"heard_{name}", lambda night: {
            "sound__Repeat": again(sound, every, many, loud * (night if not by_day else 1 - night), first)["sound.Repeat"]})
        made += [entity(f"heard_{name}", *([tag("heard_gulls")] if name == "gulls" and "tag.Tag" not in follows else []), on_ground(at, up), again(sound, every, many, loud, first), from_there(12, reach, falloff=1),
                        {part.replace("__", "."): fields for part, fields in follows.items()}, while_on("raining", True)), *keys]
    return made + [once("bird_warbler_1", "dawn", 3, 0.9), once("bird_dove_1", "dusk", 3, 0.8)]


# --------------------------------------------------------------------------------------- the storm
GATHERS = 0.9                   # hours before the night: the sky darkens, the wind gets up
STORM = 0.0025                  # how fast, the share of the way each tick
SKY = {                         # hour: what the storm leaves of its light (sun, disc), its clouds, its horizon
    "golden": (0.25, 0, 0x6A7078, 0x8E9498), "sunset": (0.2, 0, 0x565C68, 0x7A7E88), "dusk": (0, 0, 0x343A4C, 0x474D62),
    "moonrise": (0, 0, 0x343A4C, 0x474D62), "night": (0.45, 0, 0x1C2436, 0x263150), "night_end": (0.45, 0, 0x1C2436, 0x263150)}
RGB = (("red", 16), ("green", 8), ("blue", 0))
FAR = 210                       # metres one sees through the rain
BOLTS = [                       # where each falls, and how long its thunder takes: (x, z), ticks, thunder, volume
    ((150, -70), 95, 2, 0.9), ((95, 25), 32, 1, 1.0), ((120, -110), 70, 2, 1.0)]


def follows(name, onto, target, calm, wild, source="front", low=0.0, high=1.0):
    return entity(f"{name}_in_the_storm", bind(VALUE, target, source, onto, low=low, high=high, out_low=calm, out_high=wild))


def front(night):
    """Two numbers from 0 to 1: "weather" is the rain that falls; "front", slower, is all that comes with it, the sky, the wind and
    the sea, which begin before the first drop and calm down after the last."""
    settle = {"rules.Number": {}, "tween2d.Settle": {"field": VALUE, "toward": 0, "rate": STORM}}
    toward = "tween2d.Settle.toward"
    hours = {name: (sun, horizon, sees, light) for name, _, _, horizon, _, light, sun, _, _, _, _, sees in ambiance.HOURS}
    made = [
        entity("front", tag("front"), settle),
        entity(None, watch("turn", VALUE, "front_nears", night - GATHERS, night, once=False)),
        entity(None, press("front_nears", "front_comes"), while_on("rain_due")),
        entity(None, press("rain_comes", "front_comes")), entity(None, on("front_comes", "front", toward, 1)),
        entity(None, on("rain_stops", "front", toward, 0)), entity(None, press("rests", "front_passes", 110)),
        entity(None, press("stays_dry", "front_passes"), while_on("raining", True)),
        entity(None, on("front_passes", "front", toward, 0)),
        follows("clouds", "day", "light3d.Sky.clouds", ambiance.CLOUDS, 1), follows("mist", "day", "light3d.Fog.start", ambiance.HAZE, 12),
        follows("wind", "wind", "wind3d.Wind.speed", 0.6, 2.6), follows("gusts", "wind", "wind3d.Wind.gust", 1.4, 6),
        *[follows(f"{name}_of_the_light", "day", f"postfx.Effects.{name}", dry, wet) for name, dry, wet in (
            ("tint_red", 255, 196), ("tint_green", 255, 214), ("tint_blue", 255, 232), ("saturation", 1.08, 0.74))],
        # The sea gets up, and is heard.
        follows("swell", "sea", "water3d.Water.swell", 0.35, 0.85), follows("ripple", "sea", "water3d.Water.ripple", 0.5, 1),
        follows("foam", "sea", "water3d.Water.foam", 0.45, 1.0),
        follows("surf", "heard_surf", VOLUME, 1, 0.25), follows("breakers", "heard_breakers", VOLUME, 0, 1, low=0.25),
        loop("heard_wind", "wind", 0, 1.0), loop("heard_palms", "palms", 0, 1.0),
        follows("wind_heard", "heard_wind", VOLUME, 0.25, 1.5), follows("palms_heard", "heard_palms", VOLUME, 0, 1.2, low=0.1),
    ]
    for name, (sun, disc, cloud, horizon) in SKY.items():
        key = f"day_{name}"
        was, sky, sees, light = hours[name]
        own = ambiance.CLOUD[name]
        slides = [("light3d.Fog.end", sees, FAR)]
        slides += [("light3d.Sun.intensity", was, was * sun)] if was else []
        slides += [("light3d.Sun.disc", ambiance.MOON if name.startswith(("moon", "night")) else 1, disc)]
        for part, a, b in (("cloud", own, cloud), ("horizon", sky, horizon)):
            slides += [(f"light3d.Sky.{part}_{colour}", a >> shift & 255, b >> shift & 255) for colour, shift in RGB]
        # (its glow behind the clouds would stay red)
        slides += [(f"light3d.Sun.{colour}", light >> shift & 255, 0x707888 >> shift & 255) for colour, shift in RGB
                   if not name.startswith(("moon", "night"))]
        made += [follows(f"{key}_{field.rsplit('.', 1)[1]}", key, field, calm, wild) for field, calm, wild in slides]
    return made


def keys_named(sky):
    """The hours of the sky, each by its name: the storm changes them (a Blend writes them on the sky)."""
    for one in sky:
        if one["name"] in {f"day_{name}" for name in SKY}:
            one["components"] |= tag(one["name"])
    return sky


def rain():
    """What falls around who looks, less under a roof; what it does to the ground, to the leaves, and what still drips."""
    white = {**rgb(0xC4D4EC), **rgb(0xC4D4EC, "end_")}
    around = [entity(f"{what}_{axis}", bind(f"transform3d.Position.{axis}", f"transform3d.Position.{axis}", "walker", what, copy=True))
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
            *[entity(f"{name}_{axis}", bind(f"transform3d.Position.{axis}", f"transform3d.Position.{axis}", "walker", name,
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
        *[loop(f"heard_rain_{where}", sound, 0, 0.6, while_on("indoors", where == "outside"))
          for where, sound in (("outside", "rain"), ("inside", "rain_roof"))],
        follows("noise_outside", "heard_rain_outside", VOLUME, 0, 1, "weather", low=0.4),
        follows("noise_inside", "heard_rain_inside", VOLUME, 0, 1, "weather", low=0.4),
        # Once it is over, the leaves drip for a while, and a far thunder goes away.
        flag("dripping", "rain_stops", "dripped"), entity(None, press("rain_stops", "dripped", 2400)),
        loop("heard_drips", "drips", 1, 4, while_on("dripping", False, "raining", True)),
        once("thunder_3", "front_nears_heard", 1, 0.5), once("thunder_3", "rolls_away", 1, 0.45, 0.9),
        entity(None, press("front_comes", "front_nears_heard", 700), while_on("storm_due")),
        entity(None, press("storm_over", "rolls_away", 900)),
    ]


def lightning():
    """Three bolts over the sea: the whole island lights up, then the thunder comes, sooner from the nearer ones."""
    made = [
        entity("flash", tag("flash"), {"rules.Number": {}},
               track(None, VALUE, "flashes", [(0, 0), (2, 1), (6, 0.25), (9, 0.85), (13, 0.3), (40, 0)], smooth=False)),
        entity("flash_lights", bind(VALUE, "postfx.Effects.exposure", "flash", "day", out_low=ambiance.FILM["exposure"], out_high=2.6)),
    ]
    for i, ((x, z), wait, kind, volume) in enumerate(BOLTS, 1):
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


# ------------------------------------------------------------------------------ the fire and the pot
def hearth(at):
    """The fire under the rain steams and hisses; the pot over it boils."""
    steam = {"shape": 4, "lifetime": 1.8, "speed": 1.0, "speed_spread": 0.3, "spread": 16, "area_x": 0.4, "area_z": 0.4, "size": 0.14,
             "end_size": 0.75, "size_spread": 0.35, "appear": 0.2, "vanish": 0.3, "wind": 0.5, "wander": 0.2, "opacity": 0.3,
             "opacity_end": 0.0, **rgb(0xE4E6EA), **rgb(0xC4C8D0, "end_")}
    boils = there_while("pot_there", False, "fire_lit")
    return [
        entity("fire_steams", tag("fire_steams"), on_ground(at, 0.5), {"particles3d.Emitter": {"rate": 0, **steam, "end_size": 1.1}}, while_on("fire_lit")),
        follows("steam", "fire_steams", "particles3d.Emitter.rate", 0, 16, "weather", low=0.4),
        entity("fire_hisses", on_ground(at, 0.5), again("quench", 4.3, 1, 0.35, 1.0, 1.25, 0.2), from_there(1.5, 14), while_on("raining", False, "fire_lit")),
        entity("pot_steams", on_ground(at, 0.95), {"particles3d.Emitter": {"rate": 15, **steam, "area_x": 0.22, "area_z": 0.22}}, boils),
        entity("pot_boils", on_ground(at, 0.8), {"sound.Loop": {"sound": "boil", "fade": 1.2}}, from_there(2, 15), boils),
        once("pot_1", "pot_on", 3, 0.8), once("pot_1", "pot_taken", 3, 0.6),
    ]


def spring(at, foot):
    """Water that falls in the pool, at foot (x, y, z): drops, a little spray, and butterflies by day; the pot that fills."""
    foot = {"transform3d.Position": xyz(*foot)}
    drops = {**rgb(0xDDF4F6), **rgb(0xBFE6EC, "end_"), "gravity": 7, "shape": 0, "appear": 0.02, "vanish": 0.3}
    follows_day, keys = ambiance.by_the_hour("butterflies", lambda night: {"particles3d__Emitter": {"rate": 0.7 * (1 - night)}})
    return [
        entity("spring_drops", foot, {"particles3d.Emitter": {
            "rate": 34, "lifetime": 0.45, "speed": 1.0, "speed_spread": 0.5, "spread": 110, "area_x": 0.1, "area_z": 0.1, "size": 0.03,
            "end_size": 0.015, "opacity": 0.8, "opacity_end": 0.5, "reach": 40, "max": 30, **drops}}),
        entity("spring_splash", foot, {"particles3d.Emitter": {
            "action": "fills_pot", "burst": 45, "rate": 0, "lifetime": 0.6, "speed": 1.9, "speed_spread": 0.9, "spread": 100, "area_x": 0.15, "area_z": 0.15, "size": 0.032,
            "end_size": 0.02, **drops}}),
        entity("butterflies", on_ground(at, 1.0), {"particles3d.Emitter": {
            "rate": 0.7, "lifetime": 9, "lifetime_spread": 2, "speed": 0.35, "speed_spread": 0.2, "spread": 360, "wander": 1.6, "area_x": 6, "area_y": 1,
            "area_z": 6, "size": 0.1, "end_size": 0.1, "shape": 3, "spin": 900, "max": 10, "reach": 45, **rgb(0xFFD65A), **rgb(0xFF9E4A, "end_")}},
            {part.replace("__", "."): fields for part, fields in follows_day.items()}), *keys,
        once("pot_fill_1", "fills_pot", 2, 1),
    ]


def barrel():
    """While it rains, the drops that leap on the canvas, and those that fall into the barrel. Parts of the rain collector."""
    part, runs = {"transform3d.Position": {}, "transform3d.Attach": xyz(0, 1.35, 0)}, while_on("raining", False, "rainwater_up")
    return [
        entity("leaps_on_canvas", part, {"particles3d.Emitter": {
            "rate": 60, "lifetime": 0.3, "lifetime_spread": 0.06, "speed": 1.5, "speed_spread": 0.6, "spread": 90, "gravity": 9, "area_x": 0.8,
            "area_z": 0.8, "size": 0.026, "end_size": 0.014, "appear": 0.01, "vanish": 0.3, "shape": 0, "opacity": 0.8, "opacity_end": 0.5,
            "glow": 0.5, "glow_end": 0.4, "max": 30, **rgb(0xD2E6F0), **rgb(0xD2E6F0, "end_")}}, runs),
        entity("drips_in", part, again("plop_1", 0.55, 3, 0.7, 0.2, 1.4, 0.25), from_there(1.5, 14), runs)]


# --------------------------------------------------------------------------------------- the wreck
def wreck(at):
    """It groans in the wind from afar, its canvas claps until it is taken, and a whole side of it comes down at a time."""
    here = on_ground(at, 1.5)
    falls = [("load_3", 1.0), ("load_6", 0.92), ("keel_reached", 0.84)]
    return [
        entity("wreck_groans", here, again("boat_creak_1", 9.5, 4, 1.5, 3, 0.6, 0.12), from_there(5, 48, falloff=1.3), while_on("wreck_down", True)),
        entity("wreck_sail", here, {"sound.Loop": {"sound": "sail", "volume": 0.7, "fade": 2}}, from_there(4, 34), while_on("has_canvas", True)),
        flag("has_canvas", "load_3"),
        *[one for action, pitch in falls for one in (
            once("planks_fall_1", action, 2, 1, pitch, 0.04, here, from_there(12, 60)),
            entity(None, {"camera3d.Shake": {"action": action, "amount": 0.55}}),
            entity(None, here, {"particles3d.Emitter": {        # splinters
                "action": action, "burst": 34, "rate": 0, "lifetime": 1.3, "lifetime_spread": 0.3, "speed": 4, "speed_spread": 2, "spread": 100,
                "gravity": 9, "area_x": 3, "area_z": 1.5, "size": 0.1, "end_size": 0.08, "size_spread": 0.5, "shape": 3, "spin": 500, "vanish": 0.2,
                **rgb(0x8A6A48), **rgb(0x6E5238, "end_")}}))],
        *[once("boat_creak_1", f"load_{load}", 4, 1.4, 0.7, 0.1) for load in (1, 2, 4, 5, 7, 8)],
        once("sail_flap_1", "load_3", 4, 0.8), once("pot_1", "found_bowl", 3, 0.8), once("page_1", "found_letter", 3, 1),
    ]


# --------------------------------------------------------------------------------------- the works
def made_of(kinds):
    """What a stage sounds like as it is done: (sound, variants, volume)."""
    for kind, sound in (("stone", ("stones_set_1", 3, 1.0)), ("canvas", ("sail_flap_1", 4, 0.9)), ("leaf", ("leaves_laid_1", 3, 1.0))):
        if kind in kinds:
            return sound
    return "beam_set_1", 3, 1.0


def works(name, ground, stages):
    """The parts of a site that tell each of its stages: "<name>_up_<stage>", a knock or a rustle, dust or bits of leaves."""
    made, part = [], {"transform3d.Position": {}, "transform3d.Attach": xyz(0, 0.25, 0)}
    for done, kinds in enumerate(stages, 1):
        if not kinds:
            continue
        action, (sound, many, volume) = f"{name}_up_{done}", made_of(kinds)
        look = {"shape": 4, "size": 0.16, "end_size": 0.55, "lifetime": 1.3, "speed": 0.9, "speed_spread": 0.5, "gravity": 0.4, "opacity": 0.45,
                "opacity_end": 0.0, "wind": 0.4, **rgb(0xD8C49A), **rgb(0xE6D8BC, "end_")}
        if "leaf" in kinds:
            look = {"shape": 3, "size": 0.09, "end_size": 0.09, "lifetime": 2.6, "speed": 1.4, "speed_spread": 0.8, "gravity": 1.6, "drag": 1.2,
                    "wander": 2, "spin": 360, "offset_y": 2.2, "wind": 0.5, **rgb(0x6E8A3C), **rgb(0x8A8A46, "end_")}
        made += [entity(None, watch(name, "build3d.Site.stage", action, done, done)),
                 once(sound, action, many, volume, 1, 0.05, part, from_there(6, 40)),
                 entity(None, part, {"particles3d.Emitter": {"action": action, "burst": 46, "rate": 0, "spread": 150, "area_x": ground[0] * 0.9,
                                                            "area_z": ground[1] * 0.9, "max": 60, **look}})]
    return made


# --------------------------------------------------------------------------- the great fire, the raft, the house
def great_fire():
    """Its logs burst while it burns, and its embers are heard until they are cold. Parts of it (ending.beacon)."""
    part, burns = {"transform3d.Position": {}, "transform3d.Attach": xyz(0, 1.2, 0)}, while_on("beacon_lit", False, "beacon_out", True)
    return [
        *[entity(f"logs_burst_{i}", part, again("log_cracks_1", every, 3, volume, first, pitch, 0.1), from_there(4, 60), burns)
          for i, (every, first, volume, pitch) in enumerate(((5.3, 4, 1.0, 1.0), (8.7, 7, 0.8, 0.82)), 1)],
        entity("embers_heard", part, {"sound.Loop": {"sound": "embers", "fade": 2}}, from_there(2, 16), while_on("beacon_out"))]


def house_hearth():
    """The fire of the house, from the first evening. A part of it (ending.house)."""
    return entity("hearth_heard", {"transform3d.Position": {}, "transform3d.Attach": xyz(-1.4, 0.8, 0), "sound.Loop": {
        "sound": "fire", "volume": 0.55, "fade": 1.5}}, from_there(1.5, 13), while_on("evening", False, "has_house"))


def ending(raft_from):
    """From the sea a shell answers the fire; a raft comes in, someone jumps down; then the days that go by, and what is written."""
    at_sea = {"transform3d.Position": xyz(raft_from[0], 1, raft_from[1])}
    return [
        once("horn", "raft_answers", 1, 1, 1, 0, at_sea, from_there(70, 260), name="horn_heard"),
        entity("his_raft_heard", tag("his_raft_heard"), at_sea, {"sound.Loop": {"sound": "hull_laps", "volume": 1.4, "fade": 2}},
               again("oar_in_1", 2.3, 4, 1.2, 1.0), from_there(5, 70), while_on("raft_comes", False, "beacon_out", True)),
        *[entity(f"his_raft_heard_{axis}", bind(f"transform3d.Position.{axis}", f"transform3d.Position.{axis}", "basile_place", "his_raft_heard", copy=True))
          for axis in "xz"],
        once("boat_sand_1", "raft_lands", 3, 1, name="raft_beaches"), once("step_water_1", "basile_lands", 5, 1.2, 0.9, name="basile_jumps"),
        once("days_pass", "days_fly", spread=0, name="days_heard"),
        entity(None, press("title_end", "name_written", 40)), once("written", "name_written", spread=0, name="name_heard"),
    ]


# --------------------------------------------------------------------------------- what hands do
PIECES = (("wood", "put_wood_1", 3, 0.8), ("stick", "put_wood_1", 3, 0.5), ("plank", "put_wood_1", 3, 0.9), ("stone", "put_stone_1", 3, 0.9), ("leaf", "leaves_laid_1", 3, 0.45),
          ("rope", "take_leaf_1", 3, 1.0), ("coconut", "take_fruit_1", 3, 0.9),
          ("dried", "basket_1", 3, 0.9))


# (an action, what is heard of it, how many variants, how loud, its pitch): what the hands of the first age do.
GESTURES = (("saw_goes", "saw_1", 4, 0.9, 1), ("planks_drop", "put_wood_1", 3, 0.8, 1), ("braids", "braid_1", 2, 1, 1),
            ("unstocked", "take_wood_1", 3, 0.5, 1),
            ("tool_broke", "tool_breaks", 1, 1, 1), ("gourd_filled", "gourd_fill_1", 2, 1, 1),
            ("gourd_empty", "gourd_fill_1", 2, 0.3, 1.5), ("drinks_spring", "drink_1", 2, 1, 1), ("belly_aches", "belly_1", 2, 1, 1))


# What gives way when it is taken down, by what it was made of: each blow (torn_<what>) is one of the tool.
FALLS = {"house": ("torn_stone_1", 2, 1, 1), "fire": ("torn_wood_1", 3, 0.6, 1.15), "cabin": ("planks_fall_1", 2, 0.7, 1.1), "beacon": ("planks_fall_1", 2, 0.9, 0.95)}


def fallen(names):
    """A blow on what is built is that of the tool in the hand: only the hatchet and the pick take it down."""
    blows = [(what, tool, *heard) for what in ("wood", "stone", "fire") for tool, heard in (
        ("axe", ("put_stone_1", 3, 0.7) if what == "stone" else ("axe_1", 4, 0.9)), ("pick", ("pickaxe_1", 4, 0.9) if what == "stone" else ("put_wood_1", 3, 0.8)),
        ("mallet", ("hammer_1", 4, 0.7)))]
    return [*[once(sound, f"torn_{what}", many, volume, 1, 0.05, {"phase.ActiveIn": {"phases": [tool]}}, name=f"heard_torn_{what}_{tool}")
              for what, tool, sound, many, volume in blows], *[once(sound, f"{name}_down", many, volume, pitch, name=f"heard_{name}_down")
            for name in names for sound, many, volume, pitch in (FALLS.get(name, ("torn_wood_1", 3, 0.9, 1)),)]]


def notebook():
    """The notebook is heard as it opens, and as it closes, whatever closed it: it stops the game, so that the times it was
    opened are only seen to grow once the game goes on."""
    return [once("book_opens_1", "open_book", 2, 1, 1, 0.04, while_on("craft_book"), name="book_opens"),
            entity("book_closes", {"sound.OnChange": {"sound": "book_closes", "source": "craft_book", "field": "toggle.Toggle.times", "volume": 1}})]


def hands():
    """What is put down sounds as what it is, and what is refused says so."""
    return [
        *[once(sound, action, many, volume, pitch, name=f"heard_{action}") for action, sound, many, volume, pitch in GESTURES], *notebook(),
        # A log is sawn in three strokes, only when there is one (`saws` is said without a log too), then its planks drop.
        *[entity(None, press("planks_made", "saw_goes", wait)) for wait in (1, 38, 75)], entity(None, press("planks_made", "planks_drop", 112)),
        *[entity(f"puts_{kind}", {"sound.OnChange": {"sound": sound, "variants": many, "source": kind, "field": "reserve.Reserve.amount",
                                                     "falls": True, "volume": volume, "pitch_spread": 0.06}}, while_on("rests_hands", True))
          for kind, sound, many, volume in PIECES],
        flag("rests_hands", "hold_still", "let_go"),
        once("post_1", "placed", 4, 0.7),
        *[once("step_done", action, 1, 0.25, spread=0) for action in (
            "her_cabin_built", "rainwater_built", "dryer_built", "bench_built", "beacon_built")],
        *[once("deny", action, 1, 0.5, spread=0) for action in ("rack_is_full", "too_deep", "no_log", "too_loaded", "nothing_to_store")],
        # A hull that leans on something says so at every tick: it knocks once, then again a while later.
        flag("hull_leans", "hull_knocks", "hull_rests"), entity(None, press("bump", "hull_knocks"), while_on("hull_leans", True)),
        entity(None, press("hull_knocks", "hull_rests", 70)), once("hull_knock_1", "hull_knocks", 3, 0.9, 1.0, 0.08),
        once("leaves_laid_1", "lies_down", 3, 0.6, 0.85),
        *[entity(None, press(action, "lies_down")) for action in ("rests",)],
        once("basket_1", "fish_dries", 3, 0.5),
        once("fire_takes", "lights_beacon", 1, 1.0, spread=0),
    ]


# ---------------------------------------------------------------------------------------- the whole
def weathered(around):
    """The sounds of the places (make_game.heard), which the storm changes: the breakers take over from the surf, birds and insects
    are silent under the rain, the fire is hardly heard while it sinks."""
    made = []
    for one in around:
        parts = one["components"]
        if one["name"] in ("heard_crickets", "heard_birds"):
            parts |= while_on("raining", True)
        elif one["name"] == "heard_surf":
            parts |= tag(one["name"])
        if one["name"] == "heard_surf":
            made.append({"name": "heard_breakers", "components": {**parts, **tag("heard_breakers"), "sound.Loop": {
                "sound": "surf_storm", "volume": 0, "fade": 1.5}}})
        made.append(one)
    return made


def everything(start, wreck_at, spring_at, jungle, night, raft_from, built):
    return [*steps(), *birds((start[0] + 26, start[1] - 30), jungle), *flock((start[0] + 26, start[1] - 30)), *front(night), *rain(), *lightning(),
            *spring(*spring_at), *wreck(wreck_at), *ending(raft_from), *hands(), *fallen(built)]
