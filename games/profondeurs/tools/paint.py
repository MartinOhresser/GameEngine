"""The pictures of Profondeurs, drawn point by point from a few shapes (no binary that cannot be
reviewed), with the drawing tools of tools/gamekit."""
import math
import os
import random

from gamekit.fonts import save_font
from gamekit.pictures import Picture, box, clamp, disc, mix, polygon, save_atlas

# The colours of the five layers: the rock at the top of the layer and at its bottom, its lit rims,
# the wall behind it, and the light of the place (the dark is never quite black).
LAYER_LOOKS = [
    dict(rock=(70, 50, 38), low=(62, 52, 50), top=(142, 104, 70), back=(38, 28, 24), dark=(52, 43, 54)),
    dict(rock=(84, 78, 72), low=(70, 52, 50), top=(168, 156, 138), back=(40, 38, 40), dark=(44, 44, 58)),
    dict(rock=(56, 36, 36), low=(48, 34, 50), top=(172, 84, 48), back=(36, 18, 18), dark=(66, 36, 32)),
    dict(rock=(54, 40, 72), low=(32, 42, 62), top=(128, 152, 96), back=(26, 22, 42), dark=(44, 40, 70)),
    dict(rock=(22, 40, 54), low=(16, 24, 38), top=(62, 156, 160), back=(10, 22, 32), dark=(26, 40, 62)),
]

ORE_COLOURS = dict(coal=(96, 104, 124), copper=(232, 128, 72), iron=(204, 120, 100),
                   silver=(206, 220, 236), gold=(255, 204, 72), ruby=(255, 64, 88),
                   amethyst=(190, 104, 255), platinum=(176, 240, 228), luminite=(72, 255, 208),
                   diamond=(206, 236, 255))


def over(shapes):
    """The colour of the first shape that holds a point: a list of (distance, colour_at)."""
    def colour(x, y):
        for distance, paint in shapes:
            d = distance(x, y)
            if d < 0.5:
                return (*paint(x, y), clamp(0.5 - d))
        return None
    return colour


def flat(colour):
    return lambda x, y: colour


def shaded(light, dark, x0, y0, x1, y1):
    """From light at (x0, y0) to dark at (x1, y1)."""
    dx, dy = x1 - x0, y1 - y0
    length = dx * dx + dy * dy
    return lambda x, y: mix(light, dark, clamp(((x - x0) * dx + (y - y0) * dy) / length))


def gem(cell, rng, cx, cy, length, width, angle, colour):
    """One crystal: two facets, a lighter one and a darker one, and a bright edge."""
    c, s = math.cos(angle), math.sin(angle)

    def at(along, across):
        return cx + c * along - s * across, cy + s * along + c * across
    tip, left, right = at(length, 0), at(length * 0.72, width), at(length * 0.72, -width)
    foot_l, foot_r = at(-length * 0.25, width * 0.8), at(-length * 0.25, -width * 0.8)
    middle, foot = at(length * 0.66, width * 0.15), at(-length * 0.25, 0)
    light, dark = mix(colour, (255, 255, 255), 0.45), mix(colour, (8, 8, 24), 0.45)
    cell.fill(polygon([tip, left, foot_l, foot_r, right]), dark)
    cell.fill(polygon([tip, left, foot_l, foot, middle]), colour)
    cell.fill(polygon([tip, left, middle]), light)
    del rng


def nugget(cell, rng, cx, cy, radius, colour):
    """A lump of metal: a many-sided stone lit from above."""
    points = []
    for i in range(7):
        a = math.tau * i / 7 + rng.uniform(-0.25, 0.25)
        r = radius * rng.uniform(0.78, 1.05)
        points.append((cx + math.cos(a) * r, cy + math.sin(a) * r * 0.86))
    body = polygon(points)
    light, dark = mix(colour, (255, 255, 255), 0.35), mix(colour, (10, 6, 20), 0.6)
    paint = shaded(light, dark, cx - radius * 0.5, cy - radius, cx + radius * 0.5, cy + radius)
    cell.paint(over([(body, paint)]))
    cell.fill(polygon([(cx - radius * 0.5, cy - radius * 0.35), (cx - radius * 0.05, cy - radius * 0.62),
                       (cx + radius * 0.25, cy - radius * 0.3), (cx - radius * 0.2, cy - radius * 0.05)]),
              mix(colour, (255, 255, 255), 0.7), 0.75)


