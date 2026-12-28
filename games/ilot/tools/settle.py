"""Settling in, in games/ilot: once Maelle is home, all that a life for two asks for, in the order the player likes. Here the
wreck, that may be taken apart for the planks it gives, and what Maelle says of all that; the rain is in water.py, the fish
and the stores in stores.py, what she is asked to do in tasks.py. Her cabin is the second one that is built (her_cabin):
the notebook has one recipe for them all.

Flags (toggles) that the screen reads too: wreck_told (she let the player touch her ship), wreck_down, has_cabin_two (she has a
cabin of her own)."""

import math

from pieces import AMOUNT, VALUE, drawn, on_ground, taken
from kit import (add, entity, on, press, rgb, tag, there_while, toggle, watch, while_on, xyz)

SHARE = "strike3d.Sturdy.share"
WRECK_YAW = 30
LOADS, PLANKS = 9, 6                # the wreck gives its planks in so many times, so many each time
ROPES = (2, 4, 6, 7, 8)             # the loads that bring a rope too
FINDS = {2: "found_bowl", 5: "found_letter"}
SAIL = 3                            # the load that brings the sail down
TAKES = {"rainwater": {"plank": 4, "leaf": 8, "rope": 2}, "dryer": {"stick": 8, "rope": 2}}      # what each work is made of
BLOWS = 6                           # of the hatchet, for a load, out of rhythm


WORDS = {"do.planks": ("Ramasser les planches", "Pick up the planks")}      # said here until words_home.py says it


def flag(name, turned_on, off=None, *more):
    return entity(name, tag(name), toggle(turned_on, off), *more)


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
          for whose, answer, when in (("hers", "not_yet", there_while("she_is_home", False, "wreck_told", True)),
                                      ("nobodys", "wreck_solid", there_while("wreck_nobodys")))
          for name, size, at in (("hull", (11.4, 4, 5.2), (-4.4, 1.6, -0.6)), ("ribs", (8, 2.4, 2.6), (5.4, 1, -0.9)))],
        *[part(f"dust_{i}", {"strike3d.Stage": {"over": round(over, 4), "upto": round(upto, 4)}, "particles3d.Emitter": {
            "burst": 50, "rate": 0, "lifetime": 2.4, "speed": 1.2, "speed_spread": 0.8, "spread": 80, "gravity": 0.3,
            "size": 0.3, "end_size": 1.3, "shape": 4, "opacity": 0.3, "opacity_end": 0, "wind": 0.6, "area_x": 4.5, "area_y": 1, "area_z": 2, **rgb(0xB49A80),
            **rgb(0xD0BEA8, "end_")}}, unseen, at=(-4, 1.4, -0.5)) for i, (_, over, upto) in enumerate(pictures) if i],
    ]}


