"""Paper drawn by script, without any library: an open notebook, a loose page of any size, and what is put
on them in pencil (boxes, ruled lines, bookmarks, a cross, a tick, a wash of colour). Everything comes out of
seeded noise, so that a page is the same at each run. See hud.Hud.sheet and recipes.screen(paper=...)."""
import math

from .icons import coverage
from .pictures import Picture, box, clamp, mix

SCALE = 1.5             # pixels of a picture for one point of the screen
MARGIN = 14             # around a cell of a button, as theme.Theme.cells leaves
SHADOW = 10             # around a loose page, for its shadow
LEATHER, STITCH = (96, 64, 44), (170, 132, 92)
EDGE, STAIN = (150, 112, 70), (128, 84, 44)
OCHRE = (178, 116, 44)
WASH = (232, 166, 66)


def _noise(seed):
    """Smooth noise from 0 to 1, one hill for each unit of x and y."""
    known = {}

    def at(i, j):
        value = known.get((i, j))
        if value is None:
            h = (i * 374761393 + j * 668265263 + seed * 2246822519) & 0xffffffff
            h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
            value = known[(i, j)] = (h ^ (h >> 16)) / 0xffffffff
        return value

    def noise(x, y):
        i, j = math.floor(x), math.floor(y)
        u, v = x - i, y - j
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        top, low = at(i, j), at(i, j + 1)
        top += (at(i + 1, j) - top) * u
        low += (at(i + 1, j + 1) - low) * u
        return top + (low - top) * v

    return noise


def _grain(noise, colour, x, y):
    """The paper at a point (in points of the screen): wide clouds, short fibres, a speck now and then."""
    tone = (noise(x / 90, y / 90) - 0.5) * 12 + (noise(x / 17 + 40, y / 17) - 0.5) * 5
    tone += (noise(x / 9 + 80, y / 2.2) - 0.5) * 3
    if noise(x / 2.6 + 7, y / 2.6 + 9) > 0.93:
        tone -= 9
    return tuple(clamp(part + tone * share, 0, 255) for part, share in zip(colour, (1.0, 1.0, 0.9)))


def _stained(noise, colour, x, y, stains):
    """colour with the rings and drops of stains: (x, y, radius, width of the ring, how dark)."""
    for cx, cy, radius, ring, dark in stains:
        if abs(x - cx) > radius * 1.5 or abs(y - cy) > radius * 1.5:
            continue
        angle = math.atan2(y - cy, x - cx)
        rough = radius * (1 + (noise(angle * 2.4 + cx, radius) - 0.5) * 0.22)
        away = math.hypot(x - cx, y - cy) - rough
        share = dark * 0.35 * clamp(-away / 3)                        # the faint inside
        share += dark * clamp(1 - abs(away + ring / 2) / ring) * (0.4 + noise(angle * 5, cy))
        colour = mix(colour, STAIN, clamp(share))
    return colour


def _leaf(noise, x, y, rect, rough, open_side=0):
    """How far a point is from the worn edge of a page (x0, y0, x1, y1), negative inside; open_side -1 or 1:
    that side runs into the fold and stays straight."""
    x0, y0, x1, y1 = rect
    wear = (noise(x / 23 + 3, y / 23) - 0.5) * rough + (noise(x / 5, y / 5 + 3) - 0.5) * rough * 0.5
    left = x0 - x + (wear if open_side != -1 else 0)
    right = x - x1 + (wear if open_side != 1 else 0)
    return max(left, right, y0 - y + wear, y - y1 + wear)


def _worn(colour, inside, noise, x, y):
    """The page browned towards its edge, inside points away from it."""
    share = clamp(1 - inside / 26) ** 2 * (0.3 + 0.5 * noise(x / 40 + 11, y / 40))
    return mix(colour, EDGE, share)


