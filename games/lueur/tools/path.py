"""A level written from left to right: each word lays a stretch of the way, and what a player does to
cross it (its route, see routes.py). So a level and the proof that it can be crossed are one text.

The cursor is (x, y): the end of the ground laid so far, and its height.
"""
import reach
from world import CRATE_H, CRATE_W, HERO_H, Level

TAKE_OFF = 12  # how far from an edge his middle is when the route jumps
STAND = HERO_H / 2  # his middle above his feet


class Path(Level):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.x, self.y = -100, self.start[1]
        self.direction = 1
        self.footing = 0  # how much ground was laid since the last void
        self.marks = {}  # word -> where in the route it first comes (trials.py starts from there)

    # -- the route, in short

    def mark(self, word):
        self.marks.setdefault(word, len(self.route))

    def does(self, *steps):
        self.route += steps

    def until_x(self, x, most=900):
        self.does(("until", f"x {'>' if self.direction > 0 else '<'} {x:g}", most))

    def go(self, way=1):
        if way:
            self.direction = way
        self.does(("go", way))

    def leap(self, at, hold=32, twice=None):
        """Jumps at x, and lands; twice: the second jump, so many ticks after the first."""
        self.until_x(at)
        self.does(("jump", hold if twice is None else min(hold, twice - 4)), ("wait", 8))
        if twice:
            self.does(("wait", twice - 8), ("jump", 30), ("wait", 8))
        self.does(("until", "ground == 1", 240))

    def see(self, name=""):
        self.does(("look", name))

    # -- ground

    def flat(self, length):
        """Level ground."""
        self.land(self.x, self.x + length, self.y)
        self.x += length
        self.footing += length
        return self.x - length, self.x

    def brink(self, least=170):
        """Before a void: ground enough to land on and run."""
        if self.footing < least:
            self.flat(least - self.footing)
        self.footing = 0

    def walk(self, length, bumps=20):
        """Ground that rolls a little, with nothing to do on it."""
        x0, x1 = self.flat(length)
        x = x0 + 130
        while x < x1 - 260:
            half = self.rng.uniform(150, 300)
            if x + 2 * half > x1 - 60:
                break
            height = self.rng.uniform(0.5, 1.2) * bumps
            self.hill(x + half, self.y, height if self.rng.random() < 0.7 else -height * 0.7, half)
            x += 2 * half + self.rng.uniform(-30, 160)
        return x0, x1

    def nook(self, high=190):
        """A slab over the way that he only reaches by turning back: a lost light."""
        self.mark("nook")
        self.flat(620)
        x = self.x - 190
        self.stone(90, 60, x)
        self.ledge(x - 290, x - 170, self.y - high, 40)
        self.secret(x - 245, self.y - high - 62)
        self.flat(60)

    def down(self, height):
        self.y += height

    def up(self, height, jump=True):
        """A step up: he jumps it."""
        if jump:
            reach.check(f"{self.name}, x {self.x:g}", 0, height, 1)
            self.leap(self.x - 70)
        self.y -= height

    def slope(self, height, run):
        """The ground climbs (height above 0) or falls, walked: no jump."""
        steps = max(1, round(run / 8))
        for index in range(steps):
            top = self.y - height * (index + 1) / steps
            self.land(self.x + run * index / steps, self.x + run * (index + 1) / steps + 1, top,
                      stand=False)
        self.surfaces.append((self.x, self.x + run, max(self.y, self.y - height), "land"))
        self.x += run
        self.footing += run
        self.y -= height

    def gap(self, width, depth=180, kind="thorns", rise=0, twice=None, jump=True):
        """A gap to jump; the ground goes on rise higher."""
        if jump:
            self.brink()
        x0, x1 = self.x, self.x + width
        self.footing = 0
        if jump:
            reach.check(f"{self.name}, x {x0:g}", width, rise, 2 if twice else 1)
            self.leap(x0 - TAKE_OFF, twice=twice)
        if kind == "thorns":
            self.land(x0 - 1, x1 + 1, self.y + depth, stand=False)
            self.thorns(x0, x1, self.y + depth)
        elif kind == "water":
            self.land(x0 - 1, x1 + 1, self.y + depth + 60, stand=False)
            self.water(x0, x1, self.y + 40, depth + 40)
        else:
            self.abyss(x0 - 200, x1 + 200, self.bottom + 60)
        self.x = x1
        self.y -= rise
        return x0, x1

    def pit_shade(self, x0, x1, y, depth):
        from world import LAYERS, sprite
        self.add(self.named("pit_shade"), (x0 + x1) / 2, y + depth / 2, {
            "sprite2d.Sprite": sprite("shade_down", x1 - x0 + 24, depth + 20,
                                      LAYERS["ground"] - 2)})

    def stone(self, width=70, height=48, at=None):
        """A low stone on the ground laid last, to hop over."""
        x = self.x - 200 if at is None else at
        self.mound(x - width / 2 - 14, x + width / 2 + 14, self.y, height, 14)
        self.leap(x - width / 2 - 70, 14 if height < 60 else 30)

    def brambles(self, width=90, lead=260, after=220):
        """Brambles across the way, to jump."""
        self.flat(lead)
        x0, x1 = self.flat(width)
        self.thorns(x0, x1, self.y)
        self.leap(x0 - TAKE_OFF - 14)
        self.flat(after)

    def pods(self, count=1, lead=300, apart=330, after=160, high=200, speed=120):
        """Thorny pods that go up and down across the way: he waits for each to climb."""
        self.mark("pods")
        self.flat(lead)
        for index in range(count):
            x = self.x
            name = f"pod_{self.counts.get('pod', 0)}"
            self.pod(x, self.y - HERO_H - high, self.y - 46, self.rng.random(), speed)
            self.until_x(x - 96)
            self.does(("go", 0), ("until", f"{name}.transform2d.Velocity.y < 0"),
                      ("until", f"{name}.transform2d.Position.y < {self.y - HERO_H - 60:g}"),
                      ("go", 1))
            self.until_x(x + 40)
            self.flat(apart if index < count - 1 else after)

    # -- crates

    def crate_step(self, height=200, push=420, lead=240):
        """A rock too high to climb, and a crate to push against it."""
        x0, _ = self.flat(lead + push + 100)
        self.crate(x0 + lead, self.y)
        wall = self.x
        name = f"crate_{self.counts['crate'] - 1}"
        self.stop(wall + 4, self.y)
        self.stop(x0 + 40, self.y)
        self.does(("until", f"{name}.transform2d.Position.x >= {wall - CRATE_W / 2 - 8:g}",
                   900), ("go", -1), ("wait", 16), ("go", 1), ("wait", 3), ("jump", 30),
                  ("wait", 10), ("until", "ground == 1"), ("wait", 4), ("jump", 30), ("wait", 10),
                  ("until", "ground == 1"))
        self.does(("check", f"y < {self.y - height + 1:g}"))
        self.y -= height

    def crate_bridge(self, push=420, lead=240, width=None):
        """A pit too wide to jump, as deep as a crate: filled, it is crossed."""
        self.mark("crate_bridge")
        width = 2 * CRATE_W - 10 if width is None else width
        x0, x1 = self.flat(lead + push)
        self.crate(x0 + lead, self.y)
        name = f"crate_{self.counts['crate'] - 1}"
        self.stop(x0 + 40, self.y)
        return name, x1, width

    # -- corollas

    def blooms(self, count=1, apart=250, edge=170, rise=0, under=300, kind="thorns"):
        """A gap crossed on corollas, that the spirit's light opens: from the edge, then from each
        for the next."""
        self.mark("blooms")
        self.brink()
        x0 = self.x
        width = 2 * edge + apart * (count - 1)
        places = [(x0 + edge + apart * index, self.y - rise * index) for index in range(count)]
        self.until_x(x0 - 60)
        self.does(("go", 0), ("hold", "shine"))
        for index, (x, y) in enumerate(places):
            name = self.bloom(x, y)
            self.does(("until", f"{name}.rules.Number.value >= 0.98", 300), ("let", "shine"),
                      ("go", 1), ("until", "vx > 235", 60) if index else
                      ("until", f"x > {x0 - 8:g}", 60),
                      ("jump", 32), ("wait", 8))
            # He stops over the corolla, and lights the next from there.
            self.does(("until", f"x > {x - 46:g}", 120), ("go", 0), ("hold", "shine"),
                      ("until", "ground == 1", 120))
        self.does(("go", 1), ("let", "shine"))
        self.does(("until", f"x > {places[-1][0] + 60:g}", 240), ("jump", 32), ("wait", 8),
                  ("until", "ground == 1"))
        self.gap(width, under, kind, rise * (count - 1), jump=False)

    # -- shades

    def shades(self, count=1, lead=380, reach=420, after=260, speed=60):
        """Shades that walk to and fro: he goes through them, the spirit shining."""
        self.mark("shades")
        self.flat(lead)
        x0, x1 = self.flat(reach)
        for index in range(count):
            self.shade(x0, x1, self.y, speed if index % 2 == 0 else -speed,
                       at=x0 + reach * (index + 0.5) / count)
        self.until_x(x0 - 250)
        self.does(("hold", "shine"))
        self.until_x(x1 + 150)
        self.does(("let", "shine"))
        self.flat(after)

    # -- rests

    def rest(self, lead=160, after=160):
        """A lantern flower: the place kept."""
        self.flat(lead)
        self.flower(self.x, self.y)
        self.flat(after)

    def leave(self, length=500, glow=(255, 220, 170)):
        """The way out."""
        from scenes import exit_at
        self.flat(length)
        self.land(self.x, self.width + 200, self.y)
        exit_at(self, self.width - 60, self.y, glow)
        self.does(("exit", 1500))

    def ends(self, length=700, glow=(255, 220, 170)):
        """The last stretch: the level is as wide as what was written."""
        self.width = round(self.x + length)
        self.leave(length - 60, glow)

    # -- water

    def pads(self, count=2, edge=None, apart=None, twice=None, depth=240):
        """Lily pads over dark water: none holds him for long."""
        self.mark("pads")
        self.brink()
        x0 = self.x
        edge = edge or (330 if twice else 190)
        apart = apart or (335 if twice else 212)
        width = edge + apart * (count - 1) + (270 if twice else 160)
        self.leap(x0 - TAKE_OFF, twice=twice)
        for index in range(count):
            x = x0 + edge + apart * index
            self.pad(x, self.y + 34)
            self.leap(x + (18 if twice is None else -24), twice=twice)
        self.gap(width, depth, "water", jump=False)

    def raft(self, span=900, period=640, width=190, phase=0.0, kind="water", depth=240):
        """A trunk that drifts from one bank to the other: he waits for it, and rides it."""
        self.mark("raft")
        self.brink()
        x0, x1 = self.x, self.x + span
        near, far = x0 + 190, x1 - 190
        name = f"mover_{self.counts.get('mover', 0)}"
        top = self.y + (22 if kind == "water" else 0)
        self.mover(near, top, far, top, width, 34, period, phase=phase,
                   atlas="log" if kind == "water" else "slab")
        self.until_x(x0 - 110)
        self.does(("go", 0), ("until", f"{name}.transform2d.Position.x > {near + 60:g}", 900),
                  ("until", f"{name}.transform2d.Position.x < {near + 1:g}", 900), ("go", 1))
        self.until_x(x0 - TAKE_OFF)
        self.does(("jump", 26), ("wait", 8), ("until", f"x > {near - 50:g}", 90), ("go", 0),
                  ("until", "ground == 1", 120),
                  ("until", f"{name}.transform2d.Position.x > {far - 1:g}", 900), ("go", 1))
        self.until_x(far + width / 2 - 24)
        self.does(("jump", 30), ("wait", 8), ("until", "ground == 1", 200))
        self.gap(span, depth, kind, jump=False)

    def spring_up(self, height=250, lead=260):
        """A wall only a mushroom throws him over."""
        self.flat(lead)
        x = self.x - 130
        self.spring(x, self.y)
        self.until_x(x - 120)
        self.does(("jump", 18), ("until", "vy < -900", 120),
                  ("until", "ground == 1", 240))
        self.y -= height

    # -- up and down: ledges he hops between

    def ledge_at(self, x0, x1, y, thick=44):
        self.ledge(x0, x1, y, thick)
        self.stood = (x0, x1, y)

    def hop(self, x0, x1, y, thick=44, kind="rock"):
        """The next ledge, whichever side it is, and the jump to it from the last one: one leap or
        two, as it takes."""
        a0, a1, below = self.stood
        way = 1 if (x0 + x1) > (a0 + a1) else -1
        self.go(way)
        # From the brink, or from far enough not to bump into it.
        edge = min(a1 - TAKE_OFF, x0 - 70) if way > 0 else max(a0 + TAKE_OFF, x1 + 70)
        near, far = (x0 - edge, x1 - edge) if way > 0 else (edge - x1, edge - x0)
        twice = reach.landing(below - y, near + 14, far - 14, 2 if "leap" in self.powers else 1)
        if twice is False:
            raise SystemExit(f"{self.name}: no leap lands on the ledge at {x0:g}, {y:g} from "
                             f"{edge:g}, {below:g}")
        self.leap(edge, 34, twice)
        self.does(("at", y - STAND))
        if kind == "rock":
            self.ledge_at(x0, x1, y, thick)
        elif kind == "crumble":
            self.crumble((x0 + x1) / 2, y, x1 - x0)
            self.stood = (x0, x1, y)

    # -- what opens

    def crystal_gate(self, after=700, lead=420, tag=None, height=230):
        """A crystal, and a gate that stays up a moment after it is lit."""
        self.mark("crystal_gate")
        tag = tag or f"gate_{self.counts.get('gate', 0) + 1}"
        self.flat(lead)
        x = self.x
        name = self.crystal(x, self.y - 130, tag)
        self.until_x(x - 90)
        self.does(("go", 0), ("hold", "shine"), ("until", f"{name}.rules.Number.value >= 0.98"),
                  ("wait", 30), ("let", "shine"), ("go", 1))
        self.flat(after)
        gate = self.gate(self.x, self.y, tag, height=height)
        self.lintel(self.x, self.y, height)
        self.until_x(self.x + 60)
        self.flat(160)
        return name, gate

    def lintel(self, x, y, height, thick=520, half=70):
        """The wall a gate slides up into: no way over."""
        self.rock(x - half, y - height - thick, x + half, y - height + 4)

    def stay_gate(self, after=1500, lead=420, tag=None, height=230, shades=0):
        """A crystal too far from its gate: the spirit is left there, and called back after."""
        self.mark("stay_gate")
        tag = tag or f"gate_{self.counts.get('gate', 0) + 1}"
        self.flat(lead)
        x = self.x
        name = self.crystal(x, self.y - 130, tag)
        self.until_x(x + 10)
        self.does(("go", 0), ("until", "vx < 1"), ("wait", 70), ("tap", "stay"),
                  ("until", f"{name}.rules.Number.value >= 0.98", 240), ("wait", 10), ("go", 1))
        self.flat(after)
        self.gate(self.x, self.y, tag, height=height)
        self.lintel(self.x, self.y, height)
        self.until_x(self.x + 60)
        self.does(("tap", "stay"))
        self.flat(160)
        return name

    def plate_gate(self, push=420, lead=260, after=260, height=230):
        """A plate a crate weighs down, and the gate it holds up."""
        self.mark("plate_gate")
        tag = f"gate_{self.counts.get('gate', 0) + 1}"
        x0, _ = self.flat(lead + push)
        self.crate(x0 + lead, self.y)
        crate = f"crate_{self.counts['crate'] - 1}"
        self.stop(x0 + 40, self.y)
        self.plate(self.x, self.y, tag, 150)
        self.stop(self.x + 130, self.y, 20, 60)
        self.does(("until", f"{crate}.transform2d.Position.x > {self.x - 20:g}", 900))
        # Over the crate, once the slab is up.
        self.does(("go", -1), ("wait", 14), ("go", 0), ("wait", 70), ("go", 1), ("wait", 3),
                  ("jump", 30), ("wait", 10), ("until", "ground == 1"))
        self.flat(after)
        self.gate(self.x, self.y, tag, height=height)
        self.lintel(self.x, self.y, height)
        self.until_x(self.x + 60)
        self.flat(160)

    def presses(self, count=1, lead=300, apart=420, after=220, period=230):
        """Blocks of stone that fall and climb back: he goes under while they are up."""
        self.mark("presses")
        self.flat(lead)
        for index in range(count):
            x = self.x
            name = f"press_{self.counts.get('press', 0)}"
            high, low = self.y - 370, self.y - 110
            self.press(x, high, low, period=period, phase=self.rng.random())
            self.until_x(x - 130)
            self.does(("go", 0), ("until", f"{name}.transform2d.Position.y > {low - 6:g}", 400),
                      ("until", f"{name}.transform2d.Position.y < {high + 60:g}", 400), ("go", 1))
            self.until_x(x + 110)
            self.flat(apart if index < count - 1 else after)

    def lift_up(self, height=420, lead=500, width=200):
        """A slab that climbs while its crystal shines: the spirit stays, he goes up alone, and
        calls it back."""
        self.mark("lift_up")
        tag = f"lift_{self.counts.get('lift', 0) + 1}"
        self.flat(lead)
        crystal = self.crystal(self.x - 120, self.y - 130, tag)
        self.until_x(self.x - 110)
        x = self.x + width / 2 + 4
        self.does(("go", 0), ("until", "vx < 1"), ("wait", 70), ("go", 1))
        # It is lit only once he stands on the slab: the spirit's way back to the crystal is
        # short, its light reaches it from the slab.
        self.land(self.x, self.x + width + 8, self.y + 34, stand=False)
        lift = self.lift(x, self.y, self.y - height, tag, width)
        self.until_x(x - 30)
        self.does(("go", 0), ("until", "vx < 1"), ("wait", 50), ("tap", "stay"),
                  ("until", f"{crystal}.rules.Number.value >= 0.98", 240),
                  ("until", f"{lift}.transform2d.Position.y < {self.y - height + 22:g}", 400),
                  ("go", 1))
        self.x += width + 8
        self.y -= height
        self.flat(60)
        self.until_x(self.x - 10)
        self.does(("tap", "stay"))

    # -- the mountain

    def crumbles(self, count=2, edge=40, width=150, between=130, rise=0, twice=None):
        """Ledges that give way: no stopping."""
        self.mark("crumbles")
        self.brink()
        x0 = self.x
        x = x0 + edge + 90
        self.leap(x0 - TAKE_OFF, twice=twice)
        for index in range(count):
            self.crumble(x + width / 2, self.y - rise * (index + 1), width)
            x += width
            self.leap(x - TAKE_OFF, twice=twice)
            x += between
        self.gap(x - x0, kind="abyss", rise=rise * (count + 1), jump=False)

    def glide(self, width=620, drop=0, kind="abyss", after=0):
        """A void only the veil crosses."""
        self.mark("glide")
        self.brink()
        self.until_x(self.x - TAKE_OFF)
        self.gap(width, kind=kind, rise=-drop, jump=False)
        self.does(("jump", 22), ("wait", 24), ("hold", "jump"), ("wait", 10),
                  ("until", f"x > {self.x + 20:g}", 600), ("let", "jump"),
                  ("until", "ground == 1", 300))

    def wind_up(self, height=520, width=220):
        """A column of rising wind against a wall: the veil open, it carries him over."""
        self.mark("wind_up")
        x0 = self.x
        self.flat(width + 60)
        middle = x0 + 60 + width / 2
        self.updraft(middle, self.y - height - 170, self.y, width)
        self.until_x(middle - 40)
        self.does(("go", 0), ("until", "vx < 1"), ("jump", 14), ("wait", 20), ("hold", "jump"),
                  ("until", f"y < {self.y - height - STAND - 30:g}", 600), ("go", 1),
                  ("until", f"x > {self.x + 40:g}", 400), ("let", "jump"),
                  ("until", "ground == 1", 400))
        self.y -= height

    def winds_over(self, count=2, apart=430, edge=260, width=200, height=560, rise=0):
        """Columns of wind over a void, one after the other."""
        self.brink()
        x0 = self.x
        self.until_x(x0 - TAKE_OFF)
        self.does(("jump", 22), ("wait", 24), ("hold", "jump"))
        for index in range(count):
            x = x0 + edge + apart * index
            self.updraft(x, self.y - height + 160, self.y + 160, width)
            self.until_x(x - 20)
            self.does(("go", 0), ("until", f"y < {self.y - 330:g}", 600), ("go", 1))
        self.gap(2 * edge + apart * (count - 1), kind="abyss", rise=rise, jump=False)
        self.does(("until", f"x > {self.x + 30:g}", 900), ("let", "jump"),
                  ("until", "ground == 1", 400))

    def gusty(self, length=900, push=-190, gaps=1):
        """Wind across the way, on and off: he jumps between two gusts."""
        self.mark("gusty")
        x0 = self.x
        self.flat(260)
        name = f"gust_{self.counts.get('gust', 0)}"
        for index in range(gaps):
            self.flat(530 if index else 260)  # room to be pushed back
            edge = self.x
            self.until_x(edge - 120)
            self.does(("go", 0), ("until", f"{name}.area2d.Area.rate != 0", 400),
                      ("until", f"{name}.area2d.Area.rate == 0", 400), ("go", 1))
            self.gap(150, kind="abyss")
        self.flat(max(200, length - (self.x - x0)))
        self.gusts(x0 + 100, self.x, self.y - 700, self.y + 200, push)