def wreck(at):
    """What it gives as it goes, on the sand beside it, to be taken when one can carry it."""
    given, lying = [], drawn("tas_planches", ("tas_planches_a", 0.62))
    for load in range(1, LOADS + 1):
        left, pile = (LOADS - load) / LOADS, f"planks_lie_{load}"
        along, out = -9 + 2.6 * ((load - 1) % 5) + 1.3 * ((load - 1) // 5), 4.2 + 1.5 * ((load - 1) // 5)
        fields = taken("plank", PLANKS)
        rope = [entity(None, add(f"took_planks_{load}", "rope", AMOUNT, 1))] if load in ROPES else []
        given += [
            entity(None, watch("wreck", SHARE, f"load_{load}", -1, round(left + 1e-4, 5))), entity(None, press(f"load_{load}", "planks_off")),
            flag(pile, f"load_{load}", f"took_planks_{load}"), entity(None, press(f"took_planks_{load}", "got_plank")), *rope,
            entity(f"wreck_planks_{load}", on_ground(by_the_wreck(at, along, out), lean=1), {
                "transform3d.Rotation": {"yaw": WRECK_YAW + 17 * load % 40}, "model3d.Model": {"model": lying[0], "scale": lying[1]},
                "collision3d.Sphere": {"radius": 0.75}, "build3d.Footprint": {"width": 1.4, "depth": 0.9},
                "interact3d.Usable": {"prompt": "do.planks", "action": f"took_planks_{load}", **fields}}, there_while(pile))]
        given += [entity(None, press(f"load_{load}", FINDS[load], 60))] if load in FINDS else []
    return [
        {"name": "wreck", "prefab": "wreck", "components": {
            "transform3d.Position": xyz(at[0], 0, at[1]), "transform3d.Rotation": {"yaw": WRECK_YAW}}},
        *given, entity(None, press("not_yet", "knock")), entity(None, press("wreck_solid", "knock")),
        entity("wreck_nobodys", tag("wreck_nobodys"), {"toggle.Toggle": {"on": True, "off": "home_told"}}),
        flag("wreck_told", "wreck_is_told"), flag("wreck_down", "keel_reached"),
    ]


# -------------------------------------------------------------------------------------- Maelle
def ear():
    """What is spoken to, on her body (docs/GESTES.md: a shape at the height of the chest)."""
    part = {"transform3d.Position": {}}
    listens = entity("ear", part, {
        "transform3d.Attach": xyz(0, 0.25, 0), "collision3d.Sphere": {"radius": 0.7},
        "interact3d.Usable": {"prompt": "do.talk_maelle", "action": "talk_maelle", "range": 4}}, while_on("she_listens", False, "held_still", True))
    return listens


def talks():
    """What is said when one comes to her: first of her ship, then what goes with what is being done
    (words_home.AGAIN)."""
    return [
        # From her first morning until all three stand before the house.
        flag("she_listens", "home_told", "house_gathers"),
        # Her ship: nothing of it is touched before.
        entity(None, press("talk_maelle", "talk_wreck"), while_on("wreck_told", True)),
        flag("of_her_ship", "talk_wreck", "wreck_is_told"),
        entity(None, press("talked", "wreck_is_told"), while_on("of_her_ship")),
        # Her cabin, once it stands.
        flag("cabin_two_waits", "her_cabin_built", "she_thanked"),
        entity(None, press("talk_maelle", "talk_cabin_two"), while_on("cabin_two_waits")),
        flag("of_her_cabin", "talk_cabin_two", "she_thanked"),
        entity(None, press("talked", "she_thanked"), while_on("of_her_cabin")),
        # In between.
        flag("chats", "chat_on", "her_cabin_built"),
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


# ------------------------------------------------------------------------------------- her cabin
def for_her():
    """What goes with every cabin (story.families): one that is built while another stands is to spare, and may be Maelle's."""
    return [
        entity(None, press("cabin_built", "cabin_to_spare"), while_on("has_cabin")), flag("cabin_spare", "cabin_to_spare", "cabin_down"),
        flag("cabin_hers", "cabin_is_hers", "cabin_down"), entity(None, press("cabin_down", "her_cabin_down"), while_on("cabin_hers")),
        *[entity(None, on("cabin_is_hers", "her_cabin", f"transform3d.{field}", 0, **{"from": "cabin", "from_field": f"transform3d.{field}"}))
          for field in ("Position.x", "Position.z", "Rotation.yaw")],
        entity(None, press("cabin_is_hers", "her_cabin_built", 2)),
    ]


def her_cabin(many):
    """The second cabin that stands is hers, from the day she is ashore: she takes the first there is to spare. Another one, should
    hers be taken down."""
    made, asks = [entity(None, press(start, "her_cabin_asked", wait), while_on("seeks_cabin")) for start, wait in (
        ("cabin_to_spare", 1), ("her_cabin_down", 5), ("she_moves_in", 1))], "her_cabin_asked"
    for number in range(1, many + 1):
        spare = f"cabin_spare_{number}"
        made += [entity(None, press(asks, f"cabin_is_hers_{number}"), while_on(spare)), entity(None, press(asks, f"her_cabin_not_{number}"), while_on(spare, True))]
        asks = f"her_cabin_not_{number}"
    return [
        *made, {"name": "her_cabin", "prefab": "her_cabin"}, entity(None, press("home_told", "she_moves_in", 60)),
        flag("seeks_cabin", "she_seeks", "her_cabin_built"), *[entity(None, press(start, "she_seeks")) for start in ("home_told", "her_cabin_down")],
        flag("has_cabin_two", "her_cabin_built", "her_cabin_down"), flag("cabin_two_told", "she_thanked"),
    ]


# ------------------------------------------------------------------------------------ the thread
def everything(wreck_at):
    return [
        *wreck(wreck_at), *talks(),
        # Each work has its word as it begins, whichever comes first.
        entity(None, press("load_2", "begin_cabin_two", 260)),
        entity(None, press(f"load_{SAIL}", "begin_rainwater", 260)), entity(None, press("load_6", "begin_dryer", 260)),
    ]
