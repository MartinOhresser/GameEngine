"""Hunger and thirst of games/ilot.

Two stocks that empty by themselves. At a quarter the castaway thinks of it, at a tenth the view clouds, at nothing
they faint: the materials they carried stay in a sack where they fell (tools and what the story needs stay on them)
and they wake at the best shelter built, half fed. Nobody faints while someone speaks or aboard the boat: the gauge
waits. Through the scenes of the end the gauges stop.

One wakes on the beach with little left of either. Wherever one is, one eats and drinks what one holds (uses_<kind>, hands.py); raw
fish feeds little, a cooked one well (cook.py), and a coconut is opened with the hatchet first, on the ground. Raw water turns
the stomach: for a while the hunger goes faster (water.py).

How a gauge empties, is filled and lets one faint is in tools/gamekit/needs.py; here is what this island makes of it."""

from kit import AMOUNT, bind, entity, flag, press, while_on, xyz
from gamekit.needs import FEET, Gauge, Needs, looks_out, sack, sack_prefab as sack_of, wakes, wakes_in  # noqa: F401
from gamekit.water import Flask

SPOKEN = 25  # what is left when the castaway thinks of it
# In seconds from full to nothing; and one wakes on the first morning with little of either.
NEEDS = Needs({"hunger": Gauge(25 * 60, "hungry", "hungry_food", "has_food", "hunger_blurs"),
               "thirst": Gauge(18 * 60, "thirsty", "thirsty_gourd", "gourd_holds", "thirst_blurs")}, start=30, spoken=SPOKEN)
CARRIED = ("wood", "stick", "stone", "big_stone", "leaf", "fish", "rope", "plank", "coconut", "dried", "shell", "cooked", "shell_cooked", "coconut_open")
# What one meal or one drink gives back.
FLASK = Flask("gourd", 3, mixes=True)  # sips (mixes: what the game does today; Martin is asked whether it should)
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
AWAY = 2  # hours that have gone by when one comes to
BEDS = {"shelter": ((0, 0.35, -0.1), 0.75), "cabin": ((-1.33, 0.9, -0.45), 0.85)}  # where one lies down, and how large it is to the eye (story.py)
# The scenes of the end, where nothing runs out: from the first action of each pair to the second (none: for good).
SPARED = (("lights_beacon", "raft_lands"), ("house_built", None))
NIGHT = {"hunger": 12, "thirst": 18}  # what a night's sleep takes: less than the hours it skips


def gauges():
    return NEEDS.gauges({"hunger": FOODS, "thirst": ["gourd_water"]})


def test_hook():
    """For the scenarios, bound to no key: the thirst left at its last drop (parch), both gauges full (slake)."""
    return [*NEEDS.sets("parch", 0.05, ["thirst"]), *NEEDS.sets("slake", NEEDS.full)]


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


def belly():
    """Raw water (raw_drunk): what was eaten goes faster until the stomach settles. Drunk again, it hurts as long again."""
    return [
        entity(None, press("raw_drunk", "belly_aches", 240), while_on("belly_hurts", True)), flag("belly_hurts", "belly_aches", "belly_rests"),
        flag("spring_known", "belly_aches"), entity(None, press("drinks_spring", "spring_tried"), while_on("spring_known", True)), entity(None, press("drinks_spring", "spring_again"), while_on("spring_known")),
        *NEEDS.upsets("belly", "hunger", ("raw_drunk", "belly_aches"), "belly_aches", "belly_rests", ACHES, SICK, while_on("gauges_rest", True)),
    ]


def meals():
    """What one holds is eaten, one at a time (uses_<kind>); the gourd is drunk from."""
    return [
        FLASK.drunk(), *NEEDS.sated("hunger", FULL_UP), *NEEDS.eaten(FOODS, "hunger"), entity(None, press("uses_coconut", "bites_nut")),
        *NEEDS.gives([*[(drink, SIP) for drink in ("drank_water", "drinks", "drinks_spring")], *FOODS.values()]),
        *[entity(None, {"sound.Sound": {"sound": sound, "variants": many, "action": action, "pitch_spread": 0.05}}) for sound, many, action in (
            ("take_fruit_1", 3, "got_coconut_open"), ("knap_1", 2, "nut_opens"), ("knock_1", 2, "bites_nut"), ("take_shell_1", 3, "got_shell_cooked"), ("sizzle", 1, "shell_ready"))],
    ]


