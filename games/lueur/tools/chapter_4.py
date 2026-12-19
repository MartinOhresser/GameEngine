"""Chapter IV, the mountain: ledges that give way, gusts; the spirit opens into a veil that the wind
carries; the Night climbs after him; and the top."""
from path import Path
from scenes import SNOW
from world import GROUND_Y

PEAK = [("props_peak", 0, 130, 130), ("props_peak", 1, 150, 150), ("props_peak", 2, 110, 110),
        ("props_peak", 3, 140, 140)]
FAR = [("big_peak", 0, 420, 590), ("big_peak", 1, 380, 540), ("big_peak", 2, 400, 560)]
GROUND = {"red": 17, "green": 20, "blue": 27, "top_red": 214, "top_green": 224, "top_blue": 238,
          "lip": 13, "strata": 0.35, "strata_size": 60, "cracks": 0.35, "crack_size": 90}
MIST = ((226, 232, 242, 120), (206, 214, 228, 110), (186, 196, 214, 95))


def look(ambient, tint, sun, color=(255, 236, 214), **more):
    made = {"ambient": ambient, "tint": tint, "ground": GROUND, "mist": MIST,
            "sun": {"color": color, "power": sun, "at": (860, 400), "rays": []},
            "air": {"snow": SNOW}, "lift": (9, 11, 17), "wind": (0.5, 0.7)}
    made.update(more)
    return made


def dress(level, every=330):
    level.scatter(100, level.width - 100, every, PEAK)
    level.scatter(300, level.width - 300, every * 5, FAR)


def spur():
    """The spur: what gives way, and what blows."""
    level = Path("spur", 4, 12000, look((134, 142, 166), (244, 248, 255), 0.5), top=-1600,
                 next_scene="drafts", powers=["shine", "leap", "stay"], seed=41)
    level.go()
    level.walk(800, 16)
    level.crumbles(2)
    level.slope(160, 420)
    level.walk(300, 16)
    level.gap(290, kind="abyss", twice=22)
    level.rest()
    level.gusty(900, -190)
    level.see("gust")
    level.leap(level.x - 80, twice=20)
    level.up(200, jump=False)
    level.walk(500, 16)
    level.crumbles(3, rise=30)
    level.rest()
    level.slope(200, 520)
    level.flat(240)
    level.gusty(1300, -190, gaps=2)
    level.rest()
    level.stay_gate(1300, 420)
    level.nook(270)
    level.crumbles(2, between=240, edge=130, twice=22)
    level.see("crumble")
    level.walk(400, 16)
    level.raft(1000, 640, kind="abyss")
    level.rest()
    level.slope(160, 420)
    level.walk(500, 16)
    level.ends(glow=(230, 238, 255))
    dress(level)
    return level


def drafts():
    """The drafts: the spirit opens into a veil."""
    level = Path("drafts", 4, 12000, look((140, 146, 168), (248, 248, 255), 0.6), top=-2600,
                 next_scene="crest", powers=["shine", "leap", "stay", "veil"], seed=42)
    level.go()
    level.walk(600, 16)
    level.gap(300, kind="abyss", twice=22)
    level.crumbles(2, rise=30)
    level.flat(200)
    level.rest()
    level.flat(700)
    level.shrine(level.x - 350, level.y, "veil")
    level.until_x(level.x - 360)
    level.does(("go", 0), ("look", "gift"), ("until", "story.phase.Phase.current == 1", 300),
               ("go", 1))
    level.hint("veil", level.x - 60, level.y - 280)
    level.glide(520, drop=120)
    level.walk(400, 16)
    level.glide(640, drop=60)
    level.rest()
    level.see("glide")
    level.wind_up(480)
    level.walk(400, 16)
    level.wind_up(560)
    level.secret(level.x - 170, level.y - 190)
    level.see("wind")
    level.rest()
    level.winds_over(2)
    level.walk(400, 16)
    level.glide(700, drop=160)
    level.rest()
    level.winds_over(3)
    level.walk(300, 16)
    level.wind_up(520)
    level.walk(600, 16)
    level.ends(glow=(236, 240, 255))
    dress(level)
    return level


