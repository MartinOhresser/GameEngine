"""The numbers of Profondeurs: prices, capacities, toughness, what the ores are worth; and a small
simulator of the economy that plays the whole game with them, to check that the progression has
neither a wall (many expeditions without a purchase) nor a shortcut (the bottom reached long before
the upgrades are bought).

    python3 games/profondeurs/tools/balance.py      prints the whole game, expedition by expedition

make_assets.py writes the game from these numbers and refuses to when the check fails.
"""

# --- the mine ------------------------------------------------------------------------------

CELL = 10                  # the side of a cell of ground, in world units
COLUMNS = 300              # the width of the mine, in cells
LAYER_ROWS = 240           # the height of a layer, in cells
SURFACE_ROWS = 24          # the sky over the first layer, in cells
WIDTH = COLUMNS * CELL
LAYER_HEIGHT = LAYER_ROWS * CELL
SURFACE_Y = SURFACE_ROWS * CELL
BOTTOM_Y = 5 * LAYER_HEIGHT
METRE = 10                 # world units to a metre of the depth gauge

# One layer after the other: how tough its rock is, how far apart its things are (a square of
# `cell` units holds one thing with `chance`), the share of it that is hollow (an ore needs rock
# around it), and what is found there, as weights.
LAYERS = [
    dict(name="roots", toughness=1.0, cell=220, chance=0.86,
         open=0.03, finds=dict(coal=52, copper=26, water=13, spring=9)),
    dict(name="galleries", toughness=2.4, cell=220, chance=0.88,
         open=0.10, finds=dict(iron=46, silver=22, copper=6, boulder=20, decor=6)),
    dict(name="forge", toughness=3.6, cell=225, chance=0.88,
         open=0.10, finds=dict(gold=45, ruby=21, silver=6, lava=18, decor=6, boulder=4)),
    dict(name="lungs", toughness=5.8, cell=225, chance=0.9,
         open=0.15, finds=dict(amethyst=43, platinum=20, ruby=6, gas=24, decor=7)),
    dict(name="silence", toughness=10.0, cell=230, chance=0.92,
         open=0.22, finds=dict(luminite=48, diamond=22, platinum=8, gas=12, decor=10)),
]

# The creatures of the last layer have their own squares: they live in the open, the ores in rock.
CREATURES = dict(cell=300, chance=0.95)

# What an ore is worth, in credits; each takes one place of the hold.
ORES = dict(coal=5, copper=9, iron=17, silver=29, gold=42, ruby=70,
            amethyst=115, platinum=190, luminite=340, diamond=600)

# --- the rig -------------------------------------------------------------------------------

MAX_LEVEL = 5

# A number of the rig for a level of its upgrade: low at level 0, high at level 5, along a curve
# (power 1 is a straight line, more grows late). bind.Bind does the same sum in the game.
STATS = dict(
    drill_rate=("drill", 53.0, 693.0, 1.6),        # toughness worn a second
    drill_heat=("drill", 0.3485, 0.0272, 0.42),     # heat for each unit of toughness worn
    fuel=("tank", 80.0, 460.0, 1.05),
    hull=("hull", 60.0, 260.0, 1.1),
    cooling=("hull", 9.5, 23.0, 1.0),             # heat lost a second
    hold=("hold", 16.0, 90.0, 1.1),
    lamp=("lamp", 190.0, 430.0, 1.0),             # how far the lamp lights
    speed=("thruster", 190.0, 350.0, 1.0),        # sideways
    climb=("thruster", 230.0, 480.0, 1.0),        # the fastest it climbs or falls
    lift=("thruster", 620.0, 1050.0, 1.0),        # how hard it climbs
)

FUEL_IDLE = 0.12           # a second
FUEL_THRUST = 0.85         # a second of climbing
FUEL_DRILL = 0.01028        # for each unit of toughness worn
HEAT_MAX = 100.0
DEPTH_HEAT = 7.0           # heat a second given by the rock at the bottom
OVERHEAT_HARM = 7.0        # hull lost a second when the drill is red
WATER_HARM, LAVA_HARM = 2.5, 26.0
BOULDER_HARM, BLAST_HARM, BITE_HARM = 130.0, 260.0, 16.0   # hull a second of contact

# --- the shop ------------------------------------------------------------------------------

# The price of the first level, how much dearer each next one is, and the rounding.
PRICES = dict(
    drill=(150, 3.4, 10),
    tank=(130, 3.35, 10),
    hold=(120, 3.35, 5),
    hull=(110, 3.35, 10),
    lamp=(70, 3.3, 10),
    thruster=(90, 3.35, 10),
)
UPGRADES = list(PRICES)


def stat(name, levels):
    upgrade, low, high, power = STATS[name]
    return low + (high - low) * (levels[upgrade] / MAX_LEVEL) ** power


def price(upgrade, level):
    """What the next level costs, as reserve.Purchase counts it."""
    first, growth, step = PRICES[upgrade]
    return int((first * growth ** level) / step + 0.5) * step


# --- a whole game, played by a careful but ordinary player ------------------------------------

TUNNEL = 0.37              # cells worn for a unit of way (the width of the tunnel over the cell squared)
DETOUR = 1.05              # way from an ore to the next, in squares of the layer
CARE = 0.5                # the share of its time a player really drills (looks, waits, turns back)
SPARE = 1.3                # the fuel kept for the way back, over what it really takes


