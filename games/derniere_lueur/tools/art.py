"""The pictures of derniere_lueur, drawn point by point: shapes are distances to an edge (negative
inside), put together. Nothing here changes how the game plays."""
import math
import os
import random

from gamekit import pictures
from gamekit.pictures import Picture, box, clamp, disc, mix, polygon, save_atlas, star

TAU = math.tau
INK = (7, 8, 15)          # what the creatures of the night are made of
RIM = (118, 134, 190)      # the little light their edge catches
WARM, GOLD, EMBER = (255, 244, 214), (255, 196, 92), (236, 92, 34)


# --- shapes ------------------------------------------------------------------------------------

def union(*shapes):
    return lambda x, y: min(shape(x, y) for shape in shapes)


def soft(k, *shapes):
    """Several shapes that melt into each other, k points around where they meet."""
    def distance(x, y):
        made = shapes[0](x, y)
        for shape in shapes[1:]:
            other = shape(x, y)
            h = clamp(0.5 + 0.5 * (other - made) / k)
            made = other + (made - other) * h - k * h * (1 - h)
        return made
    return distance


def without(shape, hole):
    return lambda x, y: max(shape(x, y), -hole(x, y))


def oval(cx, cy, rx, ry):
    small = min(rx, ry)
    return lambda x, y: (math.hypot((x - cx) / rx, (y - cy) / ry) - 1) * small


def limb(ax, ay, bx, by, start, end=None):
    """A stroke from a to b, start thick there and end here."""
    end = start if end is None else end
    ex, ey = bx - ax, by - ay
    long = ex * ex + ey * ey or 1.0

    def distance(x, y):
        t = clamp(((x - ax) * ex + (y - ay) * ey) / long)
        return math.hypot(x - ax - ex * t, y - ay - ey * t) - (start + (end - start) * t)
    return distance


def flame(cx, cy, size, lean=0.0):
    """A drop whose point goes up."""
    return soft(size * 0.5, disc(cx, cy, size * 0.62),
                limb(cx, cy - size * 0.2, cx + lean * size, cy - size * 1.35, size * 0.42,
                     size * 0.04))


# --- the creatures: each gives its shape and its eyes (x, y, size) at a moment t from 0 to 1 -----

def shade(t):
    sway = math.sin(TAU * t)
    tails = [limb(48 + dx, 58, 48 + dx + 4 * math.sin(TAU * (t + i / 3)), 80 - abs(dx) * 0.3, 8, 1)
             for i, dx in enumerate((-15, 0, 15))]
    return (soft(9, oval(48, 40 + sway, 20, 22), box(48, 56, 38, 18, 9), *tails),
            [(52, 38 + sway, 3.4), (63, 38 + sway, 3.0)])


def moth(t):
    lift = math.sin(TAU * t)
    wings = []
    for side in (-1, 1):
        tip = 48 + side * 36
        wings.append(polygon([(48, 44), (tip, 24 - 16 * lift), (tip - side * 4, 46 - 8 * lift),
                              (48 + side * 18, 52)]))
        wings.append(polygon([(48, 50), (48 + side * 26, 54 - 5 * lift),
                              (48 + side * 18, 70 - 4 * lift), (48, 58)]))
    return (soft(4, union(*wings), oval(48, 50, 7, 16), limb(51, 36, 58, 24, 1.5, 0.6),
                 limb(47, 36, 46, 23, 1.5, 0.6)), [(51, 39, 2.6), (45.5, 39, 2.4)])


def crawler(t):
    legs = []
    for i in range(5):
        x, move = 22 + i * 12, 5 * math.sin(TAU * (t + i * 0.3))
        legs += [limb(x, 56, x + move - 3, 64, 3, 2), limb(x + move - 3, 64, x + move, 78, 2, 1)]
    hump = [disc(24 + i * 11, 54 - 3 * math.sin(TAU * (t + i * 0.2)), 11) for i in range(5)]
    return (soft(5, *hump, *legs, limb(72, 50, 86, 42, 2, 0.8), limb(72, 54, 88, 52, 2, 0.8)),
            [(72, 51, 2.6), (66, 47, 2.2), (77, 56, 2.0)])


def wolf(t):
    step = math.sin(TAU * t)
    legs = [limb(26, 54, 18 + 10 * step, 80, 5, 2.4), limb(32, 54, 32 - 10 * step, 80, 5, 2.4),
            limb(60, 54, 58 + 10 * step, 80, 5, 2.4), limb(66, 54, 72 - 10 * step, 80, 5, 2.4)]
    body = soft(8, oval(44, 48, 27, 11), disc(66, 44, 11), oval(78, 42, 9, 7))
    ears = union(polygon([(66, 38), (68, 21), (76, 36)]), polygon([(74, 37), (79, 23), (82, 38)]))
    spine = union(*[polygon([(26 + i * 10, 41), (29 + i * 10, 28), (36 + i * 10, 41)])
                    for i in range(4)])
    return (soft(3, body, ears, spine, *legs, limb(86, 44, 93, 46, 5, 2),
                 limb(20, 46, 6, 32 + 4 * step, 4, 1)), [(80, 39.5, 2.6), (73, 39, 2.2)])


