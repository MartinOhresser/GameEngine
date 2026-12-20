"""Chapter III, the ruins: plates and stones, crystals that open doors, the spirit left behind to
hold them; then the dark, alone; then the way back up to the day."""
from path import Path
from scenes import DUST, exit_at
from world import GROUND_Y

RUINS = [("props_ruins", 0, 130, 160), ("props_ruins", 1, 120, 150),
         ("props_ruins", 2, 140, 175), ("props_ruins", 3, 130, 160)]
FAR = [("big_ruins", 0, 420, 590), ("big_ruins", 1, 420, 590), ("big_ruins", 2, 380, 540),
       ("big_ruins", 3, 420, 590)]
GROUND = {"red": 11, "green": 10, "blue": 16, "top_red": 116, "top_green": 104, "top_blue": 142,
          "lip": 8, "cracks": 0.5, "crack_size": 80, "strata": 0.3, "strata_size": 52,
          "pebbles": 0.35}
MIST = ((196, 178, 214, 105), (166, 152, 190, 95), (126, 116, 152, 75))


def look(ambient, tint, sun, **more):
    made = {"ambient": ambient, "tint": tint, "ground": GROUND, "mist": MIST,
            "sun": {"color": (255, 214, 140), "power": sun, "at": (560, 150),
                    "rays": [(180, 12, 80), (420, 9, 120), (700, 10, 100), (980, 12, 70)]},
            "air": {"dust": DUST}, "lift": (8, 5, 14)}
    made.update(more)
    if not sun:
        del made["sun"]
    return made


def dress(level, every=300):
    level.scatter(100, level.width - 100, every, RUINS)
    level.scatter(300, level.width - 300, every * 3, FAR)


def threshold():
    """The threshold: weights, and stones that fall."""
    level = Path("threshold", 3, 12000, look((96, 86, 118), (250, 238, 255), 0.9), top=-700,
                 next_scene="watchers", powers=["shine", "leap"], seed=31)
    level.go()
    level.walk(900, 10)
    level.gap(290, kind="thorns", twice=22)
    level.flat(300)
    level.presses(1)
    level.plate_gate()
    level.rest()
    level.see("gate")
    level.walk(400, 10)
    level.presses(2)
    level.leap(level.x - 80, twice=20)
    level.up(200, jump=False)
    level.nook(270)
    level.crystal_gate(620)
    level.rest()
    level.gap(300, kind="thorns", twice=22)
    level.flat(260)
    level.raft(900, 620, kind="thorns")
    level.shades(2, reach=560)
    level.plate_gate(520)
    level.rest()
    level.down(140)
    level.presses(3, apart=380, period=210)
    level.see("presses")
    level.blooms(2)
    level.walk(600, 10)
    level.ends(glow=(255, 226, 170))
    dress(level)
    return level


def watchers():
    """The watchers: the spirit learns to stay."""
    level = Path("watchers", 3, 12000, look((80, 74, 108), (244, 234, 255), 0.7), top=-900,
                 next_scene="nave", powers=["shine", "leap", "stay"], seed=32)
    level.go()
    level.walk(700, 10)
    level.crystal_gate(640)
    level.presses(1)
    level.rest()
    level.flat(700)
    level.shrine(level.x - 350, level.y, "stay")
    level.until_x(level.x - 360)
    level.does(("go", 0), ("look", "gift"), ("until", "story.phase.Phase.current == 1", 300),
               ("go", 1))
    level.hint("stay", level.x + 320, level.y - 300)
    level.stay_gate(1400, 420)
    level.see("gate")
    level.walk(400, 10)
    level.rest()
    level.stay_gate(1300, 420)
    level.gap(300, kind="thorns", twice=22)
    level.rest()
    level.lift_up(420)
    level.see("lift")
    level.nook(270)
    level.shades(2, reach=560)
    level.rest()
    level.down(200)
    level.walk(300, 10)
    level.down(180)
    level.stay_gate(1500, 420)
    level.walk(500, 10)
    level.ends(glow=(255, 226, 170))
    dress(level)
    return level


def nave():
    """The nave: the spirit in the right place, at the right time."""
    level = Path("nave", 3, 12000, look((70, 64, 100), (244, 232, 255), 0.8), top=-1500,
                 next_scene="without_her", powers=["shine", "leap", "stay"], seed=33)
    level.go()
    level.walk(600, 10)
    level.lift_up(380)
    level.nook(270)
    level.blooms(3, rise=30)
    level.rest()
    level.stay_gate(1300, 420)
    level.presses(2)
    level.rest()
    level.lift_up(460)
    level.see("lift")
    level.gap(300, kind="thorns", twice=22)
    level.flat(240)
    level.shades(2, reach=600)
    level.rest()
    level.plate_gate(460)
    level.down(200)
    level.walk(300, 10)
    level.down(200)
    level.raft(1000, 660, kind="thorns")
    level.rest()
    level.stay_gate(1600, 420)
    level.see("gate")
    level.blooms(2)
    level.lift_up(400)
    level.walk(600, 10)
    level.ends(glow=(120, 110, 160))
    dress(level)
    return level


