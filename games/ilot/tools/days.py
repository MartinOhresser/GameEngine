"""The days of games/ilot once Maelle is home: they go by on their own, one sleeps when it is night, and the rain comes
to who has something to catch it with. The first rain is a storm, and the fire has to be saved from it.

Before that the sun follows the story (story.STEPS). The hour the sky follows, blend.Blend.now of "day", only grows; the
number "turn" is the same hour, brought back by a day every morning: what comes at an hour is told from it."""

import ambiance
from kit import add, bind, entity, on, press, rect, rgb, tag, there_while, watch, while_on
from pieces import VALUE, flag, mark, number, on_ground, usable

HOME = 61.0                         # the hour they come home at, the third day (24: midnight)
NIGHT, MORNING = 67.2, 77.5         # when the night comes, and when it is over
FAR = 10000                         # hours: a Settle that goes there keeps the same pace for days
DAY_TICKS, NIGHT_TICKS = 9 * 3600, 3 * 3600
BY_DAY, BY_NIGHT = (24 - MORNING + NIGHT) / DAY_TICKS / FAR, (MORNING - NIGHT) / NIGHT_TICKS / FAR
SOON = 24 / 1500 / FAR              # when only the dark is waited for
RAIN = 4500                         # ticks it falls
NOW, RATE, TOWARD = "blend.Blend.now", "tween2d.Settle.rate", "tween2d.Settle.toward"


def hours():
    both = (("day", NOW), ("turn", VALUE))

    def pace(action, rate, *when):
        return [entity(None, on(action, who, RATE, rate), *when) for who, _ in both]

    return [
        entity("turn", tag("turn"), {"rules.Number": {}, "tween2d.Settle": {"field": VALUE, "toward": FAR, "rate": 0}}),
        *[entity(None, on("begin_settle", who, field, HOME)) for who, field in both],
        entity(None, on("begin_settle", "day", TOWARD, FAR)),
        *pace("begin_settle", BY_DAY),
        # (in the last scene they go by at a pace of their own: ending.lapse)
        *pace("night_comes", BY_NIGHT, while_on("time_flies", True)), *pace("morning_comes", BY_DAY, while_on("time_flies", True)),
        entity(None, watch("turn", VALUE, "night_comes", NIGHT, MORNING, once=False)),
        entity(None, watch("turn", VALUE, "morning_comes", MORNING, once=False)), entity(None, add("morning_comes", "turn", VALUE, -24)),
        flag("is_night", "night_comes", "morning_comes"),
        *[entity(None, press(start, end)) for start, end in (("night_comes", "dusk"), ("morning_comes", "dawn"))],
        # The great fire is built: the dark comes sooner, and stays.
        *pace("beacon_built", SOON, while_on("is_night", True)), *pace("beacon_waited", 0),
        entity(None, press("beacon_built", "beacon_waited", 60), while_on("is_night")),
        entity(None, press("night_comes", "beacon_waited", 2), while_on("has_beacon", False, "beacon_lit", True)),
        # To sleep until the morning.
        flag("may_rest", "rest_allowed", "rest_over"),
        entity(None, press("night_comes", "rest_allowed", 30), while_on("storm_due", True, "has_beacon", True)),
        entity(None, press("night_comes", "rest_allowed", 30), while_on("beacon_lit", False, "time_flies", True)),
        entity(None, press("fire_saved", "rest_allowed", 60), while_on("is_night")),
        entity(None, press("morning_comes", "rest_over")), entity(None, press("beacon_built", "rest_over")),
        entity("to_morning", tag("to_morning"), {"rules.Number": {}},
               bind(VALUE, VALUE, "turn", high=100, out_low=MORNING + 0.2, out_high=MORNING + 0.2 - 100)),
        *[entity(None, press("rests", then, wait)) for then, wait in (
            ("hold_still", 0), ("go_dark", 0), ("rested", 110), ("go_light", 150), ("let_go", 200))],
        *[entity(None, on("rested", who, field, 0, add=True, **{"from": "to_morning", "from_field": VALUE}))
          for who, field in both],
        entity(None, press("rested", "rain_stops")),
    ]


