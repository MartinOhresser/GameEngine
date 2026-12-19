"""Chapter II, the marsh: dark water, lily pads that go under, drifting trunks; the spirit learns to
lift him a second time in the air; then the water rises."""
from path import Path
from scenes import FIREFLIES, SPORES, exit_at
from world import GROUND_Y, LAYERS, sprite, track

MARSH = [("props_marsh", 0, 130, 130), ("props_marsh", 1, 150, 150),
         ("props_marsh", 2, 120, 120), ("props_marsh", 3, 160, 160)]
FAR = [("big_marsh", 0, 460, 650), ("big_marsh", 1, 420, 600), ("big_marsh", 2, 380, 540)]
GROUND = {"red": 6, "green": 11, "blue": 11, "top_red": 78, "top_green": 124, "top_blue": 92,
          "lip": 8, "tufts": 16, "tuft_density": 0.85, "pebbles": 0.1}
MIST = ((170, 214, 190, 120), (150, 196, 178, 120), (110, 158, 148, 95))


def look(ambient, tint, moon, **more):
    made = {"ambient": ambient, "tint": tint, "ground": GROUND, "mist": MIST,
            "sun": {"color": (190, 236, 206), "power": moon, "at": (880, 190), "size": 620,
                    "disc": 104, "rays": [(700, -14, 40), (960, -4, 45)]},
            "air": {"fireflies": FIREFLIES, "spores": SPORES}, "lift": (2, 8, 9)}
    made.update(more)
    return made


def dress(level, every=230):
    level.scatter(100, level.width - 100, every, MARSH)
    level.scatter(300, level.width - 300, every * 6, FAR)


def still_water():
    """The still waters: what floats, and for how long."""
    level = Path("still_water", 2, 12000, look((74, 104, 100), (226, 255, 238), 0.9),
                 next_scene="reeds", powers=["shine"], seed=21)
    level.go()
    level.walk(900)
    level.gap(160, kind="water")
    level.walk(500)
    level.pads(1)
    level.flat(400)
    level.pads(2)
    level.rest()
    level.see("pads")
    level.walk(500, 14)
    level.raft(820)
    level.walk(400, 14)
    level.up(70)
    level.nook()
    level.pads(3)
    level.rest()
    level.flat(160)
    level.blooms(1, kind="water", under=200)
    level.walk(400, 14)
    level.raft(1100, 760, phase=0.4)
    level.see("raft")
    level.flat(260)
    level.gap(165, kind="water")
    level.rest()
    level.walk(300, 14)
    level.pads(4)
    level.walk(600, 14)
    level.shades(1)
    level.ends(glow=(170, 240, 200))
    dress(level)
    return level


def reeds():
    """The reeds: mushrooms that throw him up, and the second leap."""
    level = Path("reeds", 2, 12000, look((66, 100, 100), (222, 255, 240), 0.8), top=-900,
                 next_scene="wisps", powers=["shine", "leap"], seed=22)
    level.go()
    level.walk(700, 14)
    level.spring_up(240)
    level.see("spring")
    level.walk(500, 14)
    level.pads(2)
    level.flat(200)
    level.spring_up(230)
    level.rest()
    level.flat(700)
    level.shrine(level.x - 350, level.y, "leap")
    level.until_x(level.x - 360)
    level.does(("go", 0), ("look", "gift"), ("until", "story.phase.Phase.current == 1", 300),
               ("go", 1))
    level.hint("leap", level.x - 40, level.y - 260)
    level.gap(290, kind="water", twice=22)
    level.walk(400, 14)
    level.leap(level.x - 80, twice=20)
    level.up(200, jump=False)
    level.walk(400, 14)
    level.rest()
    level.gap(300, kind="water", twice=22)
    level.flat(300)
    level.gap(290, kind="water", twice=22)
    level.nook(270)
    level.down(150)
    level.walk(500, 14)
    level.pads(2, twice=22)
    level.see("pads")
    level.rest()
    level.down(120)
    level.walk(400, 14)
    level.spring_up(260)
    level.flat(240)
    level.gap(300, kind="water", twice=22, rise=100)
    level.down(200)
    level.walk(700, 14)
    level.ends(glow=(170, 240, 200))
    dress(level)
    return level