def ores(art):
    cells, rng = [], random.Random(7)
    for name, colour in ORE_COLOURS.items():
        cell = Picture(80, 80)
        if name in ("coal", "copper", "iron", "silver", "gold", "platinum"):
            for x, y, r in ((30, 46, 17), (51, 37, 14), (49, 56, 11)):
                nugget(cell, rng, x, y, r, colour)
        else:
            for a, length, width in ((-2.3, 24, 7), (-0.7, 26, 7), (-1.5, 35, 9), (0.2, 16, 6), (2.9, 16, 6)):
                gem(cell, rng, 40 + math.cos(a) * 3, 48 + math.sin(a) * 3, length, width, a, colour)
        cells.append(cell)
    save_atlas(art, "ore", cells, columns=5)


def rig(art):
    steel, shade = (214, 190, 148), (104, 72, 58)
    dark, orange = (34, 30, 40), (238, 130, 52)
    cell = Picture(128, 112)
    hull = box(62, 58, 84, 60, 20)
    cell.fill(box(62, 94, 92, 16, 8), (26, 24, 32))           # the track
    for x in (26, 44, 62, 80, 98):
        cell.fill(disc(x, 94, 5.5), (92, 84, 92))
        cell.fill(disc(x, 94, 2.2), (30, 28, 36))
    cell.fill(box(15, 50, 18, 32, 6), (84, 80, 94))           # the thruster at the back
    cell.fill(box(13, 68, 12, 10, 3), dark)
    cell.paint(over([(hull, shaded(steel, shade, 50, 28, 66, 90))]))
    cell.paint(lambda x, y: (*orange, clamp(0.5 - max(hull(x, y) + 1.0, abs(y - 72) - 6.0))))
    cell.stroke(hull, (58, 40, 40), 3, 0.9)
    for x in (34, 48, 62, 76):
        cell.fill(disc(x, 84, 1.8), (70, 50, 46))
    window = box(80, 48, 36, 26, 11)                           # the cabin
    cell.fill(box(80, 48, 43, 33, 14), (60, 46, 48))
    cell.paint(over([(window, shaded((255, 240, 190), (240, 160, 84), 70, 34, 90, 62))]))
    cell.fill(disc(78, 48, 6.5), (66, 40, 40), 0.9)            # who drives it
    cell.fill(box(78, 60, 18, 13, 6), (66, 40, 40), 0.9)
    cell.fill(polygon([(66, 58), (74, 37), (79, 37), (71, 58)]), (255, 255, 255), 0.3)
    cell.fill(box(44, 25, 7, 16, 2), (70, 60, 66))             # the pipe, and the lamp
    cell.fill(box(44, 17, 12, 5, 2), (92, 80, 84))
    cell.fill(box(100, 34, 14, 12, 4), (70, 60, 66))
    cell.fill(disc(106, 34, 5.5), (255, 248, 214))
    save_atlas(art, "rig", cell)
    hull_cell = cell

    frames = []
    for frame in range(4):
        cell = Picture(64, 64)
        cone = polygon([(8, 10), (8, 54), (20, 50), (60, 32), (20, 14)])

        def metal(x, y, frame=frame):
            half = 22 * clamp((62 - x) / 50) + 0.5
            across = (y - 32) / half
            groove = (x * 0.085 + across * 0.33 + frame / 4) % 1.0
            tone = 0.95 - 0.62 * abs(across + 0.25)
            return mix((34, 34, 46), mix((250, 240, 222), (196, 168, 130), 0.3),
                       clamp(tone if groove < 0.62 else tone * 0.42))
        cell.paint(over([(cone, metal)]))
        cell.fill(box(8, 32, 9, 46, 3), (70, 62, 72))
        frames.append(cell)
    save_atlas(art, "drill", frames)

    icon = Picture(192, 192)
    icon.fill(box(96, 96, 188, 188, 40), (44, 28, 42))
    icon.fill(disc(128, 96, 62), (255, 190, 110), 0.3)
    for part, left, top in ((frames[0], 122, 66), (hull_cell, 10, 40)):
        def pixel(x, y, part=part, left=left, top=top):
            column, row = int(x) - left, int(y) - top
            if not (0 <= column < part.width and 0 <= row < part.height):
                return None
            red, green, blue, alpha = part.data[4 * (row * part.width + column):][:4]
            return red, green, blue, alpha / 255
        icon.paint(pixel)
    icon.save(os.path.join(art, "icon_of_the_game.png"))


