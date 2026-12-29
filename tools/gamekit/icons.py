"""Small pictures made of flat facets, like the low poly things of a 3D game: what a player picks up,
the signs of a head-up display. Each is a list of shapes in a square of 100 by 100, drawn one over
the other. Python 3 alone; a game adds its own with the same words:

    icons.ICONS["key"] = [(icons.round_shape(34, 34, 18), 0xFFD66E), (points, 0xC09030)]
"""
import math

from .fonts import coverage
from .pictures import Picture

CUT = None  # in place of a colour: takes away what is under the shape


def round_shape(x, y, rx, ry=None, corners=20, turn=0.0):
    """The points of a disc, or of an ellipse turned by some degrees; few corners: a facetted one."""
    ry = rx if ry is None else ry
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    made = []
    for i in range(corners):
        a = 2 * math.pi * (i + 0.5) / corners
        px, py = rx * math.cos(a), ry * math.sin(a)
        made.append((x + px * c - py * s, y + px * s + py * c))
    return made


def stroke(points, width):
    """The shapes of a line of some width along points, with round ends."""
    made = []
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        far = math.hypot(bx - ax, by - ay) or 1.0
        nx, ny = -(by - ay) / far * width / 2, (bx - ax) / far * width / 2
        made.append([(ax + nx, ay + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ax - nx, ay - ny)])
    return made + [round_shape(x, y, width / 2, corners=14) for x, y in points]


def line(points, width, colour):
    return [(shape, colour) for shape in stroke(points, width)]


def ring(x, y, radius, width, colour):
    return [(round_shape(x, y, radius, corners=36), colour), (round_shape(x, y, radius - width, corners=36), CUT)]


def _log(ax, ay, bx, by, r):
    far = math.hypot(bx - ax, by - ay)
    dx, dy = (bx - ax) / far, (by - ay) / far
    nx, ny = -dy, dx
    turn = math.degrees(math.atan2(dy, dx))

    def strip(low, high):
        return [(ax + nx * low, ay + ny * low), (bx + nx * low, by + ny * low),
                (bx + nx * high, by + ny * high), (ax + nx * high, ay + ny * high)]
    return [(strip(-r, r), 0x8A5630), (round_shape(bx, by, r * 0.5, r, 10, turn), 0x6E4426),
            (strip(-r, -r * 0.35), 0xB57A46), (strip(-r * 0.4, r * 0.4), 0x935C35), (strip(r * 0.35, r), 0x6B4024),
            (round_shape(ax, ay, r * 0.55, r, 10, turn), 0xE2B982), (round_shape(ax, ay, r * 0.34, r * 0.6, 8, turn), 0xBF8C58),
            (round_shape(ax, ay, r * 0.14, r * 0.26, 6, turn), 0xE2B982)]


def _leaf():
    spine = [(16, 84), (34, 60), (54, 42), (84, 26)]
    made = line(spine, 5, 0x6E8C3A)
    for i, t in enumerate((0.16, 0.3, 0.44, 0.58, 0.72, 0.86, 0.97)):
        at = t * 3
        n = min(int(at), 2)
        (ax, ay), (bx, by) = spine[n], spine[n + 1]
        x, y = ax + (bx - ax) * (at - n), ay + (by - ay) * (at - n)
        size = 34 - 20 * abs(t - 0.45)
        for side, colours in ((-1, (0x9CCB55, 0x86B848)), (1, (0x5E9440, 0x4E8238))):
            a = math.atan2(by - ay, bx - ax) + side * 1.05
            tip = (x + size * math.cos(a), y + size * math.sin(a) + 5)
            made.append(([(x - 5, y + 4), tip, (x + 6, y - 4)], colours[i % 2]))
    return made


def _rope():
    made = []
    for y, colour in ((66, 0xA07C4C), (52, 0xC39C66), (38, 0xE0BE86)):
        made += [(round_shape(48, y, 34, 19, 18), colour), (round_shape(48, y - 3, 31, 15, 18), 0xD2AE76)]
    made += [(round_shape(48, 35, 15, 7.5, 14), 0x5C4228)]
    made += line([(80, 60), (88, 74), (80, 86)], 9, 0xC39C66)
    return made


def _rimmed(parts, rim=9, dark=0x2A1C12):
    """Parts over a dark rim, so that a small picture reads on a pale ground as on a dark one."""
    edges = [one for points, _ in parts for one in line([*points, points[0]], rim, dark)]
    return edges + parts