def stump(t):
    lean = 2 * math.sin(TAU * t)
    branches = [limb(34, 32, 14 + lean, 14, 5, 1.5), limb(22 + lean, 22, 12, 30, 2.5, 1),
                limb(62, 30, 80 + lean, 10, 5, 1.5), limb(72, 18, 88 + lean, 24, 2.5, 1),
                limb(48, 26, 50 + lean, 8, 4, 1)]
    roots = [limb(40, 72, 18 + lean, 86, 8, 2), limb(48, 74, 48, 88, 8, 3),
             limb(58, 72, 80 - lean, 86, 8, 2)]
    return (soft(6, box(48, 50, 36, 50, 12), *branches, *roots), [(42, 46, 4.4), (58, 46, 4.4)])


def crow(t):
    lift = math.sin(TAU * t)
    wings = [polygon([(46, 44), (22, 30 - 22 * lift), (4, 38 - 26 * lift), (16, 44 - 12 * lift),
                      (28, 54), (46, 54)]),
             polygon([(54, 44), (62, 22 - 18 * lift), (72, 18 - 22 * lift), (66, 40 - 6 * lift),
                      (58, 54)])]
    return (soft(3, union(*wings), oval(50, 50, 18, 9), disc(68, 45, 8),
                 polygon([(73, 41), (90, 47), (73, 50)]), polygon([(34, 48), (12, 58), (34, 56)])),
            [(70, 43, 2.8)])


def watcher(t):
    tails = [limb(48 + math.cos(a) * 22, 46 + math.sin(a) * 22,
                  48 + math.cos(a + 0.25 * math.sin(TAU * t + i)) * 44,
                  46 + math.sin(a + 0.25 * math.sin(TAU * t + i)) * 44, 6, 1)
             for i, a in enumerate(TAU * k / 9 for k in range(9))]
    return soft(6, disc(48, 46, 26), *tails), [(51, 46, 11)]


def snuffer(t):
    tilt = 3 * math.sin(TAU * t)
    bell = polygon([(48 + tilt, 8), (54 + tilt, 14), (78, 58), (18, 58), (42 + tilt, 14)])
    return (soft(5, bell, box(48, 59, 66, 8, 4), box(48, 68, 26, 22, 8),
                 limb(38, 76, 34 + tilt, 88, 4, 2), limb(58, 76, 62 - tilt, 88, 4, 2),
                 limb(66, 60, 88, 46 + tilt, 3, 2), disc(48 + tilt, 8, 5)),
            [(43, 50, 3.0), (56, 50, 3.0)])


def brood(t):
    swell = 2.2 * math.sin(TAU * t)
    lumps = [disc(48 + math.cos(a) * 20, 50 + math.sin(a) * 17, 14 + swell * math.sin(a * 3))
             for a in (TAU * k / 7 for k in range(7))]
    legs = [limb(48 + dx, 62, 48 + dx * 1.5, 84, 4, 1.5) for dx in (-22, -8, 8, 22)]
    return (soft(7, disc(48, 50, 22), *lumps, *legs),
            [(40, 42, 3), (54, 38, 2.4), (62, 48, 3.2), (46, 56, 2.2), (57, 60, 2.6), (34, 53, 2)])


def wraith(t):
    flow = math.sin(TAU * t)
    robe = [limb(48 + dx, 46, 48 + dx * 1.7 + 4 * math.sin(TAU * t + dx), 90, 9, 1.5)
            for dx in (-12, -4, 4, 12)]
    arms = [limb(62, 40, 82, 50 + 4 * flow, 5, 3), limb(34, 40, 16, 54 - 4 * flow, 5, 3)]
    claws = [limb(82, 50 + 4 * flow, 92, 44 + d + 4 * flow, 2, 0.6) for d in (0, 8, 16)]
    claws += [limb(16, 54 - 4 * flow, 8, 48 + d - 4 * flow, 2, 0.6) for d in (0, 8, 16)]
    hood = polygon([(48, 4), (64, 20), (66, 38), (30, 38), (32, 20)])
    return soft(6, hood, disc(48, 30, 15), *robe, *arms, *claws), [(44, 27, 3.0), (55, 27, 3.0)]


CREATURES = {"shade": shade, "moth": moth, "crawler": crawler, "wolf": wolf, "stump": stump,
             "crow": crow, "watcher": watcher, "snuffer": snuffer, "brood": brood,
             "wraith": wraith}