def without_her():
    """Without her: the dark, alone, from one firefly to the next."""
    level = Path("without_her", 3, 12000,
                 look((9, 9, 15), (222, 224, 255), 0.0, alone=True, own_light=0.7,
                      foreground=False, mist=((60, 56, 84, 60), (50, 46, 72, 60),
                                              (40, 38, 60, 60)),
                      air={}), next_scene="well", powers=["leap"], seed=34, top=-400)
    level.go()

    def firefly(x, y, radius=330, power=0.85):
        level.lamp(x, y, radius, (206, 236, 150), power, flicker=0.35, flicker_speed=1.6)
        level.add(level.named("firefly"), x, y, {"particles2d.Emitter": {
            "rate": 5, "lifetime": 4, "lifetime_spread": 1.5, "speed": 10, "speed_spread": 8,
            "wander": 34, "area_width": 90, "area_height": 70, "size": 15, "end_size": 9,
            "red": 214, "green": 255, "blue": 150, "alpha": 240, "unlit": True, "layer": 13,
            "max": 30}})
    level.secret(50, GROUND_Y - 60)
    level.walk(700, 10)
    firefly(760, GROUND_Y - 170)
    level.flat(100)
    firefly(level.x - 20, level.y - 200)
    level.gap(160, kind="abyss")
    level.flat(300)
    firefly(level.x, level.y - 200, 380)
    level.gap(280, kind="abyss", twice=22)
    level.walk(500, 10)
    firefly(level.x - 250, level.y - 180, 260)
    level.rest()
    level.see("dark")
    firefly(level.x + 200, level.y - 220, 420)
    level.crumbles(2)
    level.flat(300)
    firefly(level.x + 260, level.y - 240, 420)
    level.presses(1)
    level.walk(600, 10)
    firefly(level.x - 320, level.y - 170, 240)
    firefly(level.x + 130, level.y - 220, 380)
    level.gap(290, kind="abyss", twice=22)
    level.rest()
    level.brambles(110)
    firefly(level.x - 280, level.y - 180, 320)
    level.leap(level.x - 80, twice=20)
    level.up(190, jump=False)
    firefly(level.x + 60, level.y - 200, 300)
    level.flat(500)
    firefly(level.x + 350, level.y - 240, 460)
    level.crumbles(3, rise=30)
    level.walk(500, 10)
    level.rest()
    level.see("crumble")
    firefly(level.x + 400, level.y - 230, 400)
    level.raft(900, 640, kind="abyss")
    level.flat(260)
    firefly(level.x + 320, level.y - 230, 420)
    level.presses(2)
    level.down(150)
    level.walk(600, 10)
    firefly(level.x - 300, level.y - 180, 260)
    level.rest()
    level.gap(300, kind="abyss", twice=22)
    firefly(level.x - 150, level.y - 220, 340)
    level.flat(300)
    level.gap(300, kind="abyss", twice=22, rise=60)
    firefly(level.x - 150, level.y - 220, 340)
    level.walk(800, 10)
    level.ends(900, glow=(150, 205, 255))
    # She is there, at the end.
    level.prop("spirit", level.width - 200, level.y - 100, 88, 88, 11, unlit=True)
    level.lamp(level.width - 200, level.y - 144, 620, (190, 222, 255), 1.0)
    dress(level, 520)
    return level


def well():
    """The well: up, from slab to slab, to the day."""
    floor, right = GROUND_Y, 2100
    level = Path("well", 3, 2700, look((84, 78, 108), (250, 240, 255), 1.1, foreground=False),
                 top=-4200, next_scene="spur", powers=["shine", "leap", "stay"], seed=35,
                 rise=0.4)
    level.go()
    level.land(-100, right + 700, floor)
    level.surfaces.append((0, right, floor, "land"))
    level.rock(right, level.top - 300, right + 700, floor + 100)
    level.flower(600, floor)
    level.secret(right - 60, floor - 60)
    level.stood = (0, 1000, floor)
    y = floor
    # First turn: plain steps, then a stone press on the way back.
    for x0, x1, rise, kind in [
            (1010, 1190, 120, "rock"), (1330, 1510, 170, "rock"), (1660, right + 10, 180, "rock"),
            (1250, 1480, 150, "rock"), (900, 1100, 170, "crumble"), (540, 760, 170, "rock"),
            (-100, 380, 150, "rock")]:
        y -= rise
        level.hop(x0, x1, y, kind=kind)
    level.flower(150, y)
    level.see("climb")
    for x0, x1, rise, kind in [
            (560, 760, 160, "rock"), (900, 1080, 170, "crumble"), (1220, 1400, 170, "crumble"),
            (1560, right + 10, 160, "rock"), (1180, 1380, 170, "rock"), (800, 1010, 170, "rock"),
            (-100, 560, 150, "rock")]:
        y -= rise
        level.hop(x0, x1, y, kind=kind)
    level.flower(150, y)
    # Corollas on the wall, that the spirit must open from below.
    for x0, x1, rise, kind in [
            (700, 900, 170, "rock"), (1040, 1200, 170, "crumble"), (1340, 1500, 170, "crumble"),
            (1640, right + 10, 170, "rock"), (1220, 1460, 170, "rock"), (860, 1040, 170, "crumble"),
            (500, 700, 170, "crumble"), (-100, 340, 150, "rock")]:
        y -= rise
        level.hop(x0, x1, y, kind=kind)
        if x0 == 1640:
            level.see("high")
    level.flower(150, y)
    for x0, x1, rise, kind in [(500, 720, 160, "rock"), (900, 1100, 160, "rock"),
                               (1280, 1480, 160, "rock"), (1640, right + 10, 160, "rock")]:
        y -= rise
        level.hop(x0, x1, y, kind=kind)
    level.carve(right - 10, y - 900, right + 900, y)
    level.width = right + 600
    level.does(("go", 1))
    exit_at(level, level.width - 60, y, (255, 236, 200))
    level.does(("exit", 1500))
    level.lamp(1000, y - 100, 1300, (255, 226, 170), 0.7)
    level.lamp(1000, y + 1300, 900, (200, 180, 240), 0.35)
    return level


def levels():
    return [threshold(), watchers(), nave(), without_her(), well()]
