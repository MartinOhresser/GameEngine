"""How the menus of one game look: its colours, its shapes, its sizes, its places. Two games that
change the numbers here do not look alike."""
from dataclasses import dataclass, field

from .pictures import Picture, box, clamp, cut_box, disc, mix, polygon, save_atlas, star

STYLES = ("round", "pill", "sharp", "cut", "line", "mark")
BADGES = {
    "star": lambda c, r: star(c, c, r),
    "disc": lambda c, r: disc(c, c, r * 0.85),
    "diamond": lambda c, r: polygon([(c, c - r), (c + r * 0.72, c), (c, c + r), (c - r * 0.72, c)]),
    "hexagon": lambda c, r: polygon([(c, c - r), (c + r * 0.87, c - r / 2), (c + r * 0.87, c + r / 2),
                                     (c, c + r), (c - r * 0.87, c + r / 2), (c - r * 0.87, c - r / 2)]),
    "spark": lambda c, r: star(c, c, r, 4, 0.32),
}
MARGIN = 14  # clear pixels around a button, where its glow spreads


@dataclass
class Theme:
    """Sizes are pixels of the game's window; colours (red, green, blue), and with a fourth
    number from 0 to 255 for how solid they are. Places are shares of the window: (0.5, 0.5) is
    its middle."""
    screen: tuple = (1280, 720)

    # The words.
    font: str = "font"            # an atlas of the game (fonts.save_font)
    title_font: str = ""          # for the name of the game and the headings (none: font)
    text: tuple = (236, 240, 248)
    title_colour: tuple = ()      # none: text
    title_size: int = 92
    heading_size: int = 56
    text_size: int = 32
    row_text: int = 24
    title_spacing: float = 0

    # The shapes. round, pill, sharp, cut: a box; line: a rule under the words; mark: only a
    # small bar beside the one chosen.
    style: str = "round"
    row_style: str = "line"       # the lines of the options
    level_style: str = ""         # the boxes of the levels (none: style, or round)
    radius: float = 14
    fill: tuple = (40, 48, 70, 210)
    focus_fill: tuple = (84, 108, 170, 240)
    edge: tuple = (120, 136, 176, 160)
    focus_edge: tuple = (236, 240, 255, 255)
    edge_width: float = 2
    accent: tuple = (255, 206, 92)  # badges won, marks, arrows
    glow: float = 0.45            # light around the one chosen (0: none)
    badge: str = "star"           # star, disc, diamond, hexagon or spark: what a level gives
    detail: float = 1.5           # pixels of the pictures for one of the window

    # Behind the menus.
    shade: tuple = (6, 8, 16, 170)  # over the game, under a page
    panel: tuple = ()             # a box behind a page (none: no box)
    panel_edge: tuple = ()

    # Sizes and places.
    button: tuple = (340, 62)
    button_gap: int = 14
    row: tuple = (760, 46)
    row_gap: int = 6
    level: tuple = (112, 112)
    level_gap: int = 22
    align: str = "center"         # the words of the buttons: center or left
    title_at: tuple = (0.5, 0.25)
    menu_at: tuple = (0.5, 0.66)  # the middle of the buttons of the title
    layer: int = 900
    fade: int = 18                # ticks to darken before another scene, and to light up after
    fade_colour: tuple = (0, 0, 0)
    extra: dict = field(default_factory=dict)  # more numbers of text2d.Text (spacing...)

    def __post_init__(self):
        for style in (self.style, self.row_style, self.level_style or "round"):
            if style not in STYLES:
                raise ValueError(f"unknown style {style!r}: one of {', '.join(STYLES)}")
        if self.badge not in BADGES:
            raise ValueError(f"unknown badge {self.badge!r}: one of {', '.join(BADGES)}")

    # --- pictures --------------------------------------------------------------------------

    def _shape(self, style, width, height, grown):
        cx, cy, k = grown[0] / 2, grown[1] / 2, self.detail
        if style == "cut":
            return cut_box(cx, cy, width * k, height * k, self.radius * k)
        radius = {"pill": height / 2, "round": self.radius}.get(style, 0.0)
        return box(cx, cy, width * k, height * k, radius * k)

    def _boxed(self, style, width, height, fill, edge, glow=0.0):
        """One cell: a box filled from top to bottom (a little lighter above), its edge, and the
        light around it."""
        k = self.detail
        cell = Picture((width + 2 * MARGIN) * k, (height + 2 * MARGIN) * k)
        shape = self._shape(style, width, height, (cell.width, cell.height))
        top = mix(fill[:3], (255, 255, 255), 0.10)
        half, reach, light = self.edge_width * k / 2, MARGIN * k, (*edge[:3], 255)
        solid, line = fill[3] / 255, edge[3] / 255

        def colour(x, y):
            d = shape(x, y)
            if d > 0.5:
                if glow <= 0 or d >= reach:
                    return None
                return (*light[:3], glow * (1 - d / reach) ** 2)
            inside = clamp(0.5 - d)
            on_edge = clamp(0.5 - (abs(d + half) - half)) * line if half > 0 else 0.0
            body = mix(top, fill[:3], y / cell.height)
            return (*mix(body, edge[:3], on_edge), inside * max(solid, on_edge))
        return cell.paint(colour)

    def _ruled(self, style, width, height, focused):
        """One cell of a style without a box: a rule under the words, or a mark beside them."""
        k = self.detail
        cell = Picture((width + 2 * MARGIN) * k, (height + 2 * MARGIN) * k)
        left, right = MARGIN * k, (width + MARGIN) * k
        top, bottom = MARGIN * k, (height + MARGIN) * k
        ink = self.accent if focused else self.edge[:3]
        if style == "mark":
            if focused:
                middle = (top + bottom) / 2
                cell.fill(box(left + 4 * k, middle, 5 * k, height * 0.52 * k, 2.5 * k), self.accent)
                cell.paint(lambda x, y: (*self.accent[:3], 0.16 * clamp(1 - (x - left) / (
                    right - left)) ** 1.5) if left < x < right and top < y < bottom else None)
            return cell

        def colour(x, y):
            across = clamp(min(x - left, right - x) / (70 * k))
            rule = clamp(1 - abs(y - bottom + 3 * k) / (1.2 * k)) * (0.95 if focused else 0.3)
            band = 0.15 * clamp(1 - (x - left) / (right - left)) if (
                focused and top < y < bottom) else 0.0
            return (*ink[:3], max(rule, band) * across)
        return cell.paint(colour)

    def cells(self, style, width, height):
        """The cells of a button: at rest, chosen, switched off."""
        if style in ("line", "mark"):
            return [self._ruled(style, width, height, False),
                    self._ruled(style, width, height, True), self._ruled(style, width, height, False)]
        faint = tuple(self.fill[:3]) + (self.fill[3] * 0.45,)
        pale = tuple(self.edge[:3]) + (self.edge[3] * 0.35,)
        return [self._boxed(style, width, height, self.fill, self.edge),
                self._boxed(style, width, height, self.focus_fill, self.focus_edge, self.glow),
                self._boxed(style, width, height, faint, pale)]

    def level_cells(self):
        """The boxes of the levels: open, chosen, locked (with its padlock)."""
        width, height = self.level
        style = self.level_style or (self.style if self.style in STYLES[:4] else "round")
        made = self.cells(style, width, height)
        lock, k = made[2], self.detail
        cx, cy = lock.width / 2, lock.height / 2
        unit = min(width, height) * k / 12
        ring = disc(cx, cy - unit * 0.9, unit * 1.25)
        body = box(cx, cy + unit * 0.7, unit * 3.6, unit * 2.7, unit * 0.5)
        lock.paint(lambda x, y: (*self.text[:3], 0.5 * max(
            clamp(0.5 - (abs(ring(x, y)) - unit * 0.28)) if y < cy else 0.0,
            clamp(0.5 - body(x, y)))))
        return made

    def save_badges(self, directory):
        """kit_badge: one not won yet, one won."""
        size = 72
        shape = BADGES[self.badge](size / 2, size * 0.42)
        pale = mix(self.text[:3], self.fill[:3], 0.45)
        empty = Picture(size, size).fill(shape, pale, 0.22).stroke(shape, pale, 3, 0.75)
        won = Picture(size, size).glow(shape, self.accent, size * 0.12, 0.5).fill(shape, self.accent)
        won.paint(lambda x, y: (255, 255, 255, 0.35 * clamp(0.5 - shape(x, y)) * clamp(
            1 - y / (size * 0.55))))
        save_atlas(directory, "kit_badge", [empty, won])

    def save_arrows(self, directory):
        """kit_arrow: to the left, to the right; kit_pause: the button that stops the game."""
        size = 48
        left = polygon([(size * 0.62, size * 0.26), (size * 0.34, size * 0.5), (size * 0.62, size * 0.74)])
        right = polygon([(size * 0.38, size * 0.26), (size * 0.66, size * 0.5), (size * 0.38, size * 0.74)])
        save_atlas(directory, "kit_arrow",
                   [Picture(size, size).fill(shape, self.accent) for shape in (left, right)])
        bars = []
        for strength in (0.65, 1.0):
            cell = Picture(64, 64)
            for x in (24, 40):
                cell.fill(box(x, 32, 9, 30, 3), self.text, strength)
            bars.append(cell)
        save_atlas(directory, "kit_pause", bars)