def ore_of(layer):
    """The mean worth of an ore of a layer, and the share of its things that are ores."""
    finds = layer["finds"]
    ores = {name: weight for name, weight in finds.items() if name in ORES}
    total = sum(ores.values())
    return (sum(ORES[name] * weight for name, weight in ores.items()) / total,
            total / sum(finds.values()))


def drilling(levels, layer_index):
    """Units of way a second through a layer's rock, the heat counted, and fuel for a unit of way."""
    layer = LAYERS[layer_index]
    rate = stat("drill_rate", levels)
    way = min(rate / (TUNNEL * layer["toughness"]), stat("climb", levels))
    heating = stat("drill_heat", levels) * way * TUNNEL * layer["toughness"]
    cooling = max(stat("cooling", levels) - DEPTH_HEAT * (layer_index + 0.5) / 5, 1.0)
    way *= min(cooling / heating, 1.0) * CARE
    return way, FUEL_DRILL * TUNNEL * layer["toughness"] + FUEL_IDLE / way


def expedition(levels, target):
    """(credits, seconds, whether the hold came back full) of an expedition to a layer."""
    fuel, seconds = stat("fuel", levels), 25.0
    hold, worth = stat("hold", levels), 0.0
    for index in range(target):
        way, cost = drilling(levels, index)
        fuel -= cost * LAYER_HEIGHT
        seconds += LAYER_HEIGHT / way
    deep = (target + 0.5) * LAYER_HEIGHT
    back = deep / (stat("climb", levels) * 0.85)
    fuel -= back * (FUEL_THRUST + FUEL_IDLE) * SPARE
    seconds += back
    if fuel <= 0.0:
        return 0.0, seconds, False
    mean, share = ore_of(LAYERS[target])
    way, cost = drilling(levels, target)
    layer = LAYERS[target]
    each = layer["cell"] * DETOUR / (layer["chance"] * (1.0 - layer["open"]) * share) ** 0.5
    ores = min(fuel / (cost * each), hold)
    worth = ores * mean
    # What the rock does to a hull too thin: a share of the expeditions is lost with their cargo.
    need = 45.0 + 45.0 * target
    lost = max(0.04, min(0.75, 1.0 - stat("hull", levels) / need * 0.95))
    return worth * (1.0 - lost), seconds + ores * each / way, ores >= hold


def whole_game():
    """Plays until every upgrade is bought: the list of expeditions, and what they bought."""
    levels = {name: 0 for name in UPGRADES}
    credits, log, reached = 0.0, [], None
    while any(level < MAX_LEVEL for level in levels.values()) and len(log) < 200:
        target = max(range(5), key=lambda index: expedition(levels, index)[0])
        worth, seconds, full = expedition(levels, target)
        credits += worth
        bought = []
        while True:
            offers = [(price(name, levels[name]), name)
                      for name in UPGRADES if levels[name] < MAX_LEVEL]
            # The one that brings the most for its price; the cheap ones first otherwise.
            offers = [(cost, name) for cost, name in offers if cost <= credits]
            if not offers:
                break
            cost, name = min(offers)
            credits -= cost
            levels[name] += 1
            bought.append(name)
        log.append(dict(target=target, worth=worth, seconds=seconds, full=full, bought=bought,
                        levels=dict(levels), credits=credits))
        if reached is None and target == 4:
            reached = len(log)
    return log, reached


def check(log, reached):
    """What is wrong with the progression (nothing: an empty list)."""
    problems = []
    total = sum(entry["seconds"] for entry in log) / 3600
    if not 18 <= len(log) <= 45:
        problems.append("%d expeditions to buy everything" % len(log))
    if not 1.8 <= total <= 5.0:
        problems.append("%.1f hours to buy everything" % total)
    dry = 0
    for number, entry in enumerate(log, 1):
        dry = 0 if entry["bought"] else dry + 1
        if dry > 2:
            problems.append("a wall: nothing bought for %d expeditions, at number %d" % (dry, number))
        if entry["seconds"] > 11 * 60:
            problems.append("expedition %d lasts %.0f minutes" % (number, entry["seconds"] / 60))
    if reached is None or reached < len(log) * 0.5:
        problems.append("a shortcut: the last layer pays at expedition %s of %d" % (reached, len(log)))
    targets = [entry["target"] for entry in log]
    if any(later < earlier for earlier, later in zip(targets, targets[1:])):
        problems.append("a better rig goes less deep")
    for index in range(5):
        if targets.count(index) < 2:
            problems.append("layer %d is worth only %d expeditions" % (index + 1, targets.count(index)))
    novice = {name: 0 for name in UPGRADES}
    if expedition(novice, 0)[0] < price("lamp", 0):
        problems.append("the first expedition buys nothing")
    if expedition(novice, 2)[0] > 0.0:
        problems.append("a shortcut: the third layer pays with the first rig")
    return problems


def main():
    log, reached = whole_game()
    for number, entry in enumerate(log, 1):
        print("%2d  layer %d  %6.0f cr  %4.1f min  %s  %-28s %s" % (
            number, entry["target"] + 1, entry["worth"], entry["seconds"] / 60,
            "full " if entry["full"] else "fuel ", ",".join(entry["bought"]) or "-",
            "".join(str(entry["levels"][name]) for name in UPGRADES)))
    print("%d expeditions, %.1f hours; the last layer from number %s" % (
        len(log), sum(entry["seconds"] for entry in log) / 3600, reached))
    problems = check(log, reached)
    for problem in problems:
        print("PROBLEM:", problem)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
