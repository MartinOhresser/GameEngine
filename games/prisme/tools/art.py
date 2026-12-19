"""Draws the pictures of prisme, with nothing but the standard library.

Each picture is a function of a point: how far it is from the edge of a shape (a signed
distance, negative inside) says how much of the pixel is covered, so that edges are smooth
without drawing anything twice. Coordinates go from -1 to 1 across a cell, y down. Pictures are
in greys: the game tints them (sprite2d.Sprite.red, green, blue).
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts"))
from make_png import write_png  # noqa: E402


# --- shapes: the distance to their edge ----------------------------------------------------

def disc(x, y, r):
    return math.hypot(x, y) - r


def ring(x, y, r, half):
    return abs(math.hypot(x, y) - r) - half


def box(x, y, w, h, r=0.0):
    dx, dy = abs(x) - w + r, abs(y) - h + r
    return math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0) - r


def polygon(x, y, points):
    """Distance to a polygon (any, given in order)."""
    best = 1e9
    inside = False
    count = len(points)
    for i in range(count):
        ax, ay = points[i]
        bx, by = points[(i + 1) % count]
        ex, ey = bx - ax, by - ay
        t = max(0.0, min(1.0, ((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey)))
        best = min(best, math.hypot(x - ax - ex * t, y - ay - ey * t))
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            inside = not inside
    return -best if inside else best


def around(count, r, turn=0.0):
    """The corners of a regular polygon."""
    return [(r * math.cos(turn + 2 * math.pi * i / count),
             r * math.sin(turn + 2 * math.pi * i / count)) for i in range(count)]


def star(r, inner, turn=-math.pi / 2):
    return [((r if i % 2 == 0 else inner) * math.cos(turn + math.pi * i / 5),
             (r if i % 2 == 0 else inner) * math.sin(turn + math.pi * i / 5))
            for i in range(10)]


class Paint:
    """One pixel being painted: layers laid over each other (grey 0 to 1, alpha 0 to 1)."""

    def __init__(self, pixel):
        self.pixel, self.grey, self.alpha = pixel, 0.0, 0.0

    def cover(self, distance, soft=0.0):
        """How much of the pixel a shape covers; soft blurs its edge, that wide."""
        wide = self.pixel + soft
        return max(0.0, min(1.0, 0.5 - distance / wide))

    def lay(self, grey, alpha):
        if alpha <= 0.0:
            return
        out = alpha + self.alpha * (1.0 - alpha)
        self.grey = (grey * alpha + self.grey * self.alpha * (1.0 - alpha)) / out
        self.alpha = out

    def shape(self, distance, grey, alpha=1.0, soft=0.0):
        self.lay(grey, alpha * self.cover(distance, soft))


# --- the pieces of the board ---------------------------------------------------------------

def tile(p, x, y):
    edge = box(x, y, 0.94, 0.94, 0.2)
    p.shape(edge, 0.30 + 0.05 * (1 - y) / 2, 0.85)
    p.shape(max(edge, -edge - 0.035), 0.62, 0.45)


def wall(p, x, y):
    """A block of cut stone: four slopes, each with its own light."""
    edge = box(x, y, 0.88, 0.88, 0.16)
    top, left = -y, -x
    if top >= abs(x):
        grey = 0.62
    elif -top >= abs(x):
        grey = 0.20
    elif left >= abs(y):
        grey = 0.48
    else:
        grey = 0.30
    p.shape(edge, grey)
    p.shape(box(x, y, 0.56, 0.56, 0.08), 0.38 - 0.06 * y)
    p.shape(polygon(x, y, [(-0.56, 0.56), (-0.1, -0.2), (0.56, 0.1), (0.56, 0.56)]), 0.30, 0.6)


def bar(p, x, y, long, thick):
    """The glass of a mirror, lying flat: bright on both faces."""
    p.shape(box(x, y, long + 0.10, thick + 0.16, 0.2), 0.9, 0.16, 0.16)
    p.shape(box(x, y, long, thick, thick), 0.55)
    p.shape(box(x, y, long - 0.02, thick * 0.62, thick * 0.6), 1.0)
    p.shape(box(x, y, long - 0.06, thick * 0.2, thick * 0.2), 0.72)


def mirror(p, x, y):
    p.shape(disc(x, y, 0.80), 0.16, 0.55)
    p.shape(ring(x, y, 0.80, 0.028), 0.75, 0.75)
    for i in range(8):  # the notches it turns by
        a = math.pi * i / 4
        nx, ny = x - 0.80 * math.cos(a), y - 0.80 * math.sin(a)
        p.shape(disc(nx, ny, 0.055), 0.9, 0.9)
    bar(p, x, y, 0.70, 0.105)
    p.shape(disc(x, y, 0.17), 0.35)
    p.shape(disc(x, y, 0.10), 0.95)


def fixed_mirror(p, x, y):
    """A mirror that does not turn: no ring, and a bolt at each end."""
    bar(p, x, y, 0.80, 0.105)
    for side in (-1, 1):
        p.shape(box(x - side * 0.72, y, 0.13, 0.20, 0.05), 0.42)
        p.shape(disc(x - side * 0.72, y, 0.055), 0.12)


def slider_base(p, x, y):
    """Under a piece that slides: a plate with an arrow at each end."""
    p.shape(box(x, y, 0.82, 0.60, 0.26), 0.16, 0.65)
    edge = box(x, y, 0.82, 0.60, 0.26)
    p.shape(max(edge, -edge - 0.05), 0.75, 0.8)
    for side in (-1, 1):
        sx = x * side
        p.shape(polygon(sx, y, [(0.74, 0.0), (0.58, -0.15), (0.58, 0.15)]), 0.95)


def slider_mirror(p, x, y):
    bar(p, x, y, 0.70, 0.105)
    p.shape(box(x, y, 0.15, 0.15, 0.05), 0.35)
    p.shape(box(x, y, 0.08, 0.08, 0.02), 0.95)


def rail(p, x, y):
    """A stretch of rail, lying flat, as long as the cell."""
    for side in (-1, 1):
        p.shape(max(abs(y - side * 0.13) - 0.035, abs(x) - 1.0), 0.8, 0.8)
    p.shape(max(abs(y) - 0.13, abs(x) - 1.0), 0.1, 0.35)


def rail_stop(p, x, y):
    p.shape(box(x, y, 0.34, 0.34, 0.17), 0.14, 0.95)
    edge = box(x, y, 0.34, 0.34, 0.17)
    p.shape(max(edge, -edge - 0.07), 0.85)


def lamp(p, x, y):
    """A lamp that shines to the right."""
    p.shape(box(x + 0.10, y, 0.62, 0.62, 0.3), 0.24)
    edge = box(x + 0.10, y, 0.62, 0.62, 0.3)
    p.shape(max(edge, -edge - 0.07), 0.62)
    p.shape(polygon(x, y, [(0.30, -0.30), (0.86, -0.44), (0.86, 0.44), (0.30, 0.30)]), 0.5)
    p.shape(box(x - 0.82, y, 0.06, 0.46, 0.05), 0.85)
    p.shape(disc(x + 0.10, y, 0.36), 0.85)
    p.shape(disc(x + 0.10, y, 0.28), 1.0)


def turning_base(p, x, y):
    """Under a lamp that turns: a ring in four arcs."""
    angle = (math.atan2(y, x) + math.pi / 4) % (math.pi / 2)
    if 0.16 < angle < math.pi / 2 - 0.16:
        p.shape(ring(x, y, 0.88, 0.04), 0.95, 0.95)


def facets(p, x, y, corners, lit):
    """A cut stone: a triangle from the middle to each side, each with its own grey."""
    edge = polygon(x, y, corners)
    p.shape(edge - 0.05, 0.10 if not lit else 0.9, 0.9)
    if edge > p.pixel:
        return
    count = len(corners)
    table = [(cx * 0.48, cy * 0.48) for cx, cy in corners]
    if polygon(x, y, table) < 0:
        p.shape(edge, 0.95 if lit else 0.52)
        return
    angle = math.atan2(y, x)
    for i in range(count):
        a = math.atan2(corners[i][1], corners[i][0])
        b = math.atan2(corners[(i + 1) % count][1], corners[(i + 1) % count][0])
        span = (b - a) % (2 * math.pi)
        if (angle - a) % (2 * math.pi) <= span:
            side = (a + span / 2)
            light = 0.5 + 0.5 * math.cos(side + 2.2)  # (the light comes from the top left)
            grey = 0.22 + 0.42 * light
            p.shape(edge, 0.62 + 0.38 * light if lit else grey)
            return


GEM = around(6, 0.66, math.pi / 6)
RELAY = around(8, 0.60, math.pi / 8)


def gem(lit):
    return lambda p, x, y: facets(p, x, y, GEM, lit)


def relay(lit):
    """A crystal that shines on to the right once lit."""
    def draw(p, x, y):
        p.shape(polygon(x, y, [(0.46, -0.34), (0.94, 0.0), (0.46, 0.34)]), 0.95 if lit else 0.6)
        p.shape(ring(x, y, 0.72, 0.035), 0.9 if lit else 0.55, 0.9)
        facets(p, x, y, RELAY, lit)
    return draw


def glass(p, x, y):
    edge = box(x, y, 0.74, 0.74, 0.18)
    p.shape(edge, 0.75, 0.55)
    p.shape(max(edge, -edge - 0.09), 1.0, 0.95)
    p.shape(max(edge + 0.12, abs(x + y + 0.35) - 0.12), 1.0, 0.5)
    p.shape(max(edge + 0.12, abs(x + y - 0.05) - 0.04), 1.0, 0.5)


PRISM = [(0.80, 0.0), (-0.52, -0.76), (-0.52, 0.76)]


def prism(p, x, y):
    """Points to where green goes out."""
    edge = polygon(x, y, PRISM)
    p.shape(edge - 0.05, 0.95, 0.9)
    p.shape(edge, 0.22, 0.9)
    p.shape(edge, 0.55 + 0.4 * x, 0.55)
    for a, b in (((0.80, 0.0), 1), ((-0.52, -0.76), 0.75), ((-0.52, 0.76), 0.5)):
        ax, ay = a
        t = max(0.0, min(1.0, ((x - ax) * (-0.08 - ax) + (y - ay) * -ay)
                         / ((-0.08 - ax) ** 2 + ay * ay)))
        near = math.hypot(x - ax - (-0.08 - ax) * t, y - ay + ay * t)
        p.shape(near - 0.022, b, 0.8)


def door(p, x, y):
    edge = box(x, y, 0.86, 0.86, 0.14)
    p.shape(edge, 0.22)
    p.shape(max(edge, -edge - 0.10), 0.72)
    for i in (-1, 0, 1):
        p.shape(box(x - i * 0.40, y, 0.09, 0.70, 0.05), 0.62 - 0.1 * x)


def door_open(p, x, y):
    edge = box(x, y, 0.86, 0.86, 0.14)
    corner = max(0.0, 0.42 - min(abs(x), abs(y))) * 10
    p.shape(max(edge, -edge - 0.10) + corner, 0.8, 0.8)


def mark(kind):
    """A sign that a door shares with the crystal that opens it."""
    def draw(p, x, y):
        shape = [lambda: polygon(x, y + 0.08, around(3, 0.62, -math.pi / 2)),
                 lambda: disc(x, y, 0.46),
                 lambda: box(x, y, 0.42, 0.42, 0.04),
                 lambda: max(min(box(x, y, 0.56, 0.17), box(x, y, 0.17, 0.56)), -2.0)][kind]()
        p.shape(shape - 0.22, 0.05, 0.85)
        p.shape(shape, 1.0)
    return draw


def cursor(p, x, y):
    edge = box(x, y, 0.97, 0.97, 0.24)
    corner = max(0.0, 0.52 - min(abs(x), abs(y))) * 10
    p.shape(max(edge, -edge - 0.09) + corner, 1.0)


def finger(p, x, y):
    """A hand with a finger out; its tip is near the middle of the cell."""
    parts = [box(x - 0.02, y - 0.35, 0.13, 0.42, 0.13), box(x - 0.22, y - 0.50, 0.13, 0.28, 0.13),
             box(x - 0.42, y - 0.54, 0.12, 0.24, 0.12), box(x - 0.22, y - 0.74, 0.34, 0.24, 0.16),
             polygon(x, y, [(-0.36, 0.36), (-0.24, 0.30), (-0.06, 0.56), (-0.06, 0.82)])]
    shape = min(parts)
    p.shape(shape - 0.07, 0.05, 0.9)
    p.shape(shape, 1.0)


def tip(p, x, y):
    """A small arrow at the edge of a cell, to the right: where a colour goes out of a prism."""
    p.shape(polygon(x, y, [(0.68, -0.15), (0.90, 0.0), (0.68, 0.15)]) - 0.02, 1.0)


def halo_ring(p, x, y):
    p.shape(ring(x, y, 0.86, 0.06), 1.0, 1.0, 0.06)


PIECES = [tile, wall, mirror, fixed_mirror, slider_base, slider_mirror, rail, rail_stop, lamp,
          turning_base, gem(False), gem(True), relay(False), relay(True), glass, prism, door,
          door_open, mark(0), mark(1), mark(2), mark(3), cursor, finger, halo_ring,
          tip]
PIECE = {name: index for index, name in enumerate(
    ["tile", "wall", "mirror", "fixed", "slider_base", "slider_mirror", "rail", "rail_stop",
     "lamp", "turning_base", "gem", "gem_lit", "relay", "relay_lit", "glass", "prism", "door",
     "door_open", "mark0", "mark1", "mark2", "mark3", "cursor", "finger", "ring",
     "tip"])}


# --- the interface -------------------------------------------------------------------------

def button_back(strong):
    def draw(p, x, y):
        edge = disc(x, y, 0.92)
        p.shape(edge, 0.16 if not strong else 0.42, 0.8)
        p.shape(max(edge, -edge - 0.06), 0.8 if not strong else 1.0, 0.9)
    return draw


def icon_pause(p, x, y):
    for side in (-1, 1):
        p.shape(box(x - side * 0.2, y, 0.10, 0.36, 0.04), 1.0)


def icon_restart(p, x, y):
    angle = (math.atan2(y, x) + math.pi / 2) % (2 * math.pi)
    if angle > 0.9:
        p.shape(ring(x, y, 0.36, 0.065), 1.0)
    p.shape(polygon(x, y, [(0.02, -0.60), (0.36, -0.36), (0.02, -0.12)]), 1.0)


def icon_hint(p, x, y):
    p.shape(disc(x, y + 0.12, 0.31), 1.0)
    p.shape(box(x, y - 0.22, 0.15, 0.14, 0.03), 1.0)
    p.shape(box(x, y - 0.46, 0.13, 0.045, 0.04), 1.0)


def icon_next(p, x, y):
    p.shape(polygon(x, y, [(-0.26, -0.42), (0.46, 0.0), (-0.26, 0.42)]) - 0.04, 1.0)


def icon_levels(p, x, y):
    for i in (-1, 1):
        for j in (-1, 1):
            p.shape(box(x - i * 0.21, y - j * 0.21, 0.14, 0.14, 0.04), 1.0)


def star_full(p, x, y):
    edge = polygon(x, y, star(0.78, 0.36)) - 0.08
    p.shape(edge, 0.82 - 0.18 * y)
    p.shape(polygon(x, y, star(0.52, 0.22)), 1.0, 0.6)


def star_empty(p, x, y):
    edge = polygon(x, y, star(0.78, 0.36)) - 0.08
    p.shape(edge, 0.12, 0.7)
    p.shape(max(edge, -edge - 0.09), 0.7, 0.8)


def plain(p, x, y):
    p.lay(1.0, 1.0)


ICONS = [plain, button_back(False), button_back(True), icon_pause, icon_restart, icon_hint,
         icon_next, icon_levels, star_full, star_empty]
ICON = {name: index for index, name in enumerate(
    ["plain", "button", "button_focus", "pause", "restart", "hint", "next", "levels", "star",
     "star_empty"])}


def sheet(draws, columns, size):
    """The pixels of an atlas, row by row."""
    rows = (len(draws) + columns - 1) // columns
    width = columns * size
    out = [bytearray(width * 4) for _ in range(rows * size)]
    for index, draw in enumerate(draws):
        ox, oy = index % columns * size, index // columns * size
        for j in range(size):
            row = out[oy + j]
            y = (j + 0.5) / size * 2.1 - 1.05  # (a little room at the edge: pictures are smoothed)
            for i in range(size):
                paint = Paint(2.1 / size)
                draw(paint, (i + 0.5) / size * 2.1 - 1.05, y)
                if paint.alpha > 0.0:
                    grey = max(0, min(255, round(paint.grey * 255)))
                    at = (ox + i) * 4
                    row[at:at + 4] = bytes((grey, grey, grey, round(paint.alpha * 255)))
    return width, rows * size, out


def beam_sheet():
    """The light of a ray, across it: soft at the edges."""
    width, height = 16, 64
    out = []
    for j in range(height):
        d = abs((j + 0.5) / height * 2 - 1)
        light = math.exp(-((d / 0.16) ** 2)) * 0.9 + max(0.0, 1 - d) ** 2.5 * 0.35
        edge = max(0.0, min(1.0, (1 - d) * 6))
        value = round(255 * min(1.0, light) * edge)
        out.append(bytearray(bytes((255, 255, 255, value)) * width))
    return width, height, out


def backdrop(seed):
    """Great facets, as if seen from inside a crystal: cells around random points, each a little
    lighter or darker, fading to the dark at the edges."""
    rng = random.Random(seed)
    width, height = 270, 480
    sites = [(rng.random(), rng.random() * height / width, rng.uniform(0.25, 1.0))
             for _ in range(34)]
    out = []
    for j in range(height):
        row = bytearray()
        for i in range(width):
            x, y = (i + 0.5) / width, (j + 0.5) / width
            near = sorted((math.hypot(x - sx, (y - sy) * 0.6), grey) for sx, sy, grey in sites)[:2]
            (d0, grey), (d1, _) = near
            edge = max(0.0, 1 - (d1 - d0) / 0.012)
            light = 0.16 + 0.22 * grey * (1 - d0 * 1.6) + 0.12 * edge
            middle = math.hypot(x - 0.5, (y - 0.82) * 0.55)
            light *= max(0.0, 1.15 - middle * 1.1)
            value = max(0, min(255, round(light * 255)))
            row += bytes((value, value, value, 255))
        out.append(row)
    return width, height, out


def badge():
    """The icon of the game: the prism, white light on one side and the colours on the other."""
    size, out = 256, []
    spread = ((255, 70, 70), (255, 190, 60), (110, 255, 120), (80, 210, 255), (170, 100, 255))
    for j in range(size):
        row = bytearray()
        for i in range(size):
            x, y = (i + 0.5) / size * 2 - 1, (j + 0.5) / size * 2 - 1
            far = math.hypot(x, y)
            color = [10 + 22 * (1.4 - far), 18 + 36 * (1.4 - far), 40 + 66 * (1.4 - far)]

            def shine(light, distance, wide, color=color):
                share = math.exp(-((distance / wide) ** 2))
                for part in range(3):
                    color[part] += (light[part] - color[part]) * share
            if x < 0:
                shine((255, 255, 255), y - 0.12 + 0.35 * x, 0.035)
            else:
                for index, light in enumerate(spread):
                    shine(light, y - 0.10 - (index * 0.13 - 0.04) * x * 1.3, 0.03 + 0.012 * x)
            paint = Paint(2.0 / size)
            prism(paint, -(y - 0.02) / 0.72, x / 0.72)
            color = [c + (paint.grey * 255 * g - c) * paint.alpha
                     for c, g in zip(color, (0.86, 0.93, 1.0))]
            edge = paint.cover(box(x, y, 0.98, 0.98, 0.36))
            row += bytes([max(0, min(255, round(c))) for c in color] + [round(255 * edge)])
        out.append(row)
    return size, size, out


def draw_all(folder):
    """Writes every picture; returns the atlases: (name, image, cell width, cell height)."""
    made = []

    def keep(name, pixels, cell):
        width, height, rows = pixels
        write_png(os.path.join(folder, name + ".png"), width, height, rows)
        made.append((name, cell[0], cell[1]))

    keep("pieces", sheet(PIECES, 5, 192), (192, 192))
    keep("icons", sheet(ICONS, 5, 128), (128, 128))
    keep("beam", beam_sheet(), (16, 64))
    keep("facets", backdrop(5), (270, 480))
    write_png(os.path.join(folder, "icon.png"), *badge())
    keep("prism", sheet([prism], 1, 480), (480, 480))
    return made
