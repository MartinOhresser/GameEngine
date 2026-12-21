#!/usr/bin/env python3
"""Rebuilds every file of rallumer_la_nuit: the sky went out, and you light it again, star by star,
up to a hundred billion.

    python3 games/rallumer_la_nuit/tools/make_assets.py [--no-art] [--no-sounds]

The night never ends: the sky turns, the stars come to the flame even when it is left alone, and
the dust they leave is spent at any time on the map of the sky, over the night that goes on.
Every number that balances the game is in this first part. tools/balance.py plays the whole game
with them.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(HERE, "..")
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "..", "tools")]
from gamekit import Kit, Theme, active, fonts, shown, sounds  # noqa: E402
import shapes  # noqa: E402

GOAL = 100_000_000_000

# --- the night -------------------------------------------------------------------------------------
DRIFT = 14             # how fast the sky turns, units a second
FLAME = {"reach": 36, "heat": 9}
CELL, CHANCE = 48, 0.4   # the sleeping stars: one square of the sky, how often it holds one
AGAIN = 5              # seconds before another star shows behind one that was lit
# What a kind of star needs to light up (heat), how many stars it is worth, how far and how hard it
# heats the others as it lights up, how big it is, how often it comes.
KINDS = {
    "star": {"needs": 1.0, "worth": 1, "chain": 50, "blaze": 0.55, "size": 60, "often": 100},
    "gold": {"needs": 4.0, "worth": 8, "chain": 72, "blaze": 1.3, "size": 80, "often": 7},
    "giant": {"needs": 16.0, "worth": 70, "chain": 150, "blaze": 4.0, "size": 120, "often": 0},
    "galaxy": {"needs": 60.0, "worth": 900, "chain": 210, "blaze": 12.0, "size": 130, "often": 0},
}
WISPS = 5              # at most, around the flame
LANTERN_EVERY = 300    # ticks between two lanterns, for each of the two that let them out, at the first level
SPARK_EVERY = 90       # ticks between two throws of sparks, at the first level
BREATH_EVERY = 1200    # ticks between two great breaths of the flame

# --- what the dust buys --------------------------------------------------------------------------
# Prices follow a curve: FIRST stars the first day, PACE times more the next, and always STEEPER. An
# upgrade is set on it by its day; a level costs SHARE of what the curve says. (Played, a day of the
# curve is two or three nights: tools/balance.py.)
FIRST, PACE, STEEPER, SHARE = 60, 2.2, 1.015, 0.25
# key: (constellation, stat, what one level gives, the day of its first level, how many days
# between two levels, levels, name, what it does)
# In a constellation, each star opens the next one (shapes.LINKS).
UPGRADES = {
    "reach": ("fox", "reach", {"share": 0.2}, 0, 3.2, 7, ("Grande flamme", "Wide flame"),
              ("La flamme est plus large.", "The flame is wider.")),
    "heat": ("fox", "heat", {"share": 0.5}, 1, 3.6, 6, ("Flamme vive", "Keen flame"),
             ("Les étoiles s'allument plus vite.", "Stars light up sooner.")),
    "sparks": ("fox", "sparks", {"add": 1}, 1.5, 4, 6, ("Étincelles", "Sparks"),
               ("La flamme lance une étincelle de plus, toute seule.", "The flame throws one more spark, by itself.")),
    "wisps": ("fox", "wisps", {"add": 1}, 6, 4, WISPS, ("Feux follets", "Will-o'-wisps"),
              ("Un petit feu de plus tourne autour de la flamme.", "One more small fire circles the flame.")),
    "wisp_heat": ("fox", "wisp_heat", {"share": 0.6}, 9, 4, 4, ("Feux ardents", "Burning wisps"),
                  ("Les feux follets chauffent plus fort.", "The wisps burn hotter.")),
    "spark_pace": ("fox", "spark_pace", {"share": 0.5}, 12, 4, 4, ("Feu vif", "Quick fire"),
                   ("Les étincelles jaillissent plus souvent.", "Sparks fly more often.")),

    "chain": ("sower", "chain", {"share": 0.16}, 1, 3, 7, ("Grande traînée", "Long trail"),
              ("Une étoile qui s'allume réveille de plus loin.", "A star that lights up wakes others further away.")),
    "blaze": ("sower", "blaze", {"share": 0.45}, 2, 3.2, 6, ("Souffle chaud", "Warm breath"),
              ("Elle réchauffe davantage ses voisines.", "It warms its neighbours more.")),
    "density": ("sower", "density", {"share": 0.2}, 3, 4, 6, ("Semailles", "Sowing"),
                ("Le ciel porte plus d'étoiles endormies.", "The sky holds more sleeping stars.")),
    "gold": ("sower", "gold", {"share": 1.0}, 3.5, 3, 5, ("Grains d'or", "Golden grain"),
             ("Les étoiles d'or sont plus fréquentes.", "Golden stars come more often.")),
    "giant": ("sower", "giant", {"add": 1.2}, 7.5, 3.2, 5, ("Géantes rouges", "Red giants"),
              ("Des géantes : dures à rallumer, elles embrasent tout.",
               "Giants: hard to light, they set everything ablaze.")),
    "speed": ("sower", "speed", {"share": 0.4}, 8, 4.2, 4, ("Ciel qui tourne", "Turning sky"),
              ("Le ciel tourne plus vite, de nouvelles étoiles arrivent plus tôt.",
               "The sky turns faster, new stars come sooner.")),

    "lanterns": ("lantern", "lanterns", {"add": 1}, 2.5, 3.2, 8, ("Lanternes", "Lanterns"),
                 ("Des lanternes montent du lac, de plus en plus.", "Lanterns rise from the lake, more and more.")),
    "lantern_reach": ("lantern", "lantern_reach", {"share": 0.22}, 6, 4, 5, ("Papier fin", "Thin paper"),
                      ("Les lanternes éclairent plus loin.", "Lanterns shine further.")),
    "lantern_heat": ("lantern", "lantern_heat", {"share": 0.6}, 7, 3.6, 6, ("Bonne cire", "Good wax"),
                     ("Les lanternes chauffent plus fort.", "Lanterns burn hotter.")),
    "comets": ("lantern", "comets", {"add": 1}, 12, 4, 4, ("Comète", "Comet"),
               ("Une comète de plus traverse le ciel.", "One more comet crosses the sky.")),
    "comet_reach": ("lantern", "comet_reach", {"share": 0.3}, 15, 3.5, 4, ("Longue chevelure", "Long tail"),
                    ("Les comètes embrasent plus large.", "Comets burn a wider path.")),
    "nova": ("lantern", "nova", {"add": 95}, 8, 4, 5, ("Grand souffle", "Great breath"),
             ("Toutes les vingt secondes, la flamme éclate, plus large à chaque niveau.",
              "Every twenty seconds the flame bursts, wider at each level.")),

    "depth": ("whale", "worth", {"times": 2}, 1.5, 2.6, 7, ("Regard lointain", "Far sight"),
              ("Chaque étoile en rallume une autre derrière elle : x2.", "Each star lights another behind it: x2.")),
    "gold_worth": ("whale", "gold_worth", {"times": 2}, 5, 3.2, 5, ("Or pur", "Pure gold"),
                   ("Les étoiles d'or valent le double.", "Golden stars are worth double.")),
    "abyss": ("whale", "worth", {"times": 3}, 7, 3, 5, ("Profondeurs", "Depths"),
              ("Le regard plonge plus loin : x3.", "The eye reaches deeper: x3.")),
    "giant_worth": ("whale", "giant_worth", {"times": 2}, 10, 3.4, 5, ("Cœur de géante", "Giant heart"),
                    ("Les géantes et les galaxies valent le double.", "Giants and galaxies are worth double.")),
    "galaxy": ("whale", "galaxy", {"add": 0.6}, 14, 3, 4, ("Galaxies", "Galaxies"),
               ("Des galaxies entières dorment là-haut.", "Whole galaxies sleep up there.")),
    "infinite": ("whale", "worth", {"times": 5}, 16, 3.4, 3, ("Infini", "Infinity"),
                 ("Il y a toujours quelque chose derrière : x5.", "There is always something behind: x5.")),
}


def rounded(price):
    """Two digits that count: 1 234 is 1 200."""
    unit = 10 ** max(0, math.floor(math.log10(price)) - 1)
    return max(5, round(price / unit) * unit)


def price_of(key):
    """The price of the first level, how much dearer each next one is, and what prices are rounded to."""
    start, gap, levels = UPGRADES[key][3:6]

    def curve(day):
        return SHARE * FIRST * PACE ** day * STEEPER ** (day * day)

    price, steps = rounded(curve(start)), max(1, levels - 1)
    return price, round((curve(start + gap * steps) / price) ** (1 / steps), 2), max(1, 10 ** (math.floor(math.log10(price)) - 1))


# What else a level gives (another stat).
ALSO = {
    "speed": [("again", {"share": 0.4})],
    "lanterns": [("lantern_pace", {"share": 0.75})],
    "nova": [("nova_wide", {"add": 95 * 2.3})],
    # What a star is worth, a golden one and a giant are too.
    "depth": [("gold_worth", {"times": 2}), ("giant_worth", {"times": 2})],
    "abyss": [("gold_worth", {"times": 3}), ("giant_worth", {"times": 3})],
    "infinite": [("gold_worth", {"times": 5}), ("giant_worth", {"times": 5})],
}
# What a whole constellation gives.
POWERS = {
    "fox": ("Le Renard", "The Fox", [("reach", {"share": 0.5}), ("heat", {"share": 1.0})],
            ("Le Renard veille : flamme plus large et plus vive.", "The Fox watches: a wider, keener flame.")),
    "sower": ("Le Semeur", "The Sower", [("chain", {"share": 0.35})],
              ("Le Semeur passe : le feu court de plus loin en plus loin.", "The Sower walks: fire runs further and further.")),
    "lantern": ("La Lanterne", "The Lantern", [("lantern_pace", {"share": 3.0}), ("lantern_heat", {"share": 1.0})],
                ("La Lanterne brille : plus de lanternes, et plus chaudes.", "The Lantern shines: more lanterns, and hotter.")),
    "whale": ("La Baleine", "The Whale", [("worth", {"times": 3}), ("gold_worth", {"times": 3}), ("giant_worth", {"times": 3})],
              ("La Baleine chante : tout compte triple.", "The Whale sings: everything counts three times.")),
}
OF = {name: [key for key, spec in UPGRADES.items() if spec[0] == name] for name in POWERS}

WIDTH, HEIGHT = 1280, 720
CREAM, GOLD, PALE = (255, 240, 212), (255, 206, 120), (190, 200, 224)
THEME = Theme(
    screen=(WIDTH, HEIGHT), font="font", title_font="title", title_colour=CREAM, title_size=84,
    heading_size=46, style="line", row_style="line", text=(232, 234, 242), fill=(14, 22, 44, 200),
    focus_fill=(34, 48, 86, 230), edge=(150, 170, 214, 120), focus_edge=(255, 220, 150, 255),
    accent=GOLD, badge="spark", shade=(3, 6, 16, 190), button=(320, 54), button_gap=6,
    title_at=(0.5, 0.26), menu_at=(0.5, 0.70), fade_colour=(2, 4, 10), fade=26)
KEPT = ["stars", "dust", "seconds", *UPGRADES]
WORDS = {"fr": {}, "en": {}}
NONE = 4294967295

# Things of the world, from the farthest to the nearest.
SKY, DUST, MILKY, SLEEPING, LIT, WAVE = -100, -96, -94, -60, -58, -50
LAKE, LANTERN, FAR, MIST, FIRE, NEAR = -44, -42, -38, -30, -10, 10
HORIZON = shapes.HORIZON - HEIGHT / 2
TIP = (shapes.TIP[0] - shapes.WIDE / 2, shapes.TIP[1] - HEIGHT / 2)


# --- small parts --------------------------------------------------------------------------------------

def say(key, french, english):
    """Adds a text of the game and gives its key."""
    WORDS["fr"][key], WORDS["en"][key] = french, english
    return key


def named(name, *parts):
    made = {}
    for part in parts:
        if set(made) & set(part):
            raise ValueError(f"{name} has {set(made) & set(part)} twice")
        made.update(part)
    return {"name": name, "components": made}


def at(x, y):
    return {"transform2d.Position": {"x": x, "y": y}}


def tag(name):
    return {"tag.Tag": {"tag": name}}


def rgb(colour):
    return dict(zip(("red", "green", "blue"), colour))


def cell(name):
    return shapes.CELLS.index(name)


def picture(atlas, width, height, layer, **more):
    return {"sprite2d.Sprite": {"atlas": atlas, "width": width, "height": height, "layer": layer, **more}}


def light(name, size, layer, alpha=255, colour=(255, 255, 255), **more):
    """One of the lights of the stars atlas: it adds to what is behind."""
    return picture("stars", size, size, layer, frame=cell(name), additive=True, alpha=alpha,
                   **rgb(colour), **more)


def still():
    """Stays put on the screen while the sky goes by."""
    return {"sprite2d.Parallax": {"x": 0, "y": 0}}


def copies(source, target, from_=None, onto=None, **more):
    made = {"source": source, "target": target, "copy": True, **more}
    made.update({k: v for k, v in (("from", from_), ("onto", onto)) if v})
    return {"bind.Bind": made}


def follows(source, target, low, high, out_low, out_high, from_=None, onto=None, **more):
    made = {"source": source, "target": target, "low": low, "high": high, "out_low": out_low,
            "out_high": out_high, **more}
    made.update({k: v for k, v in (("from", from_), ("onto", onto)) if v})
    return {"bind.Bind": made}


def value(field, base, stat=None, **more):
    """A number worked out from what was bought."""
    return {"stats.Value": {"field": field, "base": base, **({"stat": stat} if stat else {}), **more}}


def dims(dark, bright):
    """Its light, under a dark sky and under a full one."""
    return follows("rules.Number.value", "sprite2d.Sprite.alpha", 0.35, 0.95, dark, bright, "bright")


def heats(reach, rate):
    """Warms the sleeping stars around."""
    return {"area2d.Area": {"radius": reach, "layers": ["star"], "field": "beam2d.Heat.amount",
                            "rate": rate, "max": 1000000}}


def prefab(*parts, more=()):
    made = {}
    for part in parts:
        made.update(part)
    return {"components": made, **({"parts": [{"components": part} for part in more]} if more else {})}


OWNED = {"on_owner": True}


# --- the stars ------------------------------------------------------------------------------------------

TINTS = {"star": (150, 196, 255), "gold": (255, 204, 110), "giant": (255, 120, 84), "galaxy": (190, 180, 255)}


def star_prefabs():
    made = {}
    for kind, spec in KINDS.items():
        size = spec["size"]
        big = {"star": 1.0, "gold": 1.35, "giant": 2.2, "galaxy": 2.5}[kind]
        made[f"sleeping_{kind}"] = prefab(
            {"transform2d.Position": {}, "scatter2d.Placed": {"scatter": "sower"},
             "collision2d.Collider": {"width": 4, "height": 4, "layer": ["star"]},
             "beam2d.Heat": {"melts": spec["needs"], "cool": spec["needs"] * 0.12, "prefab": f"waking_{kind}"}},
            light("sleeping", round(58 * big), SLEEPING, 190, mixed(TINTS[kind])),
            follows("beam2d.Heat.amount", "sprite2d.Sprite.alpha", 0, spec["needs"], 190, 255))
        # A breath between the spark and the light: that is what makes a wave of a chain.
        made[f"waking_{kind}"] = prefab(
            {"transform2d.Position": {}, "spawner2d.Remains": {"prefab": f"lighting_{kind}",
                                                               "after": 4 if kind == "star" else 8}},
            light("star" if kind == "star" else "gold", size * 0.7, LIT, 255, (255, 236, 210)))
        worth = {"star": "worth", "gold": "gold_worth"}.get(kind, "giant_worth")
        made[f"lighting_{kind}"] = prefab(
            {"transform2d.Position": {}, "transform2d.Scale": {},
             "beam2d.Blast": {"radius": spec["chain"], "heat": spec["blaze"]},
             # It counts, and leaves as much dust, at once.
             "rules.Once": {"source": "kept_stars", "field": "rules.Number.value", "value": spec["worth"],
                            "add": True, "also": "kept_dust", "also_field": "reserve.Reserve.amount"},
             "spawner2d.Remains": {"prefab": f"lit_{kind}", "after": 34},
             "particles2d.Emitter": {
                 "rate": 0, "burst": {"star": 5, "gold": 11, "giant": 34, "galaxy": 46}[kind], "lifetime": 0.7,
                 "lifetime_spread": 0.35, "speed": 44 * big, "speed_spread": 36 * big, "drag": 0.8, "size": 5,
                 "end_size": 1, "unlit": True, "layer": WAVE, "alpha": 230, **rgb(TINTS[kind])}},
            light("flash", round(size * 1.5), LIT, 230),
            # The fuller the sky, the softer each light: a chain of hundreds must not blind.
            dims(230, 70 if kind == "star" else 110),
            {"tween2d.Tween": {"field": "transform2d.Scale.factor", "from": 1.5, "to": 0.72, "ticks": 33, "easing": 2}},
            more=[
                value("rules.Once.value", spec["worth"], "worth", whole=True, **OWNED) if kind == "star" else
                value("rules.Once.value", spec["worth"], worth, whole=True, high=1e12, **OWNED),
                value("beam2d.Blast.radius", spec["chain"], "chain", **OWNED),
                value("beam2d.Blast.heat", spec["blaze"], "blaze", **OWNED)])
        made[f"lit_{kind}"] = prefab(
            {"transform2d.Position": {}, "lifetime.Lifetime": {"ticks": 1500},
             "tween2d.Track": {"field": "sprite2d.Sprite.alpha", "keys": 3, "t0": 0, "v0": 245, "t1": 1000, "v1": 225,
                               "t2": 1499, "v2": 0}},
            light(kind, size, LIT, 245))
        made[f"shining_{kind}"] = prefab(  # in the sky of the end
            {"transform2d.Position": {}, "scatter2d.Placed": {"scatter": "sower"},
             "tween2d.Track": {"field": "sprite2d.Sprite.alpha", "keys": 2, "t0": 60, "v0": 0,
                               "t1": {"star": 420, "gold": 620, "giant": 800, "galaxy": 900}[kind], "v1": 235}},
            light(kind, size, LIT, 0))
        if kind in ("gold", "giant", "galaxy"):
            made[f"lighting_{kind}"]["parts"].append({"components": {
                "transform2d.Position": {}, "transform2d.Scale": {}, "lifetime.Lifetime": {"ticks": 30},
                **light("ring", round(spec["chain"] * 2.2), WAVE, 170),
                "tween2d.Track": {"field": "transform2d.Scale.factor", "keys": 2, "t0": 0, "v0": 0.1, "t1": 29, "v1": 1},
                **follows("transform2d.Scale.factor", "sprite2d.Sprite.alpha", 0.2, 1, 150 if kind == "gold" else 190, 0)}})
    return made


def mixed(colour):
    """A sleeping star: its own colour, faint."""
    return tuple(round(150 + (c - 150) * 0.8) for c in colour)


def helper_prefabs():
    """What lights stars without the player."""
    return {
        "lantern": prefab(
            {"transform2d.Position": {}, "transform2d.Velocity": {}, "lifetime.Lifetime": {"ticks": 560},
             "transform2d.Scale": {"factor": 0.2},
             "tween2d.Tween": {"field": "transform2d.Scale.factor", "from": 0.25, "to": 1, "ticks": 150, "easing": 2},
             "particles2d.Emitter": {"rate": 5, "lifetime": 1.3, "speed": 8, "angle": 90, "spread": 50, "size": 4,
                                     "end_size": 1, "unlit": True, "layer": LANTERN - 1, "alpha": 170,
                                     **rgb((255, 176, 90))}},
            picture("paper", 30, 42, LANTERN), heats(38, 3),
            more=[value("area2d.Area.radius", 38, "lantern_reach", **OWNED),
                  value("area2d.Area.rate", 3, "lantern_heat", **OWNED)]),
        "comet": prefab(
            {"transform2d.Position": {}, "transform2d.Velocity": {}, "lifetime.Lifetime": {"ticks": 200},
             "particles2d.Emitter": {"rate": 130, "lifetime": 0.9, "speed": 14, "spread": 360, "size": 15,
                                     "end_size": 2, "unlit": True, "layer": WAVE, "alpha": 130,
                                     **rgb((150, 200, 255)), "max": 200}},
            light("flash", 130, WAVE, 255, (214, 232, 255)), heats(56, 240),
            more=[value("area2d.Area.radius", 56, "comet_reach", **OWNED)]),
        # What the flame throws around by itself.
        "spark": prefab(
            {"transform2d.Position": {}, "transform2d.Velocity": {}, "lifetime.Lifetime": {"ticks": 54},
             "particles2d.Emitter": {"rate": 36, "lifetime": 0.45, "speed": 5, "spread": 360, "size": 6, "end_size": 1,
                                     "unlit": True, "layer": FIRE, "alpha": 200, **rgb((255, 188, 96)), "max": 30}},
            light("node_lit", 30, FIRE + 2, 235), heats(24, 40)),
        # The great breath of the flame: its reach is what was bought.
        "nova": prefab(
            {"transform2d.Position": {}, "transform2d.Scale": {}, "lifetime.Lifetime": {"ticks": 50},
             "beam2d.Blast": {"radius": 1, "heat": 90},
             "tween2d.Track": {"field": "transform2d.Scale.factor", "keys": 2, "t0": 0, "v0": 0.02, "t1": 48, "v1": 1},
             **follows("transform2d.Scale.factor", "sprite2d.Sprite.alpha", 0.3, 1, 255, 0)},
            light("ring", 2, WAVE, 255),
            more=[value("beam2d.Blast.radius", 1, "nova", **OWNED),
                  value("sprite2d.Sprite.width", 2, "nova_wide", **OWNED),
                  value("sprite2d.Sprite.height", 2, "nova_wide", **OWNED)]),
    }


# --- what is kept ---------------------------------------------------------------------------------------

def record(key, field, stock=True):
    made = {"key": key, "source": f"kept_{key}", "field": field, "restore": True}
    return {"records.Record": {**made, "current": True} if stock else made}


def kept(kit, counting=False):
    """The stars, the dust they leave, what it bought and its strength, and (counting) the time
    played."""
    made = [*kit.kept("stars"),
            named("kept_dust", tag("kept_dust"), {"reserve.Reserve": {"kind": "dust", "amount": 0, "max": 1e13}},
                  record("dust", "reserve.Reserve.amount")),
            # A stock that fills by itself: the seconds of the night.
            named("kept_seconds", tag("kept_seconds"), {"reserve.Reserve": {
                "kind": "time", "amount": 0, "max": 1e9, "drain": -1 if counting else 0}},
                  record("seconds", "reserve.Reserve.amount")),
            # How bright the sky is, from 0 to 1: each time ten times more stars, one step more.
            named("bright", tag("bright"), {"rules.Number": {}},
                  follows("rules.Number.value", "rules.Number.value", 0, GOAL, 0, 1, "kept_stars", power=0.1)),
            # How many stars of the map can be bought now.
            named("can_buy", tag("can_buy"), {"rules.Number": {}}, value("rules.Number.value", 0, "can_buy"))]
    for key, (constellation, stat, gain, _, _, levels, *_) in UPGRADES.items():
        price, growth, step = price_of(key)
        made.append(named(f"kept_{key}", tag(f"kept_{key}"), {
            "reserve.Purchase": {"action": f"buy_{key}", "kind": "dust", "price": price, "growth": growth,
                                 "step": step, "limit": levels,
                                 "done_action": f"bought_{key}", "refused_action": "refused"},
            "stats.Level": {"max": levels}, "stats.Modifier": {"stat": stat, **gain},
            **copies("reserve.Purchase.count", "stats.Level.level"),
            **record(key, "reserve.Purchase.count")}))
        # A star whose way is not open yet cannot be bought: it is out of price.
        opener = opened_by(constellation, OF[constellation].index(key))
        if opener:
            made.append(named(f"opens_{key}", follows("reserve.Purchase.count", "reserve.Purchase.price", 0, 1,
                                                      1e15, price, f"kept_{opener}", f"kept_{key}")))
        made.append(named(f"can_{key}", {"stats.Modifier": {"stat": "can_buy", "add": 1, "flat": True},
                                         "stats.Level": {"max": 1},
                                         **copies("reserve.Purchase.affordable", "stats.Level.level", f"kept_{key}")}))
        # Its star shines in its constellation.
        made.append(named(f"shines_{key}", {"stats.Modifier": {"stat": f"shines_{constellation}", "add": 1,
                                                               "flat": True}, "stats.Level": {"max": 99},
                                            **copies("stats.Level.level", "stats.Level.level", f"kept_{key}")}))
        for other, more in ALSO.get(key, []):
            made.append(named(f"{key}_{other}", {"stats.Modifier": {"stat": other, **more}, "stats.Level": {"max": 99},
                                                 **copies("stats.Level.level", "stats.Level.level", f"kept_{key}")}))
    for name, (_, _, gifts, _) in POWERS.items():
        made.append(named(f"whole_{name}", tag(f"whole_{name}"), {"rules.Number": {}},
                          value("rules.Number.value", 0, f"shines_{name}")))
        for i, (stat, gain) in enumerate(gifts):
            made.append(named(f"power_{name}_{i}", {
                "stats.Level": {"max": 1}, "stats.Modifier": {"stat": stat, **gain},
                **follows("rules.Number.value", "stats.Level.level", 5.5, 5.5, 0, 1, f"whole_{name}")}))
    return made


# --- the sky and the land ---------------------------------------------------------------------------------

def sky(turns=True):
    """The dark, and what comes back to it as the stars do."""
    made = [named("sky", at(0, 0), picture("sky", 2400, HEIGHT, SKY, unlit=True), still())]
    # Planes of far stars, each from a brightness to another.
    for i, (low, high, cell_, count, size, alpha, colour) in enumerate((
            (0.10, 0.28, 190, 9, 1.1, 170, (200, 220, 255)), (0.2, 0.45, 150, 14, 0.9, 190, (255, 236, 214)),
            (0.36, 0.9, 110, 20, 0.8, 200, (214, 226, 255)))):
        made.append(named(f"far_stars_{i}", {"starfield2d.Starfield": {
            "seed": 11 + i, "cell": cell_, "count": count, "parallax": 0.7, "size": size, "size_spread": 1.2,
            "alpha": 0, "dim": 0.85, "twinkle": 0.25, "layer": DUST + i % 2, **rgb(colour)}},
            follows("rules.Number.value", "starfield2d.Starfield.alpha", low, high, 0, alpha, "bright")))
    for name, low, high, most in (("milky_blue", 0.18, 0.62, 235), ("milky_gold", 0.42, 1.0, 175)):
        for where, y, tall, layer in ((name, -HEIGHT / 2 + 260, 520, MILKY),
                                      (f"{name}_lake", HORIZON + 2 + 115, 230, LAKE + 1)):
            made.append(named(where, at(0, y), picture(where, shapes.TILE, tall, layer, additive=True, unlit=True, alpha=0),
                              {"sprite2d.Parallax": {"x": 0.7, "y": 0, "repeat_x": True}},
                              follows("rules.Number.value", "sprite2d.Sprite.alpha", low, high, 0, most, "bright")))
    return made


def land(foreground=True):
    far_high = shapes.FAR_HIGH
    lake_high = HEIGHT - shapes.HORIZON - 2
    made = [
        named("lake", at(0, HORIZON + 2 + lake_high / 2), picture("lake", shapes.WIDE, lake_high, LAKE, unlit=True), still()),
        named("far", at(0, HORIZON + 2 - far_high / 2), picture("far", shapes.WIDE, far_high, FAR, unlit=True), still()),
        named("mist", at(0, HORIZON + 4), picture("mist", shapes.WIDE, 110, MIST, unlit=True, alpha=200),
              {"sprite2d.Parallax": {"x": 0.9, "y": 0, "repeat_x": True}})]
    if foreground:
        made += [
            named("near", at(0, 0), picture("near", shapes.WIDE, HEIGHT, NEAR, unlit=True), still()),
            # What the lamp shows of the land: it wavers as a flame does.
            named("near_lit", tag("near_lit"), at(0, 0),
                  picture("near_lit", shapes.WIDE, HEIGHT, NEAR + 1, additive=True, unlit=True), still(),
                  {"tween2d.Track": {"field": "sprite2d.Sprite.alpha", "keys": 6, "t0": 0, "v0": 235, "t1": 19, "v1": 190,
                                     "t2": 37, "v2": 250, "t3": 71, "v3": 205, "t4": 90, "v4": 244, "t5": 121,
                                     "v5": 235, "loop": True}}),
            named("lamp", tag("lamp"), at(*TIP), light("soft", 210, NEAR + 2, 150, (255, 170, 80)), still()),
            named("lamp_heart", at(*TIP), light("node_lit", 70, NEAR + 3, 255), still()),
            named("fireflies", at(0, 270), {"particles2d.Emitter": {
                "rate": 4, "lifetime": 5, "lifetime_spread": 2, "speed": 8, "wander": 26, "size": 4, "end_size": 3,
                "unlit": True, "layer": NEAR + 4, "alpha": 170, **rgb((226, 214, 110)), "area_width": 1300,
                "area_height": 130, "max": 40}},
                {"follow2d.Follow": {"target": "camera", "offset_y": 270, "stiffness": 1}})]
    return made


def camera(speed, **more):
    return named("camera", tag("camera"), at(0, 0), {
        "transform2d.Velocity": {"x": speed}, "camera2d.Camera": {}, "camera2d.CameraShake": {"decay": 24},
        "postfx.Effects": {"bloom": 0.55, "vignette": 0.42, "vignette_size": 0.5, "grain": 0.03, "lift_blue": 4,
                           "paused_blur": 0.35, **more}})


# --- the night --------------------------------------------------------------------------------------------

def flame():
    """The fire that left the lamp and follows the hand."""
    playing = active("over", True)
    made = [
        named("hand", tag("hand"), at(*TIP), {"aim2d.Aim": {"stick_x": "move_x", "stick_y": "move_y", "stick_speed": 900}}),
        # It sways around the hand: left alone, it still sweeps a strip of the sky.
        named("flame", tag("flame"), at(*TIP), {"follow2d.Follow": {"target": "hand", "stiffness": 0.24, "wave_x": 70,
                                                                    "wave_y": 26, "wave_period": 5.3}},
              heats(FLAME["reach"], FLAME["heat"]), playing, shown("over", True),
              light("node_lit", 92, FIRE + 2),
              {"particles2d.Emitter": {"rate": 46, "lifetime": 0.8, "lifetime_spread": 0.4, "speed": 16,
                                       "gravity_y": -20, "wander": 34, "size": 9, "end_size": 1, "unlit": True,
                                       "layer": FIRE, "alpha": 190, **rgb((255, 168, 70)), "area_width": 8,
                                       "area_height": 8}},
              value("area2d.Area.radius", FLAME["reach"], "reach")),
        # What it does by itself: sparks all around, and now and then a great breath.
        named("sparks", tag("sparks"), at(*TIP), {"follow2d.Follow": {"target": "flame", "stiffness": 1},
                                                  "autofire.AutoFire": {
            "range": 0, "cooldown": SPARK_EVERY, "wait": 40, "prefab": "spark", "projectile_speed": 300, "aim": 3,
            "angle": -90, "spread": 180, "count": 0, "action": "sparks_fly"}},
              value("autofire.AutoFire.count", 0, "sparks", whole=True), playing),
        named("spark_pace", tag("spark_pace"), {"rules.Number": {"value": SPARK_EVERY}},
              value("rules.Number.value", SPARK_EVERY, "spark_pace", inverse=True)),
        named("spark_pace_set", copies("rules.Number.value", "autofire.AutoFire.cooldown", "spark_pace", "sparks")),
        named("breath", tag("breath"), at(*TIP), {"follow2d.Follow": {"target": "flame", "stiffness": 1},
                                                  "autofire.AutoFire": {
            "range": 0, "cooldown": BREATH_EVERY, "wait": 300, "prefab": "nova", "projectile_speed": 0, "aim": 3,
            "count": 0, "action": "breath"}},
              value("autofire.AutoFire.count", 0, "nova", whole=True, high=1), playing),
        named("flame_heat", {"stats.Value": {"field": "rules.Number.value", "base": FLAME["heat"], "stat": "heat"},
                             "rules.Number": {"value": FLAME["heat"]}, **tag("flame_heat")}),
        named("flame_trail", follows("toggle.Toggle.on", "particles2d.Emitter.rate", 0, 1, 46, 0, "over", "flame")),
        named("flame_heats", copies("rules.Number.value", "area2d.Area.rate", "flame_heat", "flame")),
        # How far it reaches: a soft light that grows with it.
        named("halo", tag("halo"), at(*TIP), {"follow2d.Follow": {"target": "flame", "stiffness": 1}},
              light("soft", 120, FIRE + 1, 105, (255, 170, 84))),
        named("halo_wide", follows("area2d.Area.radius", "sprite2d.Sprite.width", 0, 400, 0, 1120, "flame", "halo")),
        named("halo_high", follows("area2d.Area.radius", "sprite2d.Sprite.height", 0, 400, 0, 1120, "flame", "halo")),
        named("halo_ring", at(*TIP), {"follow2d.Follow": {"target": "flame", "stiffness": 1}}, tag("halo_ring"),
              light("ring", 80, FIRE + 1, 54, (255, 196, 120))),
        named("ring_wide", follows("area2d.Area.radius", "sprite2d.Sprite.width", 0, 400, 0, 980, "flame", "halo_ring")),
        named("ring_high", follows("area2d.Area.radius", "sprite2d.Sprite.height", 0, 400, 0, 980, "flame", "halo_ring")),
        # The lake gives it back.
        named("gleam", tag("gleam"), at(*TIP), picture("stars", 120, 190, LAKE + 3, frame=cell("streak"), additive=True,
                                                       unlit=True, alpha=120, **rgb((255, 160, 76))),
              follows("transform2d.Position.y", "transform2d.Position.y", -360, HORIZON, HORIZON + 190, HORIZON + 20,
                      "flame")),
        named("gleam_goes", copies("transform2d.Position.x", "transform2d.Position.x", "flame", "gleam"))]
    for name in ("halo", "halo_ring", "gleam"):
        next(e for e in made if e["name"] == name)["components"].update(shown("over", True))
    # The wisps go out with the flame.
    made.append(named("wisps_out", {"stats.Modifier": {"stat": "wisps", "add": -1000}, "stats.Level": {"max": 1},
                                    **copies("toggle.Toggle.on", "stats.Level.level", "over")}))
    for i in range(WISPS):
        made.append(named(f"wisp_{i}", tag(f"wisp_{i}"), at(0, 0), {
            "follow2d.Orbit": {"target": "flame", "radius": 74, "speed": 150, "rank": i, "count": 0}},
            heats(24, 2.4), light("node_lit", 48, FIRE + 2, 220),
            follows("follow2d.Orbit.count", "particles2d.Emitter.rate", i + 0.5, i + 0.5, 0, 16),
            {"particles2d.Emitter": {"rate": 0, "lifetime": 0.5, "speed": 6, "size": 6, "end_size": 1, "unlit": True,
                                     "layer": FIRE, "alpha": 150, **rgb((255, 180, 90))}},
            value("follow2d.Orbit.count", 0, "wisps", whole=True, low=0)))
        for field, base, stat in (("rate", 2.4, "wisp_heat"), ("radius", 24, "reach")):
            made.append(named(f"wisp_{i}_{field}", tag(f"wisp_{i}_{field}"), {"rules.Number": {"value": base}},
                              value("rules.Number.value", base, stat)))
            made.append(named(f"wisp_{i}_{field}_set", copies("rules.Number.value", f"area2d.Area.{field}",
                                                              f"wisp_{i}_{field}", f"wisp_{i}")))
    return made


def sowing():
    """The sleeping stars, laid out as the sky turns."""
    made = [named("sower", tag("sower"), at(0, 0), {"scatter2d.Scatter": {
        "target": "camera", "cell": CELL, "reach": 900, "forget": 1000, "chance": CHANCE, "seed": 1, "rows": 8,
        "top": -250, "again": AGAIN}}, value("scatter2d.Scatter.chance", CHANCE, "density", high=1)),
        # Stars come back sooner behind those that were lit.
        named("sower_again", tag("sower_again"), {"rules.Number": {"value": AGAIN}},
              value("rules.Number.value", AGAIN, "again", inverse=True)),
        named("sower_again_set", copies("rules.Number.value", "scatter2d.Scatter.again", "sower_again", "sower"))]
    for kind, spec in KINDS.items():
        stat = {"gold": "gold", "giant": "giant", "galaxy": "galaxy"}.get(kind)
        made.append(named(f"choice_{kind}", {"scatter2d.Choice": {
            "scatter": "sower", "prefab": f"sleeping_{kind}", "weight": spec["often"], "room": 3 if kind == "star" else 8}},
            *([value("scatter2d.Choice.weight", spec["often"], stat)] if stat else [])))
    return made


def helpers():
    """Who lets out lanterns and comets, while the night lasts."""
    playing = active("over", True)
    return [
        *(part for i, (x, wide, period, wait) in enumerate(((-330, 210, 5.3, 40), (90, 260, 7.9, 130)))
          for part in (
              named(f"shore_{i}", tag(f"shore_{i}"), at(0, HORIZON - 4), {
                  "follow2d.Follow": {"target": "camera", "offset_x": x, "offset_y": HORIZON - 4, "stiffness": 1,
                                      "wave_x": wide, "wave_period": period},
                  "autofire.AutoFire": {"range": 0, "cooldown": LANTERN_EVERY, "wait": wait, "prefab": "lantern",
                                        "projectile_speed": 56 + i * 12, "aim": 3, "angle": -94 + i * 9, "count": 0,
                                        "action": "lantern_leaves"}},
                    value("autofire.AutoFire.count", 0, "lanterns", whole=True, high=1), playing),
              named(f"pace_{i}", tag(f"pace_{i}"), {"rules.Number": {"value": LANTERN_EVERY}},
                    value("rules.Number.value", LANTERN_EVERY, "lantern_pace", inverse=True)),
              named(f"pace_{i}_set", copies("rules.Number.value", "autofire.AutoFire.cooldown", f"pace_{i}",
                                            f"shore_{i}")))),
        named("comet_way", at(0, -260), {
            "follow2d.Follow": {"target": "camera", "offset_x": 800, "offset_y": -230, "stiffness": 1, "wave_y": 100,
                                "wave_period": 7.7},
            "autofire.AutoFire": {"range": 0, "cooldown": 520, "wait": 200, "prefab": "comet", "projectile_speed": 640,
                                  "aim": 3, "angle": 171, "spread": 11, "count": 0, "action": "comet_comes"}},
            value("autofire.AutoFire.count", 0, "comets", whole=True), playing)]


def counts(kit):
    """The stars, and how far it is to a hundred billion; the dust, and the way to the map."""
    half = 220
    hud = shown("ended", True)
    left = (0, 0)
    return [
        kit.label("count", say("hud.count", "{grouped}", "{grouped}"), (0.5, 0), 0, 46, 46, colour=CREAM, spacing=2,
                  extra={**copies("rules.Number.value", "text2d.Text.value", "kept_stars"), **hud}),
        kit.label("count_of", say("hud.of", "étoiles rallumées sur cent milliards", "stars lit out of a hundred billion"),
                  (0.5, 0), 0, 83, 19, colour=PALE, extra=hud),
        kit.picture("goal_track", "kit_plain", (0.5, 0), 0, 104, half * 2, 2, -40, hud, alpha=50),
        # A step for each ten times more stars, as the sky brightens.
        kit.picture("goal_bar", "kit_plain", (0.5, 0), -half, 104, 10, 3, -39, {
            "ui.Bar": {"value": 0, "max": 1, "length": half * 2, "thickness": 3},
            **copies("rules.Number.value", "ui.Bar.value", "bright"), **hud}, pivot_x=0, **rgb(GOLD)),
        kit.label("dust", say("hud.dust", "{grouped}", "{grouped}"), left, 40, 40, 28, (0, 0.5), colour=GOLD,
                  extra={**copies("reserve.Reserve.amount", "text2d.Text.value", "kept_dust"), **hud}),
        kit.label("dust_words", say("hud.dust_words", "poussière d'étoile", "stardust"), left, 40, 70, 17, (0, 0.5),
                  colour=PALE, extra=hud),
        kit._pointer_menu("hud"),
        *kit.button("hud", 0, say("hud.map", "La carte du ciel", "The map of the sky"), "open_map", left, 40 + 160, 118,
                    extra=hud),
        # It glows while something can be bought.
        kit.picture("map_glow", "stars", left, 40 + 160, 118, 420, 150, 19,
                    {**follows("rules.Number.value", "sprite2d.Sprite.alpha", 0, 1, 0, 120, "can_buy"), **hud},
                    additive=True, frame=cell("soft"), **rgb((255, 190, 96))),
        kit.label("map_key", say("hud.map_key", "Tab", "Tab"), left, 40 + 336, 118, 15, (0, 0.5), colour=PALE,
                  alpha=150, extra=hud)]


def ends(kit):
    """There is no night to end: only the hundred billionth star, and the map that opens over it."""
    made = [
        # The map of the sky. (Its toggle answers to "ended": while it is open, Escape closes it and
        # does not pause the game.)
        named("sky_map", tag("ended"), {"toggle.Toggle": {"action": "open_map", "off": "back"}},
              active("complete", True)),
        named("over", tag("over"), {"toggle.Toggle": {"turn_on": "all_lit"}}),
        *kit.go("night", {"to_ending": "ending"}),
        # The very last star.
        named("last_star", {"rules.Watch": {"source": "kept_stars", "own": False, "field": "rules.Number.value",
                                            "min": GOAL, "max": 1e18, "action": "all_lit"}}),
        named("complete", tag("complete"), {"toggle.Toggle": {"turn_on": "all_lit"}}),
        named("ending_later", {"rules.Press": {"start": "all_lit", "action": "to_ending", "delay": 170, "ticks": 1}})]
    return made


def hint(kit):
    """The first minute says what to do."""
    words = kit.label("hint", say("hint", "Approche la flamme des étoiles endormies, ou laisse le ciel venir à elle.",
                                  "Bring the flame to the sleeping stars, or let the sky come to it."),
                      (0.5, 0.5), 0, 40, 24, colour=CREAM, alpha=0,
                      extra={"tween2d.Track": {"field": "text2d.Text.alpha", "keys": 4, "t0": 40, "v0": 0, "t1": 90,
                                               "v1": 235, "t2": 420, "v2": 235, "t3": 480, "v3": 0},
                             **follows("reserve.Reserve.amount", "text2d.Text.letters", 1, 2, 300, 0, "kept_seconds")})
    return [words]


def heard(kit):
    def when(name, action, volume, spread=0.0, sound=None):
        return named(f"hear_{name}", {"sound.Sound": {"sound": sound or name, "action": action, "volume": volume,
                                                      "pitch_spread": spread}})
    return [named("hear_stars", {"sound.OnChange": {"sound": "chime_1", "variants": 5, "source": "kept_stars",
                                                    "field": "rules.Number.value", "at": 0, "volume": 0.30,
                                                    "pitch_spread": 0.02}}),
            when("lantern", "lantern_leaves", 0.22, 0.1), when("comet", "comet_comes", 0.5, 0.08),
            when("breath", "breath", 0.5, 0.05), when("sparks", "sparks_fly", 0.12, 0.2, "spark"),
            when("map_opens", "open_map", 0.5, sound="ui_accept"), when("map_closes", "back", 0.5, sound="ui_back"),
            *[named(f"hear_bought_{key}", {"sound.Sound": {"sound": "bought", "action": f"bought_{key}", "volume": 0.6,
                                                           "pitch_spread": 0.06}}) for key in UPGRADES],
            named("hear_refused", {"sound.Sound": {"sound": "ui_deny", "action": "refused", "volume": 0.5}})]


def night(kit):
    made = [camera(DRIFT), named("softer", follows("rules.Number.value", "postfx.Effects.bloom", 0.35, 0.95, 0.55, 0.22,
                                                   "bright", "camera"))]
    made += kept(kit, counting=True)
    made.append(named("sky_turns", tag("sky_turns"), {"rules.Number": {"value": DRIFT}},
                      value("rules.Number.value", DRIFT, "speed")))
    made.append(named("camera_turns", copies("rules.Number.value", "transform2d.Velocity.x", "sky_turns", "camera")))
    made += sky() + land() + sowing() + flame() + helpers() + counts(kit) + ends(kit) + hint(kit) + heard(kit)
    made += sky_map(kit)
    made.append(named("sparks_budget", {"particles2d.Budget": {"max": 1600}}))
    made += kit.music("night", 0.5) + kit.pause(restart=None)
    return made + kit.fade_in()


# --- the map of the sky, over the night -------------------------------------------------------------------

ZOOM = 0.94
PLACES = {"fox": (-310, -152), "sower": (310, -152), "lantern": (-310, 102), "whale": (310, 102)}


def node_at(name, i):
    x, y = shapes.NODES[name][i]
    cx, cy = PLACES[name]
    return cx + (x - shapes.FRAME[0] / 2) * ZOOM, cy + (y - shapes.FRAME[1] / 2) * ZOOM


def opened_by(name, i):
    """The star that opens the i-th one of a constellation (none: open from the start)."""
    return next((OF[name][a] for a, b in shapes.LINKS[name] if b == i), None)


def constellation(kit, name):
    french, english, _, power = POWERS[name]
    cx, cy = PLACES[name]
    middle = (0.5, 0.5)
    whole = f"whole_{name}"
    made = [
        kit.picture(f"figure_{name}", f"figure_{name}", middle, cx, cy, shapes.FRAME[0] * ZOOM, shapes.FRAME[1] * ZOOM, 1,
                    follows("rules.Number.value", "sprite2d.Sprite.alpha", 0, 6, 26, 255, whole, power=2.4),
                    additive=True),
        kit.label(f"name_{name}", say(f"name.{name}", french, english), middle, cx, cy + 124, 19, colour=PALE, font="title",
                  extra=follows("rules.Number.value", "text2d.Text.alpha", 0, 6, 120, 255, whole)),
        # Whole, it says what it gives.
        kit.label(f"power_{name}", say(f"power.{name}", *power), middle, cx, cy + 145, 16, colour=GOLD, alpha=0,
                  extra=follows("rules.Number.value", "text2d.Text.alpha", 5.5, 5.5, 0, 255, whole))]
    for a, b in shapes.LINKS[name]:
        (xa, ya), (xb, yb) = node_at(name, a), node_at(name, b)
        long = math.hypot(xb - xa, yb - ya)
        made.append(kit.picture(
            f"link_{OF[name][b]}", "stars", middle, (xa + xb) / 2, (ya + yb) / 2, round(long - 18, 2), 64, 2,
            {"transform2d.Rotation": {"angle": round(math.degrees(math.atan2(yb - ya, xb - xa)), 2)},
             **follows("reserve.Purchase.count", "sprite2d.Sprite.alpha", 0, 1, 40, 190, f"kept_{OF[name][b]}")},
            additive=True, frame=cell("line"), **rgb((170, 200, 255))))
    for i, key in enumerate(OF[name]):
        made += star_for_sale(kit, name, i, key)
    return made


def star_for_sale(kit, name, i, key):
    x, y = node_at(name, i)
    middle, here = (0.5, 0.5), f"star_{key}"
    levels, names, tells = UPGRADES[key][5:]
    kit.places[key] = (WIDTH / 2 + x, HEIGHT / 2 + y)
    order = list(UPGRADES).index(key)
    opener = opened_by(name, i)
    made = [
        kit.picture(here, "stars", middle, x, y, 64, 64, 10, {
            **tag(here), "ui.Button": {"menu": "map", "order": order, "action": f"buy_{key}", "width": 46, "height": 46,
                                       "normal_frame": cell("node"), "focus_frame": cell("node"),
                                       "disabled_frame": cell("sleeping")}}, additive=True, frame=cell("node")),
        named(f"{here}_frame", follows("reserve.Purchase.count", "ui.Button.normal_frame", 0, 1, cell("node"),
                                       cell("node_lit"), f"kept_{key}", here)),
        named(f"{here}_focus", follows("reserve.Purchase.count", "ui.Button.focus_frame", 0, 1, cell("node"),
                                       cell("node_lit"), f"kept_{key}", here)),
        # It gets bigger with its levels, and breathes when it can be bought.
        named(f"{here}_wide", follows("reserve.Purchase.count", "sprite2d.Sprite.width", 0, levels, 62, 104, f"kept_{key}", here)),
        named(f"{here}_high", follows("reserve.Purchase.count", "sprite2d.Sprite.height", 0, levels, 62, 104, f"kept_{key}", here)),
        kit.picture(f"{here}_ready", "stars", middle, x, y, 74, 74, 9, {
            **tag(f"{here}_ready"),
            **follows("reserve.Purchase.affordable", "sprite2d.Sprite.alpha", 0, 1, 0, 120, f"kept_{key}")},
            additive=True, frame=cell("soft"), **rgb((255, 190, 96))),
        kit.picture(f"{here}_chosen", "stars", middle, x, y, 66, 66, 11,
                    follows("ui.Button.focused", "sprite2d.Sprite.alpha", 0, 1, 0, 255, here),
                    additive=True, frame=cell("ring")),
        kit.picture(f"{here}_flash", "stars", middle, x, y, 190, 190, 12, {"tween2d.Track": {
            "field": "sprite2d.Sprite.alpha", "start": f"bought_{key}", "keys": 3, "t0": 0, "v0": 0, "t1": 4, "v1": 255,
            "t2": 34, "v2": 0}}, additive=True, frame=cell("flash"), alpha=0)]
    if opener:
        for part, field, low, high in ((here, "ui.Button.enabled", 0, 1),):
            made.append(named(f"{here}_opens", follows("reserve.Purchase.count", field, 0, 1, low, high,
                                                       f"kept_{opener}", part)))
        made.append(named(f"{here}_waits", follows("reserve.Purchase.count", "sprite2d.Sprite.blue", 0, 1, 130, 255,
                                                   f"kept_{opener}", here)))
        ready = next(e for e in made if e["name"] == f"{here}_ready")
        made.append(named(f"{here}_hidden", follows("reserve.Purchase.count", "sprite2d.Sprite.red", 0, 1, 0, 255,
                                                    f"kept_{opener}", f"{here}_ready")))
        made.append(named(f"{here}_hidden_too", follows("reserve.Purchase.count", "sprite2d.Sprite.green", 0, 1, 0, 190,
                                                        f"kept_{opener}", f"{here}_ready")))
        ready["components"]["sprite2d.Sprite"]["blue"] = 60
    # Under the map, what the star that is chosen does.
    bottom = (0.5, 1)
    lines = (("title", say(f"up.{key}", *names), -86, 26, CREAM, "title"), ("tells", say(f"up.{key}.tells", *tells), -54, 18, PALE, "font"))
    for part, words, dy, size, colour, font in lines:
        made.append(kit.label(f"{here}_{part}", words, bottom, 0, dy, size, colour=colour, font=font, alpha=0,
                              extra=follows("ui.Button.focused", "text2d.Text.alpha", 0, 1, 0, 255, here)))
    made += [
        kit.label(f"{here}_level", say(f"map.level_{levels}", f"niveau {{value}} sur {levels}", f"level {{value}} of {levels}"),
                  bottom, -12, -24, 18, (1, 0.5), colour=PALE, alpha=0,
                  extra={**tag(f"{here}_level"), **copies("reserve.Purchase.count", "text2d.Text.value", f"kept_{key}")}),
        named(f"{here}_level_seen", follows("ui.Button.focused", "text2d.Text.alpha", 0, 1, 0, 255, here, f"{here}_level")),
        kit.label(f"{here}_price", say("map.price", "{grouped} de poussière", "{grouped} dust"), bottom, 12, -24, 18, (0, 0.5),
                  colour=GOLD, alpha=0, extra={**tag(f"{here}_price"),
                                               **copies("reserve.Purchase.cost", "text2d.Text.value", f"kept_{key}")}),
        named(f"{here}_price_seen", follows("ui.Button.focused", "text2d.Text.alpha", 0, 1, 0, 255, here, f"{here}_price")),
        named(f"{here}_price_red", follows("reserve.Purchase.affordable", "text2d.Text.green", 0, 1, 120, 206, f"kept_{key}",
                                           f"{here}_price")),
        named(f"{here}_price_blue", follows("reserve.Purchase.affordable", "text2d.Text.blue", 0, 1, 110, 120, f"kept_{key}",
                                            f"{here}_price")),
        named(f"{here}_price_gone", follows("reserve.Purchase.sold_out", "text2d.Text.letters", 0, 1, 300, 0, f"kept_{key}",
                                            f"{here}_price"))]
    return made


def sky_map(kit):
    """The constellations, over the night that goes on: shown while the map is open."""
    made = [
        kit._curtain("map_shade", (4, 8, 22, 165), -20),
        kit._controller("map"),
        kit.label("map_title", say("map.title", "La carte du ciel", "The map of the sky"), (0, 0), 40, 36, 26, (0, 0.5),
                  colour=CREAM, font="title"),
        kit.label("map_tells", say("map.tells", "La poussière rallume les constellations.", "Dust lights the constellations."),
                  (0, 0), 40, 64, 17, (0, 0.5), colour=PALE),
        kit.label("map_total", say("map.total", "{grouped} étoiles", "{grouped} stars"), (1, 0), -40, 36, 20, (1, 0.5),
                  colour=PALE, extra=copies("rules.Number.value", "text2d.Text.value", "kept_stars")),
        kit.label("map_dust", say("map.dust", "{grouped}", "{grouped}"), (0.5, 0), 0, 30, 36, colour=GOLD,
                  extra={**copies("reserve.Reserve.amount", "tween2d.Settle.toward", "kept_dust"),
                         "tween2d.Settle": {"field": "text2d.Text.value", "rate": 0.14}}),
        kit.label("map_dust_words", say("map.dust_words", "poussière d'étoile", "stardust"), (0.5, 0), 0, 58, 16, colour=PALE)]
    for name in POWERS:
        made += constellation(kit, name)
    made += kit.button("map", 40, say("map.close", "Retour au ciel", "Back to the sky"), "back", (1, 1), -170, -46)
    page = shown("ended")
    for entity in made:
        parts = entity["components"]
        if any(k in parts for k in ("sprite2d.Sprite", "text2d.Text", "ui.Button")):
            parts.update(page)
    return made


# --- the end, the title ---------------------------------------------------------------------------------------

def ending(kit):
    made = [camera(9, letterbox=0.1), *kept(kit), *sky(), *land()]
    # Every star that was lit, at last all together.
    made.append(named("sower", tag("sower"), at(0, 0), {"scatter2d.Scatter": {
        "target": "camera", "cell": 52, "reach": 900, "forget": 1000, "chance": 0.9, "seed": 8, "rows": 7, "top": -330}}))
    for kind, often in (("star", 70), ("gold", 24), ("giant", 5), ("galaxy", 3)):
        made.append(named(f"choice_{kind}", {"scatter2d.Choice": {"scatter": "sower", "prefab": f"shining_{kind}",
                                                                  "weight": often, "room": 4}}))
    lines = (("Il y eut une première étoile.", "There was a first star."),
             ("Puis une autre, derrière elle.", "Then another, behind it."),
             ("Tu as rallumé la nuit.", "You lit the night again."))
    for i, words in enumerate(lines):
        start = 90 + i * 250
        made.append(kit.label(f"line_{i}", say(f"end.{i}", *words), (0.5, 0.5), 0, 60, 30, colour=CREAM, alpha=0, extra={
            "tween2d.Track": {"field": "text2d.Text.alpha", "keys": 4, "t0": start, "v0": 0, "t1": start + 50, "v1": 255,
                              "t2": start + 190, "v2": 255, "t3": start + 240, "v3": 0}}))
    appear = {"tween2d.Track": {"field": "text2d.Text.alpha", "keys": 2, "t0": 880, "v0": 0, "t1": 960, "v1": 255}}
    made += [
        kit.label("end_count", say("end.count", "100 000 000 000", "100 000 000 000"), (0.5, 0.5), 0, -60, 70, colour=GOLD,
                  alpha=0, extra=appear),
        kit.label("end_time", say("end.time", "étoiles, en {grouped} minutes", "stars, in {grouped} minutes"), (0.5, 0.5), 0, 4,
                  24, colour=CREAM, alpha=0,
                  extra={**appear, **follows("reserve.Reserve.amount", "text2d.Text.value", 0, 6e6, 0, 1e5, "kept_seconds")}),
        named("end_waits", {"rules.Press": {"start": "ending_starts", "action": "end_ready", "delay": 960, "ticks": 1}}),
        named("ready", tag("ready"), {"toggle.Toggle": {"turn_on": "end_ready"}}),
        named("clock", {"tween2d.Tween": {"field": "rules.Number.value", "from": 0, "to": 1, "ticks": 2, "use_action": True,
                                          "action": "ending_starts"}, "rules.Number": {}}),
        kit._controller("end"),
        *kit.button("end", 0, "kit.to_title", "to_title", (0.5, 0.5), 0, 110, shown("ready")),
        *kit.go("end", {"to_title": "title"})]
    return made + kit.music("calm", 0.7) + kit.fade_in()


def title(kit):
    made = [camera(7), *kept(kit), *sky(), *land()]
    # What is kept is only shown here: the menu forgets it on a new game.
    menus = kit.title("night", resume="night", name="game.name")
    names = {entity["name"] for entity in made}
    menus = [entity for entity in menus if not (entity["name"].startswith("saved_") and entity["name"] in names)]
    made += menus
    made.append(kit.label("title_tells", "game.tells", (0.5, 0.26), 0, 66, 24, colour=PALE, extra=kit.on_title()))
    return made + kit.music("calm", 0.6)


def sing(directory):
    bank = sounds.Bank(directory, seed=23, key="E", scale="pentatonic", timbre="glass")
    bank.interface()
    for i, step in enumerate((0, 2, 4, 5, 7)):
        bank.pickup(f"chime_{i + 1}", step)
    bank.success("bought", (0, 2, 4))
    bank.success("breath", (4, 2, 0))
    bank.pickup("spark", 9)
    bank.whoosh("lantern", 0.6, 200, 900)
    bank.whoosh("comet", 1.3, 400, 3600)
    soft = sounds.Bank(directory, seed=24, key="E", scale="minor", timbre="soft")
    soft.ambience("calm", seconds=32, chords=((0, 2, 4), (5, 7, 9), (3, 5, 7), (4, 6, 8)), bells=0.5)
    soft.ambience("night", seconds=32, chords=((0, 2, 4), (3, 5, 7), (5, 7, 9), (0, 4, 7)), octave=-1, air=0.22,
                  bells=0.6)


INPUTS = {
    "open_map": {"key:tab": 1, "key:m": 1, "pad:north": 1},
    "move_x": {"key:left": -1, "key:right": 1, "key:a": -1, "key:q": -1, "key:d": 1, "pad:left_x": 1, "pad:right_x": 1,
               "pad:dpad_left": -1, "pad:dpad_right": 1},
    "move_y": {"key:up": -1, "key:down": 1, "key:w": -1, "key:z": -1, "key:s": 1, "pad:left_y": 1, "pad:right_y": 1,
               "pad:dpad_up": -1, "pad:dpad_down": 1}}


def build(directory=GAME, scenarios=None, seed=5):
    kit = Kit(directory, THEME, kept=KEPT)
    say("game.name", "Rallumer la nuit", "Relight the Night")
    say("game.tells", "Cent milliards d'étoiles se sont éteintes.", "A hundred billion stars went out.")
    say("kit.play", "Commencer", "Begin")
    scenes = {"title": title(kit), "night": night(kit), "ending": ending(kit)}
    made = {**star_prefabs(), **helper_prefabs()}
    manifest = {
        "schema_version": 1, "name": "rallumer_la_nuit", "title": "Rallumer la nuit", "version": "0.1.0",
        "icon": "art/icon.png",
        "description": "The sky went out. Wake its stars with the flame of your lamp, or let them come to it, let each one "
                       "light the next, spend their dust on the constellations, and go on up to a hundred billion.",
        "window": {"width": WIDTH, "height": HEIGHT, "adapt": True},
        "simulation": {"tick_rate": 60, "seed": seed},
        # What is kept is read first, then the numbers that follow it, then the sky laid from them.
        "modules": ["transform2d", "tag", "records", "collision2d", "health", "path2d", "reserve", "bounds2d", "spawner2d", "stats"],
        "lists": {"sound": [f"chime_{i}" for i in range(1, 6)]},
        "prefabs": [f"prefabs/{name}.json" for name in made]}
    everything = [part for item in made.values() for part in (item, *item.get("parts", []))]
    kit.merge(manifest, everything + [item for scene in scenes.values() for item in scene])
    plays = scenarios if scenarios is not None else __import__("plays").plays(kit)
    kit.save_game(manifest, scenes, WORDS, bindings=INPUTS, scenarios=plays)
    for name, item in made.items():
        kit.write(f"prefabs/{name}.json", {"schema_version": 1, "name": name, **item})
    return kit


def main():
    folder = os.path.join(GAME, "art")
    if "--no-art" not in sys.argv:
        import art
        art.draw(folder)
        fonts.save_font(folder, "font", "DejaVuSans", 48)
        fonts.save_font(folder, "title", "DejaVuSerif", 72)
    if "--no-sounds" not in sys.argv:
        sing(os.path.join(GAME, "sounds"))
    build()


if __name__ == "__main__":
    main()