def _grilled_fish():
    """The fish of "fish", golden from the fire, with the marks of the grill."""
    skin = [([(66, 50), (92, 28), (86, 50), (92, 74)], 0xB9773A),
            ([(8, 52), (26, 32), (50, 26), (72, 48), (52, 72), (26, 70)], 0xD9A066),
            ([(40, 26), (56, 14), (60, 32)], 0xB9773A)]
    marks = [one for x in (36, 49) for one in line([(x, 34), (x + 8, 66)], 5, 0x7A4418)]
    return _rimmed(skin) + marks + [(round_shape(22, 47, 4.5, corners=10), 0x2A1C12)]


def _drop():
    body = [(50, 8), (62, 28), (74, 48), (79, 64), (73, 79), (62, 89), (50, 92), (38, 89), (27, 79), (21, 64),
            (26, 48), (38, 28)]
    return _rimmed([(body, 0x7FB8D8)], dark=0x12283A) + [(round_shape(37, 66, 6, 12, 14, turn=0.4), 0xD6EEF9)]


ICONS = {
    # --- things
    "grilled_fish": _grilled_fish(),
    "drop": _drop(),
    "wood": _log(24, 72, 64, 58, 15) + _log(30, 44, 78, 28, 16),
    "stone": [([(14, 66), (22, 38), (44, 20), (70, 26), (88, 52), (78, 78), (40, 84)], 0x9BA2A8),
              ([(22, 38), (44, 20), (50, 46)], 0xDDE3E6), ([(44, 20), (70, 26), (50, 46)], 0xC6CDD2),
              ([(70, 26), (88, 52), (50, 46)], 0xA3ABB2), ([(14, 66), (22, 38), (50, 46), (40, 84)], 0xB4BCC2),
              ([(88, 52), (78, 78), (50, 46)], 0x79828A), ([(50, 46), (78, 78), (40, 84)], 0x8C959C)],
    "leaf": _leaf(),
    "fish": [([(66, 50), (92, 28), (88, 50), (92, 74)], 0x3F86B4), ([(66, 50), (92, 28), (88, 50)], 0x62ABD6),
             ([(8, 52), (26, 32), (50, 26), (72, 48), (52, 72), (26, 70)], 0x4E9CCB),
             ([(26, 32), (50, 26), (72, 48), (40, 48)], 0x7CC4E8), ([(8, 52), (26, 32), (40, 48)], 0x93D2F0),
             ([(8, 52), (40, 48), (72, 48), (52, 72), (26, 70)], 0xB9DDE8), ([(40, 48), (72, 48), (52, 72)], 0x8FC0D4),
             ([(40, 26), (56, 14), (60, 32)], 0x3F86B4), (round_shape(24, 47, 4.5, corners=10), 0x14202A)],
    "plank": [([(10, 62), (72, 20), (90, 32), (28, 76)], 0xC99A62), ([(10, 62), (28, 76), (28, 86), (10, 72)], 0x7C5230),
              ([(28, 76), (90, 32), (90, 42), (28, 86)], 0x97683C), ([(20, 62), (74, 25), (78, 28), (25, 66)], 0xDDB47E),
              (round_shape(28, 64, 3, corners=8), 0x5A3A20), (round_shape(76, 32, 3, corners=8), 0x5A3A20)],
    "rope": _rope(),
    "coconut": [(round_shape(50, 52, 36, corners=9), 0x7A4B2C), ([(16, 42), (36, 18), (52, 50)], 0xA8713F),
                ([(36, 18), (68, 20), (52, 50)], 0x94603A), ([(68, 20), (86, 46), (52, 50)], 0x7A4B2C),
                ([(86, 46), (76, 78), (52, 50)], 0x5C361E), ([(76, 78), (44, 88), (52, 50)], 0x4C2C18),
                (round_shape(44, 40, 4.5, corners=8), 0x3A2010), (round_shape(58, 38, 4.5, corners=8), 0x3A2010),
                (round_shape(53, 50, 4.5, corners=8), 0x3A2010)],
    "shell": [([(50, 86), (12, 52), (20, 28), (38, 16), (62, 16), (80, 28), (88, 52)], 0xF0C9B4),
              ([(50, 86), (12, 52), (20, 28)], 0xF9E2D2), ([(50, 86), (38, 16), (62, 16)], 0xE8B59E),
              ([(50, 86), (62, 16), (80, 28)], 0xF6D8C6), ([(50, 86), (80, 28), (88, 52)], 0xD49B86),
              ([(38, 80), (62, 80), (56, 92), (44, 92)], 0xD49B86)],
    "berry": line([(50, 40), (56, 22), (70, 12)], 6, 0x5E7A34) + [
        ([(56, 22), (82, 14), (74, 32)], 0x7FA046), (round_shape(34, 62, 21, corners=9), 0xB8324A),
        (round_shape(66, 66, 21, corners=9), 0x9C2340), (round_shape(50, 46, 20, corners=9), 0xD8485C),
        (round_shape(44, 40, 6, corners=8), 0xF49AA2), (round_shape(27, 56, 5, corners=8), 0xE8808C),
        (round_shape(60, 60, 5, corners=8), 0xCF5A70)],
    "flask": [([(40, 10), (60, 10), (60, 34), (82, 72), (74, 90), (26, 90), (18, 72), (40, 34)], 0xCFE6EE),
              ([(32, 54), (68, 54), (78, 74), (72, 86), (28, 86), (22, 74)], 0x4FA3D8),
              ([(32, 54), (46, 54), (36, 86), (28, 86), (22, 74)], 0x8CCBEE), ([(36, 6), (64, 6), (64, 16), (36, 16)], 0x8A5630)],
    "hatchet": line([(24, 90), (66, 22)], 10, 0x8A5630) + [
        ([(54, 10), (78, 22), (94, 54), (62, 46), (48, 34)], 0x8C959C), ([(78, 22), (94, 54), (74, 44)], 0xDDE3E6)],
    "fire": [([(50, 6), (70, 34), (82, 58), (72, 84), (50, 94), (28, 84), (18, 58), (34, 40)], 0xF0692A),
             ([(50, 6), (70, 34), (54, 60), (34, 40)], 0xF98A34), ([(52, 34), (68, 62), (62, 84), (48, 92), (34, 82), (32, 64)], 0xFFB63E),
             ([(50, 56), (60, 74), (54, 90), (44, 90), (40, 76)], 0xFFE9A0)],
    "coin": [(round_shape(50, 50, 38, corners=12), 0xE0A33A), (round_shape(50, 50, 28, corners=12), 0xFFD67A),
             ([(50, 30), (62, 50), (50, 70), (38, 50)], 0xE0A33A)],
    "heart": [([(50, 88), (12, 48), (14, 26), (32, 16), (50, 30), (68, 16), (86, 26), (88, 48)], 0xE4584E),
              ([(50, 30), (32, 16), (14, 26), (50, 54)], 0xF48A78), ([(50, 88), (88, 48), (50, 54)], 0xB93C3C)],
    # --- signs
    "sun": [([(50 + 44 * math.cos(a), 50 + 44 * math.sin(a)), (50 + 29 * math.cos(a + 0.22), 50 + 29 * math.sin(a + 0.22)),
              (50 + 29 * math.cos(a - 0.22), 50 + 29 * math.sin(a - 0.22))], 0xFFCF7A)
            for a in (math.pi * i / 4 for i in range(8))] + [(round_shape(50, 50, 24, corners=24), 0xFFE2AD)],
    "moon": [(round_shape(48, 52, 36, corners=36), 0xDCE6F6), (round_shape(64, 40, 31, corners=36), CUT)],
    "done": line([(20, 54), (42, 76), (82, 28)], 12, 0xFFFFFF),
    "todo": ring(50, 50, 34, 8, 0xFFFFFF),
    "diamond": [([(50, 12), (84, 50), (50, 88), (16, 50)], 0xFFFFFF)],
    "next": [([(18, 34), (82, 34), (50, 74)], 0xFFFFFF)],
    "before": [([(70, 14), (70, 86), (26, 50)], 0xFFFFFF)],
    "after": [([(30, 14), (30, 86), (74, 50)], 0xFFFFFF)],
    # (White on a dark edge: they are seen on the sand as in the night.)
    "dot": [(round_shape(50, 50, 17, corners=28), 0x1E2630), (round_shape(50, 50, 11, corners=28), 0xFFFFFF)],
    "ring": ring(50, 50, 42, 11, 0x1E2630) + ring(50, 50, 39.5, 6, 0xFFFFFF),
    # --- gestes, on the buttons of a touch screen
    "touch": ring(42, 32, 24, 5, 0xFFFFFF) + [
        (shape, 0xFFFFFF) for shape in stroke([(42, 32), (46, 66)], 17)] + [
        ([(38, 56), (74, 62), (80, 78), (70, 96), (44, 96), (26, 74), (32, 66), (42, 72)], 0xFFFFFF)],
    "use": [([(30, 46), (72, 46), (76, 66), (64, 92), (40, 92), (16, 62), (24, 56)], 0xFFFFFF)] + [
        (shape, 0xFFFFFF) for x, top in ((35, 20), (47, 12), (59, 16), (70, 26)) for shape in stroke([(x, top), (x, 52)], 10)],
    "jump": line([(22, 52), (50, 24), (78, 52)], 12, 0xFFFFFF) + line([(22, 80), (50, 52), (78, 80)], 12, 0xFFFFFF),
    "book": [([(8, 24), (30, 18), (48, 26), (48, 84), (30, 76), (8, 82)], 0xFFFFFF),
             ([(92, 24), (70, 18), (52, 26), (52, 84), (70, 76), (92, 82)], 0xFFFFFF)] + [
        (shape, CUT) for y in (38, 52) for pts in ([(16, y), (30, y - 4), (41, y + 1)], [(84, y), (70, y - 4), (59, y + 1)])
        for shape in stroke(pts, 4)],
    "pause": [([(28, 20), (42, 20), (42, 80), (28, 80)], 0xFFFFFF), ([(58, 20), (72, 20), (72, 80), (58, 80)], 0xFFFFFF)],
    "run": line([(18, 24), (44, 50), (18, 76)], 12, 0xFFFFFF) + line([(50, 24), (76, 50), (50, 76)], 12, 0xFFFFFF),
}