def book(width, height, colour, seed=5):
    """An open notebook of width by height points: a leather cover, two pages, the fold and its soft shadow."""
    noise = _noise(seed)
    middle = width / 2
    cover = box(middle, height / 2, width, height, 16)
    pages = [((13, 12, middle, height - 12), 1), ((middle, 12, width - 13, height - 12), -1)]
    stains = [(46, height - 34, 25, 3.6, 0.14), (86, height - 24, 6, 6.0, 0.12),
              (width - 34, height - 30, 10, 2.6, 0.11)]

    def at(px, py):
        x, y = px / SCALE, py / SCALE
        away = cover(x, y)
        if away > 0.5:
            return None
        rect, side = pages[0] if x < middle else pages[1]
        d = _leaf(noise, x, y, rect, 3.2, side)
        if d < 0:
            # (The browning follows the outer edges only: past the fold the page goes on.)
            beyond = (rect[0], rect[1], rect[2] + 60, rect[3]) if side == 1 else (rect[0] - 60, rect[1], rect[2], rect[3])
            page = _worn(_grain(noise, colour, x, y), -_leaf(noise, x, y, beyond, 3.2, side), noise, x, y)
            page = _stained(noise, page, x, y, stains)
            gap = abs(x - middle)
            page = mix(page, (104, 74, 46), 0.34 * math.exp(-gap / 17) + (0.3 if gap < 0.9 else 0.0))
            page = mix(page, (255, 250, 236), 0.16 * math.exp(-((gap - 44) / 22) ** 2))
            return (*page, clamp(-d * SCALE + 0.5))
        # The cover, the pages under the first one, the shadow of the page on them.
        tone = (noise(x / 3.5, y / 3.5) - 0.5) * 16 + (noise(x / 50, y / 50) - 0.5) * 18
        leather = tuple(clamp(part + tone, 0, 255) for part in LEATHER)
        if abs(away + 5.5) < 0.8 and (x + y) % 11 < 6:
            leather = mix(leather, STITCH, 0.6)
        under = _leaf(noise, x - (2.6 if x > middle else -2.6), y - 3.2, rect, 2.2, side)
        if under < 0:
            leather = mix(colour, EDGE, 0.45 if under > -1.2 else 0.3)
        leather = mix(leather, (20, 12, 6), 0.35 * clamp(1 - d / 7))
        return (*leather, clamp(0.5 - away * SCALE))

    return Picture(round(width * SCALE), round(height * SCALE)).paint(at)


ROOM, FAR, ROUGH = (40, 60), 4200, 0.55     # around a book that opens, how far the eye is, pixels for a point


def around(width, height):
    """The size of the pictures of unfolding, in points."""
    return width + 2 * ROOM[0], height + 2 * ROOM[1]


def unfolding(width, height, colour, pictures=10):
    """A notebook that opens, in so many pictures: closed, a leather cover seen from the front, which turns around its back
    and comes nearer; the last ones are almost the open book (book) in its place."""
    whole, noise = book(width, height, colour), _noise(71)
    half, tall = width / 2, height / 2
    front = box(half / 2, tall, half - 14, height - 16, 10)

    def page(x, y):                      # a point of the open book, from its corner
        column, row = int(x * SCALE), int(y * SCALE)
        return _pixel(whole, column, row) if 0 <= column < whole.width and 0 <= row < whole.height else None

    def leather(x, y):                   # a point of the cover, from the back of the book
        tone = (noise(x / 3.5, y / 3.5) - 0.5) * 16 + (noise(x / 50, y / 50) - 0.5) * 22
        skin = tuple(clamp(part + tone, 0, 255) for part in LEATHER)
        if abs(front(x, y) + 5) < 1.1 and (x + y) % 13 < 8:
            skin = mix(skin, STITCH, 0.7)
        if abs(x - 26) < 1.4:            # the crease along its back
            skin = mix(skin, (20, 12, 6), 0.45)
        if abs(x - half + 62) < 11:      # the strap that keeps it closed
            skin = mix(skin, (58, 36, 24), 0.75)
        return (*skin, 1.0)

    def at_step(step):
        t = step / (pictures - 1)
        t = t * t * (3 - 2 * t)
        angle = math.pi * t
        turned, up = math.cos(angle), math.sin(angle)
        near = 0.8 + 0.2 * t
        middle = (ROOM[0] + half - half / 2 * near * (1 + turned) / 2, ROOM[1] + tall + 34 * (1 - t))

        def at(px, py):
            u, v = (px / ROUGH - middle[0]) / near, (py / ROUGH - middle[1]) / near
            across = FAR * turned + u * up
            along = u * FAR / across if abs(across) > 1 else -1
            if 0 <= along <= half:       # the cover, on its way
                high = v * (FAR - along * up) / FAR
                if abs(high) <= tall:
                    seen = leather(along, high + tall) if turned > 0 else page(half - along, high + tall)
                    if seen:
                        return (*mix(seen[:3], (20, 12, 6), 0.42 * up), seen[3])
            if u < 0:
                return None
            seen = page(half + u, v + tall)
            return seen and (*mix(seen[:3], (20, 12, 6), 0.4 * up * clamp(1 - u / half) if turned > 0 else 0.0), seen[3])
        wide, high = around(width, height)
        return Picture(round(wide * ROUGH), round(high * ROUGH)).paint(at)

    return [at_step(step) for step in range(pictures)]


