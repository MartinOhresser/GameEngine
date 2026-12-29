"""What a fire does to what is put on it, in games/ilot: whoever holds a raw fish before the spit hangs it there, whoever holds a
shellfish lays it on the stones around the flames; it browns in plain sight, and is taken back in the hand once it is done.
Several are there at once, each for itself.

All of it belongs to one fire (story.hearth). The spit is added to it later (spit_set); until then a fish has nothing to
hang from, and it is said.

What the rest of the game hears: grills (something was put there), fish_ready and shell_ready, got_cooked and
got_shell_cooked, no_spit."""

import math

from kit import add, bind, both, entity, on, press, rgb, tag, there_while, watch, while_on, xyz
from pieces import AMOUNT, VALUE, flag, number, spend, taken, usable

ACROSS = -14            # degrees: how the spit is turned over the hearth
# kind: what it becomes, the seconds it takes, (model, scale) raw then done, what it browns to, and its places from the
# middle of the fire: (how far, the way there, how high, how it is turned), degrees and metres.
FOODS = {
    "fish": ("cooked", 25, ("dorade_broche_crue", 1), ("dorade_broche_doree", 1), (226, 178, 132),
             [(0.25, 90 + ACROSS, 0.915, ACROSS), (0.25, 270 + ACROSS, 0.915, ACROSS)]),
    "shell": ("shell_cooked", 12, ("coquillage_b", 1.6), ("coquillage_cuit", 1.6), (214, 160, 120), [(0.62, way, 0.19, way + 90) for way in (25, 150, 270)]),
}

WORDS = {       # said here until words_home.py says it
    "do.put_spit": ("Poser la broche", "Set the spit"),
}
LAYS = {"fish": "grill", "shell": "cook"}       # what one is told one may do with it: do.<this>


def rules(fire):
    """What goes on over it, without its looks."""
    made = [flag("has_spit", "spit_set", "fire_down"), *both("spit_hot", "fire_lit", "has_spit"), *both("spit_misses", "fire_lit", "has_spit", True),
            *both("spit_is_told", "spit_misses", "some_done", True),
            usable("lay_fish_bare", "no_spit", fire, while_on("spit_is_told", False, "holds_fish"), radius=0.75, height=0.45),
            # What is done comes off before anything else is put there, wherever one looks at the fire.
            number("all_done"), flag("some_done", "some_is_done", "none_is_done"),
            entity(None, watch("all_done", VALUE, "some_is_done", 1, 99, once=False)), entity(None, watch("all_done", VALUE, "none_is_done", -1, 0, once=False)),
            entity(None, on("fire_down", "all_done", VALUE, 0)),
            # (until it is built on the fire from the notebook, it is carried, and set here: these two lines go then)
            usable("put_spit", "puts_spit", fire, while_on("has_spit", True, "carries_spit"), radius=0.6, height=0.6),
            entity(None, spend("puts_spit", "spit", 1, "spit_set"))]
    for kind, (done, seconds, *_, places) in FOODS.items():
        many, room = len(places), f"{kind}_room"
        made += [
            number(f"{kind}_laid"), flag(room, f"{room}_opens", f"{room}_closes", on=True),
            entity(None, watch(f"{kind}_laid", VALUE, f"{room}_closes", many, once=False)), entity(None, watch(f"{kind}_laid", VALUE, f"{room}_opens", -1, many - 1, once=False)),
            *both(f"{kind}_wanted", "spit_hot" if kind == "fish" else "fire_lit", room), entity(None, on("fire_down", f"{kind}_laid", VALUE, 0)),
            *both(f"{kind}_goes_on", f"{kind}_wanted", "some_done", True), flag(f"{kind}_done", f"{kind}_is_done", f"{kind}_is_taken"),
            number(f"{kind}_browned"), entity(None, on("fire_down", f"{kind}_browned", VALUE, 0)),
            entity(None, watch(f"{kind}_browned", VALUE, f"{kind}_is_done", 1, many, once=False)), entity(None, watch(f"{kind}_browned", VALUE, f"{kind}_is_taken", -1, 0, once=False)),
            usable("take_cooked", f"picks_up_{kind}", fire, while_on(f"{kind}_done"), radius=0.75, height=0.45, **taken(done)),
            entity(None, press(f"picks_up_{kind}", f"finds_{kind}_1")),
            usable(LAYS[kind], f"lays_{kind}", fire, while_on(f"{kind}_goes_on", False, f"holds_{kind}"), radius=0.75, height=0.45),
            entity(None, spend(f"lays_{kind}", kind, 1, f"tries_{kind}_1"))]
        for i in range(1, many + 1):
            lies, is_done, left = f"lies_{kind}_{i}", f"done_{kind}_{i}", f"left_{kind}_{i}"
            puts, takes, cooks = f"puts_{kind}_{i}", f"takes_{kind}_{i}", f"cooks_{kind}_{i}"
            made += [
                # At the first free place; with none left it stays in the hand. (tries_, for the copies of a fire number lays_<kind>.)
                entity(None, press(f"tries_{kind}_{i}", puts), while_on(lies, True)),
                entity(None, press(f"tries_{kind}_{i}", f"tries_{kind}_{i + 1}") if i < many else add(f"tries_{kind}_{i}", kind, AMOUNT, 1), while_on(lies)),
                flag(lies, puts, takes), flag(is_done, cooks, takes), entity(None, press(puts, "grills")),
                entity(None, add(puts, f"{kind}_laid", VALUE, 1)), entity(None, add(takes, f"{kind}_laid", VALUE, -1)),
                *[entity(None, add(when, count, VALUE, by)) for when, by in ((cooks, 1), (takes, -1)) for count in (f"{kind}_browned", "all_done")],
                entity(None, press(f"finds_{kind}_{i}", takes), while_on(is_done)),
                *([entity(None, press(f"finds_{kind}_{i}", f"finds_{kind}_{i + 1}"), while_on(is_done, True))] if i < many else []),
                # The seconds it still takes: they only go by over flames.
                entity(left, tag(left), {"reserve.Reserve": {"kind": "heat", "amount": 0, "fill": 0, "max": seconds, "drain": 1, "empty_action": cooks}},
                       while_on("fire_lit", False, lies)),
                entity(None, on(puts, left, AMOUNT, seconds)), entity(None, press(cooks, f"{kind}_ready")), entity(None, press(takes, f"got_{done}")),
                # A fire that is taken apart gives back what was on it.
                entity(None, add("fire_down", kind, AMOUNT, 1), while_on(lies, False, is_done, True)), entity(None, add("fire_down", done, AMOUNT, 1), while_on(is_done)),
                *[entity(None, on("fire_down", one, "toggle.Toggle.on", 0)) for one in (lies, is_done)],
            ]
    return made