# Tools and what is made with them, whatever the game.
WOODEN, DARK, PALE, IRON = 0x9A6236, 0x6B4024, 0xC98F58, 0x5C666E
ICONS["mallet"] = line([(30, 92), (56, 40)], 10, WOODEN) + [
    ([(28, 24), (76, 6), (90, 42), (42, 60)], 0x8A5630), ([(28, 24), (76, 6), (80, 17), (32, 35)], PALE),
    ([(76, 6), (90, 42), (79, 46), (65, 10)], DARK)]
ICONS["pickaxe"] = line([(30, 92), (58, 34)], 10, WOODEN) + line(
    [(10, 46), (30, 24), (58, 16), (80, 26), (92, 48)], 9, IRON) + line([(48, 40), (66, 22)], 12, DARK)
ICONS["rod"] = line([(12, 90), (44, 48), (84, 8)], 6, WOODEN) + line([(12, 90), (28, 69)], 10, DARK) + \
    line([(84, 8), (86, 62)], 2.4, 0x4A5560) + line([(86, 62), (86, 74), (78, 80), (72, 73)], 4, IRON)
ICONS["gourd"] = [
    (round_shape(46, 66, 28, 26, corners=11), 0xC98A3E), (round_shape(50, 32, 15, 16, corners=9), 0xD79C50),
    ([(20, 60), (30, 44), (46, 42), (40, 88), (26, 82)], 0xE3B06A), ([(66, 46), (74, 66), (64, 86), (52, 91), (58, 60)], 0xA66A2C),
    ([(43, 6), (57, 6), (58, 20), (42, 20)], DARK)] + line([(35, 45), (62, 45)], 5, 0x7A4A24)