FRAMES = 4


def creature(shape, eyes, size, k=1.0):
    """A silhouette: ink, a thin rim, and white eyes that the sprite's colour paints."""
    cell = Picture(size, size)

    def look(x, y):
        d = shape(x / k, y / k) * k
        if d > 0.8:
            return None
        edge = clamp(1 - abs(d + 1.2) / 1.6) * clamp(1.15 - y / size) * 0.75
        return (*mix(INK, RIM, edge), clamp(0.6 - d))
    cell.paint(look)
    for x, y, radius in eyes:
        cell.glow(disc(x * k, y * k, radius * k * 0.6), (255, 255, 255), radius * k * 2.2, 0.55)
        cell.fill(disc(x * k, y * k, radius * k), (255, 255, 255))
    return cell


# --- the three giants -----------------------------------------------------------------------------

def giant_moth(t):
    lift = math.sin(TAU * t)
    wings = []
    for side in (-1, 1):
        wings += [polygon([(48, 36), (48 + side * 26, 14 - 8 * lift), (48 + side * 46, 12 - 12 * lift),
                           (48 + side * 43, 32 - 6 * lift), (48 + side * 34, 46 - 3 * lift), (48, 50)]),
                  polygon([(48, 46), (48 + side * 32, 50 - 3 * lift), (48 + side * 36, 70 - 4 * lift),
                           (48 + side * 22, 84 - 3 * lift), (48 + side * 14, 64), (48, 58)])]
    return (soft(3, union(*wings), oval(48, 46, 6, 20), limb(50, 28, 62, 10, 1.4, 0.5),
                 limb(46, 28, 34, 10, 1.4, 0.5)),
            [(51, 30, 2.0), (45, 30, 2.0), (78, 25 - 8 * lift, 3.4), (18, 25 - 8 * lift, 3.4),
             (73, 64 - 3 * lift, 2.2), (23, 64 - 3 * lift, 2.2)])


def walker(t):
    step = 4 * math.sin(TAU * t)
    crown = []
    for i, (dx, dy) in enumerate(((-34, -26), (-20, -38), (-6, -42), (9, -41), (22, -36), (36, -24))):
        x, y = 48 + dx, 44 + dy + math.sin(TAU * t + i)
        crown += [limb(48 + dx * 0.25, 36, x, y, 4, 0.8),
                  limb(48 + dx * 0.7, 40 + dy * 0.6, x + 7, y + 9, 1.6, 0.5),
                  limb(48 + dx * 0.6, 40 + dy * 0.5, x - 8, y + 8, 1.6, 0.5)]
    legs = [limb(42, 62, 26 + step, 90, 6, 2.5), limb(54, 62, 70 - step, 90, 6, 2.5),
            limb(48, 64, 48 + step * 0.6, 92, 5, 2)]
    arms = [limb(36, 46, 12, 62 + step, 4.5, 1.5), limb(60, 46, 86, 60 - step, 4.5, 1.5)]
    return (soft(4, oval(48, 48, 15, 20), *crown, *legs, *arms),
            [(43, 42, 2.8), (54, 42, 2.8), (48.5, 52, 3.8)])


def eclipse(t):
    """The last one: a great snuffer under a crown, with arms that want to close."""
    tilt = 1.5 * math.sin(TAU * t)
    bell = polygon([(48 + tilt, 14), (58 + tilt, 20), (74, 58), (22, 58), (38 + tilt, 20)])
    crown = union(*[polygon([(34 + i * 7 + tilt, 20), (36.5 + i * 7 + tilt, 4 - (i % 2) * 3),
                             (40 + i * 7 + tilt, 20)]) for i in range(4)])
    arms = [limb(68, 48, 88, 34 + tilt, 4, 2.5), limb(88, 34 + tilt, 80, 18, 2.5, 0.8),
            limb(88, 34 + tilt, 92, 18, 2.5, 0.8), limb(28, 48, 8, 34 - tilt, 4, 2.5),
            limb(8, 34 - tilt, 16, 18, 2.5, 0.8), limb(8, 34 - tilt, 4, 18, 2.5, 0.8)]
    robe = [limb(48 + dx, 60, 48 + dx * 1.35 + 2 * math.sin(TAU * t + dx), 92, 6, 1.2)
            for dx in (-22, -13, -4, 5, 14, 22)]
    return (soft(3, bell, box(48, 58, 58, 6, 3), crown, *arms, *robe),
            [(42, 46, 3.2), (55, 46, 3.2), (48.5, 33, 2.2)])


GIANTS = {"great_moth": giant_moth, "walker": walker, "eclipse": eclipse}


# --- the four lights ------------------------------------------------------------------------------