def looks():
    """The parts of the fire that show it, and give it back: each kind at each place, raw, then done."""
    part = {"transform3d.Position": {}}
    parts = [entity("spit", part, there_while("has_spit"), {"transform3d.Attach": {"yaw": ACROSS}, "model3d.Model": {"model": "broche"}})]
    for kind, (done, seconds, raw, cooked, browns, places) in FOODS.items():
        for i, (far, way, high, turned) in enumerate(places, 1):
            x, z = far * math.sin(math.radians(way)), far * math.cos(math.radians(way))
            lies, is_done, left = f"lies_{kind}_{i}", f"done_{kind}_{i}", f"left_{kind}_{i}"
            at = lambda up=0.0: {"transform3d.Attach": {**xyz(x, high + up, z), "yaw": turned}}
            seen = lambda model: {"model3d.Model": {"model": model[0], "scale": model[1]}}
            parts += [
                entity(f"raw_{kind}_{i}", part, at(), tag(f"raw_{kind}_{i}"), seen(raw), there_while(lies, False, is_done, True)),
                entity(None, part, at(), seen(cooked), there_while(is_done)),
                entity(None, part, at(0.1), {"particles3d.Emitter": {
                    "rate": 7, "lifetime": 1.8, "speed": 0.6, "spread": 14, "size": 0.08, "end_size": 0.32, "size_spread": 0.35, "wind": 0.4, "wander": 0.2,
                    "shape": 4, "appear": 0.2, "vanish": 0.2, "opacity": 0.2, "opacity_end": 0.0, **rgb(0xE8E2DA), **rgb(0xC8C4C2, "end_")}}, there_while("fire_lit", False, lies)),
                entity(None, part, at(0.05), {"collision3d.Sphere": {"radius": 0.3}, "interact3d.Usable": {
                    "prompt": "do.take_cooked", "action": f"takes_{kind}_{i}", **taken(done)}}, while_on(is_done)),
                *[entity(None, bind(AMOUNT, f"model3d.Model.{channel}", left, f"raw_{kind}_{i}", low=0.85 * seconds, high=0, out_low=255, out_high=brown))
                  for channel, brown in zip(("red", "green", "blue"), browns)]]
    for one in parts:
        one["components"].update({"transform2d.Hidden": {}} if "toggle.ShownBy" in one["components"] else {})
    return parts
