"""Chapter I, the forest: walk, jump, push; then the spirit learns to shine, which opens corollas and
undoes shades; then the Night comes."""
from path import Path
from scenes import DUST, FIREFLIES, LEAVES
from world import GROUND_Y

FOREST = [("props_forest", 0, 150, 150), ("props_forest", 1, 130, 130),
          ("props_forest", 2, 170, 170), ("props_forest", 3, 120, 120)]
FAR = [("big_forest", 0, 460, 650), ("big_forest", 1, 420, 600), ("big_forest", 2, 380, 540)]
GROUND = {"red": 8, "green": 10, "blue": 12, "top_red": 92, "top_green": 118, "top_blue": 104,
          "lip": 8, "tufts": 12, "tuft_density": 0.75, "pebbles": 0.3}


def look(ambient, tint, sun, **more):
    made = {"ambient": ambient, "tint": tint, "ground": GROUND,
            "sun": {"color": (255, 196, 120), "power": sun, "at": (420, 470),
                    "rays": [(250, 17, 70), (470, 12, 90), (640, 8, 60), (860, 5, 45)]},
            "air": {"fireflies": FIREFLIES, "leaves": LEAVES}}
    made.update(more)
    return made


def dress(level, every=260):
    """What grows along the way, once the land is known."""
    level.scatter(100, level.width - 100, every, FOREST)
    level.scatter(300, level.width - 300, every * 5, FAR)


def forest(name, opening=False):
    """The edge of the wood: walk, jump, push."""
    level = Path(name, 1, 12000, look((92, 100, 132), (255, 246, 232), 1.0), next_scene="hollow",
                 seed=11)
    level.opening = opening
    level.go()
    level.walk(1500)
    level.hint("walk", 560, GROUND_Y - 210)
    level.flat(200)
    level.hint("jump", level.x - 60, GROUND_Y - 260)
    level.gap(120)
    level.walk(700)
    level.flat(300)
    level.stone(at=level.x - 100)
    level.see("stones")
    level.walk(500)
    level.up(80)
    level.flat(360)
    level.up(90)
    level.walk(700)
    level.secret(level.x - 620, level.y - 190)
    level.flat(120)
    level.gap(150)
    level.rest()
    level.crate_step(200, 460, 300)
    level.see("ledge")
    level.walk(600)
    level.slope(-150, 420)
    level.flat(200)
    level.gap(165)
    level.flat(240)
    level.gap(150)
    level.walk(420)
    level.rest()
    level.see("rest")
    level.down(60)
    level.walk(500)
    # A fallen trunk over a wide pit, in three stumps.
    level.flat(160)
    for rise in (40, 40, -60):
        level.gap(150, 260, rise=rise)
        level.flat(110)
    level.gap(150, 260)
    level.walk(900)
    level.slope(120, 400)
    level.brambles(90)
    level.brambles(110)
    level.walk(500)
    level.ends()
    dress(level)
    return level


def hollow():
    """Under the trees: the pods, the crate that fills a pit, and the gift of light."""
    level = Path("hollow", 1, 12000, look((66, 74, 108), (232, 240, 255), 0.55),
                 next_scene="brambles", powers=["shine"], seed=12)
    level.go()
    level.walk(700)
    level.pods(1)
    level.walk(300)
    level.pods(2)
    level.flat(160)
    level.gap(160)
    level.rest()
    level.up(90)
    level.nook()
    level.walk(300)
    # The pit the crate fills.
    crate, edge, width = level.crate_bridge(520, 320, 260)
    level.land(edge - 1, edge + width + 1, level.y + 90, stand=False)
    level.x += width
    level.stop(level.x + 10, level.y + 90, 20, 80)
    level.does(("until", f"{crate}.transform2d.Position.y > {level.y + 40:g}", 900))
    level.leap(edge + 40, 30)
    level.walk(500)
    level.see("bridge")
    level.gap(160)
    level.flat(200)
    level.pods(3, apart=360, speed=140)
    level.rest()
    level.walk(500)
    # The gift: from here on, the spirit can shine.
    level.flat(700)
    level.shrine(level.x - 350, level.y, "shine")
    level.until_x(level.x - 360)
    level.does(("go", 0), ("look", "gift"), ("until", "story.phase.Phase.current == 1", 300),
               ("go", 1))
    level.hint("shine", level.x + 60, level.y - 260)
    level.flat(300)
    level.blooms(1)
    level.see("bloom")
    level.walk(400)
    level.rest()
    level.blooms(2)
    level.walk(600)
    level.ends(glow=(150, 190, 255))
    dress(level)
    return level


def brambles():
    """The brambles: corollas one after the other, and the first shades."""
    level = Path("brambles", 1, 12000, look((56, 66, 104), (222, 234, 255), 0.4),
                 next_scene="nightfall", powers=["shine"], seed=13)
    level.go()
    level.walk(600)
    level.blooms(2)
    level.walk(400)
    level.hint("shine", level.x + 250, level.y - 260)
    level.shades(1)
    level.rest()
    level.see("shade")
    level.up(80)
    level.nook()
    level.blooms(3, rise=40)
    level.walk(500)
    level.shades(2, reach=620)
    level.gap(160)
    level.rest()
    level.brambles(110)
    level.pods(2)
    level.blooms(2, rise=60)
    level.walk(400)
    level.shades(1, reach=300)
    level.rest()
    level.slope(-160, 500)
    level.flat(240)
    level.blooms(4, apart=240)
    level.see("bridge")
    level.walk(700)
    level.ends(glow=(150, 180, 255))
    dress(level)
    return level


def nightfall():
    """The Night rises and swallows the forest behind him."""
    level = Path("nightfall", 1, 12000,
                 look((60, 62, 92), (255, 226, 214), 0.8, wind=(0.5, 0.8)),
                 next_scene="still_water", powers=["shine"], seed=14)
    level.go()
    level.secret(50, GROUND_Y - 60)
    level.walk(1700)
    level.rest()
    level.flat(400)
    rises = level.action()
    level.trigger(level.x - 200, level.y, rises)
    first = level.x - 1750
    level.flat(500)
    level.stone(at=level.x - 100)
    level.walk(400)
    level.gap(150)
    level.flat(300)
    level.stone(at=level.x - 60)
    level.flat(260)
    level.gap(160)
    level.walk(500)
    level.see("chase")
    level.up(80)
    level.flat(300)
    level.gap(160)
    level.flat(300)
    level.brambles(100, 160, 160)
    level.slope(-120, 360)
    level.flat(160)
    level.gap(150)
    level.flat(260)
    level.gap(160)
    level.walk(600)
    level.up(90)
    level.flat(280)
    level.brambles(100, 120, 200)
    level.gap(165)
    level.walk(700)
    last = level.x
    level.ends(glow=(190, 220, 200))
    # It gains on him: a little behind a child who never stops.
    level.night(rises, [(0, -900), (40, first), (100, first + 400), (round(100 + (last - first) / 3.95), last)],
                GROUND_Y - 200)
    dress(level)
    return level


def levels():
    prologue = forest("prologue", opening=True)
    prologue.route = []
    return [prologue, forest("forest"), hollow(), brambles(), nightfall()]
