#!/usr/bin/env python3
"""Rebuilds every file of bastion: a keep in the middle of a valley, three roads that lead to it,
and what you build beside them to hold it.

    python3 games/bastion/tools/make_assets.py [--no-art] [--no-sounds]

Run it where the fonts of the system are (Linux, or WSL: tools/gamekit/fonts.py looks in
/usr/share/fonts). Every number that balances the game is in the first part: change a line and run
the script again. The game itself is not here: a building is a prefab (an AutoFire, a
ContactDamage, a rule that pays), a raider a prefab with a Health, a Bounty and a PathFollower, the
waves are entities (a WaveGroup each, with the gate it comes from), the roads are entities (a
Waypoint each). This script only writes them down.

The logic is on a plane: what is drawn here, from above, is a first picture of it. The pieces will
later be drawn in volume, seen from above at an angle, without changing a rule.

The test benches (scenes/test_*.json) are the real game with few raiders, so that each rule is
checked on a situation that is easy to read.
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "tools"))
from gamekit import Kit, Play, Theme, active, fonts, pictures, sounds  # noqa: E402

# --- the valley -----------------------------------------------------------------------------------

WIDTH, HEIGHT = 1280, 720
CELL = 48                       # a cell, in world units
COLS, ROWS = 15, 11
AREA_W, AREA_H = COLS * CELL + 16, ROWS * CELL + 16
MARGIN_TOP, MARGIN_BOTTOM = 64, 104   # the bar of the gold and the lives, and the one of the shop
ZOOM = min(WIDTH / AREA_W, (HEIGHT - MARGIN_TOP - MARGIN_BOTTOM) / AREA_H)
MIDDLE_Y = (MARGIN_TOP + HEIGHT - MARGIN_BOTTOM) / 2

KEEP = (7, 5)
# The three roads: the cells where each turns, from its gate (at the edge of the valley) to the
# keep. The east one is the longest: what comes from there gives more time.
ROADS = {
    "north": [(3, 0), (3, 3), (7, 3), KEEP],
    "west": [(0, 8), (4, 8), (4, 5), KEEP],
    "east": [(14, 1), (11, 1), (11, 8), (9, 8), (9, 5), KEEP],
}
SIDES = list(ROADS)
# The relief: cliffs and boulders nothing is built on, and a pond. The keep stands on a hill (only
# drawn for now; in volume it will be one).
CLIFFS = [(0, 2), (1, 2), (0, 3), (6, 0), (13, 4), (14, 4), (13, 5), (1, 10), (2, 10), (14, 9),
          (12, 10), (13, 10)]
WATER = [(5, 9), (6, 8), (7, 8), (6, 9), (7, 9)]

# The phases of the interface: building, a building chosen, a building that cannot be improved
# any more chosen.
PHASES = ["build", "chosen", "chosen_last"]

START_GOLD = 160

# --- the buildings -------------------------------------------------------------------------------
# Per building: its price, how it picks a target (1: the one furthest along its road, 0: the
# closest), and for each of its three levels its numbers and the price of the improvement that
# makes it that level.
BUILDINGS = ["archers", "ballista", "catapult", "brazier", "farm"]
STATS = {
    # Quick arrows: good against many weak raiders, weak against shields (armor).
    "archers": {"cost": 45, "targeting": 1, "levels": [
        {"damage": 2, "range": 125, "cooldown": 32, "speed": 480, "upgrade": 0},
        {"damage": 3, "range": 135, "cooldown": 26, "speed": 500, "upgrade": 35},
        {"damage": 4, "range": 150, "cooldown": 20, "speed": 520, "upgrade": 60}]},
    # A heavy bolt that goes through a whole file of raiders.
    "ballista": {"cost": 85, "targeting": 1, "levels": [
        {"damage": 6, "range": 180, "cooldown": 95, "speed": 720, "pierce": 3, "upgrade": 0},
        {"damage": 9, "range": 195, "cooldown": 85, "speed": 740, "pierce": 4, "upgrade": 70},
        {"damage": 14, "range": 210, "cooldown": 75, "speed": 760, "pierce": 5, "upgrade": 110}]},
    # A stone that crushes everything where it lands.
    "catapult": {"cost": 110, "targeting": 1, "levels": [
        {"damage": 5, "range": 200, "cooldown": 130, "speed": 230, "splash": 40, "upgrade": 0},
        {"damage": 8, "range": 215, "cooldown": 115, "speed": 240, "splash": 48, "upgrade": 90},
        {"damage": 12, "range": 230, "cooldown": 100, "speed": 250, "splash": 56, "upgrade": 140}]},
    # No shot: it burns and slows everything around it, again and again.
    "brazier": {"cost": 75, "levels": [
        {"damage": 1, "radius": 62, "cooldown": 30, "slow": 0.7, "upgrade": 0},
        {"damage": 2, "radius": 70, "cooldown": 26, "slow": 0.6, "upgrade": 60},
        {"damage": 3, "radius": 78, "cooldown": 22, "slow": 0.5, "upgrade": 100}]},
    # No defence: gold each time a wave is held.
    "farm": {"cost": 60, "levels": [
        {"income": 12, "upgrade": 0},
        {"income": 20, "upgrade": 50},
        {"income": 30, "upgrade": 80}]},
}
SLOW_TICKS = 40  # how long the slow of a brazier lasts

# The keep: the lives of the game, a bow of its own, and two improvements that also mend it.
KEEP_LEVELS = [
    {"health": 20, "damage": 1, "range": 130, "cooldown": 50, "upgrade": 0},
    {"health": 30, "damage": 2, "range": 150, "cooldown": 40, "upgrade": 150},
    {"health": 40, "damage": 3, "range": 170, "cooldown": 30, "upgrade": 250},
]

# --- the raiders: health, armor (taken off each blow), speed, bounty, damage to the keep, size -----
RAIDERS = {
    "raider": {"health": 9, "armor": 0, "speed": 40, "bounty": 4, "damage": 1, "size": 30},
    "scout": {"health": 6, "armor": 0, "speed": 78, "bounty": 3, "damage": 1, "size": 26},
    "shield": {"health": 16, "armor": 2, "speed": 34, "bounty": 8, "damage": 2, "size": 32},
    "ram": {"health": 70, "armor": 3, "speed": 24, "bounty": 22, "damage": 5, "size": 44},
    "warlord": {"health": 600, "armor": 2, "speed": 20, "bounty": 150, "damage": 20, "size": 56},
}

# The waves: (wave, raider, count, ticks between two, ticks before the first, gate).
WAVES = [
    (1, "raider", 6, 60, 0, "north"),
    (2, "raider", 6, 55, 0, "west"), (2, "raider", 4, 55, 200, "north"),
    (3, "scout", 8, 35, 0, "east"), (3, "raider", 5, 50, 100, "north"),
    (4, "shield", 4, 90, 0, "north"), (4, "raider", 6, 45, 100, "west"),
    (5, "scout", 10, 30, 0, "west"), (5, "shield", 4, 80, 150, "east"),
    (6, "raider", 12, 30, 0, "north"), (6, "raider", 12, 30, 60, "west"),
    (7, "ram", 2, 200, 0, "east"), (7, "shield", 6, 60, 120, "north"),
    (8, "scout", 16, 18, 0, "north"), (8, "scout", 16, 18, 200, "west"),
    (9, "shield", 10, 50, 0, "east"), (9, "raider", 14, 25, 0, "west"),
    (10, "ram", 4, 150, 0, "north"), (10, "scout", 20, 15, 100, "east"),
    (11, "shield", 12, 40, 0, "west"), (11, "shield", 12, 40, 60, "north"),
    (11, "ram", 2, 150, 300, "east"),
    (12, "raider", 25, 14, 0, "east"), (12, "ram", 4, 120, 200, "west"),
    (13, "shield", 15, 35, 0, "north"), (13, "scout", 25, 12, 0, "west"),
    (13, "ram", 3, 150, 0, "east"),
    (14, "ram", 6, 110, 0, "west"), (14, "shield", 16, 30, 0, "east"),
    (14, "scout", 30, 10, 300, "north"),
    (15, "warlord", 1, 0, 0, "north"), (15, "shield", 12, 40, 120, "west"),
    (15, "scout", 24, 14, 300, "east"), (15, "ram", 4, 150, 600, "east"),
]
LAST_WAVE = max(wave for wave, *_ in WAVES)


def refund(name, level):
    """What a building of this level gives back: six tenths of all that was paid for it."""
    levels = STATS[name]["levels"]
    paid = STATS[name]["cost"] + sum(levels[i]["upgrade"] for i in range(1, level))
    return paid * 6 // 10


def building(name, level):
    return f"{name}_{level}"


def shot(name, level):
    return f"shot_{name}_{level}"


def raider(kind, side):
    return f"{kind}_{side}"


SHOOTERS = ["archers", "ballista", "catapult", "keep"]
# The prefabs, in the order of the manifest: a "prefab" number (Placer.prefab) is a place in it.
PREFABS = ([building(b, lv) for b in BUILDINGS for lv in (1, 2, 3)] +
           [building("keep", lv) for lv in (1, 2, 3)] +
           [shot(s, lv) for s in SHOOTERS for lv in (1, 2, 3)] +
           [raider(kind, side) for kind in RAIDERS for side in SIDES])
FIRST_OF = {b: PREFABS.index(building(b, 1)) for b in BUILDINGS}


# --- the board ------------------------------------------------------------------------------------

def centre(col, row):
    return (col - (COLS - 1) / 2) * CELL, (row - (ROWS - 1) / 2) * CELL


def pixel_of(col, row, width=WIDTH, height=HEIGHT):
    """Where a touch on a cell is, in pixels of a window of that size (the camera fits the valley
    between the two bars)."""
    zoom = min(width / AREA_W, (height - MARGIN_TOP - MARGIN_BOTTOM) / AREA_H)
    middle = (MARGIN_TOP + height - MARGIN_BOTTOM) / 2
    x, y = centre(col, row)
    return round(width / 2 + x * zoom, 2), round(middle + y * zoom, 2)


def road_cells(side):
    cells = []
    points = ROADS[side]
    for (c0, r0), (c1, r1) in zip(points, points[1:]):
        step_c, step_r = (c1 > c0) - (c1 < c0), (r1 > r0) - (r1 < r0)
        col, row = c0, r0
        while True:
            if (col, row) not in cells and (col, row) != KEEP:
                cells.append((col, row))
            if (col, row) == (c1, r1):
                break
            col, row = col + step_c, row + step_r
    return cells


ROAD_CELLS = [cell for side in SIDES for cell in road_cells(side)]
assert len(ROAD_CELLS) == len(set(ROAD_CELLS)), "two roads cross"
assert not set(ROAD_CELLS) & set(CLIFFS + WATER), "a road goes through a cliff or the pond"
BLOCKED = set(ROAD_CELLS) | set(CLIFFS) | set(WATER) | {KEEP}

# --- the look -------------------------------------------------------------------------------------

THEME = Theme(
    screen=(WIDTH, HEIGHT), font="font", title_font="title", title_colour=(250, 226, 170),
    title_size=110, heading_size=54, style="cut", radius=10, text=(240, 234, 220),
    fill=(40, 34, 30, 225), focus_fill=(92, 66, 40, 245), edge=(150, 124, 92, 170),
    focus_edge=(255, 214, 140, 255), accent=(240, 180, 90), badge="hexagon",
    shade=(10, 8, 6, 190), panel=(30, 26, 22, 235), panel_edge=(150, 124, 92, 130),
    button=(320, 56), title_at=(0.5, 0.28), menu_at=(0.5, 0.68), fade_colour=(6, 5, 4))
WARM, PALE = (250, 222, 160), (240, 234, 220)
SHOP_W, SHOP_H = 130, 52     # a button of the shop
SHOP_STEP = 140
SHOP_X = -385                # the first one, from the middle of the window
NEXT_X, NEXT_W = 360, 150
UPGRADE_X, SELL_X, CHOSEN_W = -300, -140, 150
SHOP_Y = -52                 # from the bottom of the window

WORDS = {
    "fr": {"game.name": "Bastion", "hud.gold": "Or {value}", "hud.wave": "Vague {value}",
           "hud.wave_last": "/ {value}", "hud.lives": "Donjon {value}",
           "button.upgrade": "Améliorer {value}", "button.sell": "Vendre {value}",
           "button.next": "Vague suivante",
           "title.hint": "Trois routes mènent au donjon. Bâtissez à côté, tenez quinze vagues."},
    "en": {"game.name": "Bastion", "hud.gold": "Gold {value}", "hud.wave": "Wave {value}",
           "hud.wave_last": "/ {value}", "hud.lives": "Keep {value}",
           "button.upgrade": "Improve {value}", "button.sell": "Sell {value}",
           "button.next": "Next wave",
           "title.hint": "Three roads lead to the keep. Build beside them, hold fifteen waves."},
}
NAMES = {"archers": ("Archers", "Archers"), "ballista": ("Baliste", "Ballista"),
         "catapult": ("Catapulte", "Catapult"), "brazier": ("Brasier", "Brazier"),
         "farm": ("Ferme", "Farm")}
for _name, (_fr, _en) in NAMES.items():
    WORDS["fr"][f"button.{_name}"] = f"{_fr} {STATS[_name]['cost']}"
    WORDS["en"][f"button.{_name}"] = f"{_en} {STATS[_name]['cost']}"

kit = Kit(GAME, THEME)


# --- pictures -------------------------------------------------------------------------------------

P = 64  # the side of a piece, in points
PIECES = {}  # name -> cell of the atlas "pieces"


def shade(colour, by):
    return tuple(max(0, min(255, round(c * by))) for c in colour[:3])


def piece():
    return pictures.Picture(P, P)


def drop_shadow(pic, cx=32, cy=40, rx=22, ry=10):
    return pic.paint(lambda x, y: (0, 0, 0, 0.35 * max(0.0, 1 - ((x - cx) / rx) ** 2 -
                                                       ((y - cy) / ry) ** 2)))


def pips(pic, level, colour=(255, 214, 90)):
    """One golden dot per level, at the foot of the piece."""
    for i in range(level):
        pic.fill(pictures.disc(32 - (level - 1) * 5 + i * 10, 58, 3.2), colour)
        pic.stroke(pictures.disc(32 - (level - 1) * 5 + i * 10, 58, 3.6), (40, 30, 20), 1.2)
    return pic


def tower_base(pic, stone=(150, 140, 126), size=20):
    """A round stone tower seen from above: its wall, its walk, its crenels."""
    drop_shadow(pic, 34, 38, 26, 22)
    pic.fill(pictures.disc(32, 32, size + 4), shade(stone, 0.62))
    pic.fill(pictures.disc(32, 31, size + 2), stone)
    pic.fill(pictures.disc(32, 31, size - 3), shade(stone, 0.8))
    for i in range(8):
        a = i * math.pi / 4
        pic.fill(pictures.box(32 + math.cos(a) * (size + 0.5), 31 + math.sin(a) * (size + 0.5),
                              6, 6, 1.5), shade(stone, 1.15))
    return pic


def draw_building(name, level):
    pic = piece()
    if name == "archers":
        tower_base(pic, (156, 146, 128))
        pic.fill(pictures.disc(32, 31, 8), (60, 92, 54))            # the archers' cloaks
        pic.stroke(pictures.disc(32, 31, 12), (120, 84, 46), 2.5)    # a bow drawn
        pic.fill(pictures.polygon([(32, 14), (36, 24), (28, 24)]), (230, 220, 190))
    elif name == "ballista":
        tower_base(pic, (138, 128, 118))
        pic.fill(pictures.box(32, 31, 34, 6, 2), (110, 72, 40))      # the arms
        pic.fill(pictures.box(32, 31, 6, 26, 2), (84, 54, 30))       # the rail
        pic.fill(pictures.polygon([(32, 10), (36, 20), (28, 20)]), (200, 206, 214))
        pic.stroke(pictures.polygon([(16, 32), (32, 40), (48, 32)]), (230, 220, 190), 1.5)
    elif name == "catapult":
        drop_shadow(pic, 34, 40, 26, 18)
        pic.fill(pictures.box(32, 34, 40, 34, 5), (96, 64, 36))      # the frame
        pic.fill(pictures.box(32, 34, 32, 26, 3), (130, 90, 52))
        for x in (16, 48):
            for y in (20, 48):
                pic.fill(pictures.disc(x, y, 5), (60, 44, 30))       # wheels
        pic.fill(pictures.box(32, 26, 6, 30, 2), (78, 50, 28))       # the arm
        pic.fill(pictures.disc(32, 12, 7), (90, 70, 50))             # the cup, and its stone
        pic.fill(pictures.disc(32, 12, 4.5), (150, 146, 140))
    elif name == "brazier":
        drop_shadow(pic, 33, 38, 22, 16)
        pic.fill(pictures.disc(32, 33, 18), (70, 62, 58))
        pic.fill(pictures.disc(32, 32, 15), (40, 34, 32))
        pic.glow(pictures.disc(32, 30, 9), (255, 150, 40), 14, 0.8)
        pic.fill(pictures.star(32, 30, 12, 7, 0.5), (255, 120, 30))
        pic.fill(pictures.star(32, 30, 7, 5, 0.5), (255, 226, 120))
    elif name == "farm":
        drop_shadow(pic, 34, 38, 28, 22)
        for i in range(5):                                           # rows of wheat
            pic.fill(pictures.box(16 + i * 8, 40, 5, 30, 2), (214, 180, 82))
        pic.fill(pictures.box(30, 20, 30, 20, 2), (156, 70, 50))     # the barn's roof
        pic.fill(pictures.box(30, 20, 30, 3, 1), (110, 46, 34))
        pic.fill(pictures.box(30, 28, 10, 6, 1), (70, 44, 30))
    elif name == "keep":
        drop_shadow(pic, 34, 38, 30, 26)
        stone = (172, 162, 144)
        pic.fill(pictures.box(32, 32, 50, 50, 4), shade(stone, 0.6))
        pic.fill(pictures.box(32, 31, 46, 46, 3), stone)
        pic.fill(pictures.box(32, 31, 30, 30, 2), shade(stone, 0.78))
        for x, y in ((11, 10), (53, 10), (11, 52), (53, 52)):       # corner towers
            pic.fill(pictures.disc(x, y, 8), shade(stone, 1.1))
            pic.fill(pictures.disc(x, y, 4), shade(stone, 0.7))
        pic.fill(pictures.box(32, 31, 14, 14, 1), (150, 54, 44))     # the banner
        pic.fill(pictures.box(32, 31, 4, 14, 1), (240, 210, 120))
    return pips(pic, level)


def draw_raider(kind):
    pic = piece()
    stats = RAIDERS[kind]
    r = stats["size"] * 0.42
    body = {"raider": (150, 60, 48), "scout": (190, 140, 60), "shield": (90, 96, 116),
            "ram": (100, 70, 44), "warlord": (60, 20, 24)}[kind]
    drop_shadow(pic, 33, 38, r + 4, r * 0.6 + 2)
    if kind == "ram":
        pic.fill(pictures.box(32, 32, 44, 26, 6), shade(body, 0.7))
        pic.fill(pictures.box(32, 31, 40, 22, 5), body)
        pic.fill(pictures.box(32, 31, 52, 8, 4), (70, 50, 34))       # the trunk
        pic.fill(pictures.disc(58, 31, 5), (120, 124, 130))          # its iron head
        return pic
    pic.fill(pictures.disc(32, 32, r), shade(body, 0.7))
    pic.fill(pictures.disc(32, 31, r - 2), body)
    pic.fill(pictures.disc(32, 30, r * 0.45), (226, 190, 160))       # a head, seen from above
    if kind == "shield":
        pic.fill(pictures.box(32 + r * 0.7, 31, 7, r * 1.6, 3), (170, 176, 190))
    if kind == "warlord":
        pic.fill(pictures.star(32, 29, r * 0.55, 5, 0.5), (240, 200, 80))   # a crown
        pic.stroke(pictures.disc(32, 31, r - 1), (200, 40, 40), 2)
    if kind == "scout":
        pic.fill(pictures.polygon([(8, 31), (20, 25), (20, 37)]), (230, 200, 120))
    return pic


def draw_world():
    """The pieces of the valley: the gate a road comes from, a boulder, the shots, the rings."""
    gate = piece()
    drop_shadow(gate, 33, 40, 28, 18)
    gate.fill(pictures.box(32, 32, 52, 40, 4), (70, 58, 50))
    gate.fill(pictures.box(32, 34, 26, 30, 10), (22, 18, 16))         # the dark way through
    gate.fill(pictures.box(10, 30, 12, 40, 3), (110, 96, 84))
    gate.fill(pictures.box(54, 30, 12, 40, 3), (110, 96, 84))
    gate.glow(pictures.box(32, 36, 18, 22, 6), (255, 90, 40), 8, 0.5)
    cliff = piece()
    drop_shadow(cliff, 34, 40, 28, 20)
    cliff.fill(pictures.polygon([(6, 44), (14, 14), (34, 6), (56, 18), (60, 46), (36, 58)]),
               (96, 90, 84))
    cliff.fill(pictures.polygon([(14, 38), (20, 16), (34, 10), (50, 20), (40, 40)]),
               (134, 128, 118))
    cliff.fill(pictures.polygon([(22, 22), (34, 14), (44, 22), (34, 28)]), (170, 164, 150))
    arrow = piece().fill(pictures.disc(32, 32, 6), (240, 230, 200))
    arrow.stroke(pictures.disc(32, 32, 6.5), (60, 40, 20), 1.5)
    bolt = piece().fill(pictures.disc(32, 32, 8), (180, 190, 204))
    bolt.stroke(pictures.disc(32, 32, 8.5), (40, 40, 50), 2)
    stone = piece().fill(pictures.disc(32, 32, 12), (130, 124, 116))
    stone.fill(pictures.disc(29, 29, 6), (170, 164, 154))
    stone.stroke(pictures.disc(32, 32, 12.5), (50, 44, 40), 2)
    keep_shot = piece().fill(pictures.disc(32, 32, 5), (255, 236, 170))
    ring = piece().stroke(pictures.disc(32, 32, 30), (255, 255, 255), 3.5)
    square = piece().stroke(pictures.box(32, 32, 62, 62, 6), (255, 255, 255), 4)
    disc = piece().paint(lambda x, y: (255, 255, 255, max(0.0, 1 - math.hypot(x - 32, y - 32) / 32)
                                       ** 1.5))
    return {"gate": gate, "cliff": cliff, "arrow": arrow, "bolt": bolt, "stone": stone,
            "keep_shot": keep_shot, "ring": ring, "square": square, "glow": disc}


def noise(seed, scale):
    """A smooth noise from 0 to 1, made of a few waves (deterministic)."""
    rng = random.Random(seed)
    waves = [(rng.uniform(0.5, 1.5) / scale, rng.uniform(0.5, 1.5) / scale,
              rng.uniform(0, 6.28), rng.uniform(0, 6.28)) for _ in range(5)]

    def at(x, y):
        total = sum(math.sin(x * fx + px) * math.sin(y * fy + py) for fx, fy, px, py in waves)
        return 0.5 + total / 10
    return at


def draw_terrain():
    """The valley seen from above, one point a unit: grass, the roads, the hill of the keep, the
    pond, the frame. A faint grid shows the cells."""
    width, height = AREA_W, AREA_H
    left, top = -width / 2, -height / 2
    grass, dark_grass = (104, 138, 70), (78, 108, 56)
    road, road_edge = (178, 150, 104), (132, 108, 74)
    hill, water, deep = (128, 156, 82), (70, 120, 150), (46, 86, 120)
    frame = (66, 52, 40)
    roads = set(ROAD_CELLS) | {KEEP}
    pond = set(WATER)
    wobble = noise(3, 40)
    fine = noise(9, 7)
    keep_x, keep_y = centre(*KEEP)

    def cell_of(x, y):
        col = math.floor((x + COLS * CELL / 2) / CELL)
        row = math.floor((y + ROWS * CELL / 2) / CELL)
        return col, row

    def colour(px, py):
        x, y = left + px, top + py
        if abs(x) > COLS * CELL / 2 or abs(y) > ROWS * CELL / 2:
            return (*frame, 1)
        col, row = cell_of(x, y)
        cx, cy = centre(col, row)
        n = wobble(x, y) * 0.7 + fine(x, y) * 0.3
        base = pictures.mix(dark_grass, grass, n)
        # The hill: lighter grass that rises round the keep, with a soft edge.
        rise = max(0.0, 1 - math.hypot(x - keep_x, y - keep_y) / (CELL * 2.2))
        base = pictures.mix(base, hill, min(1.0, rise * 1.8))
        if (col, row) in pond:
            d = min(abs(x - cx), abs(y - cy))
            base = pictures.mix(water, deep, fine(x, y))
            if d > CELL / 2 - 3:
                base = shade(base, 0.85)
        elif (col, row) in roads:
            # A road is the cell, joined to its neighbours on the road, with ruts.
            inside = abs(x - cx) < CELL * 0.36 and abs(y - cy) < CELL * 0.36
            joined = ((x > cx and (col + 1, row) in roads) or (x < cx and (col - 1, row) in roads)
                      ) and abs(y - cy) < CELL * 0.36 or ((y > cy and (col, row + 1) in roads) or (
                          y < cy and (col, row - 1) in roads)) and abs(x - cx) < CELL * 0.36
            if inside or joined:
                base = pictures.mix(road_edge, road, 0.5 + fine(x * 2, y * 2) * 0.5)
        # The faint lines between cells.
        gx = (x + COLS * CELL / 2) % CELL
        gy = (y + ROWS * CELL / 2) % CELL
        if min(gx, gy) < 1.0:
            base = shade(base, 0.92)
        return (*base, 1)
    return pictures.Picture(width, height).paint(colour)


def draw_art():
    art = os.path.join(GAME, "art")
    fonts.save_font(art, "font", "DejaVuSans", 48)
    fonts.save_font(art, "title", "DejaVuSerif-Bold", 96)
    cells = []
    for name in BUILDINGS + ["keep"]:
        for level in (1, 2, 3):
            PIECES[building(name, level)] = len(cells)
            cells.append(draw_building(name, level))
    for kind in RAIDERS:
        PIECES[kind] = len(cells)
        cells.append(draw_raider(kind))
    for name, pic in draw_world().items():
        PIECES[name] = len(cells)
        cells.append(pic)
    pictures.save_atlas(art, "pieces", cells, 8)
    pictures.save_atlas(art, "terrain", draw_terrain())


def index_pieces():
    """The cells of the atlas, as draw_art lays them out (for --no-art)."""
    names = [building(n, lv) for n in BUILDINGS + ["keep"] for lv in (1, 2, 3)]
    names += list(RAIDERS) + ["gate", "cliff", "arrow", "bolt", "stone", "keep_shot", "ring",
                              "square", "glow"]
    PIECES.update({name: i for i, name in enumerate(names)})


def sing():
    bank = sounds.Bank(os.path.join(GAME, "sounds"), seed=11, key="D", scale="dorian",
                       timbre="soft")
    bank.effects()
    bank.ambience("watch", seconds=24, chords=((0, 2, 4), (3, 5, 7), (4, 6, 8)), air=0.3,
                  bells=0.2)


# --- prefabs --------------------------------------------------------------------------------------

def sprite(frame, size, layer, **more):
    return {"sprite2d.Sprite": {"atlas": "pieces", "frame": PIECES[frame], "width": size,
                                "height": size, "layer": layer, **more}}


def on_board():
    return {"transform2d.Position": {}, "grid2d.GridPos": {"grid": "board", "from_position": True}}


def shooter(name, level, numbers, targeting):
    return {"autofire.AutoFire": {
        "range": numbers["range"], "cooldown": numbers["cooldown"], "prefab": shot(name, level),
        "projectile_speed": numbers["speed"], "targeting": targeting, "target_layer": ["enemy"]}}


def building_prefabs():
    out = {}
    for name in BUILDINGS:
        stats = STATS[name]
        for level in (1, 2, 3):
            numbers = stats["levels"][level - 1]
            parts = {**on_board(), **sprite(building(name, level), 58, 3),
                     "economy.Sellable": {"refund": refund(name, level)}}
            if name in ("archers", "ballista", "catapult"):
                parts.update(shooter(name, level, numbers, stats["targeting"]))
            elif name == "brazier":
                # It hurts what is in the disc of its Collider, every cooldown ticks.
                parts.update({
                    "collision2d.Collider": {"width": 2 * numbers["radius"],
                                             "height": 2 * numbers["radius"],
                                             "layer": ["structure"], "mask": []},
                    "combat2d.ContactDamage": {
                        "amount": numbers["damage"], "layers": ["enemy"],
                        "cooldown": numbers["cooldown"], "round": True,
                        "speed_factor": numbers["slow"], "speed_ticks": SLOW_TICKS},
                    "particles2d.Emitter": {
                        "rate": 10 + 4 * level, "lifetime": 0.9, "speed": 26, "speed_spread": 14,
                        "angle": -90, "spread": 50, "size": 7, "end_size": 2, "red": 255,
                        "green": 150, "blue": 50, "alpha": 200, "layer": 6, "max": 48,
                        "area_width": 14, "area_height": 8, "offset_y": -4}})
            else:
                # Each wave held pays the farm's income into the wallet.
                parts["rules.OnAction"] = {"action": "wave_cleared", "source": "wallet",
                                           "field": "reserve.Reserve.amount",
                                           "value": numbers["income"], "add": True}
            if level < 3:
                parts["economy.Upgradable"] = {"next_prefab": building(name, level + 1),
                                               "price": stats["levels"][level]["upgrade"]}
            out[building(name, level)] = parts
    for level in (1, 2, 3):
        numbers = KEEP_LEVELS[level - 1]
        parts = {**on_board(), **sprite(building("keep", level), 76, 3),
                 "tag.Tag": {"tag": "base"},
                 "health.Health": {"amount": numbers["health"], "max": numbers["health"],
                                   "on_zero": "lose", "despawn_on_zero": False},
                 **shooter("keep", level, {**numbers, "speed": 460}, 0)}
        if level < 3:
            parts["economy.Upgradable"] = {"next_prefab": building("keep", level + 1),
                                           "price": KEEP_LEVELS[level]["upgrade"]}
        out[building("keep", level)] = parts
    return out


def shot_prefabs():
    out = {}
    look = {"archers": ("arrow", 18), "ballista": ("bolt", 22), "catapult": ("stone", 30),
            "keep": ("keep_shot", 16)}
    for name in SHOOTERS:
        for level in (1, 2, 3):
            numbers = KEEP_LEVELS[level - 1] if name == "keep" else STATS[name]["levels"][level - 1]
            speed = numbers.get("speed", 460)
            projectile = {"damage": numbers["damage"], "layers": ["enemy"],
                          "homing": 0.0 if name == "ballista" else 0.25}
            if "splash" in numbers:
                projectile["splash_radius"] = numbers["splash"]
                projectile["homing"] = 0.1
            if "pierce" in numbers:
                projectile["pierce"] = numbers["pierce"]
            frame, size = look[name]
            out[shot(name, level)] = {
                "transform2d.Position": {}, "transform2d.Velocity": {},
                **sprite(frame, size, 6),
                "collision2d.Collider": {"width": 10, "height": 10, "layer": ["shot"], "mask": []},
                "combat2d.Projectile": projectile,
                "lifetime.Lifetime": {"ticks": int(numbers["range"] / speed * 60 * 1.6) + 10}}
    return out


def raider_prefabs():
    out = {}
    for kind, stats in RAIDERS.items():
        for side in SIDES:
            size = stats["size"]
            out[raider(kind, side)] = {
                "transform2d.Position": {}, **sprite(kind, size * 1.5, 2),
                "collision2d.Collider": {"width": size - 6, "height": size - 6,
                                         "layer": ["enemy"], "mask": []},
                "health.Health": {"amount": stats["health"], "max": stats["health"],
                                  "armor": stats["armor"]},
                "economy.Bounty": {"kind": "gold", "amount": stats["bounty"]},
                "path2d.PathFollower": {"path": side, "speed": stats["speed"],
                                        "end_target": "base", "end_damage": stats["damage"]}}
    return out


def prefabs():
    out = {**building_prefabs(), **shot_prefabs(), **raider_prefabs()}
    assert list(out) == PREFABS, "the prefabs are not in the order of PREFABS"
    return out


# --- scenes ---------------------------------------------------------------------------------------

def named(name, components):
    return {"name": name, "components": components}


def at(name, x, y, components):
    return named(name, {"transform2d.Position": {"x": x, "y": y}, **components})


def tagged(tag, components):
    return {**components, "tag.Tag": {"tag": tag}}


def bound(source, field, components, target="text2d.Text.value"):
    return {**components, "bind.Bind": {"source": field, "from": source, "target": target,
                                        "copy": True}}


def shown_in(*phases):
    return {"phase.ShowIn": {"phases": list(phases)}}


def valley():
    """The ground, the camera that fits it between the two bars, the board, the roads, the relief
    and the gates."""
    made = [
        at("backdrop", 0, 0, {
            "sprite2d.Sprite": {"atlas": "kit_plain", "width": 8000, "height": 8000,
                                "layer": -20, "red": 34, "green": 30, "blue": 26}}),
        at("terrain", 0, 0, {"sprite2d.Sprite": {"atlas": "terrain", "width": AREA_W,
                                                 "height": AREA_H, "layer": -10}}),
        at("board", 0, 0, {"grid2d.Grid": {"id": "board", "columns": COLS, "rows": ROWS,
                                           "cell_width": CELL, "cell_height": CELL}}),
        at("camera", 0, 0, {
            "camera2d.Camera": {"zoom": 1},
            "camera2d.CameraFit": {"width": AREA_W, "height": AREA_H, "margin_top": MARGIN_TOP,
                                   "margin_bottom": MARGIN_BOTTOM, "max_zoom": 1.5},
            "postfx.Effects": {"vignette": 0.35, "vignette_size": 0.7}}),
    ]
    for col, row in ROAD_CELLS:
        made.append(at(f"road_{col}_{row}", *centre(col, row), {
            "grid2d.GridPos": {"grid": "board", "col": col, "row": row}, "grid2d.Blocked": {}}))
    for col, row in CLIFFS:
        made.append(at(f"cliff_{col}_{row}", *centre(col, row), {
            "grid2d.GridPos": {"grid": "board", "col": col, "row": row}, "grid2d.Blocked": {},
            **sprite("cliff", 58, 1)}))
    for col, row in WATER:
        made.append(at(f"pond_{col}_{row}", *centre(col, row), {
            "grid2d.GridPos": {"grid": "board", "col": col, "row": row}, "grid2d.Blocked": {}}))
    for side in SIDES:
        for index, cell in enumerate(ROADS[side]):
            made.append(at(f"{side}_{index}", *centre(*cell), {
                "path2d.Waypoint": {"path": side, "index": index}}))
        made.append(at(f"gate_{side}", *centre(*ROADS[side][0]), {
            "tag.Tag": {"tag": f"gate_{side}"}, **sprite("gate", 60, 1)}))
    return made


def phases():
    def transition(name, action, source, target):
        return named(name, {"phase.Transition": {"action": action, "from_any": False,
                                                 "from": source, "to": target}})
    return [named("game_phase", {"phase.Phase": {"current": "build"}}),
            transition("to_chosen", "selected", PHASES, "chosen"),
            transition("to_chosen_last", "final", PHASES, "chosen_last"),
            transition("to_build", "deselected", ["chosen", "chosen_last"], "build")]


def waves_entities(groups, current=0):
    made = [named("waves", {"tag.Tag": {"tag": "waves"}, "waves.WaveController": {
        "current": current, "spawn_x": centre(*KEEP)[0], "spawn_y": centre(*KEEP)[1],
        "start_action": "start_wave", "started_action": "wave_started",
        "cleared_action": "wave_cleared", "all_cleared_action": "win"}})]
    for index, (wave, kind, count, interval, delay, side) in enumerate(groups):
        made.append(named(f"group_{index:02d}", {"waves.WaveGroup": {
            "wave": wave, "prefab": raider(kind, side), "count": count,
            "interval_ticks": interval, "delay_ticks": delay, "from": f"gate_{side}"}}))
    return made


def keep_entity():
    return at("keep", *centre(*KEEP), {}) | {"prefab": building("keep", 1)}


def shop(gold):
    made = [
        named("wallet", {"tag.Tag": {"tag": "wallet"}, "reserve.Reserve": {
            "kind": "gold", "amount": gold, "max": 1000000}}),
        # The hand: it follows the pointer over the board (GridCursor), buys what the shop chose
        # (Placer), and its square shows the building that is chosen.
        at("hand", 0, 0, {
            "tag.Tag": {"tag": "hand"},
            "grid2d.GridCursor": {"grid": "board", "pointer_x": "pointer_x",
                                  "pointer_y": "pointer_y", "click": "click",
                                  "left": "cursor_left", "right": "cursor_right",
                                  "up": "cursor_up", "down": "cursor_down", "accept": "build"},
            "economy.Placer": {
                "grid": "board", "kind": "gold", "prefab": building("archers", 1),
                "price": STATS["archers"]["cost"], "placed_action": "placed",
                "refused_action": "refused", "selected_action": "selected",
                "final_action": "final", "deselected_action": "deselected",
                "upgrade_action": "upgrade", "sell_action": "sell"},
            **sprite("square", CELL + 6, 5, red=255, green=214, blue=110),
            **active("ended", True)}),
    ]
    for index, name in enumerate(BUILDINGS):
        pick = f"pick_{name}"
        made.append(named(f"{pick}_prefab", {"rules.OnAction": {
            "action": pick, "source": "hand", "field": "economy.Placer.prefab",
            "value": FIRST_OF[name]}}))
        made.append(named(f"{pick}_price", {"rules.OnAction": {
            "action": pick, "source": "hand", "field": "economy.Placer.price",
            "value": STATS[name]["cost"]}}))
        # The mark under the button of the chosen building moves to it.
        made.append(named(f"{pick}_mark", {"rules.OnAction": {
            "action": pick, "source": "shop_mark", "field": "transform2d.Anchor.offset_x",
            "value": SHOP_X + index * SHOP_STEP}}))
    return made


def cursor_mark():
    """The square that shows where the cursor is when a gamepad or the keys move it (the pointer
    shows itself): its place and its opacity follow the GridCursor."""
    made = [at("cursor_mark", 0, 0, {
        "tag.Tag": {"tag": "cursor_mark"},
        **sprite("square", CELL, 4, red=255, green=255, blue=255, alpha=0)})]
    left, top = centre(0, 0)
    right, bottom = centre(COLS - 1, ROWS - 1)
    for name, source, target, high, low_out, high_out in (
            ("col", "col", "transform2d.Position.x", COLS - 1, left, right),
            ("row", "row", "transform2d.Position.y", ROWS - 1, top, bottom),
            ("shown", "keyed", "sprite2d.Sprite.alpha", 1, 0, 150)):
        made.append(named(f"cursor_mark_{name}", {"bind.Bind": {
            "source": f"grid2d.GridCursor.{source}", "from": "hand", "target": target,
            "onto": "cursor_mark", "high": high, "out_low": low_out, "out_high": high_out}}))
    return made


def label(name, words, anchor, dx, dy, size, pivot=(0.5, 0.5), colour=PALE, extra=None):
    return at(name, 0, 0, {
        "transform2d.Anchor": {"anchor_x": anchor[0], "anchor_y": anchor[1], "offset_x": dx,
                               "offset_y": dy},
        "text2d.Text": {"string": words, "font": "font", "size": size, "screen": True,
                        "pivot_x": pivot[0], "pivot_y": pivot[1], "red": colour[0],
                        "green": colour[1], "blue": colour[2]},
        **(extra or {})})


def button(name, words, action, order, dx, width, phases_shown, extra=None, label_extra=None):
    """A button of the bottom bar: its box (the kit's), its words over it."""
    box = at(name, 0, 0, {
        "tag.Tag": {"tag": name},
        "transform2d.Anchor": {"anchor_x": 0.5, "anchor_y": 1.0, "offset_x": dx,
                               "offset_y": SHOP_Y},
        "sprite2d.Sprite": {"atlas": "kit_button", "width": width + 16, "height": SHOP_H + 16,
                            "screen": True, "layer": 40},
        "ui.Button": {"menu": "shop", "order": order, "action": action, "width": width,
                      "height": SHOP_H, "normal_frame": 0, "focus_frame": 1,
                      "disabled_frame": 2},
        **shown_in(*phases_shown), **(extra or {})})
    words_entity = label(f"{name}_label", words, (0.5, 1.0), dx, SHOP_Y, 19, extra={
        "tag.Tag": {"tag": f"{name}_label"}, **shown_in(*phases_shown), **(label_extra or {})})
    return [box, words_entity]


def interface():
    made = [
        label("gold", "hud.gold", (0, 0), 24, 30, 26, (0, 0.5), WARM,
              bound("wallet", "reserve.Reserve.amount", {})),
        label("wave", "hud.wave", (0.5, 0), -6, 30, 26, (1, 0.5), PALE,
              bound("waves", "waves.WaveController.current", {})),
        label("wave_last", "hud.wave_last", (0.5, 0), 6, 30, 26, (0, 0.5), PALE,
              bound("waves", "waves.WaveController.last", {})),
        label("lives", "hud.lives", (1, 0), -96, 30, 26, (1, 0.5), WARM,
              bound("base", "health.Health.amount", {})),
        named("shop_menu", {"ui.Menu": {"group": "shop", "use_pointer": True,
                                        "pointer_x": "pointer_x", "pointer_y": "pointer_y",
                                        "click": "click", "focused": 99}}),
        # The mark under the button of the building that is chosen (archers at first).
        at("shop_mark", 0, 0, {
            "tag.Tag": {"tag": "shop_mark"},
            "transform2d.Anchor": {"anchor_x": 0.5, "anchor_y": 1.0, "offset_x": SHOP_X,
                                   "offset_y": SHOP_Y + SHOP_H / 2 + 6},
            "sprite2d.Sprite": {"atlas": "kit_plain", "width": SHOP_W - 20, "height": 5,
                                "screen": True, "layer": 41, "red": 255, "green": 206,
                                "blue": 110},
            **shown_in("build")}),
    ]
    for index, name in enumerate(BUILDINGS):
        made += button(f"button_{name}", f"button.{name}", f"pick_{name}", index,
                       SHOP_X + index * SHOP_STEP, SHOP_W, ["build"])
    made += button("button_upgrade", "button.upgrade", "upgrade", 5, UPGRADE_X, CHOSEN_W,
                   ["chosen"], label_extra=bound("hand", "economy.Placer.upgrade_price", {}))
    made += button("button_sell", "button.sell", "sell", 6, SELL_X, CHOSEN_W,
                   ["chosen", "chosen_last"],
                   label_extra=bound("hand", "economy.Placer.sell_value", {}))
    # The keep cannot be sold: with nothing to give back, the button fades and does nothing.
    for name, onto, target, high in (("sell_enabled", "button_sell", "ui.Button.enabled", 1),
                                     ("sell_alpha", "button_sell", "sprite2d.Sprite.alpha", 255),
                                     ("sell_words", "button_sell_label", "text2d.Text.alpha",
                                      255)):
        made.append(named(name, {"bind.Bind": {
            "source": "economy.Placer.sell_value", "from": "hand", "target": target,
            "onto": onto, "low": 0, "high": 1, "out_low": 0, "out_high": high}}))
    made += button("button_next", "button.next", "start_wave", 7, NEXT_X, NEXT_W, PHASES)
    return made


def sounds_of_the_game():
    return [kit.thing(f"sound_{action}", {"sound.Sound": {"sound": sound, "action": action,
                                                         "volume": volume}})
            for action, sound, volume in (("placed", "ui_accept", 0.8), ("refused", "ui_deny", 0.8),
                                          ("upgrade", "pickup", 0.7), ("sell", "ui_back", 0.7),
                                          ("wave_started", "whoosh", 0.8),
                                          ("wave_cleared", "success", 0.6))]


def game_scene(buildings=(), groups=WAVES, raiders=(), gold=START_GOLD, current=0,
               keep_health=None, keep_quiet=False):
    """The game (with a few buildings and raiders given, for a bench)."""
    keep = keep_entity()
    if keep_health is not None:
        keep["components"]["health.Health"] = {"amount": keep_health}
    if keep_quiet:
        keep["components"]["autofire.AutoFire"] = {"wait": FAR}
    made = valley() + [keep] + phases() + waves_entities(groups, current) + shop(gold)
    made += cursor_mark() + interface() + sounds_of_the_game()
    for name, col, row in buildings:
        made.append(at(f"{name}_{col}_{row}", *centre(col, row), {}) | {"prefab": name})
    for name, kind, side, cell, speed in raiders:
        made.append(at(name, *centre(*cell), {"path2d.PathFollower": {"speed": speed}}) |
                    {"prefab": raider(kind, side)})
    made += kit.music("watch", 0.6)
    made += kit.pause(restart="game")
    made += kit.level_end(restart="game")
    return made + kit.fade_in()


def title_scene():
    made = [at("terrain", 0, 0, {"sprite2d.Sprite": {"atlas": "terrain", "width": AREA_W,
                                                     "height": AREA_H, "layer": -10,
                                                     "red": 150, "green": 150, "blue": 150}}),
            at("camera", 0, 0, {"camera2d.Camera": {},
                                "camera2d.CameraFit": {"width": AREA_W - 120,
                                                       "height": AREA_H - 120},
                                "postfx.Effects": {"vignette": 0.6, "vignette_size": 0.5}}),
            at("keep", *centre(*KEEP), sprite(building("keep", 3), 76, 3))]
    made += kit.title("game", name="game.name")
    made.append(kit.label("title_hint", "title.hint", (0.5, 1), 0, -40, 22, colour=WARM,
                          extra=kit.on_title()))
    return made + kit.music("watch", 0.6)


# Benches: what is built, the waves, the raiders already on a road, the gold, the wave reached.
FAR = 100000  # a delay that never comes: a wave that creates nothing
BENCHES = {
    # Three raiders standing together on the north road (they do not walk): one stone hurts all.
    "test_splash": dict(buildings=[("catapult_1", 5, 1)], groups=[(1, "raider", 1, 0, FAR, "north")],
                        raiders=[("r1", "raider", "north", (3, 1), 0),
                                 ("r2", "raider", "north", (3, 1), 0),
                                 ("r3", "raider", "north", (3, 1), 0)]),
    # A file of five raiders along the west road, and a ballista at its end, in line with them:
    # its bolt goes through the file.
    "test_pierce": dict(buildings=[("ballista_1", 5, 8)], groups=[(1, "raider", 1, 0, FAR, "west")],
                        raiders=[(f"r{i + 1}", "raider", "west", (4 - i, 8), 0) for i in range(5)]),
    # A shield beside archers: its armor takes two points off every arrow (which still hurts one).
    "test_armor": dict(buildings=[("archers_1", 2, 1)], groups=[(1, "raider", 1, 0, FAR, "north")],
                       raiders=[("s1", "shield", "north", (3, 1), 0)]),
    # A brazier with raiders walking slowly past it: it burns them and slows them.
    "test_brazier": dict(buildings=[("brazier_1", 4, 4)], groups=[(1, "raider", 1, 0, FAR, "north")],
                         raiders=[("r1", "raider", "north", (4, 3), 0)]),
    # One scout from each gate, against nothing (the keep holds its fire): they reach the keep
    # and hurt it.
    "test_gates": dict(groups=[(1, "scout", 1, 0, 0, "north"), (1, "scout", 1, 0, 0, "west"),
                               (1, "scout", 1, 0, 0, "east")], keep_quiet=True),
    # Two short waves, one raider each, against two ballistas of the last level near the gates.
    "test_waves": dict(buildings=[("ballista_3", 2, 1), ("ballista_3", 1, 7)],
                       groups=[(1, "raider", 1, 0, 0, "north"), (2, "raider", 1, 0, 0, "west")]),
    # The last wave: the warlord, against catapults and ballistas of the last level.
    "test_warlord": dict(buildings=[("catapult_3", 2, 2), ("catapult_3", 4, 2), ("ballista_3", 4, 1),
                                    ("ballista_3", 2, 3), ("catapult_3", 5, 4), ("ballista_3", 6, 4),
                                    ("catapult_3", 8, 4)],
                         groups=[(LAST_WAVE, "warlord", 1, 0, 0, "north")], current=LAST_WAVE - 1),
    # Plenty of gold, to go through the levels of a building and of the keep.
    "test_rich": dict(gold=2000),
    # The keep has two lives left and two fast raiders come to it.
    "test_defeat": dict(groups=[(1, "raider", 1, 0, FAR, "north")],
                        raiders=[("r1", "raider", "north", ROADS["north"][0], 300),
                                 ("r2", "raider", "north", ROADS["north"][0], 300)],
                        keep_health=2),
}


def scenes():
    made = {"title": title_scene(), "game": game_scene()}
    for name, bench in BENCHES.items():
        made[name] = game_scene(**bench)
    return made


# --- scenarios ------------------------------------------------------------------------------------

GOLD = "wallet.reserve.Reserve.amount == %d"
LIVES = "lives.text2d.Text.value == %d"
PHASE = "game_phase.phase.Phase.current == %d"
WAVE = "waves.waves.WaveController.current == %d"
BUILD, CHOSEN, CHOSEN_LAST = range(3)


def touch(play, col, row, tick, screen=(WIDTH, HEIGHT)):
    return play.click(pixel_of(col, row, *screen), tick, click="click")


def press_button(play, dx, tick, screen=(WIDTH, HEIGHT)):
    return play.click((screen[0] / 2 + dx, screen[1] + SHOP_Y), tick, click="click")


def scenarios(size):
    plays = []
    add = plays.append
    arch, ball, cata, braz, farm = (STATS[b]["cost"] for b in BUILDINGS)

    add(Play("start_state", "game", "A new game: the gold, the keep's lives, no wave yet, building.")
        .expect(GOLD % START_GOLD, 5).expect(LIVES % KEEP_LEVELS[0]["health"], 5)
        .expect(PHASE % BUILD, 5).expect(WAVE % 0, 5)
        .expect("waves.waves.WaveController.last == %d" % LAST_WAVE, 5)
        .expect("entities == %d" % size, 30).lasts(30))
    add(Play("the_title_starts_the_game", "title", "Play, on the title screen, opens the valley.")
        .click(kit.places["title_new_game"], 20).expect("scene is game").lasts(120))
    add(touch(Play("buying_takes_the_price", "game", "A touch on a free cell builds what is "
                   "chosen (archers to begin with) and takes its price."), 2, 1, 10)
        .expect(GOLD % (START_GOLD - arch), 30).expect("entities == %d" % (size + 1), 30).lasts(30))
    steps = ["cursor_right"] * 2 + ["cursor_down"] * 1 + ["build"]
    play = Play("played_with_a_gamepad", "game", "Without a pointer: the cursor goes from cell to "
                "cell (a gamepad or the arrows), shows where it is, and build builds there.")
    for i, step in enumerate(steps):
        play.press(step, 10 + 4 * i)
    add(play.expect("cursor_mark.sprite2d.Sprite.alpha == 0", 9)
        .expect(GOLD % (START_GOLD - arch), 50).expect("entities == %d" % (size + 1), 50)
        .expect("cursor_mark.sprite2d.Sprite.alpha == 150", 50)
        .expect("cursor_mark.transform2d.Position.x == %g" % centre(2, 1)[0], 50)
        .expect("cursor_mark.transform2d.Position.y == %g" % centre(2, 1)[1], 50).lasts(50))
    add(touch(touch(Play("nothing_on_the_roads_and_the_relief", "game", "The roads, the cliffs, "
                         "the pond and the keep are not for building."), 3, 2, 10), 0, 2, 20)
        .click(pixel_of(6, 8), 30, click="click").click(pixel_of(*KEEP), 40, click="click")
        .expect(GOLD % START_GOLD, 50).expect("entities == %d" % size, 50).lasts(50))
    add(touch(touch(touch(Play("not_enough_gold", "game", "What costs more than the gold left is "
                               "not built: after two archers, %d gold is too little for a "
                               "catapult (%d)." % (START_GOLD - 2 * arch, cata)), 2, 1, 10),
                    2, 2, 20).press("pick_catapult", 30), 5, 1, 40)
        .expect(GOLD % (START_GOLD - 2 * arch), 60).expect("entities == %d" % (size + 2), 60)
        .lasts(60))
    add(touch(touch(Play("the_shop_chooses_what_is_built", "game", "A key chooses the building of "
                         "the next purchase: the ballista costs %d." % ball)
                    .press("pick_ballista", 5), 2, 1, 15).press("pick_archers", 25), 2, 2, 35)
        .expect(GOLD % (START_GOLD - ball - arch), 50).expect("entities == %d" % (size + 2), 50)
        .lasts(50))
    add(touch(press_button(Play("the_buttons_of_the_shop_work", "game", "The buttons of the "
                                "bottom bar choose too: the fourth is the brazier, and its mark "
                                "moves under it."), SHOP_X + 3 * SHOP_STEP, 5), 2, 1, 20)
        .expect(GOLD % (START_GOLD - braz), 40)
        .expect("shop_mark.transform2d.Anchor.offset_x == %d" % (SHOP_X + 3 * SHOP_STEP), 40)
        .lasts(40))
    add(touch(touch(Play("archers_kill_and_the_bounty_is_paid", "game", "Two archers beside the "
                         "north road shoot the raiders of the first wave: they are worth their "
                         "bounty, and the keep is not touched.", long=True), 2, 1, 10), 2, 2, 15)
        .press("start_wave", 20)
        .expect(WAVE % 1, 30)
        .expect("wallet.reserve.Reserve.amount > %d" % (START_GOLD - 2 * arch), 900)
        .expect(LIVES % KEEP_LEVELS[0]["health"], 900).lasts(900))
    # A phone held upright (360 x 800): the game, wider than tall, takes its narrowest shape,
    # 900 x 720 (an aspect of 1.25), with bands above and below; touches are in its pixels.
    phone = (900, 720)
    add(touch(press_button(touch(Play(
        "played_on_a_phone_held_upright", "game", "On a 360 x 800 screen the game takes its "
        "narrowest shape: archers are built with a touch, the ballista chosen with its button, "
        "built, and the next wave called with its button; every one of them is in reach.",
        screen={"width": 360, "height": 800}), 2, 1, 10, phone), SHOP_X + SHOP_STEP, 20, phone),
        2, 2, 30, phone).click((phone[0] / 2 + NEXT_X, phone[1] + SHOP_Y), 40, click="click")
        .expect(GOLD % (START_GOLD - arch - ball), 38).expect(WAVE % 1, 60).lasts(60))
    plays += choosing_and_selling(size)
    plays += the_buildings()
    plays += the_waves(size)
    plays += the_end()
    return plays


def choosing_and_selling(size):
    arch = STATS["archers"]["cost"]
    up = STATS["archers"]["levels"]

    ballista = [{"cost": STATS["ballista"]["cost"]}, *STATS["ballista"]["levels"][1:]]

    def selected(name, comment, scene="game", long=False, pick=None):
        play = Play(name, scene, comment, long=long)
        if pick:
            play.press(pick, 5)
        return touch(touch(play, 2, 1, 10), 2, 1, 20)

    return [
        touch(selected("touching_a_building_selects_it", "A touch on a building selects it: the "
                       "phase shows what can be done with it, and a touch elsewhere lets it go."),
              7, 9, 40)
        .expect(PHASE % CHOSEN, 30)
        .expect("hand.economy.Placer.upgrade_price == %d" % up[1]["upgrade"], 30)
        .expect("hand.economy.Placer.sell_value == %d" % refund("archers", 1), 30)
        .expect(PHASE % BUILD, 60).expect("hand.economy.Placer.sell_value == 0", 60).lasts(60),
        selected("a_building_can_be_improved", "Improving takes the price, replaces the building "
                 "with the next level and selects that one.").press("upgrade", 30)
        .expect(GOLD % (START_GOLD - arch - up[1]["upgrade"]), 60).expect(PHASE % CHOSEN, 60)
        .expect("entities == %d" % (size + 1), 60)
        .expect("hand.economy.Placer.upgrade_price == %d" % up[2]["upgrade"], 60)
        .expect("hand.economy.Placer.sell_value == %d" % refund("archers", 2), 60).lasts(60),
        selected("an_improvement_needs_the_gold", "Without the gold, the improvement is refused "
                 "and nothing changes: a ballista improved once leaves too little for the "
                 "second.", pick="pick_ballista").press("upgrade", 30, 50)
        .expect(GOLD % (START_GOLD - ballista[0]["cost"] - ballista[1]["upgrade"]), 80)
        .expect("hand.economy.Placer.upgrade_price == %d" % ballista[2]["upgrade"], 80).lasts(80),
        selected("selling_gives_a_refund", "Selling gives back six tenths of what the building "
                 "cost, and frees its cell.").press("sell", 30)
        .expect(GOLD % (START_GOLD - arch + refund("archers", 1)), 60).expect(PHASE % BUILD, 60)
        .expect("entities == %d" % size, 60).lasts(60),
        selected("the_last_level_can_only_be_sold", "A building of the last level has nothing "
                 "to improve: the phase says so, and selling it still works.", "test_rich")
        .press("upgrade", 30, 50, 70).press("sell", 100)
        .expect(GOLD % (2000 - arch - up[1]["upgrade"] - up[2]["upgrade"]), 80)
        .expect(PHASE % CHOSEN_LAST, 80).expect("hand.economy.Placer.upgrade_price == 0", 80)
        .expect(GOLD % (2000 - arch - up[1]["upgrade"] - up[2]["upgrade"] +
                        refund("archers", 3)), 140)
        .expect(PHASE % BUILD, 140).lasts(140),
        press_button(press_button(selected(
            "the_buttons_improve_and_sell", "The Improve and Sell buttons do the same as their "
            "actions."), UPGRADE_X, 30), SELL_X, 60)
        .expect(GOLD % (START_GOLD - arch - up[1]["upgrade"] + refund("archers", 2)), 100)
        .expect(PHASE % BUILD, 100).expect("entities == %d" % size, 100).lasts(100),
        touch(Play("the_keep_is_improved_and_mended", "test_rich", "The keep can be improved "
                   "too: it is mended up to its new strength, and it cannot be sold.")
              .click(pixel_of(*KEEP), 10, click="click"), *KEEP, 10)
        .press("upgrade", 30).press("sell", 60)
        .expect(PHASE % CHOSEN, 20).expect("button_sell.ui.Button.enabled == false", 20)
        .expect(GOLD % (2000 - KEEP_LEVELS[1]["upgrade"]), 90)
        .expect(LIVES % KEEP_LEVELS[1]["health"], 90).lasts(90),
    ]


def the_buildings():
    cat = STATS["catapult"]["levels"][0]
    bal = STATS["ballista"]["levels"][0]
    raider_hp = RAIDERS["raider"]["health"]
    shield = RAIDERS["shield"]
    braz = STATS["brazier"]["levels"][0]
    farm = STATS["farm"]["levels"][0]
    return [
        Play("a_catapult_hurts_a_group", "test_splash", "A stone hurts everything where it lands: "
             "three raiders side by side lose %d points each." % cat["damage"])
        .expect("r1.health.Health.amount == %d" % (raider_hp - cat["damage"]), 90)
        .expect("r2.health.Health.amount == %d" % (raider_hp - cat["damage"]), 90)
        .expect("r3.health.Health.amount == %d" % (raider_hp - cat["damage"]), 90).lasts(90),
        Play("a_ballista_bolt_goes_through", "test_pierce", "A bolt goes through %d raiders of "
             "a file and stops in the next one: the first %d are hurt, the last is not."
             % (bal["pierce"], bal["pierce"] + 1))
        .expect("r1.health.Health.amount == %d" % (raider_hp - bal["damage"]), 60)
        .expect("r2.health.Health.amount == %d" % (raider_hp - bal["damage"]), 60)
        .expect("r3.health.Health.amount == %d" % (raider_hp - bal["damage"]), 60)
        .expect("r4.health.Health.amount == %d" % (raider_hp - bal["damage"]), 60)
        .expect("r5.health.Health.amount == %d" % raider_hp, 60).lasts(60),
        Play("armor_blunts_the_arrows", "test_armor", "A shield takes %d points off each arrow: "
             "the first arrow of the archers (2) hurts it by 1 only." % shield["armor"])
        .expect("s1.health.Health.amount == %d" % (shield["health"] - 1), 30).lasts(30),
        Play("a_brazier_burns_and_slows", "test_brazier", "A brazier burns what stands near it, "
             "every %d ticks, and slows it." % braz["cooldown"])
        .expect("r1.health.Health.amount == %d" % (raider_hp - braz["damage"]), 5)
        .expect("r1.transform2d.SpeedScale.factor == %g" % braz["slow"], 5)
        .expect("r1.health.Health.amount == %d" % (raider_hp - 2 * braz["damage"]),
                braz["cooldown"] + 5).lasts(braz["cooldown"] + 5),
        touch(Play("a_farm_pays_when_a_wave_is_held", "test_waves", "A farm gives its income each "
                   "time a wave is held.").press("pick_farm", 5), 13, 8, 10)
        .press("start_wave", 20)
        .expect(GOLD % (START_GOLD - STATS["farm"]["cost"]), 18)
        .expect("waves.waves.WaveController.running == false", 400)
        .expect(GOLD % (START_GOLD - STATS["farm"]["cost"] + farm["income"] +
                        RAIDERS["raider"]["bounty"]), 400).lasts(400),
    ]


def the_waves(size):
    return [
        Play("each_road_has_its_gate", "test_gates", "A wave may come from several gates at once: "
             "one scout leaves each gate, and all three reach the keep by their own road, the one "
             "of the north first, the one of the long east road last.", long=True)
        .press("start_wave", 5)
        .expect(LIVES % KEEP_LEVELS[0]["health"], 300)
        .expect(LIVES % (KEEP_LEVELS[0]["health"] - 2), 500)
        .expect(LIVES % (KEEP_LEVELS[0]["health"] - 3), 800).lasts(800),
        Play("a_wave_is_held_when_its_raiders_are_gone", "test_waves", "The wave starts when it "
             "is asked for, and is over when its raiders are all dead; the next one waits.")
        .press("start_wave", 5)
        .expect(WAVE % 1, 7).expect("waves.waves.WaveController.running == true", 7)
        .expect(WAVE % 1, 400).expect("waves.waves.WaveController.running == false", 400)
        .expect(LIVES % KEEP_LEVELS[0]["health"], 400).lasts(400),
        Play("the_last_wave_wins", "test_waves", "When the last wave is held, the game is won.")
        .press("start_wave", 5, 300)
        .expect(WAVE % 2, 320).expect("won.toggle.Toggle.on == true", 900)
        .expect(LIVES % KEEP_LEVELS[0]["health"], 900).lasts(900),
        Play("the_warlord_comes_last", "test_warlord", "The fifteenth wave is the warlord: the "
             "heaviest weapons bring him down before he reaches the keep, and the game is won.",
             long=True).press("start_wave", 5)
        .expect(WAVE % LAST_WAVE, 20).expect("won.toggle.Toggle.on == true", 2400)
        .expect(LIVES % KEEP_LEVELS[0]["health"], 2400).lasts(2400),
    ]


def the_end():
    return [
        Play("the_keep_can_fall", "test_defeat", "Raiders that reach the keep hurt it, and with "
             "no life left the game is lost.").expect(LIVES % 0, 300)
        .expect("lost.toggle.Toggle.on == true", 300).lasts(300),
        touch(Play("nothing_is_built_after_the_defeat", "test_defeat", "When the game is lost, "
                   "a touch builds nothing."), 2, 1, 200)
        .expect(GOLD % START_GOLD, 300).lasts(300),
        Play("again_after_the_defeat", "test_defeat", "Try again, on the defeat screen, starts "
             "the valley over.").click(kit.places["lost_restart"], 260)
        .expect("scene is game", 400).expect(LIVES % KEEP_LEVELS[0]["health"], 400)
        .expect(GOLD % START_GOLD, 400).lasts(400),
        Play("the_game_pauses", "game", "Escape pauses the game: no wave starts, no building is "
             "bought, until it goes on.").press("pause", 5).press("start_wave", 20)
        .expect(WAVE % 0, 40).expect("pause.toggle.Toggle.on == true", 40).lasts(40),
    ]


# --- the manifest ---------------------------------------------------------------------------------

def manifest():
    return {
        "schema_version": 1,
        "name": "bastion",
        "title": "Bastion",
        "version": "0.1.0",
        "description": "Hold the keep in the middle of the valley: raiders come by three roads, "
                       "from the north, the west and the east. Build archers, ballistas, "
                       "catapults, braziers and farms beside the roads, improve them, improve the "
                       "keep itself, and hold fifteen waves. Touch a free cell to build, a "
                       "building to improve or sell it; 1 to 5 choose what is built, space calls "
                       "the next wave.",
        "modules": ["transform2d", "collision2d", "camera2d", "grid2d", "health", "lifetime",
                    "combat2d", "tag", "path2d", "autofire", "waves", "reserve", "economy",
                    "rules", "phase", "sprite2d", "text2d", "scene_switch", "ui", "bind",
                    "particles2d", "postfx", "sound", "toggle"],
        "simulation": {"tick_rate": 60, "seed": 1},
        "window": {"width": WIDTH, "height": HEIGHT, "adapt": True},
        "lists": {"grid": ["board"], "resource": ["gold"], "layer": ["enemy", "shot", "structure"],
                  "path": SIDES, "phase": PHASES},
        "atlases": ["art/pieces.json", "art/terrain.json", "art/font.json", "art/title.json"],
        "start_scene": "title",
        "scenes": ["scenes/title.json", "scenes/game.json"] +
                  [f"scenes/{name}.json" for name in BENCHES],
    }


BINDINGS = {
    "pick_archers": {"key:1": 1, "pad:dpad_left": 1},
    "pick_ballista": {"key:2": 1, "pad:dpad_up": 1},
    "pick_catapult": {"key:3": 1, "pad:dpad_right": 1},
    "pick_brazier": {"key:4": 1, "pad:dpad_down": 1},
    "pick_farm": {"key:5": 1, "pad:left_shoulder": 1},
    "start_wave": {"key:space": 1, "key:n": 1, "pad:right_shoulder": 1},
    "upgrade": {"key:u": 1, "pad:north": 1},
    "sell": {"key:s": 1, "pad:west": 1},
    "cursor_left": {"key:left": 1, "pad:left_stick_left": 1},
    "cursor_right": {"key:right": 1, "pad:left_stick_right": 1},
    "cursor_up": {"key:up": 1, "pad:left_stick_up": 1},
    "cursor_down": {"key:down": 1, "pad:left_stick_down": 1},
    "build": {"key:return": 1, "pad:south": 1},
    "click": {"mouse:left": 1},
}


def main():
    if "--no-art" in sys.argv:
        index_pieces()
    else:
        draw_art()
    if "--no-sounds" not in sys.argv:
        sing()
    made = scenes()
    size = len(made["game"]) - 1  # once the scene has lit up (the curtain of fade_in is gone)
    kit.save_game(manifest(), made, WORDS, bindings=BINDINGS, prefabs=prefabs(),
                  scenarios=scenarios(size))
    print(f"wrote {len(PREFABS)} prefabs, {len(made)} scenes")


if __name__ == "__main__":
    main()