def wick(t):
    lean = 0.18 * math.sin(TAU * t)
    return flame(48, 50 + math.sin(TAU * t), 24, lean), (255, 176, 70), [(43, 50), (56, 50)]


def lantern(t):
    swing = 1.5 * math.sin(TAU * t)
    case = union(box(48 + swing, 52, 34, 38, 8), box(48 + swing, 31, 22, 6, 2),
                 box(48 + swing, 74, 26, 5, 2),
                 without(disc(48 + swing, 24, 8), disc(48 + swing, 24, 5)))
    return case, (255, 214, 120), [(43 + swing, 51), (54 + swing, 51)]


def swarm(t):
    dots = [disc(48 + math.cos(TAU * (k / 6 + t / 2)) * (14 + 4 * math.sin(TAU * t + k)),
                 50 + math.sin(TAU * (k / 6 + t / 2)) * 15, 8 - (k % 3)) for k in range(6)]
    return union(soft(5, disc(48, 50, 13), *dots), disc(22, 34 + 4 * math.sin(TAU * t), 3),
                 disc(76, 62 - 4 * math.sin(TAU * t), 3)), (190, 255, 150), [(44, 49), (54, 49)]


def vigil(t):
    turn = TAU * t / 8
    rays = star(48, 50, 33 + math.sin(TAU * t), 8, 0.62)
    spin = (math.cos(turn), math.sin(turn))

    def turned(x, y):
        dx, dy = x - 48, y - 50
        return rays(48 + dx * spin[0] + dy * spin[1], 50 - dx * spin[1] + dy * spin[0])
    return union(turned, disc(48, 50, 20)), (150, 214, 255), [(43, 49), (54, 49)]


SPIRITS = (wick, lantern, swarm, vigil)


def spirit(shape, colour, eyes, size=96):
    cell = Picture(size, size)
    cell.glow(shape, colour, 22, 0.5)

    def look(x, y):
        d = shape(x, y)
        if d > 0.8:
            return None
        heart = clamp(-d / 15)
        return (*mix(mix(colour, (255, 120, 40), 0.25), (255, 252, 236), heart ** 0.7), clamp(0.6 - d))
    cell.paint(look)
    for x, y in eyes:
        cell.fill(oval(x, y, 2.6, 4.2), (52, 26, 20))
    return cell


# --- what is thrown, dropped, seen for a moment ---------------------------------------------------

def glow(size, power=2.2, ring=0.0):
    half = size / 2

    def light(x, y):
        d = math.hypot(x - half, y - half) / half
        made = max(1 - d, 0) ** power
        if ring:
            made = made * 0.45 + ring * max(1 - abs(d - 0.9) / 0.09, 0) ** 1.5
        return 255, 255, 255, made
    return Picture(size, size).paint(light)


def bolt(seed):
    rng = random.Random(seed)
    made, x = Picture(96, 288), 48 + rng.uniform(-24, 24)
    points = [(x, 0)]
    for i in range(1, 9):
        x += (48 - x) * 0.3 + rng.uniform(-18, 18) * (1 if i < 8 else 0)
        points.append((x if i < 8 else 48, i * 35))
    shape = union(*[limb(*a, *b, 2.6, 2.2) for a, b in zip(points, points[1:])])
    fork = union(*[limb(*points[k], points[k][0] + side * 30, points[k][1] + 40, 1.6, 0.4)
                   for k, side in ((3, 1), (5, -1))])
    made.glow(shape, (150, 190, 255), 22, 0.55).fill(fork, (190, 214, 255), 0.8).fill(
        shape, (255, 255, 255))
    # It comes out of the dark: its top fades, instead of being cut by the edge of the picture.
    for y in range(fades := 110):
        for at in range((y * made.width) * 4 + 3, ((y + 1) * made.width) * 4, 4):
            made.data[at] = round(made.data[at] * (y / fades) ** 1.5)
    return made


def shard():
    shape = polygon([(32, 6), (44, 34), (32, 58), (20, 34)])
    return Picture(64, 64).glow(shape, (180, 230, 255), 8, 0.6).fill(shape, (214, 240, 255)).fill(
        polygon([(32, 10), (36, 34), (32, 54), (28, 34)]), (255, 255, 255))


def small_moth(t):
    lift = 0.55 + 0.45 * math.cos(TAU * t)
    wings = union(*[polygon([(32, 30), (32 + side * 24 * lift, 14), (32 + side * 20 * lift, 36),
                             (32 + side * 13 * lift, 48), (32, 38)]) for side in (-1, 1)])
    return Picture(64, 64).glow(wings, (255, 170, 230), 8, 0.5).fill(wings, (255, 214, 240)).fill(
        oval(32, 34, 3, 11), (255, 255, 255))


