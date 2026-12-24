"""Settling in, in games/ilot: once Maelle is home, all there is to do before the great fire, in the order the player
likes (words_home.WORKS). Here the wreck, that is taken apart, and the cabin of Maelle; the rain is in water.py, the
fish and the stores of a week in stores.py, what she is asked to do in tasks.py.

Flags (toggles) that the screen reads too: wreck_told (she let the player touch her ship), wreck_down, has_cabin_two."""

import math

from kit import (add, entity, on, press, rgb, tag, there_while, toggle, watch, while_on, xyz)

AMOUNT, VALUE, SHARE = "reserve.Reserve.amount", "rules.Number.value", "strike3d.Sturdy.share"
NEEDED = ("salvage", "cabin_two", "rainwater", "dryer", "week")   # what ends the step
WORKS = (*NEEDED, "tasks")          # the lines of the objective: nobody has to ask Maelle for help
WRECK_YAW = 30
LOADS, PLANKS = 9, 6                # the wreck gives its planks in so many times, so many each time
ROPES = (2, 4, 6, 7, 8)             # the loads that bring a rope too
FINDS = {2: "found_bowl", 5: "found_letter"}
SAIL = 3                            # the load that brings the canvas
CABIN_PLANKS = 24                   # what her cabin takes, with the rest
TAKES = {                           # what each work is made of
    "cabin_two": {"plank": CABIN_PLANKS, "wood": 8, "leaf": 6, "rope": 2}, "rainwater": {"plank": 4, "canvas": 1, "rope": 1},
    "dryer": {"wood": 6, "rope": 2}}
BLOWS = 6                           # of the hatchet, for a load, out of rhythm
HER_SIDE = 4.6                      # metres from the middle of her cabin to where she looks at it, on the side of the sea


PLACED = ("cabin_two", "rainwater", "dryer")    # the pages of the notebook


def flag(name, turned_on, off=None, *more):
    return entity(name, tag(name), toggle(turned_on, off), *more)


def during(*also):
    return while_on("step_settle", False, *also)


def by_the_wreck(wreck, along, out):
    """A place beside the wreck: along its keel, out from it towards the camp."""
    turn = math.radians(WRECK_YAW)
    return (wreck[0] + along * math.cos(turn) + out * math.sin(turn),
            wreck[1] - along * math.sin(turn) + out * math.cos(turn))


# -------------------------------------------------------------------------------------- the wreck
def wreck_prefab():
    """It comes apart in four pictures, under the hatchet: whole, less its planking, less its deck, then its keel, that
    stays. Nothing of it can be struck before Maelle agrees."""
    def part(name, *more, at=(0, 0, 0)):
        return entity(name, {"transform3d.Position": {}, "transform3d.Attach": {**xyz(*at)}}, *more)

    def box(width, height, depth):
        return {"collision3d.Box": {"width": width, "height": height, "depth": depth}, "collision3d.Solid": {}}

    pictures = (("epave", 2 / 3, 1), ("epave_sans_bordage", 1 / 3, 2 / 3), ("epave_sans_pont", 0, 1 / 3), ("epave_quille", -1, 0))
    unseen = {"transform2d.Hidden": {}, "transform2d.Disabled": {}}
    return {"schema_version": 1, "name": "wreck", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"offset": -0.2}, **tag("wreck"),
        "strike3d.Sturdy": {"material": "wood", "strength": LOADS * BLOWS * 2, "hit_action": "chop",
                            "broken_action": "keel_reached"},
        **while_on("wreck_told")}, "parts": [
        *[part(f"wreck_{i}", {"model3d.Model": {"model": model},
                              "strike3d.Stage": {"over": round(over, 4), "upto": round(upto, 4)}}, unseen if i else {})
          for i, (model, over, upto) in enumerate(pictures)],
        part("hull", box(11.4, 4, 5.2), {"strike3d.Stage": {"over": 0, "upto": 1}}, at=(-4.4, 1.6, -0.6)),
        part("ribs", box(8, 2.4, 2.6), {"strike3d.Stage": {"over": 0, "upto": 1}}, at=(5.4, 1, -0.9)),
        part("keel", box(17, 0.9, 0.9), at=(0.8, 0.1, -1.4)),
        # Around these, until she agrees: a blow does nothing but say whose ship it is. Before she is home nobody knows:
        # it only says that the hatchet is not enough.
        *[part(f"{whose}_{name}", box(*(side + 0.2 for side in size)), when,
               {"strike3d.Sturdy": {"material": "frame", "strength": 0, "hit_action": answer}}, at=at)
          for whose, answer, when in (("hers", "not_yet", there_while("step_settle", False, "wreck_told", True)),
                                      ("nobodys", "wreck_solid", there_while("wreck_nobodys")))
          for name, size, at in (("hull", (11.4, 4, 5.2), (-4.4, 1.6, -0.6)), ("ribs", (8, 2.4, 2.6), (5.4, 1, -0.9)))],
        *[part(f"dust_{i}", {"strike3d.Stage": {"over": round(over, 4), "upto": round(upto, 4)}, "particles3d.Emitter": {
            "burst": 50, "rate": 0, "lifetime": 2.4, "speed": 1.2, "speed_spread": 0.8, "spread": 80, "gravity": 0.3,
            "size": 0.3, "end_size": 1.3, "shape": 4, "opacity": 0.3, "opacity_end": 0, "wind": 0.6, "area_x": 4.5, "area_y": 1, "area_z": 2, **rgb(0xB49A80),
            **rgb(0xD0BEA8, "end_")}}, unseen, at=(-4, 1.4, -0.5)) for i, (_, over, upto) in enumerate(pictures) if i],
    ]}


