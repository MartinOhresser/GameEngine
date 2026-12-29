"""Hunger and thirst of games/ilot.

Two stocks that empty by themselves. At a quarter the castaway thinks of it, at a tenth the view clouds, at nothing
they faint: the materials they carried stay in a sack where they fell (tools and what the story needs stay on them)
and they wake at the best shelter built, half fed. Nobody faints while someone speaks or aboard the boat: the gauge
waits. Through the scenes of the end the gauges stop.

One wakes on the beach with little left of either. Wherever one is, one eats and drinks what one holds (uses_<kind>, hands.py); raw
fish feeds little, a cooked one well (cook.py), and a coconut is opened with the hatchet first, on the ground. Raw water turns
the stomach: for a while the hunger goes faster (water.py)."""

from kit import add, bind, entity, on, press, tag, there_while, toggle, watch, while_on, xyz

AMOUNT = "reserve.Reserve.amount"
VALUE = "rules.Number.value"
FULL, START = 100, 30  # and what is left on the first morning
HUNGER, THIRST = 25 * 60, 18 * 60  # seconds from full to nothing
DRAIN = {"hunger": round(FULL / HUNGER, 5), "thirst": round(FULL / THIRST, 5)}  # what goes each second
SPOKEN, BLURRED = 25, 10  # what is left when the castaway thinks of it, and when the view starts to cloud
CARRIED = ("wood", "stick", "stone", "leaf", "fish", "rope", "plank", "coconut", "dried", "shell", "cooked", "shell_cooked", "coconut_open")
# What one meal or one drink gives back.
SIP = {"thirst": 35}  # a measure of water, wherever it is drunk
ACHES, SICK = 60, 3  # seconds the stomach hurts after raw water, and how many times faster hunger then goes
FULL_UP = 95  # hunger from which one is not hungry at all, and keeps what one holds
# What is eaten from the hand: what it says once it is, and what it gives back.
FOODS = {
    "fish": ("ate_raw", {"hunger": 12}), "shell": ("ate_shell_raw", {"hunger": 6}), "cooked": ("eats", {"hunger": 45}),
    "shell_cooked": ("eats_shell", {"hunger": 15}), "dried": ("ate_dried", {"hunger": 45}), "coconut_open": ("drank_nut", {"thirst": 35, "hunger": 12}),
}
# The ranks of the places one wakes at; what is built later goes above.
BEACH, FIRE, SHELTER, CABIN = 0, 1, 2, 3
FEET = 0.95  # the middle of the walker above the ground
AWAY = 2  # hours that have gone by when one comes to
BEDS = {"shelter": ((0, 0.35, -0.1), 0.75), "cabin": ((-1.33, 0.9, -0.45), 0.85)}  # where one lies down, and how large it is to the eye (story.py)
WORDS = {       # said here until words_home.py says it
    "gain.cooked": ("+{value}  Poisson cuit", "+{value}  Cooked fish"), "gain.shell_cooked": ("+{value}  Coquillage cuit", "+{value}  Cooked shellfish"),
    "say.not_hungry": ("Je n'ai plus faim.", "I am not hungry any more."),
}
# The scenes of the end, where nothing runs out: from the first action of each pair to the second (none: for good).
SPARED = (("lights_beacon", "raft_lands"), ("house_built", None))
NIGHT = {"hunger": 12, "thirst": 18}  # what a night's sleep takes: less than the hours it skips


def gauges():
    """What empties, and what is thought of it."""
    made = []
    for need, low, blurs, has, eased in (("hunger", "hungry", "hunger_blurs", "has_food", "hungry_food"), ("thirst", "thirsty", "thirst_blurs", "gourd_holds", "thirsty_gourd")):
        made += [
            entity(need, tag(need), {"reserve.Reserve": {
                "kind": need, "amount": START, "max": FULL, "drain": DRAIN[need]}}),
            entity(None, watch(need, AMOUNT, f"{need}_nears", -1, SPOKEN, once=False)),
            # (it is not thought of in the same way with something on oneself for it)
            entity(None, press(f"{need}_nears", low), while_on(has, True)), entity(None, press(f"{need}_nears", eased), while_on(has)),
            flag(has, f"{has}_now", f"{has}_no_more"), entity(None, watch(f"{need}_carried", VALUE, f"{has}_now", 0.5, once=False)),
            entity(None, watch(f"{need}_carried", VALUE, f"{has}_no_more", -1, 0.49, once=False)),
            entity(f"{need}_carried", tag(f"{need}_carried"), {"rules.Number": {}, "stats.Value": {"field": VALUE, "stat": f"{need}_carried"}}),
            entity(None, watch(need, AMOUNT, blurs, -1, BLURRED, once=False)),
        ]
    return made + [entity(None, {"stats.Modifier": {"stat": f"{need}_carried"}}, bind(AMOUNT, "stats.Modifier.add", kind, copy=True))
                   for need, kinds in (("hunger", FOODS), ("thirst", ["gourd_water"])) for kind in kinds]