def things(art):
    glow = Picture(128, 128).paint(lambda x, y: (255, 255, 255, clamp(
        1 - math.hypot(x - 64, y - 64) / 63) ** 2))
    save_atlas(art, "glow", glow)
    save_atlas(art, "dot", Picture(8, 8).paint(lambda x, y: (255, 255, 255, 1.0)))

    def beam(x, y):  # the light of the lamp, from the left edge
        along = x / 384
        half = 12 + 150 * along
        across = abs(y - 192) / half
        return (255, 255, 255, clamp(1 - across) ** 0.8 * (1 - along) ** 1.25 * clamp(x / 10))
    save_atlas(art, "cone", Picture(384, 384).paint(beam))

    rng = random.Random(3)
    cells = []
    for _ in range(3):
        cell, points = Picture(120, 120), []
        for i in range(11):
            a = math.tau * i / 11
            r = rng.uniform(44, 54)
            points.append((60 + math.cos(a) * r, 60 + math.sin(a) * r))
        body = polygon(points)
        marks = [(rng.uniform(25, 95), rng.uniform(25, 95), rng.uniform(5, 13)) for _ in range(7)]

        def stone(x, y, marks=marks):
            tone = clamp(0.9 - (x * 0.35 + y) / 150)
            for mx, my, mr in marks:
                if math.hypot(x - mx, y - my) < mr:
                    tone -= 0.1 if y < my else -0.05
            return mix((52, 46, 48), (196, 182, 164), clamp(tone))
        cell.paint(over([(body, stone)])).stroke(body, (30, 26, 30), 4, 0.8)
        cells.append(cell)
    save_atlas(art, "boulder", cells)

    cells = []
    for beat in (0.0, 0.5, 1.0, 0.5):  # a creature: a bell that closes and opens, and its threads
        cell = Picture(96, 112)
        wide, tall = 34 - 7 * beat, 28 + 5 * beat

        def bell(x, y, wide=wide, tall=tall):
            dx, dy = (x - 48) / wide, (y - 46) / tall
            return max((math.hypot(dx, dy) - 1) * min(wide, tall), y - 56)

        def threads(x, y, beat=beat):
            if not 54 < y < 106:
                return 9.0
            best = 9.0
            for i in range(5):
                tx = 48 + (i - 2) * 11 * (1 - 0.3 * beat) + math.sin(y * 0.16 + i * 1.7 + beat * 2) * 4
                best = min(best, abs(x - tx) - 1.6 * (1 - (y - 54) / 60))
            return best
        cell.paint(lambda x, y: (120, 255, 226, clamp(0.5 - threads(x, y)) * clamp((108 - y) / 46)))
        cell.paint(lambda x, y: (*mix((206, 255, 244), (24, 132, 150), clamp((y - 20) / 34)),
                                 clamp(0.5 - bell(x, y)) * (0.62 + 0.3 * clamp(1 + bell(x, y) / 6))))
        cell.fill(disc(39, 46, 3.6), (4, 20, 30))
        cell.fill(disc(57, 46, 3.6), (4, 20, 30))
        cells.append(cell)
    save_atlas(art, "creature", cells)

    rng = random.Random(11)
    bubbles = [(rng.uniform(28, 100), rng.uniform(28, 100), rng.uniform(10, 26)) for _ in range(11)]

    def gas(x, y):
        d = min(math.hypot(x - bx, y - by) - br for bx, by, br in bubbles)
        return (*mix((206, 255, 110), (60, 140, 40), clamp(-d / 16)), clamp(0.5 - d) * 0.85)
    save_atlas(art, "gas", Picture(128, 128).paint(gas))


