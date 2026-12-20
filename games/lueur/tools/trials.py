"""Short routes that try one rule each (routes.py plays them and writes their scenarios): every danger
catches, every place kept comes back, and what must hold or open does.

TRIALS: (name of the scenario, scene, what it shows, its route: a function of the level).
"""


def before(word, *steps):
    """The level's own route up to the first time it comes to word, then these steps."""
    return lambda level: level.route[:level.marks[word]] + list(steps)


def alone(*steps):
    return lambda level: list(steps)


def place(level, name):
    """Where the thing of that name starts."""
    at = next(one for one in level.things if one["name"] == name)["components"]
    return at["transform2d.Position"]["x"], at["transform2d.Position"]["y"]


def crate_back(level):
    x, y = place(level, "crate_0")
    # Across the pit that the crate fills, then into the next one, without a jump.
    across = level.marks["crate_bridge"]
    while level.route[across][0] != "look":
        across += 1
    return level.route[:across] + [
        ("check", f"crate_0.transform2d.Position.y > {y + 30:g}"), ("go", 1), ("caught", 900),
        ("check", f"crate_0.transform2d.Position.x == {x:g}"),
        ("check", f"crate_0.transform2d.Position.y < {y + 2:g}")]


def under_the_press(level):
    x, _ = place(level, "press_0")
    return level.route[:level.marks["presses"]] + [
        ("until", f"x > {x - 130:g}"), ("go", 0),
        ("until", "press_0.transform2d.Position.y > 430", 400),
        ("until", "press_0.transform2d.Position.y < 250", 400),
        ("go", 1), ("until", f"x > {x - 20:g}"), ("go", 0), ("caught", 400)]


TRIALS = [
    ("thorns_catch", "forest",
     "He runs into the first pit: the brambles catch him, and he starts again from the start.",
     alone(("go", 1), ("caught", 500), ("check", "x < 320"), ("check", "ground == 1"))),
    ("flower_keeps", "nightfall",
     "Caught by the Night after a lantern flower, he starts again from the flower; the Night is "
     "back where it was, asleep.",
     alone(("go", 1), ("until", "x > 1830"), ("check", "keeper.checkpoint.Checkpoint.saves == 2"),
           ("until", "x > 2300"), ("go", 0), ("caught", 700), ("check", "x > 1690"),
           ("check", "x < 1860"), ("check", "night.transform2d.Position.x == -900"))),
    ("pod_catches", "hollow", "He runs under a pod as it comes down: he is caught.",
     alone(("go", 1), ("caught", 400), ("check", "x < 320"))),
    ("crate_falls_back", "hollow",
     "The crate pushed into the pit, then a death: the crate is back where it was.",
     crate_back),
    ("shade_catches", "brambles", "A shade met without light catches him.",
     before("shades", ("go", 1), ("caught", 900))),
    ("bloom_needs_light", "brambles",
     "Without the spirit's light a corolla is shut: he falls through it.",
     alone(("go", 1), ("until", "x > 486"), ("jump", 30), ("caught", 200),
           ("check", "bloom_0.rules.Number.value == 0"))),
    ("night_catches", "nightfall", "He stops when the Night rises: it catches him.",
     alone(("go", 1), ("until", "x > 2300"), ("go", 0), ("caught", 700))),
    ("water_catches", "still_water", "The dark water is not for swimming.",
     alone(("go", 1), ("caught", 500), ("check", "x < 320"))),
    ("pad_sinks", "still_water", "A lily pad goes under a child who stays on it.",
     before("pads", ("go", 1), ("until", "x > 1448"), ("jump", 30), ("until", "x > 1610"),
            ("go", 0), ("until", "ground == 1"), ("wait", 20), ("caught", 300))),
    ("flood_catches", "flood", "The water rises over the one who waits.",
     alone(("go", 1), ("until", "x > 1310"), ("go", 0), ("caught", 900),
           ("check", "water_0.transform2d.Position.y > 680"))),
    ("press_catches", "threshold", "A block of stone falls on the one who stays under it.",
     under_the_press),
    ("gate_stays_shut", "threshold", "A plate with nothing on it: its gate does not open.",
     alone(("go", 1), ("wait", 60), ("check", "gate_0.transform2d.Position.y == 445"))),
    ("gust_pushes", "spur", "A gust pushes back the one who stands in it.",
     before("gusty", ("go", 1), ("until", "x > 2960"), ("go", 0),
            ("until", "gust_0.area2d.Area.rate < -180", 500), ("until", "x < 2830", 120))),
    ("void_needs_the_veil", "drafts", "The void the veil crosses: a leap alone falls in it.",
     before("glide", ("until", "ground == 1"), ("go", 1), ("wait", 60), ("caught", 400))),
]