def sheet(width, height, colour, shadow=True, seed=11):
    """A loose page of width by height points, SHADOW points around it for its shadow. Pages of one width laid
    from the same top share their sides: a longer one covers a shorter one (without shadows, which would add up)."""
    noise = _noise(seed)
    rect = (SHADOW, SHADOW, SHADOW + width, SHADOW + height)
    stains = [(SHADOW + width * 0.86, SHADOW + height * 0.9, min(width, height) * 0.09, 2.6, 0.12)]

    def at(px, py):
        x, y = px / SCALE, py / SCALE
        d = _leaf(noise, x, y, rect, 3.6)
        if d >= 0:
            fall = clamp(1 - _leaf(noise, x - 2, y - 3, rect, 3.6) / SHADOW)
            return (20, 12, 6, 0.42 * fall ** 2) if shadow and fall > 0 else None
        page = _stained(noise, _worn(_grain(noise, colour, x, y), -d, noise, x, y), x, y, stains)
        return (*page, clamp(-d * SCALE + 0.5))

    return Picture(round((width + 2 * SHADOW) * SCALE), round((height + 2 * SHADOW) * SCALE)).paint(at)


# --- what is drawn on it -----------------------------------------------------------------------------

def _cell(width, height, colour_at):
    """A cell for a button of width by height points; colour_at takes points, its corner being (0, 0)."""
    picture = Picture(round((width + 2 * MARGIN) * SCALE), round((height + 2 * MARGIN) * SCALE))
    return picture.paint(lambda px, py: colour_at(px / SCALE - MARGIN, py / SCALE - MARGIN))


def _over(under, colour, alpha):
    """colour, of alpha, laid over under (red, green, blue, share), or over nothing (None)."""
    if alpha <= 0:
        return under
    if under is None:
        return (*colour, alpha)
    share = alpha + under[3] * (1 - alpha)
    return (*((c * alpha + u * under[3] * (1 - alpha)) / share for c, u in zip(colour, under)), share)


def pencil_box(width, height, ink, seed=21):
    """A box traced by hand, under the words of a button: at rest, chosen, switched off."""
    noise = _noise(seed)
    shape = box(width / 2, height / 2, width, height, 12)

    def look(fill, fill_alpha, edge, edge_alpha, thick):
        def at(x, y):
            d = shape(x, y) + (noise(x / 12, y / 12) - 0.5) * 2.6
            colour = _over(None, fill, fill_alpha * clamp(0.5 - d * SCALE))
            pressed = 0.65 + 0.7 * noise(x / 5 + 30, y / 5)        # a pencil is never even
            return _over(colour, edge, clamp((thick / 2 - abs(d + thick / 2)) * SCALE + 0.5) * edge_alpha * pressed)
        return _cell(width, height, at)

    return [look(ink, 0.05, ink, 0.55, 1.7), look(WASH, 0.42, OCHRE, 1.0, 2.6), look(ink, 0.02, ink, 0.2, 1.4)]


def _wash_alpha(noise, shape, x, y):
    d = shape(x, y) + (noise(x / 14, y / 6) - 0.5) * 9
    return clamp(0.5 - d / 3) * (0.75 + 0.5 * noise(x / 40 + 9, y / 7))


def ruled(width, height, ink, seed=31):
    """A line of a list: the ruled line under it; under the hand, a light wash of colour."""
    noise = _noise(seed)
    shape = box(width / 2, height / 2, width - 6, height - 12, 14)

    def look(wash):
        def at(x, y):
            colour = _over(None, WASH, wash * _wash_alpha(noise, shape, x, y))
            line = height - 1 + (noise(x / 30, 0) - 0.5) * 1.6
            inside = clamp(min(x - 4, width - 4 - x) / 14)
            return _over(colour, ink, clamp(1 - abs(y - line) * SCALE * 0.8) * 0.3 * inside)
        return _cell(width, height, at)

    return [look(0.0), look(0.3), look(0.0)]


def wash(width, height, seed=33):
    """A stroke of highlighter, behind what is chosen."""
    noise = _noise(seed)
    shape = box(width / 2, height / 2, width - 8, height - 10, 12)
    picture = Picture(round(width * SCALE), round(height * SCALE))
    return picture.paint(lambda px, py: (*WASH, 0.5 * _wash_alpha(noise, shape, px / SCALE, py / SCALE)))


