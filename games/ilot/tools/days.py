"""The days of games/ilot: they go by on their own from the moment one wakes up on the beach, whatever is done of them. One
sleeps from the evening on, where there is a roof; the rain comes to who has something to catch it with. Once Maelle has her
cabin a storm comes one night, and the fire has to be saved from it, or lit again.

The hour the sky follows, blend.Blend.now of "day", only grows; the number "turn" is the same hour, brought back by a day
every morning: what comes at an hour is told from it."""

import ambiance
from kit import add, bind, entity, on, press, rgb, tag, there_while, track, watch, while_on
from pieces import VALUE, flag, number, on_ground, usable

WAKES_AT = 6.1                      # the hour of the first morning
EVENING = 16.9                      # when one feels that the sun goes down
NIGHT, MORNING = 19.2, 29.5         # when the night comes, and when it is over (24: midnight)
FAR = 10000                         # hours: a Settle that goes there keeps the same pace for days
DAY_TICKS, NIGHT_TICKS = 9 * 3600, 3 * 3600
FIRST_TICKS = 15 * 3600             # the first day is longer: everything is to be found
FIRST_DAY = (NIGHT - WAKES_AT) / FIRST_TICKS / FAR
BY_DAY, BY_NIGHT = (24 - MORNING + NIGHT) / DAY_TICKS / FAR, (MORNING - NIGHT) / NIGHT_TICKS / FAR
SOON = 24 / 1500 / FAR              # when only the dark is waited for
RAIN = 4500                         # ticks it falls
NOW, RATE, TOWARD = "blend.Blend.now", "tween2d.Settle.rate", "tween2d.Settle.toward"


def hours():
    both = (("day", NOW), ("turn", VALUE))

    def pace(action, rate, *when):
        return [entity(None, on(action, who, RATE, rate), *when) for who, _ in both]

    return [
        # (the same for "day": make_game.sky)
        entity("turn", tag("turn"), {"rules.Number": {"value": WAKES_AT}, "tween2d.Settle": {"field": VALUE, "toward": FAR, "rate": FIRST_DAY}}),
        # (in the last scene they go by at a pace of their own: ending.lapse)
        *pace("night_comes", BY_NIGHT, while_on("time_flies", True)), *pace("morning_comes", BY_DAY, while_on("time_flies", True)),
        entity(None, watch("turn", VALUE, "night_comes", NIGHT, MORNING, once=False)),
        entity(None, watch("turn", VALUE, "morning_comes", MORNING, once=False)), entity(None, add("morning_comes", "turn", VALUE, -24)),
        flag("is_night", "night_comes", "morning_comes"), flag("evening", "dusk", "dawn"),
        entity(None, watch("turn", VALUE, "evening_nears", EVENING), while_on("has_shelter", True)),
        *[entity(None, press(start, end)) for start, end in (("night_comes", "dusk"), ("morning_comes", "dawn"))],
        # The great fire is built: the dark comes sooner, and stays.
        *pace("beacon_built", SOON, while_on("is_night", True)), *pace("beacon_waited", 0),
        entity(None, press("beacon_built", "beacon_waited", 60), while_on("is_night")),
        entity(None, press("night_comes", "beacon_waited", 2), while_on("has_beacon", False, "beacon_lit", True)),
        # Taken apart before it is lit, the hours go on as they did, and one may sleep again.
        *pace("beacon_down", BY_DAY, while_on("is_night", True)), *pace("beacon_down", BY_NIGHT, while_on("is_night")),
        entity(None, press("beacon_down", "rest_allowed", 30), while_on("is_night")),
        # To sleep until the morning, from the evening on.
        entity(None, watch("turn", VALUE, "evening_comes", EVENING, NIGHT, once=False)),
        flag("may_rest", "rest_allowed", "rest_over"),
        *[entity(None, press(start, "rest_allowed", 30), while_on("storm_due", True, "has_beacon", True)) for start in ("evening_comes", "night_comes")],
        entity(None, press("night_comes", "rest_allowed", 30), while_on("beacon_lit", False, "time_flies", True)),
        *[entity(None, press(start, "rest_allowed", 60), while_on("is_night")) for start in ("fire_saved", "fire_dies", "storm_spares")],
        entity(None, press("morning_comes", "rest_over")), entity(None, press("beacon_built", "rest_over")),
        # The storm is for tonight: whoever lies down before it is over is told why not (needs.furnish).
        flag("storm_near", "storm_nears", "storm_gone"),
        *[entity(None, press(start, "storm_nears", 30), while_on("storm_due", False, "has_beacon", True)) for start in ("evening_comes", "night_comes")],
        *[entity(None, press(start, "storm_gone")) for start in ("rest_allowed", "morning_comes", "beacon_built")],
        entity("to_morning", tag("to_morning"), {"rules.Number": {}},
               bind(VALUE, VALUE, "turn", high=100, out_low=MORNING + 0.2, out_high=MORNING + 0.2 - 100)),
        *[entity(None, press("rests", then, wait)) for then, wait in (
            ("hold_still", 0), ("go_dark", 0), ("rested", 110), ("go_light", 150), ("let_go", 200))],
        *[entity(None, on("rested", who, field, 0, add=True, **{"from": "to_morning", "from_field": VALUE}))
          for who, field in both],
        entity(None, press("rested", "rain_stops")),
    ]