def relics(art):
    tones = [(150, 106, 66), (176, 186, 196), (255, 122, 52), (150, 224, 170), (126, 240, 244)]
    cells = []
    for number, tone in enumerate(tones):
        cell = Picture(96, 96)
        light, dark = mix(tone, (255, 255, 255), 0.45), mix(tone, (10, 8, 20), 0.55)
        cell.paint(over([(disc(48, 48, 38), shaded(light, dark, 26, 14, 66, 84))]))
        cell.stroke(disc(48, 48, 38), dark, 4)
        cell.stroke(disc(48, 48, 27), dark, 2.5, 0.8)
        for i in range(5):
            a = -math.pi / 2 + math.tau * i / 5
            x, y = 48 + math.cos(a) * 17, 48 + math.sin(a) * 17
            cell.fill(disc(x, y, 5.2), light if i <= number else dark)
        cells.append(cell)
    page = Picture(96, 96)
    sheet = polygon([(22, 14), (64, 10), (78, 24), (76, 84), (24, 86)])
    page.paint(over([(sheet, shaded((250, 236, 200), (190, 156, 110), 30, 10, 70, 90))]))
    page.fill(polygon([(64, 10), (78, 24), (64, 25)]), (160, 126, 88))
    for i in range(6):
        page.fill(box(48 - (i == 5) * 9, 34 + i * 8, 38 - (i == 5) * 18, 2.4, 1), (104, 76, 58), 0.85)
    cells.append(page)
    save_atlas(art, "relic", cells)

    def gate(x, y):
        r, a = math.hypot(x - 160, y - 160), math.atan2(y - 160, x - 160)
        if r > 150:
            return None
        ring = abs(r - 132) < 14
        ribs = abs((a * 5 / math.tau) % 1 - 0.5) * r * 1.25
        tone = 0.36 + 0.22 * clamp(1 - y / 320) + (0.2 if ring else 0.0) - (0.2 if ribs < 4 and r > 34 else 0)
        for i in range(5):
            b = -math.pi / 2 + math.tau * i / 5
            if math.hypot(x - 160 - math.cos(b) * 82, y - 160 - math.sin(b) * 82) < 22:
                tone = 0.1
        return (*mix((8, 16, 26), (140, 220, 224), clamp(tone)), clamp(150 - r))
    save_atlas(art, "gate", Picture(320, 320).paint(gate))


def decor(art):
    """One thing of the caves for each layer, standing on its foot (the bottom of the cell)."""
    rng = random.Random(21)
    roots = Picture(160, 160)
    for i in range(9):
        x, lean, reach = 36 + i * 11, rng.uniform(-0.5, 0.5), rng.uniform(60, 130)
        roots.paint(lambda px, py, x=x, lean=lean, reach=reach: (118, 82, 58, clamp(
            3.6 * (1 - (160 - py) / reach) + 0.5 - abs(px - x - lean * (160 - py) - math.sin(
                py * 0.09 + x) * 5)) if 160 - py < reach else 0.0))
    props = Picture(160, 160)
    wood, old = (134, 98, 64), (70, 48, 36)
    for shape in (box(34, 92, 15, 140, 2), box(126, 92, 15, 140, 2), box(80, 24, 130, 17, 2)):
        props.paint(over([(shape, lambda x, y: mix(wood, old, clamp(0.4 + 0.3 * math.sin(
            x * 0.5 + math.sin(y * 0.15)) + y / 400)))]))
    props.paint(lambda x, y: (58, 46, 44, clamp(1.5 - abs(x - 80)) if 32 < y < 60 else 0.0))
    props.fill(box(80, 72, 20, 26, 5), (255, 206, 120)).stroke(box(80, 72, 20, 26, 5), (52, 38, 36), 3)
    spikes = Picture(160, 160)
    for x, high, wide in ((34, 70, 13), (62, 128, 18), (92, 92, 15), (120, 112, 14), (142, 48, 10)):
        tip = (x + rng.uniform(-10, 10), 160 - high)
        spikes.fill(polygon([(x - wide, 162), tip, (x + wide, 162)]), (46, 30, 36))
        spikes.fill(polygon([(x - wide, 162), tip, (x - wide * 0.2, 162)]), (150, 66, 44))
    spores = Picture(160, 160)
    for x, high, size in ((36, 62, 15), (70, 118, 24), (106, 84, 19), (134, 46, 12)):
        spores.paint(lambda px, py, x=x, high=high: (92, 84, 120, clamp(
            3.2 - abs(px - x - math.sin(py * 0.05) * 4)) if py > 160 - high else 0.0))
        cap = disc(x + math.sin((160 - high) * 0.05) * 4, 160 - high, size)
        spores.paint(over([(cap, shaded((228, 255, 140), (74, 96, 62), x - size / 2, 160 - high - size,
                                        x + size / 2, 160 - high + size))]))
    fronds = Picture(160, 160)
    for i in range(7):
        lean, high = (i - 3) * 0.24, 135 - abs(i - 3) * 20

        def frond(x, y, lean=lean, high=high):
            up = 160 - y
            if up > high:
                return None
            middle = 80 + lean * up * (1 + up / 160)
            share = clamp(3.4 * (1 - up / high) + 0.8 - abs(x - middle))
            return (*mix((14, 70, 84), (130, 255, 226), (up / high) ** 2), share)
        fronds.paint(frond)
        fronds.fill(disc(80 + lean * high * (1 + high / 160), 160 - high, 5), (206, 255, 246))
    save_atlas(art, "decor", [roots, props, spikes, spores, fronds])