def bookmarks(width, height, colour, ink, seed=41):
    """A ribbon of card that sticks out of a book, its lower end under the page: at rest, under the hand,
    switched off; then, a fourth picture, the one of the page that is open: lighter, and drawn longer."""
    noise = _noise(seed)

    def look(body, edge, thick, tall):
        shape = box(width / 2, (height + 16) / 2 - tall, width, height + 16 + 2 * tall, 11)

        def at(x, y):
            d = shape(x, y) + (noise(x / 14, y / 14) - 0.5) * 1.8
            if d > 0.5:
                return None
            tone = (noise(x / 20 + 5, y / 3) - 0.5) * 10
            fill = tuple(clamp(part + tone, 0, 255) for part in body)
            fill = mix(fill, edge, clamp((thick / 2 - abs(d + thick / 2)) * SCALE + 0.5))
            return (*fill, clamp(0.5 - d * SCALE))
        return _cell(width, height, at)

    rest, shade = mix(colour, EDGE, 0.36), mix(colour, ink, 0.55)
    return [look(rest, shade, 1.6, 0), look(mix(colour, WASH, 0.5), OCHRE, 3.0, 0), look(rest, shade, 1.6, 0),
            look(mix(colour, (255, 252, 240), 0.2), OCHRE, 2.4, 8)]


def stroke(points, thick, colour, width, height, seed=51):
    """A line drawn by hand through points (in points of a picture of width by height), thinner at its ends."""
    picture = Picture(round(width * SCALE), round(height * SCALE))
    noise = _noise(seed)
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    whole, done, left, right = sum(lengths), 0.0, [], []
    for (a, b), length in zip(zip(points, points[1:]), lengths):
        side = ((a[1] - b[1]) / length, (b[0] - a[0]) / length)
        for step in range(9):
            t = step / 8
            along = (done + t * length) / whole
            half = thick / 2 * (0.45 + 0.55 * math.sin(math.pi * clamp(along, 0.08, 0.92)))
            bend = (noise(along * 7, 1) - 0.5) * thick * 0.5
            x, y = mix(a, b, t)
            left.append(((x + side[0] * (half + bend)) * SCALE, (y + side[1] * (half + bend)) * SCALE))
            right.append(((x - side[0] * (half - bend)) * SCALE, (y - side[1] * (half - bend)) * SCALE))
        done += length
    cover = coverage([left + right[::-1]], picture.width, picture.height, 4)
    for i, share in enumerate(cover):
        if share > 0:
            picture.data[4 * i:4 * i + 4] = bytes((*(round(part) for part in colour), int(min(share, 1.0) * 255 + 0.5)))
    return picture


def cross(size, ink):
    """The cross that closes a page: at rest, under the hand, switched off. Its menu has no other button, so
    the hand is always on it: nothing sets that look apart."""
    a, b = MARGIN + size * 0.24, MARGIN + size * 0.76
    canvas = size + 2 * MARGIN

    def look(colour):
        picture = Picture(round(canvas * SCALE), round(canvas * SCALE))
        for points in (((a, a), (b, b + 1)), ((b, a + 1), (a, b))):
            one = stroke(points, size * 0.13, colour, canvas, canvas)
            picture.paint(lambda px, py, one=one: _pixel(one, int(px), int(py)))
        return picture

    return [look(ink), look(ink), look(mix(ink, (255, 255, 255), 0.5))]


def arrow(width, height, side, ink):
    """What turns the leaf, towards one side (-1 or 1): at rest, under the hand, switched off."""
    wide, tall = width + 2 * MARGIN, height + 2 * MARGIN
    x, y, reach = wide / 2, tall / 2, side * width * 0.3
    points = [(x - reach, y), (x + reach, y)], [(x + reach * 0.3, y - 8), (x + reach, y), (x + reach * 0.3, y + 8)]

    def look(colour, thick):
        picture = Picture(round(wide * SCALE), round(tall * SCALE))
        for line in points:
            one = stroke(line, thick, colour, wide, tall)
            picture.paint(lambda px, py, one=one: _pixel(one, int(px), int(py)))
        return picture

    return [look(ink, 3.6), look(OCHRE, 5.4), look(mix(ink, (255, 255, 255), 0.5), 3.0)]


def _pixel(picture, x, y):
    at = (y * picture.width + x) * 4
    red, green, blue, alpha = picture.data[at:at + 4]
    return (red, green, blue, alpha / 255) if alpha else None


def tick(size, ink):
    """A tick drawn by hand: done."""
    return stroke([(size * 0.12, size * 0.55), (size * 0.4, size * 0.82), (size * 0.92, size * 0.12)],
                  size * 0.13, ink, size, size)