def crest():
    """The crest: all it has learnt."""
    level = Path("crest", 4, 12000, look((126, 130, 160), (250, 244, 255), 0.7,
                                         (255, 220, 214)), top=-2600,
                 next_scene="storm", powers=["shine", "leap", "stay", "veil"], seed=43)
    level.go()
    level.walk(600, 16)
    level.blooms(2, kind="abyss")
    level.glide(620, drop=80)
    level.rest()
    level.lift_up(420)
    level.shades(2, reach=560)
    level.winds_over(2)
    level.rest()
    level.stay_gate(1400, 420)
    level.gap(300, kind="abyss", twice=22)
    level.gusty(900, -190)
    level.rest()
    level.see("crest")
    level.wind_up(520)
    level.nook(270)
    level.blooms(3, kind="abyss", rise=30)
    level.crumbles(3)
    level.rest()
    level.lift_up(400)
    level.glide(680, drop=200)
    level.shades(1)
    level.winds_over(3)
    level.rest()
    level.walk(600, 16)
    level.ends(glow=(255, 226, 226))
    dress(level)
    return level


def storm():
    """The storm: from draft to draft, the Night behind."""
    level = Path("storm", 4, 12000, look((86, 90, 118), (232, 236, 255), 0.35, wind=(0.9, 0.9)),
                 top=-3400, next_scene="summit", powers=["shine", "leap", "stay", "veil"],
                 seed=44)
    level.go()
    level.secret(50, GROUND_Y - 60)
    level.walk(1700, 16)
    level.rest()
    level.flat(400)
    rises = level.action()
    level.trigger(level.x - 200, level.y, rises)
    first = level.x - 1750
    level.gap(300, kind="abyss", twice=22)
    level.slope(140, 360)
    level.flat(200)
    level.glide(560, drop=60)
    level.walk(300, 16)
    level.leap(level.x - 80, twice=20)
    level.up(200, jump=False)
    level.flat(260)
    level.crumbles(3, rise=20)
    level.see("night")
    level.flat(200)
    level.wind_up(460)
    level.flat(240)
    level.glide(620, drop=80)
    level.flat(260)
    level.gap(290, kind="abyss", twice=22)
    level.slope(150, 400)
    level.flat(160)
    level.winds_over(2)
    level.see("storm")
    level.flat(260)
    level.crumbles(2)
    level.flat(200)
    level.wind_up(520)
    level.flat(300)
    level.glide(700, drop=100)
    level.walk(700, 16)
    last = level.x
    level.ends(glow=(255, 226, 214))
    level.night(rises, [(0, -900), (40, first), (100, first + 400), (round(100 + (last - first) / 2.7), last)],
                GROUND_Y - 1300, height=4600)
    dress(level)
    return level


def summit():
    """The top: the last steps, at dawn."""
    level = Path("summit", 4, 6000, look((166, 154, 170), (255, 240, 240), 1.2, (255, 190, 170),
                                         wind=(0.2, 0.3), stars=0.5), top=-1400,
                 next_scene="ending", powers=["shine", "leap", "stay", "veil"], seed=45)
    level.go()
    level.walk(900, 16)
    level.slope(200, 520)
    level.walk(500, 16)
    level.blooms(1, kind="abyss")
    level.nook(270)
    level.glide(560, drop=40)
    level.rest()
    level.see("dawn")
    level.slope(240, 620)
    level.walk(500, 16)
    level.slope(240, 700)
    level.walk(1400, 10)
    level.ends(900, glow=(255, 214, 196))
    dress(level, 420)
    return level


def levels():
    return [spur(), drafts(), crest(), storm(), summit()]