def rain():
    """When it rains, and how much: "weather", from 0 to 1. What is seen and heard of it is in atmosphere.py. Every night once
    it has a use, but that of the great fire."""
    return [
        entity("weather", tag("weather"), {"rules.Number": {}, "tween2d.Settle": {"field": VALUE, "toward": 0, "rate": 0.008}}),
        entity(None, on("rain_comes", "weather", TOWARD, 1)), entity(None, on("rain_stops", "weather", TOWARD, 0)),
        flag("rain_due", "may_rain", "stays_dry"),
        *[entity(None, press(start, end)) for start, end in (
            ("rainwater_built", "may_rain"), ("her_cabin_built", "may_rain"), ("beacon_built", "stays_dry"), ("raft_lands", "may_rain"),
            ("house_built", "stays_dry"))],
        entity(None, press("beacon_down", "may_rain"), while_on("has_rainwater")),
        entity(None, press("night_comes", "rain_nears", 200), while_on("rain_due")),
        entity(None, press("rain_nears", "rain_comes"), while_on("is_night")),       # (whoever is asleep by then has none)
        entity(None, press("rain_comes", "rain_falls", 200)), entity(None, press("rain_falls", "rain_spent", RAIN)),
        # (that of the storm falls until it is known what became of the fire)
        flag("rain_is_spent", "rain_spent", "rain_comes"), entity(None, press("rain_spent", "rain_stops"), while_on("storm_rages", True)),
        entity(None, press("storm_over", "storm_calms", 600)), entity(None, press("storm_calms", "rain_stops"), while_on("rain_is_spent")),
        entity(None, press("rain_falls", "first_drops", 100), while_on("has_rainwater")),
        entity(None, press("rain_falls", "barrel_fills", 1500), while_on("has_rainwater")),
    ]


SINKS = 90                          # seconds the fire takes to go out under the storm: time to run for two sticks
A_LOG = 25                          # and those that the first of them gives it


def sinking(fire):
    """The flames of the hearth while they go down (ambiance.fire has them the rest of the time), from what they always are to
    hardly any, as `fire_life` does; and their light."""
    life, low, made = "reserve.Reserve.fill", there_while("fire_low"), []
    full, least = ambiance.blaze(0.55, 1.3), ambiance.blaze(0.16, 0.22)
    for part in ("flames", "flames_heart", "sparks"):
        height, fields = full[part]
        name, end = f"low_{part}", least[part][1]
        made += [entity(name, tag(name), on_ground(fire, round(min(height, 0.2), 2)), {"particles3d.Emitter": fields}, low), *[
            entity(None, bind(life, f"particles3d.Emitter.{field}", "fire_life", name, out_low=end[field], out_high=fields[field]))
            for field in ("rate", "size", "end_size", "speed", "lifetime", "area_x", "area_z") if end[field] != fields[field]]]
    return [*made, entity("low_light", tag("low_light"), on_ground(fire, 0.7), {"light3d.PointLight": {
        **rgb(0xFF8238), "radius": 13, "intensity": 3, "flicker": 0.45}}, low), *[
            entity(None, bind(life, f"light3d.PointLight.{field}", "fire_life", "low_light", out_low=least, out_high=most))
            for field, least, most in (("radius", 3.5, 13), ("intensity", 0.4, 3))]]