def surface(art):
    """The evening over the mine, and the camp."""
    stops = [(0.0, (16, 18, 44)), (0.45, (66, 42, 84)), (0.75, (190, 88, 84)), (1.0, (255, 178, 110))]

    def sky(x, y):
        t = y / 256
        for (a, low), (b, high) in zip(stops, stops[1:]):
            if t <= b:
                return (*mix(low, high, (t - a) / (b - a)), 1.0)
        return (*stops[-1][1], 1.0)
    save_atlas(art, "sky", Picture(8, 256).paint(sky))

    for name, seed, colour, high, rough in (("hills_far", 4, (112, 58, 82), 0.5, 0.2),
                                            ("hills_near", 9, (48, 30, 52), 0.36, 0.3)):
        rng = random.Random(seed)
        waves = [(k, rng.uniform(0, math.tau), rough / k ** 0.9) for k in range(1, 22)]

        def ridge(x, y, waves=waves, colour=colour, high=high):
            level = high + sum(math.sin(math.tau * k * x / 1024 + p) * s for k, p, s in waves) * 0.42
            edge = 256 * (1 - clamp(level, 0.05, 0.97))
            return (*mix(colour, (20, 14, 32), clamp((y - edge) / 190)), clamp(y - edge))
        save_atlas(art, name, Picture(1024, 256).paint(ridge))

    ink, rim = (24, 18, 30), (150, 86, 66)
    camp = Picture(640, 420)  # the winding tower, the shed, the tank: its foot is the bottom
    bars = [((210, 418), (270, 70)), ((390, 418), (330, 70)), ((232, 290), (368, 290)),
            ((250, 180), (350, 180)), ((232, 290), (350, 180)), ((368, 290), (250, 180)),
            ((212, 410), (368, 290)), ((388, 410), (232, 290)), ((250, 180), (330, 70)),
            ((350, 180), (270, 70)), ((300, 60), (520, 300))]

    def tower(x, y):
        best = 99.0
        for (ax, ay), (bx, by) in bars:
            ex, ey = bx - ax, by - ay
            t = clamp(((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey))
            best = min(best, math.hypot(x - ax - ex * t, y - ay - ey * t) - 4.0)
        wheel = abs(math.hypot(x - 300, y - 52) - 36) - 4
        hub = math.hypot(x - 300, y - 52) - 7
        spokes = max(min(abs((x - 300) * math.sin(a) - (y - 52) * math.cos(a)) for a in (
            0.3, 1.35, 2.4)) - 1.8, math.hypot(x - 300, y - 52) - 34)
        return min(best, wheel, hub, spokes)
    camp.paint(lambda x, y: (*mix(rim, ink, clamp(y / 170)), clamp(0.5 - tower(x, y))))
    shed = polygon([(440, 420), (440, 320), (530, 276), (620, 320), (620, 420)])
    camp.paint(over([(shed, shaded((74, 48, 54), ink, 470, 290, 600, 420))]))
    camp.fill(polygon([(430, 324), (530, 270), (630, 324), (630, 314), (530, 260), (430, 314)]), rim)
    for x in (478, 530, 582):
        camp.fill(box(x, 360, 28, 34, 3), (255, 214, 130))
        camp.fill(box(x, 360, 3, 34), ink)
        camp.fill(box(x, 360, 28, 3), ink)
    camp.paint(over([(box(96, 352, 130, 92, 40), shaded((122, 72, 66), ink, 60, 310, 130, 400))]))
    camp.fill(box(50, 408, 9, 30), ink).fill(box(142, 408, 9, 30), ink)
    camp.fill(box(96, 352, 130, 6), (238, 130, 52), 0.7)
    save_atlas(art, "camp", camp)


def heart(art):
    rng = random.Random(5)
    veins = [(rng.uniform(0, math.tau), rng.uniform(2, 6), rng.uniform(-3, 3)) for _ in range(9)]

    def body(x, y):
        dx, dy = (x - 300) / 270, (y - 300) / 250
        r, a = math.hypot(dx, dy), math.atan2(dy, dx)
        edge = 1 + 0.05 * math.sin(3 * a + 1) + 0.03 * math.sin(7 * a)
        if r > edge:
            return None
        lit = clamp(1 - r / edge) ** 0.55
        vein = max(clamp(1 - abs(((a - b - math.sin(r * k) * 0.22 + math.pi) % math.tau) - math.pi)
                         * r * 26) for b, k, _ in veins) * clamp(r * 2)
        colour = mix(mix((8, 40, 62), (60, 214, 204), lit), (226, 255, 246), max(vein * 0.75, lit ** 5))
        return (*colour, clamp((edge - r) * 60))
    save_atlas(art, "heart", Picture(600, 600).paint(body))


def interface(art):
    """The icons, the marks of the levels, the cards and the buttons."""
    ink = (244, 232, 214)
    cells = []

    def icon(*shapes, cut=()):
        cell = Picture(64, 64)
        for shape in shapes:
            cell.fill(shape, ink)
        for shape in cut:
            cell.paint(lambda x, y, shape=shape: None)
            data = cell.data
            for at in range(64 * 64):
                inside = clamp(0.5 - shape(at % 64 + 0.5, at // 64 + 0.5))
                data[4 * at + 3] = int(data[4 * at + 3] * (1 - inside))
        cells.append(cell)
    icon(polygon([(32, 60), (14, 22), (50, 22)]), box(32, 12, 40, 12, 3),             # drill
         cut=(polygon([(17, 31), (46, 24), (46, 28), (19, 35)]), polygon([(22, 43), (42, 37), (41, 41), (24, 47)])))
    icon(box(32, 36, 36, 44, 8), box(32, 10, 14, 10, 2), cut=(box(32, 38, 22, 5), box(32, 38, 5, 22)))  # tank
    icon(polygon([(6, 18), (58, 18), (50, 54), (14, 54)]), box(32, 13, 56, 7, 2),     # hold
         cut=(box(24, 36, 4, 24), box(40, 36, 4, 24)))
    icon(polygon([(32, 4), (56, 14), (54, 38), (32, 60), (10, 38), (8, 14)]),         # hull
         cut=(polygon([(32, 14), (46, 20), (45, 36), (32, 48)]),))
    icon(disc(20, 32, 13), polygon([(30, 24), (60, 8), (60, 56), (30, 40)]), cut=(box(34, 32, 4, 30),))  # lamp
    icon(polygon([(20, 6), (44, 6), (50, 32), (14, 32)]), polygon([(22, 38), (42, 38), (32, 62)]))  # thruster
    icon(disc(32, 46, 13), box(32, 26, 14, 40, 7), cut=(box(32, 22, 5, 26, 2),))      # heat
    icon(polygon([(32, 58), (12, 34), (24, 34), (24, 6), (40, 6), (40, 34), (52, 34)]))  # depth
    icon(disc(32, 32, 24), cut=(disc(32, 32, 17), ))                                  # credits
    cells[-1].fill(box(32, 32, 8, 18, 2), ink)
    save_atlas(art, "icon", cells, columns=9)

    arrow = Picture(48, 48).fill(polygon([(8, 8), (42, 24), (8, 40), (18, 24)]), (255, 255, 255))
    save_atlas(art, "arrow", arrow)
    pips = [Picture(40, 20).stroke(box(20, 10, 34, 12, 3), (255, 255, 255), 2, 0.45),
            Picture(40, 20).fill(box(20, 10, 34, 12, 3), (255, 255, 255))]
    save_atlas(art, "pip", pips)
    for name, width, height in (("card", 372, 190), ("button", 260, 60), ("row", 400, 40)):
        cells = []
        for fill, edge, alpha in (((30, 22, 34), (150, 104, 84), 0.86), ((74, 44, 42), (255, 190, 110), 0.95),
                                  ((24, 20, 30), (76, 62, 66), 0.7)):
            cell = Picture(width, height)
            shape = box(width / 2, height / 2, width - 6, height - 6, 10)
            cell.paint(lambda x, y, shape=shape, fill=fill: (*mix(mix(fill, (255, 220, 180), 0.1), fill, clamp(
                y / height)), clamp(0.5 - shape(x, y)) * alpha))
            cells.append(cell.stroke(shape, edge, 2.5))
        save_atlas(art, name, cells, columns=1)


def letters(art):
    save_font(art, "font", "Ubuntu[wdth,wght]", 48)
    save_font(art, "title", "UbuntuSans[wdth,wght]", 96)


def everything(art):
    for draw in (ores, rig, things, relics, decor, surface, heart, interface, letters):
        draw(art)