def nut():
    """A coconut on the ground, fallen, or thrown there: it is picked up whole, or a blow of the hatchet opens it, and it is then
    picked up open. (The same thing in both cases: what falls again waits until neither is left: stores.comes_back.)"""
    from hands import flies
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
    thrown = {**{name: part for name, part in whole.items() if name != "terrain3d.OnGround"}, **flies("dropped_coconut", "coconut")}
    return [{"schema_version": 1, "name": name, "components": made, "parts": [opened]} for name, made in (("coconut", whole), ("dropped_coconut", thrown))]


def fainting():
    """Out, the things left there, carried home, awake: not while held (a talk, a sleep, the end), nor in the boat."""
    return [
        *NEEDS.fainting(while_on("may_faint", False, "rowing", True), hours=AWAY),
        # Who brought us back: Maelle, once she is ashore.
        flag("she_is_here", "home_told"),
        entity(None, press("woke", "woke_found", 180), while_on("she_is_here")),
        entity(None, press("woke", "woke_alone", 180), while_on("she_is_here", True)),
        entity(None, press("woke", "save_game", 240)),
    ]


def sack_prefab():
    return sack_of(CARRIED, "sac_affaires")


def everything(at):
    """at: the places of the story (story.places), with where one woke on the first morning under "start"."""
    return [*gauges(), *test_hook(), *NEEDS.takes("rested", NIGHT), *belly(), *meals(), *NEEDS.blurs("hunger", "thirst"), *fainting(), *NEEDS.spared(SPARED), *sack(),
            wakes("wake_on_the_beach", at["start"], BEACH)]


def by_the_fire(at):
    """Where one wakes."""
    return [wakes("wake_by_the_fire", (at[0] + 1.6, at[1] + 1.0), FIRE, while_on("fire_lit"))]


def furnish(prefabs):
    """A place to wake at in what is built to sleep in, open once it stands. Where: above the floor, and towards the
    front under a roof that slopes down to the ground."""
    homes = {"shelter": (SHELTER, (0, FEET, 1.0)), "cabin": (CABIN, (0.2, 0.68 + FEET, -0.3))}
    part = {"transform3d.Position": {}}
    for one in prefabs:
        if one["name"] in homes:
            rank, at = homes[one["name"]]
            one["parts"].append(wakes_in(f"wake_in_{one['name']}", at, rank, one["components"]["build3d.Site"]["stages"]))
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
    """Two small gauges, and what is said of what one eats and drinks."""
    made = NEEDS.screen(hud, {"hunger": ("grilled_fish", (217, 160, 102)), "thirst": ("drop", (127, 184, 216))})
    # What the water is like, and where it is.
    for words, action in (("raw_water", "spring_tried"), ("raw_again", "spring_again"), ("gourd_raw", "fills_gourd_raw"), ("gourd_safe", "fills_clean"), ("gourd_empty", "gourd_empty"),
                          ("gourd_made", "gourd_made"), ("nut_whole", "bites_nut"), ("nut_open", "nut_opens"), ("not_hungry", "not_hungry")):
        made += hud.news(f"say.{words}", action, size=27, seconds=3, at=(0.5, 0.42), colour=(236, 232, 222))
    for gain, actions in (("drank", ("drank_water", "drinks")), ("ate_fish", ("eats",)), ("ate_shell", ("eats_shell",)), ("ate_shell_raw", ("ate_shell_raw",)),
                          ("ate_dried", ("ate_dried",)), ("ate_nut", ("drank_nut",)), ("ate_raw", ("ate_raw",))):
        for action in actions:
            made += hud.news(f"gain.{gain}", action, size=27, seconds=1.4, at=(0.5, 0.36), colour=(236, 232, 222))
    return made
