"""The days of games/ilot: they go by on their own from the moment one wakes up on the beach, whatever is done of them. One
sleeps from the evening on, where there is a roof; the rain comes to who has something to catch it with. Once Maelle has her
cabin a storm comes one night, and the fire has to be saved from it, or lit again.

How the hours go by and how one sleeps is in tools/gamekit/days.py, the rain in weather.py; here is what the story does with them."""

from gamekit import skies, weather
from gamekit.days import Days
from kit import add, bind, entity, on, press, rgb, tag, there_while, track, watch, while_on
from pieces import VALUE, flag, number, on_ground, usable

# The first morning and the first day, which is longer: everything is to be found.
DAYS = Days(wakes_at=6.1, evening=16.9, night=19.2, morning=29.5, day=9 * 3600, dark=3 * 3600, first=15 * 3600)
SOON = DAYS.pace_of(24, 1500)       # when only the dark is waited for
RAIN = 4500                         # ticks it falls


def hours():
    by_day, by_night, pace = DAYS.by_day, DAYS.by_night, DAYS.pace
    return [
        DAYS.clock(), *DAYS.turns(while_on("time_flies", True), while_on("has_shelter", True)),     # (in the last scene they go by at a pace of their own: ending.lapse)
        # The great fire is built: the dark comes sooner, and stays.
        *pace("beacon_built", SOON, while_on("is_night", True)), *pace("beacon_waited", 0),
        entity(None, press("beacon_built", "beacon_waited", 60), while_on("is_night")),
        entity(None, press("night_comes", "beacon_waited", 2), while_on("has_beacon", False, "beacon_lit", True)),
        # Taken apart before it is lit, the hours go on as they did, and one may sleep again.
        *pace("beacon_down", by_day, while_on("is_night", True)), *pace("beacon_down", by_night, while_on("is_night")),
        entity(None, press("beacon_down", "rest_allowed", 30), while_on("is_night")),
        # To sleep until the morning, from the evening on.
        *DAYS.may_rest(
            *[entity(None, press(start, "rest_allowed", 30), while_on("storm_due", True, "has_beacon", True)) for start in ("evening_comes", "night_comes")],
            entity(None, press("night_comes", "rest_allowed", 30), while_on("beacon_lit", False, "time_flies", True)),
            *[entity(None, press(start, "rest_allowed", 60), while_on("is_night")) for start in ("fire_saved", "fire_dies", "storm_spares")]),
        entity(None, press("beacon_built", "rest_over")),
        # The storm is for tonight: whoever lies down before it is over is told why not (needs.furnish).
        flag("storm_near", "storm_nears", "storm_gone"),
        *[entity(None, press(start, "storm_nears", 30), while_on("storm_due", False, "has_beacon", True)) for start in ("evening_comes", "night_comes")],
        *[entity(None, press(start, "storm_gone")) for start in ("rest_allowed", "morning_comes", "beacon_built")],
        *DAYS.sleeps(), entity(None, press("rested", "rain_stops")),
    ]


def rain():
    """Every night once it has a use, but that of the great fire. That of the storm falls until it is known what became of the fire."""
    return [
        *weather.rules(RAIN, [("rainwater_built", "may_rain"), ("her_cabin_built", "may_rain"), ("beacon_built", "stays_dry"), ("raft_lands", "may_rain"), ("house_built", "stays_dry")],
                       entity(None, press("beacon_down", "may_rain"), while_on("has_rainwater")), storm=("storm_rages", "storm_over", "storm_calms")),
        entity(None, press("rain_falls", "first_drops", 100), while_on("has_rainwater")),
        entity(None, press("rain_falls", "barrel_fills", 1500), while_on("has_rainwater")),
    ]


SINKS = 90                          # seconds the fire takes to go out under the storm: time to run for two sticks
A_LOG = 25                          # and those that the first of them gives it


def sinking(fire):
    """The flames of the hearth while they go down (skies.fire has them the rest of the time), from what they always are to
    hardly any, as `fire_life` does; and their light."""
    life, low, made = "reserve.Reserve.fill", there_while("fire_low"), []
    full, least = skies.blaze(0.55, 1.3), skies.blaze(0.16, 0.22)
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
