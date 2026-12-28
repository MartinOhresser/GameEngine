"""The days of games/ilot: they go by on their own from the moment one wakes up on the beach, whatever is done of them. One
sleeps when it is night and there is a roof; the rain comes to who has something to catch it with. Once Maelle has her
cabin a storm comes one night, and the fire has to be saved from it.

The hour the sky follows, blend.Blend.now of "day", only grows; the number "turn" is the same hour, brought back by a day
every morning: what comes at an hour is told from it."""

import ambiance
from kit import add, bind, entity, on, press, rgb, tag, there_while, watch, while_on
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
        # To sleep until the morning.
        flag("may_rest", "rest_allowed", "rest_over"),
        entity(None, press("night_comes", "rest_allowed", 30), while_on("storm_due", True, "has_beacon", True)),
        entity(None, press("night_comes", "rest_allowed", 30), while_on("beacon_lit", False, "time_flies", True)),
        *[entity(None, press(start, "rest_allowed", 60), while_on("is_night")) for start in ("fire_saved", "storm_spares")],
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
    """When it rains, and how much: "weather", from 0 to 1. What is seen and heard of it is in atmosphere.py. Every night once
    it has a use, but that of the great fire."""
    return [
        entity("weather", tag("weather"), {"rules.Number": {}, "tween2d.Settle": {"field": VALUE, "toward": 0, "rate": 0.008}}),
        entity(None, on("rain_comes", "weather", TOWARD, 1)), entity(None, on("rain_stops", "weather", TOWARD, 0)),
        flag("rain_due", "may_rain", "stays_dry"),
        *[entity(None, press(start, end)) for start, end in (
            ("rainwater_built", "may_rain"), ("cabin_two_built", "may_rain"), ("beacon_built", "stays_dry"), ("raft_lands", "may_rain"),
            ("house_built", "stays_dry"))],
        entity(None, press("night_comes", "rain_nears", 200), while_on("rain_due")),
        entity(None, press("rain_nears", "rain_comes"), while_on("is_night")),       # (whoever is asleep by then has none)
        entity(None, press("rain_comes", "rain_falls", 200)), entity(None, press("rain_falls", "rain_stops", RAIN)),
        entity(None, press("rain_falls", "first_drops", 100), while_on("has_rainwater")),
        entity(None, press("rain_falls", "barrel_fills", 1500), while_on("has_rainwater")),
    ]


def storm(fire):
    """The night after Maelle has her cabin: it thunders, the fire sinks, and two pieces of wood save it. (Who builds the great
    fire before that night does without.)"""
    height, little = ambiance.blaze(0.25, 0.5)["flames"]
    low = there_while("fire_low")
    return [
        flag("storm_due", "cabin_two_built", "storm_is_off"),
        *[entity(None, press(start, "storm_is_off")) for start in ("storm_comes", "beacon_built")],
        entity(None, press("rain_comes", "storm_comes", 2), while_on("storm_due")),
        *[entity(None, press("storm_comes", f"bolt_{i}", wait)) for i, wait in enumerate((420, 1500, 2900), 1)],   # (atmosphere.lightning)
        entity(None, press("storm_comes", "storm_pours", 1000)), entity(None, press("storm_pours", "fire_sinks"), while_on("fire_lit")),
        # (no fire is lit: there is none to save)
        entity(None, press("storm_pours", "storm_spares"), while_on("fire_lit", True)), entity(None, press("storm_spares", "storm_over", 100)),
        flag("fire_low", "fire_sinks", "fire_saved"), flag("step_storm", "fire_sinks", "storm_over"),
        number("storm_logs"), entity(None, add("fed", "storm_logs", VALUE, 1), while_on("fire_low")),
        entity(None, watch("storm_logs", VALUE, "fire_saved", 2)), entity(None, press("fire_saved", "storm_over", 100)),
        usable("feed", "feed", fire, while_on("fire_low")),
        entity("low_flames", on_ground(fire, round(height, 2)), {"particles3d.Emitter": little}, low),
        entity("low_light", on_ground(fire, 0.6), {"light3d.PointLight": {
            **rgb(0xFF7A34), "radius": 5, "intensity": 0.9, "flicker": 0.5}}, low),
    ]


def everything():
    return [*hours(), *rain()]