def pieces():
    """The sheet of the small things: frame numbers are in PIECES."""
    gem = []
    for colour, size in (((120, 214, 255), 13), ((150, 255, 170), 17), ((255, 170, 240), 22)):
        shape = polygon([(32, 32 - size), (32 + size * 0.7, 32), (32, 32 + size), (32 - size * 0.7, 32)])
        gem.append(Picture(64, 64).glow(shape, colour, 9, 0.55).fill(shape, colour).fill(
            polygon([(32, 32 - size), (32 + size * 0.7, 32), (32, 32)]), (255, 255, 255), 0.45))
    heal = flame(32, 38, 17)
    ember = Picture(64, 64).glow(heal, (255, 110, 70), 10, 0.6).fill(heal, (255, 130, 80)).fill(
        flame(32, 41, 9), (255, 236, 190))
    wax = soft(4, box(32, 38, 30, 22, 7), disc(24, 28, 6), disc(38, 26, 7))
    candle = Picture(64, 64).glow(wax, GOLD, 8, 0.4).fill(wax, (255, 222, 150)).fill(
        box(27, 34, 6, 10, 3), (255, 248, 222))
    pull = without(disc(32, 32, 20), disc(32, 32, 11))
    magnet = Picture(64, 64).glow(pull, (150, 190, 255), 8, 0.6).fill(
        lambda x, y: max(pull(x, y), y - 38), (190, 214, 255)).fill(
        union(box(16.5, 43, 9, 8), box(47.5, 43, 9, 8)), (255, 255, 255))
    gift = union(box(32, 36, 34, 26, 4), box(32, 22, 38, 8, 3))
    chest = Picture(64, 64).glow(gift, GOLD, 10, 0.8).fill(gift, (196, 132, 52)).fill(
        box(32, 33, 7, 34, 2), (255, 232, 160)).fill(star(32, 33, 9, 4, 0.35), (255, 255, 255))
    dark = Picture(64, 64).glow(disc(32, 32, 13), (214, 70, 110), 14, 0.9).fill(
        disc(32, 32, 14), INK).stroke(disc(32, 32, 14), (255, 120, 150), 3)
    return [glow(64, 1.4), glow(64, 2.4), shard(), small_moth(0), small_moth(0.25), small_moth(0.5),
            *gem, ember, candle, magnet, chest, dark]


PIECES = {name: i for i, name in enumerate((
    "dot", "soft", "shard", "moth", "moth_2", "moth_3", "gem_1", "gem_2", "gem_3", "heal", "wax",
    "magnet", "gift", "dark"))}


# --- the ground and what grows on it --------------------------------------------------------------

def noise(seed, cells, size):
    """A smooth noise that joins its own edges: a function of a point, from 0 to 1."""
    rng = random.Random(seed)
    grid = [[rng.random() for _ in range(cells)] for _ in range(cells)]

    def at(x, y):
        x, y = x / size * cells, y / size * cells
        i, j = int(x), int(y)
        u, v = x - i, y - j
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        a, b = grid[j % cells], grid[(j + 1) % cells]
        i, k = i % cells, (i + 1) % cells
        return (a[i] + (a[k] - a[i]) * u) * (1 - v) + (b[i] + (b[k] - b[i]) * u) * v
    return at


def ground(seed, low, high, accent, size=320, pattern=None):
    layers = [(noise(seed + i, cells, size), weight)
              for i, (cells, weight) in enumerate(((3, 0.32), (7, 0.3), (13, 0.22), (27, 0.16)))]
    spots, grit = noise(seed + 9, 19, size), random.Random(seed)

    def look(x, y):
        value = sum(layer(x, y) * weight for layer, weight in layers)
        colour = mix(low, high, clamp((value - 0.28) / 0.46))
        if pattern:
            colour = mix(colour, low, pattern(x, y, value))
        colour = mix(colour, (0, 0, 0), grit.random() * 0.10)
        return (*mix(colour, accent, clamp((spots(x, y) - 0.72) * 3) * 0.4), 1)
    return Picture(size, size).paint(look)