def test_hook():
    """For the scenarios, bound to no key: the thirst left at its last drop (parch), both gauges full (slake)."""
    return [entity(None, on("parch", "thirst", AMOUNT, 0.05)),
            *[entity(None, on("slake", need, AMOUNT, FULL)) for need in ("hunger", "thirst")]]


def kept_full(player):
    """For play.py, a long play that is not about eating: slake fills both gauges before either runs out. It takes no
    tick of its own: what is played is not moved by it."""
    wait = player.wait

    def full(ticks):
        left = player.see(f"hunger.{AMOUNT}", f"thirst.{AMOUNT}")
        if ticks > 1 and None not in left and min(left) < SPOKEN + 5:
            player.set("slake")
            wait(1)
            player.set("slake", 0)
            return wait(ticks - 1)
        return wait(ticks)

    player.wait = full
    return player


def nights():
    """A night takes a little, never the last of it."""
    return [entity(None, {"reserve.Purchase": {"action": "rested", "kind": need, "price": price}})
            for need, price in NIGHT.items()]


def belly():
    """Raw water (raw_drunk): what was eaten goes faster until the stomach settles. Drunk again, it hurts as long again."""
    drain = "reserve.Reserve.drain"
    fed = while_on("gauges_rest", True)
    return [
        entity(None, press("raw_drunk", "belly_aches", 240), while_on("belly_hurts", True)), flag("belly_hurts", "belly_aches", "belly_rests"),
        flag("spring_known", "belly_aches"), entity(None, press("drinks_spring", "spring_tried"), while_on("spring_known", True)), entity(None, press("drinks_spring", "spring_again"), while_on("spring_known")),
        entity("belly", tag("belly"), {"reserve.Reserve": {
            "kind": "heat", "amount": 0, "max": ACHES, "drain": 1, "empty_action": "belly_rests"}}),
        *[entity(None, on(start, "belly", AMOUNT, ACHES)) for start in ("raw_drunk", "belly_aches")],
        entity(None, on("belly_aches", "hunger", drain, round(SICK * DRAIN["hunger"], 5)), fed),
        entity(None, on("belly_rests", "hunger", drain, DRAIN["hunger"]), fed),
    ]


def meals():
    """What one holds is eaten, one at a time (uses_<kind>); the gourd is drunk from."""
    fed = lambda action, *when: entity(None, {"reserve.Purchase": {
        "action": f"uses_{action}", "kind": action, "price": 1, "done_action": FOODS[action][0]}}, *when)
    return [
        entity(None, {"reserve.Purchase": {"action": "uses_gourd", "kind": "gourd_water", "price": 1, "done_action": "drank_water", "refused_action": "gourd_empty"}}),
        flag("full_up", "eaten_enough", "could_eat"), entity(None, watch("hunger", AMOUNT, "eaten_enough", FULL_UP, once=False)),
        entity(None, watch("hunger", AMOUNT, "could_eat", -1, FULL_UP - 0.01, once=False)),
        # (what is drunk as well is never refused)
        *[fed(kind, *([] if "thirst" in gives else [while_on("full_up", True)])) for kind, (_, gives) in FOODS.items()],
        *[entity(None, press(f"uses_{kind}", "not_hungry"), while_on("full_up")) for kind, (_, gives) in FOODS.items() if "thirst" not in gives],
        entity(None, press("uses_coconut", "bites_nut")),
        *[entity(None, add(action, need, AMOUNT, value)) for action, gives in (*[(drink, SIP) for drink in ("drank_water", "drinks", "drinks_spring")], *FOODS.values())
          for need, value in gives.items()],
        *[entity(None, {"sound.Sound": {"sound": sound, "variants": many, "action": action, "pitch_spread": 0.05}}) for sound, many, action in (
            ("take_fruit_1", 3, "got_coconut_open"), ("knap_1", 2, "nut_opens"), ("knock_1", 2, "bites_nut"), ("take_shell_1", 3, "got_shell_cooked"), ("sizzle", 1, "shell_ready"))],
    ]


