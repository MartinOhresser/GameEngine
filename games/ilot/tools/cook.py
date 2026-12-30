"""What a fire does to what is put on it, in games/ilot: whoever holds a raw fish before the spit hangs it there, whoever holds a
shellfish lays it on the stones around the flames; it browns in plain sight, and is taken back in the hand once it is done
(gamekit.racks.Places). Several are there at once, each for itself.

All of it belongs to one fire (story.hearth). The spit is built onto it later (story.spit_site, spit_set); until then a fish has nothing to
hang from, and it is said.

What the rest of the game hears: grills (something was put there), fish_ready and shell_ready, got_cooked and
got_shell_cooked, no_spit."""

from gamekit.racks import Places, Turned
from kit import both, entity, there_while, while_on
from pieces import GOODS, flag, usable

ACROSS = -14            # degrees: how the spit is turned over the hearth
FOODS = {
    "fish": Turned("cooked", 25, ("dorade_broche_crue", 1), ("dorade_broche_doree", 1), (226, 178, 132),
                   [(0.25, 90 + ACROSS, 0.915, ACROSS), (0.25, 270 + ACROSS, 0.915, ACROSS)], "grill", needs="spit_hot"),
    "shell": Turned("shell_cooked", 12, ("coquillage_b", 1.6), ("coquillage_cuit", 1.6), (214, 160, 120), [(0.62, way, 0.19, way + 90) for way in (25, 150, 270)], "cook"),
}
FIRE = Places(GOODS, FOODS, runs="fire_lit", gone="fire_down", starts="grills")


def rules(fire):
    """What goes on over it, without its looks."""
    return [flag("has_spit", "spit_set", "fire_down"), *both("spit_hot", "fire_lit", "has_spit"), *both("spit_misses", "fire_lit", "has_spit", True),
            *both("spit_is_told", "spit_misses", "some_done", True),
            usable("lay_fish_bare", "no_spit", fire, while_on("spit_is_told", False, "holds_fish"), radius=0.75, height=0.45), *FIRE.rules(fire)]


def looks():
    """The parts of the fire that show it, and give it back."""
    spit = entity("spit", {"transform3d.Position": {}}, there_while("has_spit"), {"transform3d.Attach": {"yaw": ACROSS}, "model3d.Model": {"model": "broche"}})
    spit["components"]["transform2d.Hidden"] = {}
    return [spit, *FIRE.looks()]