ICONS["stick"] = line([(12, 84), (88, 20)], 9, WOODEN) + line([(48, 54), (52, 28)], 6, WOODEN) + line([(14, 80), (86, 19)], 3, PALE)
ICONS["spit"] = line([(8, 40), (92, 40)], 5, WOODEN) + line([(22, 92), (22, 40), (12, 22)], 6, DARK) + line([(22, 40), (32, 22)], 6, DARK) + \
    line([(78, 92), (78, 40), (68, 22)], 6, DARK) + line([(78, 40), (88, 22)], 6, DARK)

# (a frame of wood, a blade of knapped stone, a cord wound tight: nothing of metal)
ICONS["saw"] = [([(10, 70), (90, 70), (90, 80), (10, 80)], 0x9BA2A8)] + [
    ([(12 + 11 * i, 79), (23 + 11 * i, 79), (20 + 11 * i, 92)], 0xD3D8DA) for i in range(7)] + line(
    [(11, 84), (13, 46), (20, 12)], 9, WOODEN) + line([(89, 84), (87, 46), (80, 12)], 9, DARK) + line(
    [(14, 46), (86, 46)], 7, PALE) + line([(18, 18), (82, 18)], 5, 0xD9C08C) + line([(50, 18), (56, 38)], 4, DARK)