def nut():
    """A coconut on the ground, fallen, or thrown there: it is picked up whole, or a blow of the hatchet opens it, and it is then
    picked up open. (The same thing in both cases: what falls again waits until neither is left: stores.comes_back.)"""
    from pieces import drawn, taken      # (see looking_out)

    look = lambda up: bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=1.2, out_high=1.2 * up)
    lies = {"transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"offset": 0, "lean": 1}}
    shape = {"collision3d.Sphere": {"radius": 0.5}}
    model, scale = drawn("coco_ouverte", ("noix_de_coco_c", 1.2))
    whole = {**lies, "model3d.Model": {"model": "noix_de_coco_a", "scale": 1.2}, **shape,
             "interact3d.Usable": {"prompt": "do.take_coconut", "action": "got_coconut", "vanish": True, **taken("coconut")}, **look(1.15),
             "strike3d.Sturdy": {"material": "wood", "strength": 1, "broken_action": "nut_opens"}, "strike3d.Stage": {"over": 0, "upto": 1}}
    opened = entity("opened", {"transform3d.Position": {}, "transform3d.Attach": {}, "terrain3d.OnGround": {"offset": 0, "lean": 1},
                               "strike3d.Stage": {"over": -1, "upto": 0}, "transform2d.Hidden": {}, "transform2d.Disabled": {}},
                    {"model3d.Model": {"model": model, "scale": scale}, **shape, "interact3d.Usable": {
                        "prompt": "do.take_open_nut", "action": "got_coconut_open", "vanish": True, **taken("coconut_open")}})
    thrown = {**whole, "interact3d.PutDown": {"from": "walker", "distance": 1.1, "spread": 28, "fall": 3}}
    return [{"schema_version": 1, "name": name, "components": made, "parts": [opened]} for name, made in (("coconut", whole), ("dropped_coconut", thrown))]


def blur():
    """The view clouds as the last tenth goes. Hunger leads it; thirst takes it over only once it is low."""
    lead = {"low": BLURRED, "high": 0, "out_low": 0, "out_high": 0.9}
    return [
        entity(None, bind(AMOUNT, "postfx.Effects.blur", "hunger", "day", **lead)),
        flag("parched", "thirst_blurs", "thirst_clears"),
        entity(None, watch("thirst", AMOUNT, "thirst_clears", BLURRED + 0.5, FULL + 1, once=False)),
        entity(None, bind(AMOUNT, "postfx.Effects.blur", "thirst", "day", **lead, rests=True), while_on("parched")),
    ]


def flag(name, turned_on, off=None):
    return entity(name, tag(name), toggle(turned_on, off))


def spot(name, at, rank, *when):
    return entity(name, {"transform3d.Position": xyz(at[0], 0, at[1]), "terrain3d.OnGround": {"offset": FEET},
                         "checkpoint.Spot": {"rank": rank}}, *when)


def fainting():
    """Out, the things left there, carried home, awake."""
    free = while_on("may_faint", False, "rowing", True)
    return [
        # Not while held (a talk, a sleep, the end), nor in the boat.
        flag("may_faint", "let_go", "hold_still"),
        *[entity(None, {"rules.Watch": {"source": need, "own": False, "field": AMOUNT, "min": -1, "max": 0,
                                        "action": "faint"}}, free) for need in ("hunger", "thirst")],
        entity(None, press("faint", "hold_still")), entity(None, press("faint", "go_dark", 60)),
        entity(None, press("faint", "drop_things", 130)), entity(None, press("faint", "wake_up", 160)),
        entity("carried_back", {"checkpoint.Return": {
            "action": "wake_up", "source": "walker", "x": "transform3d.Position.x", "y": "transform3d.Position.y",
            "z": "transform3d.Position.z", "done_action": "woke"}}),
        entity(None, on("woke", "walker", "transform3d.Velocity.y", 0)),
        entity(None, on("woke", "walker", "fps3d.Look.pitch", -6)),  # one comes to looking around, not at the ground
        # Some hours later, and the day goes on from there.
        entity(None, add("woke", "day", "blend.Blend.now", AWAY)),
        entity(None, add("woke", "day", "tween2d.Settle.toward", AWAY)),
        entity(None, add("woke", "turn", VALUE, AWAY)),  # the same hour, as days.py tells what comes at it
        *[entity(None, on("woke", need, AMOUNT, FULL / 2)) for need in ("hunger", "thirst")],
        entity(None, press("woke", "go_light", 60)), entity(None, press("woke", "let_go", 130)),
        # Who brought us back: Maelle, once she is ashore.
        flag("she_is_here", "home_told"),
        entity(None, press("woke", "woke_found", 180), while_on("she_is_here")),
        entity(None, press("woke", "woke_alone", 180), while_on("she_is_here", True)),
        entity(None, press("woke", "save_game", 240)),
    ]


def spared():
    """While the great fire is answered, and from the moment the house stands, the gauges stop: no one drops in the
    middle of a scene. One that is nearly empty is brought back above the thought first, so the view is clear."""
    made = [flag("gauges_rest", "gauges_stop", "gauges_go")]
    for start, end in SPARED:
        made += [entity(None, press(start, "gauges_stop"))] + ([entity(None, press(end, "gauges_go"))] if end else [])
    for need, rate in DRAIN.items():
        low = f"{need}_low"
        made += [flag(low, low, f"{need}_fine"),
                 entity(None, watch(need, AMOUNT, low, -1, SPOKEN + 5, once=False)),
                 entity(None, watch(need, AMOUNT, f"{need}_fine", SPOKEN + 5.5, FULL + 1, once=False))]
        for start, end in SPARED:
            made += [entity(None, on(start, need, AMOUNT, SPOKEN + 5), while_on(low)),
                     entity(None, on(start, need, "reserve.Reserve.drain", 0))]
            if end:
                made.append(entity(None, on(end, need, "reserve.Reserve.drain", rate)))
    return made


def looking_out(home):
    """Under a roof one comes to looking out, not into the thatch: the way it was placed is remembered. (story.home)"""
    # (here, not at the top: play.py imports this file without the paths that pieces.py wants)
    from pieces import number

    faces = f"{home}_faces"
    return [
        number(faces), entity(None, on(f"{home}_placed", faces, VALUE, 0, **{"from": "planner", "from_field": "build3d.Builder.yaw"})),
        entity(None, press(f"{home}_placed", f"{home}_turns", 2)), entity(None, add(f"{home}_turns", faces, VALUE, 180)),
        entity(None, press("woke", f"face_{home}", 10), while_on(f"in_{home}")),
        entity(None, on(f"face_{home}", "walker", "fps3d.Look.yaw", 0, **{"from": faces, "from_field": VALUE})),
    ]


def sack():
    """The sack, where the castaway last fell with something to leave. It is taken back and never goes."""
    walker = {"from": "walker"}
    return [
        flag("sack_waits", "sack_dropped", "sack_taken"),
        {"name": "sack", "prefab": "sack"},
        *[entity(None, on("sack_dropped", "sack", f"transform3d.Position.{axis}", 0,
                          from_field=f"transform3d.Position.{axis}", **walker)) for axis in ("x", "z")],
        entity(None, press("sack_dropped", "sack_left", 420)),
    ]


def sack_prefab(model="sac_affaires"):
    there = there_while("sack_waits")
    return {"schema_version": 1, "name": "sack", "components": {
        "tag.Tag": {"tag": "sack"}, "transform3d.Position": {"x": 0, "y": -50, "z": 0},
        "terrain3d.OnGround": {"offset": 0},
        "reserve.Stash": {"put": "drop_things", "take": "take_sack", "put_action": "sack_dropped",
                          "take_action": "sack_taken"}},
        "parts": [{"components": {"reserve.Reserve": {"kind": kind, "amount": 0, "max": 9999}}} for kind in CARRIED] + [
            {"components": {
                "transform3d.Position": {}, "transform3d.Attach": {}, "model3d.Model": {"model": model},
                "collision3d.Sphere": {"radius": 0.8}, "build3d.Footprint": {"width": 0.9, "depth": 0.9},
                "interact3d.Usable": {"prompt": "do.sack", "action": "take_sack"}, **there}}]}


def everything(at):
    """at: the places of the story (story.places), with where one woke on the first morning under "start"."""
    return [*gauges(), *test_hook(), *nights(), *belly(), *meals(), *blur(), *fainting(), *spared(), *sack(),
            spot("wake_on_the_beach", at["start"], BEACH)]


def by_the_fire(at):
    """Where one wakes."""
    return [spot("wake_by_the_fire", (at[0] + 1.6, at[1] + 1.0), FIRE, while_on("fire_lit"))]


def furnish(prefabs):
    """A place to wake at in what is built to sleep in, open once it stands. Where: above the floor, and towards the
    front under a roof that slopes down to the ground."""
    homes = {"shelter": (SHELTER, (0, FEET, 1.0)), "cabin": (CABIN, (0.2, 0.68 + FEET, -0.3))}
    part = {"transform3d.Position": {}}
    for one in prefabs:
        if one["name"] in homes:
            rank, at = homes[one["name"]]
            one["parts"].append(entity(f"wake_in_{one['name']}", {
                "transform3d.Position": {}, "transform3d.Attach": xyz(*at), "checkpoint.Spot": {"rank": rank},
                "build3d.InStage": {"first": one["components"]["build3d.Site"]["stages"]},
                "transform2d.Hidden": {}, "transform2d.Disabled": {}}))
            one["parts"] += [
                # The night of the storm nobody sleeps before it is over, and the bed says so (days.py).
                entity("sleepless", part, {"transform3d.Attach": xyz(*BEDS[one["name"]][0]), "collision3d.Sphere": {"radius": BEDS[one["name"]][1]},
                                           "interact3d.Usable": {"prompt": "do.sleep", "action": "storm_awake", "range": 4.5}},
                       while_on("storm_near", False, f"{one['name']}_up"))]
    return prefabs


def said(words):
    """What is thought or heard of it, every time it happens; what cannot wait cuts what is being said."""
    return [entity(f"starts_{talk}", {"dialogue.Start": {
        "action": action, "talk": talk, "on": "thoughts", "busy": 2 if action in words.URGENT else 1}})
        for action, talk in {**words.THOUGHTS, **words.CHATTER}.items()]


def screen(hud):
    """Two small gauges in the bottom left corner, a picture before each, which beats when the castaway thinks of it."""
    made = []
    for row, (need, picture, colour) in enumerate((("hunger", "grilled_fish", (217, 160, 102)),
                                                   ("thirst", "drop", (127, 184, 216)))):
        made += hud.gauge(None, need, AMOUNT, high=FULL, at=(0, 1), dy=-29 - 42 * (1 - row), length=126, colour=colour,
                          dx=126, picture=picture, beats=SPOKEN, size=34, thick=8)
    made += hud.gauge(None, "gourd_water", AMOUNT, high=3, at=(0, 1), dy=-29, length=54, colour=(127, 184, 216), dx=262,
                      picture="gourd", size=32, thick=8, when=hud.when("has_gourd", "toggle.Toggle.on"))
    # What the water is like, and where it is.
    for words, action in (("raw_water", "spring_tried"), ("raw_again", "spring_again"), ("gourd_raw", "fills_gourd_raw"), ("gourd_safe", "fills_clean"), ("gourd_empty", "gourd_empty"),
                          ("gourd_made", "gourd_made"), ("nut_whole", "bites_nut"), ("nut_open", "nut_opens"), ("not_hungry", "not_hungry")):
        made += hud.news(f"say.{words}", action, size=27, seconds=3, at=(0.5, 0.42), colour=(236, 232, 222))
    for gain, actions in (("drank", ("drank_water", "drinks")), ("ate_fish", ("eats",)), ("ate_shell", ("eats_shell",)), ("ate_shell_raw", ("ate_shell_raw",)),
                          ("ate_dried", ("ate_dried",)), ("ate_nut", ("drank_nut",)), ("ate_raw", ("ate_raw",))):
        for action in actions:
            made += hud.news(f"gain.{gain}", action, size=27, seconds=1.4, at=(0.5, 0.36), colour=(236, 232, 222))
    return made