def rain():
    """One number, from 0 to 1, that the sky, the mist, the wind, the drops and their noise all follow."""
    def follows(name, onto, target, dry, wet, low=0.0):
        return entity(f"{name}_in_the_rain", bind(VALUE, target, "weather", onto, low=low, out_low=dry, out_high=wet))

    return [
        entity("weather", tag("weather"), {"rules.Number": {}, "tween2d.Settle": {"field": VALUE, "toward": 0, "rate": 0.008}}),
        entity(None, on("rain_comes", "weather", TOWARD, 1)), entity(None, on("rain_stops", "weather", TOWARD, 0)),
        entity(None, press("night_comes", "rain_comes", 200), while_on("has_rainwater", False, "step_settle")),
        entity(None, press("rain_comes", "rain_falls", 200)), entity(None, press("rain_falls", "rain_stops", RAIN)),
        entity(None, press("rain_falls", "first_drops", 100)), entity(None, press("rain_falls", "barrel_fills", 1500)),
        follows("clouds", "day", "light3d.Sky.clouds", ambiance.CLOUDS, 0.98),
        follows("mist", "day", "light3d.Fog.start", ambiance.HAZE, 20),
        follows("wind", "wind", "wind3d.Wind.speed", 0.6, 1.8), follows("gusts", "wind", "wind3d.Wind.gust", 1.4, 4),
        # The light goes cold and dull under it.
        *[follows(f"{name}_of_the_light", "day", f"postfx.Effects.{name}", dry, wet) for name, dry, wet in (
            ("tint_red", 255, 165), ("tint_green", 255, 185), ("tint_blue", 255, 215), ("saturation", 1.08, 0.7))],
        # The drops fall around who looks, but not under the roof of the cabin.
        entity("indoors", tag("indoors"), {"toggle.Toggle": {}},
               bind("collision3d.Sensor.inside", "toggle.Toggle.on", "cabin_air")),
        entity("rain", tag("rain"), {"transform3d.Position": {}, "particles3d.Emitter": {
            "rate": 0, "lifetime": 0.8, "lifetime_spread": 0.1, "speed": 13, "speed_spread": 2, "pitch": -90, "spread": 5, "wind": 0.6,
            "area_x": 16, "area_y": 3, "area_z": 16, "offset_y": 7, "size": 0.02, "end_size": 0.02, "size_spread": 0.3,
            "stretch": 0.05, "appear": 0.01, "vanish": 0.01, "shape": 2, "max": 1400, "opacity": 0.75, "opacity_end": 0.75,
            "glow": 0.55, "glow_end": 0.55, **rgb(0xC4D4EC), **rgb(0xC4D4EC, "end_")}}, while_on("indoors", True)),
        follows("drops", "rain", "particles3d.Emitter.rate", 0, 1700, low=0.5),
        *[entity(f"rain_{axis}", bind(f"transform3d.Position.{axis}", f"transform3d.Position.{axis}", "walker", "rain", copy=True))
          for axis in "xyz"],
        *[entity(f"heard_rain_{where}", tag(f"heard_rain_{where}"), {"sound.Loop": {"sound": "rain", "volume": 0, "fade": 0.6}},
                 while_on("indoors", where == "outside")) for where in ("outside", "inside")],
        follows("noise_outside", "heard_rain_outside", "sound.Loop.volume", 0, 1, low=0.4),
        follows("noise_inside", "heard_rain_inside", "sound.Loop.volume", 0, 0.4, low=0.4),
    ]


def storm(fire):
    """The night after the canvas is up: it thunders, the fire sinks, and two pieces of wood save it."""
    height, little = ambiance.blaze(0.25, 0.5)["flames"]
    low = there_while("fire_low")
    return [
        flag("storm_due", "rainwater_built", "storm_comes"),
        entity(None, press("rain_comes", "storm_comes", 2), while_on("storm_due")),
        *[entity(None, press("storm_comes", "flashes", wait)) for wait in (420, 1300, 2700)],
        entity(None, press("flashes", "thunders", 45)),
        entity("flash", {"transform2d.Position": {}, "transform2d.Anchor": {"anchor_x": 0.5, "anchor_y": 0.5}},
               tag("flash"), rect(6000, 4000, 0xD4E0FF, 0), {
                   "tween2d.Settle": {"field": "debug_draw.Rect.alpha", "toward": 0, "rate": 0.2}}),
        entity(None, press("flashes", "flashes_again", 9)),
        entity(None, on("flashes", "flash", "debug_draw.Rect.alpha", 80)), entity(None, on("flashes_again", "flash", "debug_draw.Rect.alpha", 60)),
        entity(None, press("storm_comes", "fire_sinks", 1000)),
        flag("fire_low", "fire_sinks", "fire_saved"), flag("step_storm", "fire_sinks", "storm_over"),
        number("storm_logs"), entity(None, add("fed", "storm_logs", VALUE, 1), while_on("fire_low")),
        entity(None, watch("storm_logs", VALUE, "fire_saved", 2)), entity(None, press("fire_saved", "storm_over", 100)),
        usable("feed", "feed", fire, while_on("fire_low")), mark("fire_low", fire, 1.6, low),
        entity("low_flames", on_ground(fire, round(height, 2)), {"particles3d.Emitter": little}, low),
        entity("low_light", on_ground(fire, 0.6), {"light3d.PointLight": {
            **rgb(0xFF7A34), "radius": 5, "intensity": 0.9, "flicker": 0.5}}, low),
    ]


def everything(fire):
    return [*hours(), *rain(), *storm(fire)]