ICONS["coconut_open"] = [
    (round_shape(50, 56, 40, 34, corners=11), 0x6B3F24), (round_shape(50, 44, 40, 24, corners=14), 0x8A5630),
    (round_shape(50, 44, 34, 19, corners=14), 0xF7F2E6), (round_shape(50, 47, 23, 11, corners=12), 0xD9E6E2)]
_STEAM = [shape for x in (34, 52, 70) for shape in line([(x, 22), (x + 5, 14), (x - 2, 8), (x + 3, 1)], 3.5, 0xF4EFE6)]
ICONS["shell_cooked"] = [([(x, 24 + 0.76 * y) for x, y in points], colour) for points, colour in (
    ([(50, 86), (12, 52), (20, 28), (38, 16), (62, 16), (80, 28), (88, 52)], 0xD98F5A), ([(50, 86), (12, 52), (20, 28)], 0xF0B27C),
    ([(50, 86), (38, 16), (62, 16)], 0xC0733F), ([(50, 86), (62, 16), (80, 28)], 0xE5A06B), ([(50, 86), (80, 28), (88, 52)], 0xA65F33),
    ([(38, 80), (62, 80), (56, 92), (44, 92)], 0xA65F33))] + _STEAM

ICONS["water"] = [
    ([(50, 8), (74, 44), (80, 66), (68, 86), (50, 93), (32, 86), (20, 66), (26, 44)], 0x4FA3D8),
    ([(50, 8), (26, 44), (20, 66), (32, 86), (50, 60)], 0x86CBEE), ([(50, 93), (68, 86), (80, 66), (50, 60)], 0x2F7DB4)]
ICONS["canvas"] = [
    ([(14, 30), (74, 18), (88, 34), (86, 78), (26, 88), (14, 74)], 0xE9DFC4), ([(14, 30), (74, 18), (88, 34), (28, 46)], 0xF8F1DD),
    ([(28, 46), (26, 88), (14, 74), (14, 30)], 0xC9BC98), ([(50, 42), (58, 40), (56, 83), (48, 84)], 0xB08A58)]
ICONS["dried"] = [
    *line([(50, 4), (50, 24)], 5, 0xC39C66), ([(50, 22), (68, 46), (62, 70), (50, 76), (38, 70), (32, 46)], 0xC98A4E),
    ([(50, 22), (32, 46), (38, 70), (50, 76)], 0xE3AE70), ([(50, 74), (72, 96), (50, 90), (28, 96)], 0xA66A38),
    *line([(40, 44), (60, 44)], 3, 0x8A5630), *line([(41, 56), (59, 56)], 3, 0x8A5630)]


# (the stone, as large as its picture may be, with a small one by it for the size)
ICONS["big_stone"] = [([(1.18 * x - 12, 1.12 * y - 16) for x, y in points], colour) for points, colour in ICONS["stone"]] + [
    ([(66, 96), (70, 82), (82, 76), (95, 84), (94, 96)], 0xDDE3E6), ([(82, 76), (95, 84), (94, 96), (80, 96)], 0xB4BCC1)]


def draw(shapes, size=72, onto=None, at=(0, 0), across=None, tint=None):
    """A picture of size by size points of shapes (or of the name of one of ICONS); or drawn onto
    another one, across points wide, its corner at a place."""
    picture = onto or Picture(size, size)
    k = (across or size) / 100
    data = picture.data
    for points, colour in ICONS[shapes] if isinstance(shapes, str) else shapes:
        cover = coverage([[(at[0] + x * k, at[1] + y * k) for x, y in points]], picture.width, picture.height, 5)
        red, green, blue = (0, 0, 0) if colour is None else _rgb(colour if tint is None else tint)
        for i, share in enumerate(cover):
            if share <= 0:
                continue
            p = 4 * i
            over = min(share, 1.0)
            if colour is None:
                data[p + 3] = int(data[p + 3] * (1 - over) + 0.5)
                continue
            under = data[p + 3] / 255 * (1 - over)
            whole = over + under
            data[p] = int((red * over + data[p] * under) / whole + 0.5)
            data[p + 1] = int((green * over + data[p + 1] * under) / whole + 0.5)
            data[p + 2] = int((blue * over + data[p + 2] * under) / whole + 0.5)
            data[p + 3] = int(whole * 255 + 0.5)
    return picture


def _rgb(colour):
    return colour if isinstance(colour, tuple) else (colour >> 16 & 255, colour >> 8 & 255, colour & 255)