def wisps():
    """The wisps: shine and leap together, over the water."""
    level = Path("wisps", 2, 12000, look((54, 88, 94), (214, 250, 244), 0.6), top=-900,
                 next_scene="flood", powers=["shine", "leap"], seed=23)
    level.go()
    level.walk(600, 14)
    level.blooms(2, kind="water", under=200)
    level.shades(1, lead=340, reach=360)
    level.gap(300, kind="water", twice=22)
    level.rest()
    level.shades(2, reach=560)
    level.blooms(3, kind="water", under=200, rise=40)
    level.see("bloom")
    level.walk(400, 14)
    level.rest()
    level.raft(1000, 700)
    level.flat(200)
    level.leap(level.x - 80, twice=20)
    level.up(190, jump=False)
    level.shades(2, lead=360, reach=420)
    level.pads(3, twice=22)
    level.rest()
    level.down(140)
    level.nook(270)
    level.blooms(4, kind="water", under=200)
    level.flat(260)
    level.gap(300, kind="water", twice=22)
    level.shades(2, reach=640)
    level.rest()
    level.raft(900, 600, phase=0.5)
    level.walk(600, 14)
    level.ends(glow=(170, 240, 200))
    dress(level)
    return level


def flood():
    """The flood: a gorge, an old mill, and the water that climbs."""
    floor, width = GROUND_Y, 3000
    level = Path("flood", 2, width, look((60, 92, 96), (220, 250, 240), 0.8, foreground=False),
                 top=-3700, next_scene="threshold", powers=["shine", "leap"], seed=24, rise=0.4)
    level.go()
    # The gorge: walls both sides, ledges from one to the other.
    left, right = 500, 2500
    level.land(-100, 1500, floor)
    level.land(1500, right + 700, floor + 60)
    rises = level.action()
    level.trigger(1300, floor, rises)
    level.surfaces.append((0, 1500, floor, "land"))
    level.rock(right, level.top - 300, right + 700, floor + 100)
    level.rock(-100, level.top - 300, left - 200, floor - 900)
    level.stood = (0, 1500, floor)
    level.secret(60, floor - 60)
    level.flower(700, floor)
    level.hop(1620, 1800, floor - 90)
    level.hop(1920, 2080, floor - 190)
    level.hop(2220, right + 10, floor - 300)
    y = floor - 300
    way = -1
    spans = {-1: [(1900, 2080), (1540, 1740), (1180, 1380), (820, 1020), (left - 210, 660)],
             1: [(820, 1000), (1160, 1360), (1520, 1720), (1880, 2060), (2220, right + 10)]}
    crossing = 0
    while y > level.top + 800:
        for index, (x0, x1) in enumerate(spans[way]):
            y -= 130 + 10 * ((index + crossing) % 3)
            level.hop(x0, x1, y)
            if index == 2 and crossing in (0, 2):
                level.see("climb")
        if crossing in (1, 3):
            level.flower((spans[way][-1][0] + spans[way][-1][1]) / 2, y)
        way = -way
        crossing += 1
    # Out of the gorge, over its left or right brim.
    level.carve(*((right - 10, y - 900, right + 900, y) if way < 0 else
                  (-200, y - 900, left, y)))
    level.width = width = right + 600
    if way > 0:
        for index, (x0, x1) in enumerate(spans[1]):
            y -= 60
            level.hop(x0, x1, y)
        level.carve(right - 10, y - 900, right + 900, y)
    level.does(("go", 1))
    exit_at(level, width - 60, y, (190, 230, 255))
    level.does(("exit", 1500))
    climbed = floor - y
    # The water: behind him, always.
    level.water(-100, right + 700, floor + 130, 1400, rising=(rises, [
        (0, floor + 130), (120, floor + 60), (120 + round(climbed / 0.78), y + 60)]))
    # The old mill, its wheel still turning.
    level.prop("mill", 1500, floor - 1180, 640, 640, LAYERS["back"] - 2)
    level.add("wheel", 1150, floor - 1330, {
        "sprite2d.Sprite": sprite("wheel", 512, 512, LAYERS["back"] - 1),
        **track("transform2d.Rotation.angle", [(0, 0), (1500, 360)], loop=True, smooth=False,
                started=True),
        "transform2d.Rotation": {"angle": 0}})
    level.lamp(1500, floor - 1500, 900, (170, 220, 210), 0.4)
    level.lamp(1500, floor - 2900, 900, (190, 230, 230), 0.6)
    return level


def levels():
    return [still_water(), reeds(), wisps(), flood()]