def wreck(at, mark):
    """What it gives as it goes, and where to strike it."""
    given = []
    for load in range(1, LOADS + 1):
        left = (LOADS - load) / LOADS
        given += [entity(None, watch("wreck", SHARE, f"load_{load}", -1, round(left + 1e-4, 5))),
                  entity(None, press(f"load_{load}", "planks_off")), entity(None, add(f"load_{load}", "plank", AMOUNT, PLANKS))]
        given += [entity(None, add(f"load_{load}", "rope", AMOUNT, 1))] if load in ROPES else []
        given += [entity(None, add(f"load_{load}", "canvas", AMOUNT, 1))] if load == SAIL else []
        given += [entity(None, press(f"load_{load}", FINDS[load], 60))] if load in FINDS else []
    return [
        {"name": "wreck", "prefab": "wreck", "components": {
            "transform3d.Position": xyz(at[0], 0, at[1]), "transform3d.Rotation": {"yaw": WRECK_YAW}}},
        *given, entity(None, press("not_yet", "knock")), entity(None, press("wreck_solid", "knock")),
        entity("wreck_nobodys", tag("wreck_nobodys"), {"toggle.Toggle": {"on": True, "off": "begin_settle"}}),
        flag("wreck_told", "wreck_is_told"), flag("wreck_down", "keel_reached"),
        mark("wreck", by_the_wreck(at, -4, 2.6), 2.2, there_while("wreck_told", False, "wreck_down", True), near=5),
    ]


# -------------------------------------------------------------------------------------- Maelle
def ear():
    """What is spoken to, on her body (docs/GESTES.md: a shape at the height of the chest), and the golden point over
    her head when she has something to say."""
    part = {"transform3d.Position": {}}
    listens = entity("ear", part, {
        "transform3d.Attach": xyz(0, 0.25, 0), "collision3d.Sphere": {"radius": 0.7},
        "interact3d.Usable": {"prompt": "do.talk_maelle", "action": "talk_maelle", "range": 4}}, while_on("she_listens", False, "held_still", True))
    return listens


def over_her(name, spark, *when):
    return entity(f"mark_{name}", {"transform3d.Position": {}, "transform3d.Attach": xyz(0, 1.35, 0)}, spark, *when)


def talks():
    """What is said when one comes to her: first of her ship, then what goes with what is being done
    (words_home.AGAIN)."""
    return [
        # From her first morning until all three stand before the house.
        flag("she_listens", "begin_settle", "house_gathers"),
        # Her ship: nothing of it is touched before.
        entity(None, press("talk_maelle", "talk_wreck"), while_on("wreck_told", True)),
        flag("of_her_ship", "talk_wreck", "wreck_is_told"),
        entity(None, press("talked", "wreck_is_told"), while_on("of_her_ship")),
        # Her cabin, once it stands.
        flag("cabin_two_waits", "cabin_two_built", "she_thanked"),
        entity(None, press("talk_maelle", "talk_cabin_two"), while_on("cabin_two_waits")),
        flag("of_her_cabin", "talk_cabin_two", "she_thanked"),
        entity(None, press("talked", "she_thanked"), while_on("of_her_cabin")),
        # In between.
        flag("chats", "chat_on", "cabin_two_built"),
        entity(None, press("wreck_is_told", "chat_on", 2)), entity(None, press("she_thanked", "chat_on", 2)),
        entity(None, press("talk_maelle", "small_talk"), while_on("chats")),    # (tasks.py has what she is asked to do)
        entity(None, press("small_talk", "talk_salvage"), while_on("may_task", True, "wreck_down", True)),
        *asked(("planks", "has_cabin_two"), ("rainwater", "has_rainwater"), ("dryer", "has_dryer")),
    ]