def paving(size=320, stone=64):
    """Joints between worn stones, every other row moved by half a stone."""
    def joints(x, y, value):
        row = int(y // (stone * 0.5))
        dx = (x + (row % 2) * stone / 2) % stone
        dy = y % (stone * 0.5)
        edge = min(dx, stone - dx, dy, stone * 0.5 - dy) + (value - 0.5) * 7
        return clamp(1 - edge / 2.2) * 0.85
    return joints


def scenery():
    """Plants and stones, 12 cells: 0-3 the clearing, 4-7 the causeway, 8-11 the ruins."""
    rng, made = random.Random(5), []

    def blades(colour, count, tall, lean):
        cell = Picture(96, 96)
        for _ in range(count):
            x = rng.uniform(24, 72)
            top = rng.uniform(0.55, 1) * tall
            cell.fill(limb(x, 88, x + rng.uniform(-lean, lean), 88 - top, 2.2, 0.4),
                      mix(colour, (20, 30, 34), rng.uniform(0, 0.6)))
        return cell

    def stone(colour, *lumps):
        shape = soft(6, *lumps)
        return Picture(96, 96).fill(shape, mix(colour, (0, 0, 0), 0.55)).paint(lambda x, y: (
            *colour, clamp(0.5 - shape(x, y)) * clamp(1 - (y - 34) / 46) * 0.8))

    def cap(cell, x, y, size, colour):
        cell.fill(limb(x, y, x + 1, y + size * 1.5, size * 0.24, size * 0.3), (190, 184, 170))
        return cell.fill(lambda px, py: max(oval(x, y, size, size * 0.8)(px, py), py - y - 1), colour)

    made += [blades((96, 150, 96), 16, 44, 13), blades((120, 160, 84), 9, 30, 18),
             stone((120, 130, 146), oval(46, 70, 24, 16), oval(62, 76, 16, 10))]
    ring = Picture(96, 96)
    for x, y, size in ((30, 66, 12), (54, 58, 16), (72, 74, 9)):
        cap(ring, x, y, size, (206, 92, 84))
    made.append(ring)
    reeds = blades((130, 140, 96), 11, 70, 6)
    for x, y in ((38, 26), (56, 18), (66, 34)):
        reeds.fill(limb(x, y, x, y + 14, 3.2), (112, 76, 52)).fill(limb(x, y + 14, x, 88, 1.1), (96, 110, 80))
    made += [reeds, blades((96, 140, 132), 12, 26, 20),
             stone((104, 124, 134), oval(50, 76, 30, 10), oval(36, 72, 12, 9)),
             Picture(96, 96).paint(lambda x, y: (120, 170, 190, clamp(
                 1 - math.hypot((x - 48) / 42, (y - 66) / 17)) ** 0.5 * 0.45))]
    column = box(48, 58, 28, 58, 3)
    grooves = Picture(96, 96).fill(union(column, box(48, 86, 42, 9, 2), box(48, 30, 36, 8, 2)),
                                   (116, 112, 124))
    for x in (39, 45, 51, 57):
        grooves.fill(limb(x, 38, x, 80, 1.1), (66, 64, 78))
    made += [grooves, stone((128, 122, 132), box(44, 74, 44, 18, 4), box(66, 64, 18, 16, 3)),
             blades((118, 112, 92), 9, 34, 22)]
    bust = soft(5, disc(48, 48, 15), box(48, 74, 22, 26, 6), box(48, 86, 44, 8, 2))
    made.append(Picture(96, 96).fill(bust, (126, 124, 138)).fill(
        union(oval(43, 47, 2.4, 3.2), oval(54, 47, 2.4, 3.2)), (30, 28, 40)))
    return made


# --- the icons of the cards -----------------------------------------------------------------------

def view(floor, plants, width=240, height=104):
    """A place seen small: its ground and its plants around a light."""
    made, (big, small) = Picture(width, height), (floor.width, 96)

    def look(x, y):
        at = (int(y * 1.6) % big * big + int(x * 1.6) % big) * 4
        light = clamp(1.25 - math.hypot((x - width / 2) / 110, (y - height / 2) / 62))
        colour = mix((8, 10, 22), floor.data[at:at + 3], 0.25 + light)
        return (*(min(c, 255) for c in colour), 1)
    made.paint(look)
    for i, (px, py) in enumerate(((16, 34), (66, 2), (146, 10), (188, 46), (96, 56))):
        plant, wide = plants[i % len(plants)], 52

        def lay(x, y, plant=plant, px=px, py=py):
            u, v = (x - px) / wide * small, (y - py) / wide * small
            if not (0 <= u < small and 0 <= v < small):
                return None
            at = (int(v) * small + int(u)) * 4
            return (*plant.data[at:at + 3], plant.data[at + 3] / 255)
        made.paint(lay)
    return made


def icon(draw, colour):
    cell = Picture(96, 96)
    plate = disc(48, 48, 42)
    cell.fill(plate, mix(INK, colour, 0.16)).stroke(plate, colour, 3, 0.8)
    draw(cell, colour)
    return cell


def lit(cell, shape, colour, reach=9):
    return cell.glow(shape, colour, reach, 0.6).fill(shape, mix(colour, (255, 255, 255), 0.55))


def icons():
    """ICONS gives their order: the eight weapons, what they become, the eight strengths, then
    what is offered when nothing else is left."""
    def ray(a, start, end, thick=2.5):
        return limb(48 + math.cos(a) * start, 48 + math.sin(a) * start, 48 + math.cos(a) * end,
                    48 + math.sin(a) * end, thick, 0.8)

    def ring(radius, thick=4):
        return without(disc(48, 48, radius), disc(48, 48, radius - thick))
    zigzag = polygon([(54, 14), (32, 50), (46, 50), (40, 82), (66, 42), (51, 42)])
    wings = union(polygon([(48, 46), (18, 26), (24, 52), (34, 64), (48, 54)]),
                  polygon([(48, 46), (78, 26), (72, 52), (62, 64), (48, 54)]), oval(48, 50, 4, 15))
    blades = [polygon([(48 + math.cos(a) * 34, 60 + math.sin(a) * 40),
                       (48 + math.cos(a + .25) * 18, 66 + math.sin(a + .25) * 18), (48, 74),
                       (48 + math.cos(a - .25) * 18, 66 + math.sin(a - .25) * 18)])
              for a in (-2.4, -1.57, -0.75)]
    flies = [disc(48 + math.cos(a) * 24, 48 + math.sin(a) * 24, 5.5)
             for a in (TAU * k / 5 for k in range(5))]
    weapons = [
        ((255, 206, 110), lambda c, k: lit(lit(c, limb(26, 68, 52, 42, 1, 5), k), star(60, 36, 17, 4, .35), k)),
        ((255, 170, 90), lambda c, k: lit(lit(c, ring(31), k), disc(48, 48, 10), k)),
        ((190, 255, 140), lambda c, k: lit(c, union(*flies), k, 12)),
        ((170, 220, 255), lambda c, k: lit(lit(c, polygon([(34, 48), (84, 26), (84, 70)]), k, 4), disc(30, 48, 10), k)),
        ((255, 110, 60), lambda c, k: lit(lit(c, oval(48, 68, 28, 8), k), flame(48, 54, 17), k)),
        ((170, 180, 255), lambda c, k: lit(c, zigzag, k)),
        ((190, 240, 255), lambda c, k: lit(c, union(*blades), k)),
        ((255, 170, 226), lambda c, k: lit(c, wings, k)),
        ((255, 232, 150), lambda c, k: lit(lit(c, star(52, 42, 30, 5, .42), k), limb(14, 78, 40, 54, 1, 6), k)),
        ((255, 196, 80), lambda c, k: lit(lit(c, disc(48, 48, 15), k), union(*[ray(TAU * i / 10, 21, 36) for i in range(10)]), k)),
        ((210, 255, 170), lambda c, k: lit(lit(c, union(*flies), k, 12), union(*[limb(
            48 + math.cos(TAU * i / 5) * 24, 48 + math.sin(TAU * i / 5) * 24,
            48 + math.cos(TAU * (i + 2) / 5) * 24, 48 + math.sin(TAU * (i + 2) / 5) * 24, 1) for i in range(5)]), k, 5)),
        ((190, 236, 255), lambda c, k: lit(lit(c, union(polygon([(48, 48), (86, 32), (86, 64)]), polygon([(48, 48), (10, 32), (10, 64)])), k, 4), disc(48, 48, 12), k)),
        ((255, 90, 50), lambda c, k: lit(lit(c, union(flame(30, 62, 12), flame(66, 62, 12)), k), flame(48, 54, 23), k)),
        ((200, 190, 255), lambda c, k: lit(c, union(zigzag, limb(24, 22, 18, 46, 2.5, 1), limb(18, 46, 26, 60, 2, .8), limb(74, 26, 80, 50, 2.5, 1), limb(80, 50, 70, 66, 2, .8)), k)),
        ((214, 246, 255), lambda c, k: lit(c, star(48, 48, 36, 9, .45), k)),
        ((255, 150, 220), lambda c, k: lit(lit(c, wings, k), ring(38, 3), k, 4)),
    ]
    strengths = [
        ((170, 230, 220), lambda c, k: lit(c, union(*[limb(20, y, w, y - 4, 2, 3.5) for y, w in ((36, 70), (50, 80), (64, 62))]), k)),
        ((255, 214, 140), lambda c, k: lit(lit(c, box(48, 58, 24, 34, 4), k), flame(48, 32, 9), k)),
        ((150, 255, 160), lambda c, k: lit(c, union(box(48, 48, 12, 44, 3), box(48, 48, 44, 12, 3)), k)),
        ((255, 190, 120), lambda c, k: lit(lit(c, limb(48, 78, 52, 40, 2.5, 2), k), flame(52, 32, 10), k)),
        ((190, 180, 255), lambda c, k: lit(c, without(polygon([(48, 18), (80, 72), (16, 72)]), polygon([(48, 36), (66, 64), (30, 64)])), k)),
        ((255, 130, 110), lambda c, k: lit(c, union(limb(28, 72, 66, 30, 4, 5), polygon([(58, 22), (80, 18), (76, 40)])), k)),
        ((190, 240, 190), lambda c, k: lit(c, union(polygon([(22, 60), (44, 32), (80, 26), (62, 52), (36, 68)]), limb(18, 74, 44, 50, 2)), k)),
        ((170, 200, 255), lambda c, k: lit(c, lambda x, y: max(without(disc(48, 46, 28), disc(48, 46, 15))(x, y), y - 66), k)),
    ]
    last = [((255, 120, 90), lambda c, k: lit(c, flame(48, 56, 22), k)),
            ((255, 214, 130), lambda c, k: lit(c, soft(5, box(48, 56, 42, 30, 9), disc(36, 42, 9), disc(58, 40, 10)), k))]
    return [icon(draw, colour) for colour, draw in weapons + strengths + last]


# --- the frames of the cards ------------------------------------------------------------------------

def plate(width, height, colours):
    """A card, in as many states as there are (fill, edge, glow)."""
    made = []
    for fill, edge, light in colours:
        cell = Picture(width + 24, height + 24)
        shape = box(cell.width / 2, cell.height / 2, width, height, 16)
        if light:
            cell.glow(shape, edge, 12, light)
        cell.paint(lambda x, y: (*mix(mix(fill, (255, 255, 255), 0.06), fill, y / cell.height),
                                 clamp(0.5 - shape(x, y)) * 0.94))
        made.append(cell.stroke(shape, edge, 2.5, 0.9))
    return made


def app_icon(size=256):
    """The light in the night, for the program."""
    made, half = Picture(size, size), size / 2
    made.fill(box(half, half, size - 8, size - 8, 52), (14, 18, 36))
    made.paint(lambda x, y: (120, 92, 70, clamp(1 - math.hypot(x - half, y - half) / 118) ** 1.4))
    light, zoom = spirit(*wick(0.0)), size / 2 / 46

    def lay(x, y):
        # Between the four points around: the drawing is small, its edges stay smooth.
        u, v = clamp(x / zoom + 1.5, 0, 94), clamp(y / zoom + 1.5, 0, 94)
        left, top, seen = int(u), int(v), [0.0] * 4
        for column, row in ((0, 0), (1, 0), (0, 1), (1, 1)):
            share = abs(1 - column - (u - left)) * abs(1 - row - (v - top))
            at = ((top + row) * light.width + left + column) * 4
            solid = light.data[at + 3] / 255 * share
            seen = [a + b for a, b in zip(seen, (*(c * solid for c in light.data[at:at + 3]), solid))]
        return None if seen[3] < 0.004 else (*(c / seen[3] for c in seen[:3]), seen[3])
    return made.paint(lay)


def draw(directory):
    """Every picture of the game but those of the kit."""
    cells = [creature(*make(i / FRAMES), 96) for make in CREATURES.values() for i in range(FRAMES)]
    save_atlas(directory, "creatures", cells, 8)
    save_atlas(directory, "giants", [creature(*make(i / FRAMES), 256, 256 / 96)
                                     for make in GIANTS.values() for i in range(FRAMES)], 4)
    save_atlas(directory, "spirits", [spirit(*make(i / FRAMES)) for make in SPIRITS
                                      for i in range(FRAMES)], 4)
    save_atlas(directory, "pieces", pieces(), 7)
    save_atlas(directory, "glow", glow(128))
    save_atlas(directory, "aura", glow(192, 1.2, 0.8))
    save_atlas(directory, "bolt", [bolt(3), bolt(8)])
    plants = scenery()
    save_atlas(directory, "scenery", plants, 4)
    grounds = {"glade": ground(11, (34, 52, 50), (84, 112, 84), (150, 160, 96)),
               "causeway": ground(23, (30, 50, 64), (96, 112, 112), (130, 170, 176), pattern=paving()),
               "ruins": ground(37, (50, 42, 60), (124, 106, 108), (176, 140, 96), pattern=paving(stone=80))}
    for name, floor in grounds.items():
        save_atlas(directory, f"ground_{name}", floor)
    save_atlas(directory, "places", [view(floor, plants[4 * i:4 * i + 4])
                                     for i, floor in enumerate(grounds.values())], 3)
    save_atlas(directory, "icons", icons(), 8)
    app_icon().save(os.path.join(directory, "icon.png"))
    night, pale = (18, 22, 40), (96, 110, 160)
    chosen = ((44, 46, 72), (255, 214, 130), 0.7)
    off = ((12, 14, 24), (50, 56, 80), 0)
    save_atlas(directory, "card", plate(320, 400, [(night, pale, 0), chosen, off]), 3)
    save_atlas(directory, "tile", plate(264, 196, [(night, pale, 0), chosen, off]), 3)


if __name__ == "__main__":
    print(pictures.__name__)