def storm():
    """The night after Maelle has her cabin: it thunders and the fires sink. Two sticks save one; without them it goes out, and
    has to be rubbed for again. Either way the storm goes by, and one may sleep. (Who builds the great fire before that night
    does without.)"""
    return [
        flag("storm_due", "her_cabin_built", "storm_is_off"),
        *[entity(None, press(start, "storm_is_off")) for start in ("storm_comes", "beacon_built")],
        entity(None, press("rain_comes", "storm_comes", 2), while_on("storm_due")), flag("storm_rages", "storm_comes", "storm_over"),
        *[entity(None, press("storm_comes", f"bolt_{i}", wait)) for i, wait in enumerate((420, 1500, 2900), 1)],   # (atmosphere.lightning)
        entity(None, press("storm_comes", "storm_pours", 1000)),
        # (no fire is lit: there is none to save)
        entity(None, press("storm_pours", "storm_spares"), while_on("fire_lit", True)),
        flag("step_storm", "fire_sinks", "storm_over"),
        *[entity(None, press(start, "storm_over", 100)) for start in ("fire_saved", "fire_dies", "storm_spares")],
    ]


def sinks(fire):
    """What the storm does to one fire (story.hearth)."""
    life = "reserve.Reserve.amount"
    return [
        entity(None, press("storm_pours", "fire_sinks"), while_on("fire_lit")), flag("fire_low", "fire_sinks", "fire_kept"),
        number("storm_logs"), entity(None, add("fed", "storm_logs", VALUE, 1), while_on("fire_low")), entity(None, on("fire_kept", "storm_logs", VALUE, 0)),
        entity(None, watch("storm_logs", VALUE, "fire_saved", 2, once=False)), usable("feed", "feed", fire, while_on("fire_low")),
        *[entity(None, press(start, "fire_kept")) for start in ("fire_saved", "fire_dies", "storm_over", "fire_down")], entity(None, press("fire_dies", "fire_out")),
        entity(None, press("fire_down", "fire_dies"), while_on("fire_low")),        # (taken apart as it sinks, it is lost to the storm as well)
        # What it has left, in seconds, while it sinks.
        entity("fire_life", tag("fire_life"), {"reserve.Reserve": {
            "kind": "heat", "amount": SINKS, "max": SINKS, "drain": 1, "empty_action": "fire_dies"}}, while_on("fire_low")),
        entity(None, add("fed", "fire_life", life, A_LOG), while_on("fire_low")),
        *[entity(None, on(start, "fire_life", life, SINKS)) for start in ("fire_kept", "lights")],
        *sinking(fire),
        # Gone, it smokes for a while.
        entity("ashes_smoke", tag("ashes_smoke"), on_ground(fire, 0.25), {"particles3d.Emitter": {
            "rate": 0, "lifetime": 3.2, "lifetime_spread": 0.8, "speed": 0.7, "speed_spread": 0.2, "spread": 12, "area_x": 0.25, "area_z": 0.25,
            "size": 0.12, "end_size": 0.6, "size_spread": 0.35, "appear": 0.2, "vanish": 0.3, "wind": 0.45, "wander": 0.2, "shape": 4,
            "opacity": 0.32, "opacity_end": 0.0, **rgb(0xB8B4B6), **rgb(0xA8A6AA, "end_")}}, there_while("fire_lit", True)),
        entity(None, track("ashes_smoke", "particles3d.Emitter.rate", "fire_dies", [(0, 26), (240, 12), (1800, 4), (3600, 0)])),
    ]


def everything():
    return [*hours(), *rain(), *storm()]