def asked(*works):
    """The ship down, she says a word of the first of these works that is not done, or of anything."""
    made, asks = [entity(None, press("small_talk", "asks_1"), while_on("may_task", True, "wreck_down"))], "asks_1"
    for i, (talk, done) in enumerate(works, 2):
        made += [entity(None, press(asks, f"talk_{talk}"), while_on(done, True)), entity(None, press(asks, f"asks_{i}"), while_on(done))]
        asks = f"asks_{i}"
    return made + [entity(None, press(asks, "talk_any"))]


# ------------------------------------------------------------------------------------ the thread
def everything(wreck_at, mark):
    done = {"salvage": "keel_reached", "cabin_two": "she_thanked", "rainwater": "rainwater_built", "dryer": "dryer_built",
            "week": "week_ready"}
    return [
        *wreck(wreck_at, mark), *talks(),
        flag("has_cabin_two", "cabin_two_built"), flag("cabin_two_told", "she_thanked"),
        # Each work has its word as it begins, whichever comes first.
        entity(None, press("begin_settle", "salvage_near", 660)),
        entity(None, press("salvage_near", "begin_salvage"), while_on("wreck_told", True, "held_still", True)),
        entity(None, press("load_2", "begin_cabin_two", 260)),
        entity(None, press(f"load_{SAIL}", "begin_rainwater", 260)), entity(None, press("load_6", "begin_dryer", 260)),
        # The notebook is spoken of each time there is enough for one more of its pages.
        *[entity(None, press(f"load_{load}", "opens_book", 30), while_on("all_placed", True)) for load in (3, 5, 7)],
        *[entity(None, watch(f"plan_{name}", "build3d.Plan.left", f"{name}_placed", 0, 0)) for name in PLACED],
        entity("placed_there", tag("placed_there"), {"rules.Number": {}}),
        *[entity(None, add(f"{name}_placed", "placed_there", VALUE, 1)) for name in PLACED],
        entity(None, watch("placed_there", VALUE, "none_to_place", len(PLACED))), flag("all_placed", "none_to_place"),
        # Her cabin is placed: she comes to see, and stands on the side of the sea.
        entity(None, watch("cabin_two", "build3d.Site.stage", "cabin_two_half", 1)),
        # What the next one takes is said until it is placed, one at a time.
        *[flag(f"wishes_{name}", f"begin_{name}", f"{name}_placed") for name in PLACED],
        *[flag(f"wants_{name}", f"asks_{name}", f"{name}_placed") for name in PLACED],
        entity(None, press("begin_cabin_two", "asks_cabin_two")),
        entity(None, press("begin_rainwater", "asks_rainwater"), while_on("wishes_cabin_two", True)),
        entity(None, press("cabin_two_placed", "asks_rainwater"), while_on("wishes_rainwater")),
        entity(None, press("begin_dryer", "asks_dryer"), while_on("wishes_cabin_two", True, "wishes_rainwater", True)),
        entity(None, press("rainwater_placed", "asks_dryer"), while_on("wishes_dryer")),
        entity(None, press("cabin_two_placed", "asks_dryer"), while_on("wishes_dryer", False, "wishes_rainwater", True)),
        entity(None, press("cabin_two_placed", "she_comes_to_see", 1)),
        entity(None, add("she_comes_to_see", "her_place", "transform2d.Position.x", HER_SIDE)),
        # All of it is done.
        entity("settled", tag("settled"), {"rules.Number": {}}),
        *[entity(None, add(done[work], "settled", VALUE, 1)) for work in NEEDED],
        entity(None, watch("settled", VALUE, "all_settled", len(NEEDED))), entity(None, press("all_settled", "done_settle", 90)),
    ]
