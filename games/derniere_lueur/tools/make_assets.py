#!/usr/bin/env python3
"""Rebuilds every file of derniere_lueur: you are the last light of the night, and it wants you out.

    python3 games/derniere_lueur/tools/make_assets.py [--no-art] [--no-sounds]

Every number that balances the game is in this first part. tools/balance.py plays whole nights
with them, without a window, and says how they went.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(HERE, "..")
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "..", "tools")]
from gamekit import Kit, Play, Theme, active, fonts, shown, sounds  # noqa: E402
import art  # noqa: E402

# --- the hero -------------------------------------------------------------------------------------
BOT_REACH = 150       # how near tools/balance.py lets a shadow come
NIGHT = 900           # seconds until dawn passes; the night then goes on, darker, without end
LONGEST = 3600        # seconds the endless night is written for (nobody gets there)
HERO = {"life": 100, "speed": 178, "light": 400, "light_dying": 130, "grace": 24, "pull": 92}
SLOTS = 4             # weapons, and as many strengths, carried at once
XP = {"first": 5, "add": 5.0, "grow": 0.042}  # experience of the first level, and how it goes up

# --- the weapons ------------------------------------------------------------------------------------
# (at level 1, more at each level); count and pierce are rounded down. cooldown and life in ticks,
# size a factor. "becomes" is what it turns into at level 5, with the strength "with".
LEVELS = 5
WEAPONS = {
    "spark": {"damage": (9, 3.5), "count": (1, 0.5), "cooldown": (30, -2), "pierce": (0, 0.34),
              "with": "haste", "becomes": {"damage": 34, "count": 3, "cooldown": 17, "pierce": 3}},
    "halo": {"damage": (3, 1), "size": (1, 0.13), "with": "vigor",
             "becomes": {"damage": 15, "size": 2.0}},
    "flies": {"damage": (10, 4), "count": (3, 0.75), "with": "mend",
              "becomes": {"damage": 40, "count": 10}},
    "beam": {"damage": (4, 1.2), "cooldown": (6, -0.4), "pierce": (2, 0.5), "with": "duration",
             "becomes": {"damage": 12, "cooldown": 4, "pierce": 6, "count": 2}},
    "embers": {"damage": (4, 1.2), "count": (1, 0.5), "cooldown": (125, -8), "size": (1, 0.11),
               "life": (150, 15), "with": "area",
               "becomes": {"damage": 12, "count": 4, "cooldown": 85, "size": 1.7, "life": 230}},
    "bolt": {"damage": (18, 6), "count": (1, 0.75), "cooldown": (70, -4), "size": (1, 0.1),
             "with": "power", "becomes": {"damage": 54, "count": 6, "cooldown": 50, "size": 1.7}},
    "shards": {"damage": (8, 2.2), "count": (4, 1), "cooldown": (66, -4), "pierce": (1, 0.34),
               "life": (22, 2), "with": "speed",
               "becomes": {"damage": 18, "count": 16, "cooldown": 50, "pierce": 2, "life": 32}},
    "moths": {"damage": (11, 4), "count": (2, 0.75), "cooldown": (74, -4), "pierce": (1, 0.5),
              "life": (190, 12), "with": "pull",
              "becomes": {"damage": 26, "count": 6, "cooldown": 58, "pierce": 3, "life": 250}},
}
HALO_RADIUS, POOL_RADIUS, STRIKE_RADIUS = 92, 44, 50
HALO_EVERY, POOL_EVERY, FLY_EVERY = 24, 18, 16   # ticks between two wounds
FLY_RING, FLY_SPEED = 82, 185

# --- the strengths: what one level gives, as a share or as points --------------------------------------
STRENGTHS = {"haste": {"share": 0.10}, "vigor": {"add": 20}, "mend": {"add": 0.4},
             "duration": {"share": 0.15}, "area": {"share": 0.10}, "power": {"share": 0.10},
             "speed": {"share": 0.07}, "pull": {"add": 42}}

# Once a weapon or a strength is at its last level, its cards go on without end: what each gives.
MORE_DAMAGE = 0.12    # of a weapon, transformed or not
MORE = {"haste": {"share": 0.05}, "vigor": {"add": 10}, "mend": {"add": 0.2}, "duration": {"share": 0.06},
        "area": {"share": 0.05}, "power": {"share": 0.07}, "speed": {"share": 0.02}, "pull": {"add": 20}}
ENDLESS = 9999

# --- what is bought between two nights: (strength, one level, levels, price, more each level) -----------
WORKSHOP = {
    "oil": ("vigor", {"add": 10}, 5, 20, 15), "wool": ("armor", {"add": 1}, 2, 80, 120),
    "lens": ("power", {"share": 0.05}, 5, 30, 25), "bellows": ("haste", {"share": 0.04}, 5, 30, 25),
    "mirror": ("area", {"share": 0.04}, 5, 25, 20), "boots": ("speed", {"share": 0.03}, 5, 20, 15),
    "wisdom": ("wisdom", {"share": 0.06}, 5, 30, 25), "dice": ("", {}, 3, 40, 40),
}
DAWN_WAX = 150        # wax for a night survived

# --- the creatures: life, speed, wound, what they leave, size, weight ---------------------------------
# rush: every so many seconds it stands (how long), then leaps (how long, how fast).
# attack: what it does from afar, see ATTACKS.
CREATURES = {
    "shade": {"life": 12, "speed": 60, "wound": 6, "leaves": "small", "size": 46, "weight": 1},
    "moth": {"life": 7, "speed": 96, "wound": 4, "leaves": "small", "size": 40, "weight": 0.6,
             "sway": 38},
    "crawler": {"life": 32, "speed": 46, "wound": 8, "leaves": "small", "size": 54, "weight": 2,
                "rush": (4.2, 0.6, 0.35, 270)},
    "crow": {"life": 17, "speed": 120, "wound": 7, "leaves": "small", "size": 50, "weight": 0.8,
             "sway": 22, "rush": (2.8, 0.4, 0.55, 370)},
    "wolf": {"life": 48, "speed": 76, "wound": 11, "leaves": "medium", "size": 66, "weight": 2,
             "rush": (3.2, 0.5, 0.6, 345)},
    "stump": {"life": 140, "speed": 34, "wound": 14, "leaves": "medium", "size": 78, "weight": 6,
              "attack": "roots"},
    "watcher": {"life": 42, "speed": 64, "wound": 6, "leaves": "medium", "size": 60, "weight": 1.5,
                "stop": 290, "attack": "fan"},
    "snuffer": {"life": 95, "speed": 66, "wound": 13, "leaves": "medium", "size": 68, "weight": 3,
                "attack": "ring"},
    "brood": {"life": 115, "speed": 50, "wound": 10, "leaves": "brood", "size": 74, "weight": 4,
              "attack": "spit"},
    "wraith": {"life": 190, "speed": 82, "wound": 16, "leaves": "large", "size": 74, "weight": 3,
               "attack": "hunters"},
}
# From afar: ticks between two, reach, what is thrown, how fast, how many (more for each tier), how
# far apart. A ring goes all around; roots come out of the ground under the light, after a warning.
ATTACKS = {
    "fan": {"every": 150, "reach": 440, "throws": "dark_shot", "speed": 165, "count": (1, 2), "spread": 15},
    "spit": {"every": 210, "reach": 360, "throws": "dark_shot", "speed": 150, "count": (3, 1), "spread": 18},
    "ring": {"every": 230, "reach": 340, "throws": "dark_shot", "speed": 135, "count": (8, 3), "spread": 0},
    "hunters": {"every": 220, "reach": 520, "throws": "dark_hunter", "speed": 150, "count": (1, 1), "spread": 50},
    "roots": {"every": 240, "reach": 430, "throws": "roots", "speed": 0, "count": (1, 0), "spread": 0},
}
SHOTS = {"dark_shot": 6, "dark_hunter": 8, "roots": 12}   # the wound of each
ROOTS = {"radius": 62, "warning": 55, "lasts": 14}         # ticks between the mark and the blow
# A later night sends the same ones, stronger: (life, speed, wound) times this, and other eyes.
TIERS = {1: (1, 1, 1), 2: (2.5, 1.1, 1.3), 3: (7, 1.2, 1.7)}
ELITE = (14, 0.9, 1.5, 1.7)   # life, speed, wound, size of the one that carries a gift
GIANTS = {
    "great_moth": {"life": 2600, "speed": 92, "wound": 18, "size": 190, "at": 300,
                   "rush": (4.0, 0.7, 0.8, 400), "ring": (170, 10, 150, 9), "also": ["hunters"]},
    "walker": {"life": 11000, "speed": 50, "wound": 24, "size": 230, "at": 600,
               "ring": (130, 16, 160, 11), "also": ["roots"]},
    "eclipse": {"life": 28000, "speed": 74, "wound": 30, "size": 260, "at": 840,
                "rush": (5.0, 0.8, 0.9, 420), "ring": (110, 20, 185, 13), "also": ["roots", "hunters"]},
}
GIANTS_AGAIN = (1080, 180)    # after dawn, one of them in turn: the first second, and how often
# What comes is stronger as time goes, whatever the hour it was written for: (field, share of it a
# minute, compound, from which second, at most). The hero gains by steps that cost more and more;
# the life of the dark is compound: slowly ahead of the hero in the night, far ahead after dawn.
# Its limits are only there for life to remain a number the engine can hold: nobody lasts that long.
GROWTH = [
    ("health.Health", 0.075, True, 0, 50), ("health.Health", 0.22, True, NIGHT, 500),
    ("combat2d.ContactDamage.amount", 0.06, False, 0, 0), ("combat2d.ContactDamage.amount", 0.12, False, NIGHT, 0),
    ("follow2d.Chase.speed", 0.012, False, 0, 1.6),
]
SHOTS_GROW = 0.06             # and the wound of what they throw, a minute
# After dawn the light burns down by itself, from this second: life a second lost, more each minute.
# Whatever the hero has become, the night ends.
BURNS_DOWN = (960, 1.0)
LEAVES = {  # table: (what, chance, how many, around)
    "small": [("gem_1", 0.6, 1, 0), ("heal", 0.004, 1, 0), ("wax", 0.016, 1, 6), ("magnet", 0.0012, 1, 0)],
    "medium": [("gem_2", 1, 1, 0), ("heal", 0.012, 1, 0), ("wax", 0.05, 1, 6), ("magnet", 0.003, 1, 0)],
    "large": [("gem_3", 1, 1, 0), ("heal", 0.015, 1, 0), ("wax", 0.08, 1, 6)],
    "brood": [("gem_2", 1, 1, 0), ("moth_2", 1, 4, 24)],
    "elite": [("gem_3", 1, 2, 20), ("gift", 1, 1, 0), ("wax", 1, 3, 30)],
    "giant": [("gem_3", 1, 14, 90), ("gift", 1, 1, 0), ("wax", 1, 14, 80), ("heal", 1, 1, 40)],
}
GEMS = {"gem_1": 4, "gem_2": 8, "gem_3": 20}
HEAL = 25

# --- the night: (from, to, creature, how many at once, seconds between, arc, scatter) ------------------
# A name that ends with _2 or _3 is of that tier. An arc of 360 closes a ring around the hero.
CROWD = 260           # alive at once, at most
RING = (900, 980)     # how far they appear: out of sight on the longest phone
WAVES = [
    (0, 70, "shade", 2, 2.0, 60, 40), (25, 150, "moth", 4, 7, 0, 60),
    (60, 190, "shade", 4, 2.2, 90, 50), (80, 250, "watcher", 1, 11, 360, 0),
    (100, 250, "crawler", 2, 2.8, 120, 50), (140, 300, "stump", 1, 14, 360, 0),
    (180, 330, "shade_2", 3, 2.3, 120, 50), (195, 340, "crow", 4, 5, 20, 60),
    (215, 370, "wolf", 2, 4.4, 180, 40), (240, 241, "shade_2", 26, 1, 360, 20),
    (250, 440, "watcher", 2, 10, 360, 30), (290, 460, "snuffer", 1, 9, 360, 0),
    (300, 460, "stump", 2, 6, 360, 40), (310, 450, "moth_2", 6, 4.4, 0, 80),
    (350, 560, "shade_2", 5, 2.2, 360, 50), (400, 560, "brood", 1, 7, 360, 0),
    (420, 600, "wolf_2", 3, 4.4, 120, 50), (430, 610, "crawler_2", 4, 3.2, 360, 50),
    (440, 620, "watcher_2", 2, 8, 360, 30), (480, 481, "moth_2", 50, 1, 360, 30),
    (540, 730, "snuffer", 3, 4.4, 180, 50), (560, 740, "brood", 2, 6, 360, 40),
    (600, 780, "shade_3", 5, 2.2, 360, 60), (610, 780, "crow_2", 8, 4.4, 40, 70),
    (690, 850, "wraith", 2, 3.6, 360, 50), (700, 850, "stump_2", 2, 5, 360, 50),
    (720, 721, "shade_3", 46, 1, 360, 30), (780, 900, "wolf_3", 3, 3.4, 360, 60),
    (780, 900, "watcher_2", 3, 5, 360, 40), (800, 900, "snuffer_2", 3, 3.4, 360, 60),
    (840, 900, "wraith_2", 3, 3.4, 360, 60), (850, 900, "moth_3", 12, 3, 90, 90),
    # ... and after dawn, until the light goes out.
    (900, LONGEST, "wraith_2", 2, 4, 360, 60), (903, LONGEST, "snuffer_2", 3, 5, 360, 60),
    (906, LONGEST, "watcher_2", 3, 7, 360, 40), (909, LONGEST, "stump_2", 2, 7, 360, 50),
    (912, LONGEST, "wolf_3", 3, 4, 360, 60), (915, LONGEST, "crow_2", 8, 7, 40, 70),
    (918, LONGEST, "moth_3", 10, 7, 90, 90), (900, LONGEST, "shade_3", 5, 2.2, 360, 60),
]
ELITES = [(80, "shade"), (165, "crawler"), (270, "wolf"), (390, "stump"), (510, "wolf_2"),
          (660, "snuffer"), (750, "wraith")]
ELITES_AGAIN = (960, 120)     # after dawn, the last two in turn

# --- the places: how their creatures compare, and what opens them ----------------------------------------
PLACES = {
    "glade": {"life": 1.0, "opens": None},
    "causeway": {"life": 1.05, "opens": ("best_time", 540), "width": 1000},
    "ruins": {"life": 1.5, "opens": ("best_time", 720)},
}
HEROES = {
    "wick": {"weapon": "spark", "opens": None, "gives": [("power", {"share": 0.10})]},
    "lantern": {"weapon": "halo", "opens": ("best_time", 300),
                "gives": [("vigor", {"add": 30}), ("speed", {"share": -0.06})]},
    "swarm": {"weapon": "flies", "opens": ("best_time", 480),
              "gives": [("speed", {"share": 0.12}), ("vigor", {"add": -15})]},
    "vigil": {"weapon": "beam", "opens": ("dawns", 1),
              "gives": [("area", {"share": 0.12}), ("duration", {"share": 0.12})]},
}

# --- the words ----------------------------------------------------------------------------------------
NAMES = {
    "spark": ("Étincelle", "Spark"), "halo": ("Halo", "Halo"), "flies": ("Lucioles", "Fireflies"),
    "beam": ("Phare", "Lighthouse"), "embers": ("Braises", "Embers"), "bolt": ("Éclair", "Lightning"),
    "shards": ("Éclats de miroir", "Mirror shards"), "moths": ("Phalènes", "Pale moths"),
    "spark_best": ("Étoile filante", "Falling star"), "halo_best": ("Soleil intérieur", "Inner sun"),
    "flies_best": ("Constellation", "Constellation"), "beam_best": ("Grand phare", "Great beacon"),
    "embers_best": ("Brasier", "Blaze"), "bolt_best": ("Orage", "Thunderstorm"),
    "shards_best": ("Miroir brisé", "Broken mirror"), "moths_best": ("Nuée de soie", "Silken swarm"),
    "haste": ("Souffle", "Breath"), "vigor": ("Cire épaisse", "Thick wax"),
    "mend": ("Regain", "Renewal"), "duration": ("Longue mèche", "Long wick"),
    "area": ("Prisme", "Prism"), "power": ("Ardeur", "Ardour"), "speed": ("Pas léger", "Light step"),
    "pull": ("Aimant", "Lodestone"),
    "oil": ("Huile claire", "Clear oil"), "wool": ("Manteau de laine", "Woollen coat"),
    "lens": ("Lentille", "Lens"), "bellows": ("Soufflet", "Bellows"),
    "mirror": ("Miroir poli", "Polished mirror"), "boots": ("Bottes usées", "Worn boots"),
    "wisdom": ("Carnet de veille", "Watch diary"), "dice": ("Dés d'os", "Bone dice"),
    "wick": ("Mèche", "Wick"), "lantern": ("Falot", "Lantern"), "swarm": ("Nuée", "Swarm"),
    "vigil": ("Vigie", "Vigil"),
    "glade": ("La clairière", "The glade"), "causeway": ("La chaussée", "The causeway"),
    "ruins": ("Les ruines", "The ruins"),
    "great_moth": ("La Grande Phalène", "The Great Moth"), "walker": ("Le Marcheur d'écorce", "The Bark Walker"),
    "eclipse": ("L'Éteigneur", "The Snuffer"),
}
TELLS = {
    "spark": ("Vole vers l'ennemi le plus proche.", "Flies to the nearest enemy."),
    "halo": ("Brûle et repousse tout ce qui approche.", "Burns and pushes back all that comes near."),
    "flies": ("Tournent autour de vous.", "Circle around you."),
    "beam": ("Un rayon qui balaie la nuit.", "A beam that sweeps the night."),
    "embers": ("Des flaques de feu sous l'ennemi.", "Pools of fire under the enemy."),
    "bolt": ("Frappe les plus robustes.", "Strikes the toughest."),
    "shards": ("Une gerbe courte et brutale.", "A short and brutal spray."),
    "moths": ("Cherchent leur proie.", "Seek their prey."),
    "haste": ("Armes plus rapides", "Faster weapons"), "vigor": ("Vie", "Life"),
    "mend": ("Vie par seconde", "Life a second"), "duration": ("Durée des feux", "Fires last"),
    "area": ("Taille des feux", "Size of fires"), "power": ("Dégâts", "Damage"),
    "speed": ("Vitesse", "Speed"), "pull": ("Portée de ramassage", "Gathering reach"),
    "armor": ("Dégâts subis", "Wounds taken"), "wisdom": ("Expérience", "Experience"),
    "wick": ("Dégâts +10 %", "Damage +10%"), "lantern": ("Vie +30, vitesse -6 %", "Life +30, speed -6%"),
    "swarm": ("Vitesse +12 %, vie -15", "Speed +12%, life -15"),
    "vigil": ("Feux plus grands et plus longs", "Larger, longer fires"),
    "glade": ("Vaste et douce", "Wide and gentle"), "causeway": ("Étroite : pas de détour", "Narrow: no way round"),
    "ruins": ("Les ombres y sont anciennes", "The shadows there are old"),
}
NUMBERS = {"damage": ("Dégâts", "Damage"), "count": ("Nombre", "Number"),
           "cooldown": ("Attente", "Wait"), "pierce": ("Traverse", "Goes through"),
           "size": ("Taille", "Size"), "life": ("Durée", "Lasts")}

WIDTH, HEIGHT = 1280, 720
THEME = Theme(
    screen=(WIDTH, HEIGHT), font="font", title_font="title", title_colour=(255, 222, 150),
    title_size=100, heading_size=54, style="mark", row_style="mark", text=(226, 230, 244),
    fill=(16, 20, 36, 220), focus_fill=(46, 48, 78, 240), edge=(92, 104, 150, 150),
    focus_edge=(255, 214, 130, 255), accent=(255, 206, 110), badge="diamond",
    shade=(3, 4, 12, 196), button=(340, 56), button_gap=8, title_at=(0.5, 0.24), menu_at=(0.5, 0.7),
    fade_colour=(2, 3, 8))
WARM, PALE, DIM = (255, 222, 150), (226, 230, 244), (150, 160, 196)
EYES = {1: (255, 255, 255), 2: (255, 196, 70), 3: (255, 84, 74)}
ICON = {name: i for i, name in enumerate(
    [*WEAPONS, *(w + "_best" for w in WEAPONS), *STRENGTHS, "heal", "wax"])}
WORKSHOP_ICON = {"oil": "vigor", "wool": "heal", "lens": "power", "bellows": "haste",
                 "mirror": "area", "boots": "speed", "wisdom": "spark_best", "dice": "wax"}
PLACE_NAMES, HERO_NAMES = list(PLACES), list(HEROES)
WORDS = {"fr": {}, "en": {}}


def say(key, french, english):
    """Adds a text of the game and gives its key."""
    WORDS["fr"][key], WORDS["en"][key] = french, english
    return key


def wrapped(text, wide):
    """The same words, on lines of at most `wide` letters."""
    made = []
    for line in text.split("\n"):
        now = ""
        for word in line.split(" "):
            if now and len(now) + 1 + len(word) > wide:
                made.append(now)
                now = word
            else:
                now = f"{now} {word}".strip()
        made.append(now)
    return "\n".join(made)


# --- small parts --------------------------------------------------------------------------------------

def named(name, components):
    return {"name": name, "components": components}


def value(field, base, per=0.0, stat=None, **more):
    """A number worked out from a level and the strengths, written on the entity or its owner."""
    made = {"field": field, "base": base, **more}
    if per:
        made["per_level"] = per
    if stat:
        made["stat"] = stat
    return {"stats.Value": made}


def gives(field, base, per=0.0, stat=None, **more):
    """A number of what a weapon makes, worked out the same way."""
    return {"autofire.Give": {"field": field, "value": base},
            **value("autofire.Give.value", base, per, stat, **more)}


def sprite(atlas, frame, width, height=None, layer=0, colour=(255, 255, 255), **more):
    made = {"atlas": atlas, "frame": frame, "width": width, "height": height or width,
            "layer": layer, **more}
    made.update({n: c for n, c in zip(("red", "green", "blue"), colour) if c != 255})
    return {"sprite2d.Sprite": made}


def shine(name, size, layer=0, colour=(255, 255, 255), atlas="pieces", **more):
    """A light thing: it keeps its colours in the dark and adds to what is under it."""
    frame = art.PIECES[name] if atlas == "pieces" else 0
    return sprite(atlas, frame, size, None, layer, colour, unlit=True, additive=True, **more)


def copies(source, target, tag=None, onto=None, **more):
    made = {"source": source, "target": target, "copy": True, **more}
    if tag:
        made["from"] = tag
    if onto:
        made["onto"] = onto
    return {"bind.Bind": made}


def follows(source, target, low, high, out_low, out_high, tag=None, onto=None, **more):
    made = {"source": source, "target": target, "low": low, "high": high, "out_low": out_low,
            "out_high": out_high, **more}
    if tag:
        made["from"] = tag
    if onto:
        made["onto"] = onto
    return {"bind.Bind": made}


def on(action, source, field, number, **more):
    """When an action comes, a number of a tagged entity changes."""
    return {"rules.OnAction": {"action": action, "source": source, "field": field, "value": number,
                               **more}}


# --- the weapons: prefabs ---------------------------------------------------------------------------------

def shot(colour, size, body, life, atlas_piece="soft", speed_to=None, **projectile):
    return {"transform2d.Position": {}, "transform2d.Velocity": {}, "lifetime.Lifetime": {"ticks": life},
            "collision2d.Collider": {"width": body, "height": body, "layer": ["light"], "mask": []},
            "combat2d.Projectile": {"layers": ["enemy"], "hit_prefab": "hit", **projectile},
            **shine(atlas_piece, size, 30, colour)}


def number(spec, name, default=0):
    """(at level 1, more at each level) of a number of a weapon, evolved or not."""
    found = spec.get(name, default)
    return found if isinstance(found, tuple) else (found, 0)


def carried(name, action, levels, parts, body=None, start=0):
    """A weapon as an entity of the scene: it follows the hero, works from its first level on, and
    takes one of the places for weapons."""
    base = name.removesuffix("_best")
    return {"components": {
        "tag.Tag": {"tag": f"w_{name}"}, "transform2d.Position": {},
        "follow2d.Follow": {"target": "hero", "stiffness": 1},
        "stats.Level": {"max": levels, "action": action, "gate": True, "level": start},
        "stats.Modifier": {"stat": "weapons", "add": 1, "flat": True}, **(body or {})},
        "parts": [{"components": part} for part in [*parts, beyond(
            base, {"stat": "power", "share": MORE_DAMAGE, "own": True}, f"m_{base}" if base == name else None)]]}


def beyond(name, gain, tag=None):
    """What goes on without end once the last level is reached: its own level, and what it gives."""
    return {**({"tag.Tag": {"tag": tag}} if tag else {}),
            "stats.Level": {"max": ENDLESS, "action": f"more_{name}"}, "stats.Modifier": gain}


def gun_parts(spec, life=None):
    """What every weapon that throws something has in common."""
    cooldown, count = number(spec, "cooldown"), number(spec, "count", 1)
    parts = [value("autofire.AutoFire.cooldown", *cooldown, "haste", on_owner=True, inverse=True,
                   whole=True, low=3),
             gives("combat2d.Projectile.damage", *number(spec, "damage"), "power", whole=True)]
    if count != (1, 0):
        parts.append(value("autofire.AutoFire.count", *count, on_owner=True, whole=True, low=1))
    if "pierce" in spec:
        parts.append(gives("combat2d.Projectile.pierce", *number(spec, "pierce"), whole=True))
    if "life" in spec or life:
        parts.append(gives("lifetime.Lifetime.ticks", *number(spec, "life", life), "duration", whole=True))
    if "size" in spec:
        parts.append(gives("transform2d.Scale.factor", *number(spec, "size"), "area"))
    return parts


def weapon(name, spec, evolved):
    """The prefab of a weapon, and those of what it makes: {name: prefab}."""
    key = name + ("_best" if evolved else "")
    levels = 1 if evolved else LEVELS
    action = f"best_{name}" if evolved else f"up_{name}"
    fires = {"target_layer": ["enemy"], "prefab": f"shot_{key}", "cooldown": number(spec, "cooldown")[0],
             "count": int(number(spec, "count", 1)[0]), "action": f"fires_{name}"}
    damage = number(spec, "damage")
    made, body, parts = {}, {}, []
    if name == "spark":
        fires.update({"range": 520, "projectile_speed": 470, "spread": 9})
        made[f"shot_{key}"] = shot((255, 214, 120), 40 if evolved else 26, 18 if evolved else 12, 75,
                                   knock=45, **({"splash_radius": 44} if evolved else {}))
        if evolved:
            made[f"shot_{key}"]["particles2d.Emitter"] = {
                "rate": 40, "lifetime": 0.35, "speed": 14, "size": 12, "end_size": 2, "red": 255,
                "green": 196, "blue": 90, "unlit": True, "alpha": 170, "layer": 29, "max": 16}
        parts = gun_parts(spec)
    elif name == "beam":
        fires.update({"range": 0, "aim": 3, "turn": 10, "projectile_speed": 640, "spread": 180})
        made[f"shot_{key}"] = shot((160, 214, 255), 44 if evolved else 32, 30 if evolved else 22, 40,
                                   knock=24)
        parts = gun_parts(spec, 40)
    elif name == "shards":
        fires.update({"range": 0 if evolved else 260, "aim": 3 if evolved else 0, "turn": 7,
                      "projectile_speed": 540, "spread": 20 if evolved else 11})
        made[f"shot_{key}"] = shot((255, 255, 255), 30, 16, 24, "shard", knock=110)
        made[f"shot_{key}"]["sprite2d.Sprite"]["additive"] = False
        made[f"shot_{key}"]["transform2d.Rotation"] = {}
        made[f"shot_{key}"]["tween2d.Tween"] = {"field": "transform2d.Rotation.angle", "from": 0,
                                                "to": 540, "ticks": 60}
        parts = gun_parts(spec)
    elif name == "moths":
        fires.update({"range": 0, "aim": 2, "projectile_speed": 250, "spread": 360 / 7})
        made[f"shot_{key}"] = {**shot((255, 190, 234), 38 if evolved else 30, 18, 190, "moth",
                                      homing=0.11, knock=20),
                               "sprite2d.SpriteAnimation": {"first_frame": art.PIECES["moth"],
                                                            "frame_count": 3, "ticks_per_frame": 5}}
        parts = gun_parts(spec)
    elif name == "embers":
        fires.update({"range": 330, "place": True, "targeting": 5, "projectile_speed": 0})
        wide = 2 * POOL_RADIUS
        made[f"shot_{key}"] = {
            "transform2d.Position": {}, "transform2d.Scale": {}, "lifetime.Lifetime": {"ticks": 150},
            "collision2d.Collider": {"width": wide, "height": wide, "layer": ["light"], "mask": []},
            "combat2d.ContactDamage": {"layers": ["enemy"], "round": True, "scaled": True,
                                       "cooldown": POOL_EVERY},
            **shine("", wide * 1.15, -3, (255, 120, 50), "aura", alpha=150),
            "particles2d.Emitter": {"rate": 16, "lifetime": 0.8, "speed": 26, "spread": 50,
                                    "gravity_y": -40, "area_width": wide * 0.8,
                                    "area_height": wide * 0.6, "size": 10, "end_size": 2, "red": 255,
                                    "green": 140, "blue": 50, "unlit": True, "layer": 28, "max": 20}}
        parts = gun_parts(spec)
        parts[1] = gives("combat2d.ContactDamage.amount", *damage, "power", whole=True)
    elif name == "bolt":
        fires.update({"range": 470, "place": True, "targeting": 3, "projectile_speed": 0})
        made[f"shot_{key}"] = {
            "transform2d.Position": {}, "transform2d.Scale": {}, "transform2d.Velocity": {},
            "lifetime.Lifetime": {"ticks": 3},
            "collision2d.Collider": {"width": 24, "height": 24, "layer": ["light"], "mask": []},
            "combat2d.Projectile": {"layers": ["enemy"], "splash_radius": STRIKE_RADIUS, "scaled": True,
                                    "hit_prefab": "strike", "knock": 60}}
        parts = gun_parts(spec)
    elif name == "halo":
        wide = 2 * HALO_RADIUS
        body = {"collision2d.Collider": {"width": wide, "height": wide, "layer": ["light"], "mask": []},
                "combat2d.ContactDamage": {
                    "layers": ["enemy"], "round": True, "scaled": True, "cooldown": HALO_EVERY,
                    "knock": 70, **({"speed_factor": 0.7, "speed_ticks": 40} if evolved else {})},
                "transform2d.Scale": {},
                **shine("", wide * 1.1, -2, (255, 186, 92), "aura", alpha=0),
                **follows("stats.Level.level", "sprite2d.Sprite.alpha", 0, 1, 0, 120 if evolved else 84)}
        parts = [value("combat2d.ContactDamage.amount", *damage, "power", on_owner=True, whole=True),
                 value("transform2d.Scale.factor", *number(spec, "size"), "area", on_owner=True)]
    elif name == "flies":
        # The level gives the count, the count says which of the flies are there.
        body = {"rules.Number": {}, **value("rules.Number.value", 0, number(spec, "count")[1], f"{key}_count",
                                            whole=True)}
        parts = [{"stats.Modifier": {"stat": f"{key}_count", "add": number(spec, "count")[0], "flat": True}}]
        for rank in range(int(number(spec, "count")[0] + number(spec, "count")[1] * (levels - 1))):
            parts.append({
                "transform2d.Position": {}, "transform2d.Hidden": {}, "transform2d.Disabled": {},
                "follow2d.Orbit": {"target": "hero", "radius": FLY_RING * (1.4 if evolved else 1),
                                   "speed": FLY_SPEED, "rank": rank, "count": 0},
                "collision2d.Collider": {"width": 26, "height": 26, "layer": ["light"], "mask": []},
                "combat2d.ContactDamage": {"layers": ["enemy"], "cooldown": FLY_EVERY, "knock": 80},
                **copies("rules.Number.value", "follow2d.Orbit.count", from_owner=True),
                **value("combat2d.ContactDamage.amount", *damage, "power", whole=True),
                **shine("soft", 46 if evolved else 38, 31, (190, 255, 130)),
                "particles2d.Emitter": {"rate": 22, "lifetime": 0.4, "speed": 6, "size": 12, "end_size": 2,
                                        "red": 170, "green": 255, "blue": 110, "alpha": 130,
                                        "unlit": True, "layer": 29, "max": 12}})
    if name not in ("halo", "flies"):
        body = {"autofire.AutoFire": fires}
    entity = carried(key, action, levels, parts, body)
    if name == "flies":
        entity["components"]["stats.Level"]["gate"] = False
    return {f"weapon_{key}": entity, **{other: {"components": parts} for other, parts in made.items()}}


# --- the creatures -----------------------------------------------------------------------------------------

def creature(kind, tier=1, elite=False, hard=1.0):
    spec = CREATURES[kind]
    life, speed, wound = (a * b for a, b in zip((spec["life"], spec["speed"], spec["wound"]), TIERS[tier]))
    size, weight, leaves = spec["size"], spec["weight"], spec["leaves"]
    if elite:
        life, speed, wound = life * ELITE[0], speed * ELITE[1], wound * ELITE[2]
        size, weight, leaves = size * ELITE[3], weight * 6, "elite"
    body = round(size * 0.52)
    chase = {"target": "hero", "speed": round(speed, 1), "accel": 420, "sway": spec.get("sway", 14)}
    if "rush" in spec:
        chase.update(zip(("rush_every", "rush_pause", "rush_time", "rush_speed"), spec["rush"]))
    if "stop" in spec:
        chase["stop"] = spec["stop"]
    total = max(round(life * hard), 1)
    made = {"transform2d.Position": {}, "transform2d.Velocity": {}, "follow2d.Chase": chase,
            "crowd2d.Apart": {"radius": round(size * 0.3, 1), "weight": weight},
            "collision2d.Collider": {"width": body, "height": body, "layer": ["enemy"], "mask": []},
            "health.Health": {"amount": total, "max": total},
            "combat2d.ContactDamage": {"amount": round(wound), "layers": ["hero"], "cooldown": 34},
            "combat2d.Drop": {"table": leaves}, "sprite2d.Facing": {"threshold": 12},
            **sprite("creatures", list(CREATURES).index(kind) * art.FRAMES, size, None, 10,
                     (255, 176, 250) if elite else EYES[tier], unlit=True),
            "sprite2d.SpriteAnimation": {"first_frame": list(CREATURES).index(kind) * art.FRAMES,
                                         "frame_count": art.FRAMES, "ticks_per_frame": 9}}
    if "attack" in spec:
        made["autofire.AutoFire"] = attack(spec["attack"], tier + elite)
    if elite:
        made["light2d.Light"] = {"radius": 130, "red": 255, "green": 120, "blue": 240, "intensity": 0.8}
        # The one that carries a gift defends it, whatever it is.
        made.setdefault("autofire.AutoFire", attack("ring", tier))
    return made


def attack(name, tier=1, every=None):
    """What a creature does from afar, as an autofire.AutoFire: nothing while the light is too far."""
    spec = ATTACKS[name]
    count = spec["count"][0] + spec["count"][1] * (tier - 1)
    made = {"range": spec["reach"], "cooldown": every or spec["every"], "wait": (every or spec["every"]) // 2,
            "prefab": spec["throws"], "projectile_speed": spec["speed"], "target_layer": ["hero"]}
    if name == "roots":
        return {**made, "place": True}
    if name == "ring":
        return {**made, "aim": 3, "turn": 180 / count, "count": count, "spread": round(360 / count, 3)}
    return {**made, "count": count, "spread": spec["spread"]}


def giant(index, kind, hard=1.0):
    spec = GIANTS[kind]
    frame = index * art.FRAMES
    chase = {"target": "hero", "speed": spec["speed"], "accel": 260, "sway": 10}
    if "rush" in spec:
        chase.update(zip(("rush_every", "rush_pause", "rush_time", "rush_speed"), spec["rush"]))
    every, count, fast, hurt = spec["ring"]
    life = round(spec["life"] * hard)
    return {"tag.Tag": {"tag": f"giant_{index}"},
            "transform2d.Position": {}, "transform2d.Velocity": {}, "follow2d.Chase": chase,
            "crowd2d.Apart": {"radius": spec["size"] * 0.3, "weight": 60},
            "collision2d.Collider": {"width": spec["size"] * 0.55, "height": spec["size"] * 0.6,
                                     "layer": ["enemy"], "mask": []},
            "health.Health": {"amount": life, "max": life, "on_zero": f"giant_{index}_falls"},
            "combat2d.ContactDamage": {"amount": spec["wound"], "layers": ["hero"], "cooldown": 34},
            "combat2d.Drop": {"table": "giant"}, "sprite2d.Facing": {"threshold": 12},
            "autofire.AutoFire": {"range": 0, "aim": 3, "turn": 360 / count * 0.5, "count": count,
                                  "spread": round(360 / count, 3), "cooldown": every, "wait": every,
                                  "prefab": f"dark_ring_{index}", "projectile_speed": fast,
                                  "target_layer": ["hero"], "action": "giant_shoots"},
            **sprite("giants", frame, spec["size"], None, 14, ((255, 150, 220), (170, 255, 150),
                                                               (255, 90, 70))[index], unlit=True),
            "sprite2d.SpriteAnimation": {"first_frame": frame, "frame_count": art.FRAMES,
                                         "ticks_per_frame": 11},
            "light2d.Light": {"radius": 260, "red": 255, "green": 90, "blue": 110, "intensity": 0.7}}


def giant_parts(kind):
    """The other attacks of a giant: each shoots on its own, from where the giant is."""
    return [{"components": {"transform2d.Position": {}, "transform2d.Attach": {}, "autofire.AutoFire": {
        **attack(name, 3, 170 + 60 * i), "range": 900}}} for i, name in enumerate(GIANTS[kind]["also"])]


def wounds(field, amount):
    """The wound of what is thrown: more and more as the night goes."""
    return value(field, amount, 0, "dread", whole=True)


def dark_shot(wound, size=30, life=330):
    return {"transform2d.Position": {}, "transform2d.Velocity": {}, "lifetime.Lifetime": {"ticks": life},
            "collision2d.Collider": {"width": 13, "height": 13, "layer": ["dark"], "mask": []},
            "combat2d.Projectile": {"layers": ["hero"], "damage": wound},
            **wounds("combat2d.Projectile.damage", wound),
            **sprite("pieces", art.PIECES["dark"], size, None, 32, unlit=True)}


def dark_hunter(wound):
    """It turns after the light, slowly: to be outrun, or led astray."""
    made = dark_shot(wound, 36, 300)
    made["combat2d.Projectile"]["homing"] = 0.022
    made["sprite2d.Sprite"].update({"green": 150, "blue": 255, "red": 210})
    made["particles2d.Emitter"] = {"rate": 24, "lifetime": 0.45, "speed": 8, "size": 13, "end_size": 2,
                                   "red": 170, "green": 70, "blue": 220, "alpha": 150, "unlit": True,
                                   "layer": 31, "max": 14}
    return made


def roots(wound):
    """A mark on the ground that fills, then the blow: what still stands there is hurt, once."""
    wide, warning, lasts = 2 * ROOTS["radius"], ROOTS["warning"], ROOTS["lasts"]
    return {"transform2d.Position": {}, "transform2d.Scale": {"factor": 0.3},
            "lifetime.Lifetime": {"ticks": warning + lasts},
            "collision2d.Collider": {"width": wide, "height": wide, "layer": ["dark"], "mask": []},
            "combat2d.ContactDamage": {"amount": wound, "layers": ["hero"], "round": True, "wait": warning,
                                       "cooldown": 600},
            **wounds("combat2d.ContactDamage.amount", wound),
            **shine("", wide * 1.15, -2, (255, 60, 90), "aura", alpha=150),
            "tween2d.Tween": {"field": "transform2d.Scale.factor", "from": 0.3, "to": 1, "ticks": warning,
                              "easing": 2}}


ROOTS_PARTS = [
    # The edge of the danger is there from the start; the blow is a flash.
    {"components": {"transform2d.Position": {}, "transform2d.Attach": {},
                    **shine("", 2 * ROOTS["radius"] * 1.15, -3, (200, 40, 80), "aura", alpha=70)}},
    {"components": {"transform2d.Position": {}, "transform2d.Attach": {},
                    **shine("", 2 * ROOTS["radius"] * 1.5, 33, (255, 120, 130), "glow", alpha=0),
                    "tween2d.Track": {"field": "sprite2d.Sprite.alpha", "keys": 4, "t0": 0, "v0": 0,
                                      "t1": ROOTS["warning"] - 1, "v1": 0, "t2": ROOTS["warning"] + 2, "v2": 255,
                                      "t3": ROOTS["warning"] + ROOTS["lasts"], "v3": 0}}},
]


# --- every prefab ------------------------------------------------------------------------------------------

def burst(colour, count, speed, life, size, ticks=50, **more):
    return {"transform2d.Position": {}, "lifetime.Lifetime": {"ticks": ticks},
            "particles2d.Emitter": {"rate": 0, "burst": count, "lifetime": life, "speed": speed,
                                    "speed_spread": speed * 0.6, "drag": 0.8, "size": size, "end_size": 1,
                                    "red": colour[0], "green": colour[1], "blue": colour[2],
                                    "unlit": True, "layer": 33, "max": count, **more}}


def pickup_prefab(name, size, radius=12, glow=True, **pickup):
    look = sprite("pieces", art.PIECES[name], size, None, 4, unlit=True)
    return {"transform2d.Position": {}, "pickup.Pickup": {"radius": radius, **pickup}, **look}


def hero_prefab(bot):
    """The hero, with what belongs to it: its numbers, its light, its bar of life."""
    steer = ({"crowd2d.Weave": {"speed": HERO["speed"], "away": ["enemy", "dark"], "away_reach": BOT_REACH,
                                "toward": "gem", "toward_reach": 420, "pull": 0.75, "turn": 0.25,
                                "home": "centre", "leash": 1500}} if bot else
             {"action_control.Controlled": {"speed": HERO["speed"], "acceleration": 1500}})
    speed = "crowd2d.Weave.speed" if bot else "action_control.Controlled.speed"
    parts = [
        value(speed, HERO["speed"], 0, "speed", on_owner=True),
        value("health.Health.max", HERO["life"], 0, "vigor", on_owner=True, whole=True, low=1),
        value("health.Health.armor", 0, 0, "armor", on_owner=True, whole=True),
        value("health.Mend.per_second", 0, 0, "mend", on_owner=True),
        value("pickup.Collector.pull_radius", HERO["pull"], 0, "pull", on_owner=True),
        # Its light is its life: it shrinks with it.
        {**follows("health.Health.share", "light2d.Light.radius", 0, 1, HERO["light_dying"], HERO["light"],
                   from_owner=True, onto_owner=True)},
        {"transform2d.Position": {}, "transform2d.Attach": {}, "tag.Tag": {"tag": "hero_glow"},
         **shine("", 210, 3, (255, 190, 110), "glow", alpha=110)},
        {"transform2d.Position": {}, "transform2d.Attach": {"offset_x": -27, "offset_y": 38},
         **sprite("kit_plain", 0, 54, 6, 39, (20, 22, 36), unlit=True, pivot_x=0)},
        {"transform2d.Position": {}, "transform2d.Attach": {"offset_x": -26, "offset_y": 38},
         **sprite("kit_plain", 0, 52, 4, 40, (255, 196, 96), unlit=True, pivot_x=0),
         "ui.Bar": {"length": 52, "thickness": 4},
         **copies("health.Health.share", "ui.Bar.value", from_owner=True)},
    ]
    return {"components": {
        "tag.Tag": {"tag": "hero"}, "transform2d.Position": {}, "transform2d.Velocity": {}, **steer,
        "camera2d.CameraTarget": {},
        "collision2d.Collider": {"width": 24, "height": 24, "layer": ["hero"], "mask": ["wall"]},
        "collision2d.Body": {},
        "health.Health": {"amount": HERO["life"], "max": HERO["life"], "despawn_on_zero": False,
                          "grace": HERO["grace"], "on_zero": "lose"},
        "health.Mend": {"per_second": 0}, **active("ended", True),
        "pickup.Collector": {"radius": 20, "pull_radius": HERO["pull"], "pull_speed": 520},
        "light2d.Light": {"radius": HERO["light"], "red": 255, "green": 214, "blue": 150, "flicker": 0.08},
        **sprite("spirits", 0, 62, None, 20, unlit=True),
        "sprite2d.SpriteAnimation": {"first_frame": 0, "frame_count": art.FRAMES, "ticks_per_frame": 8},
        "sprite2d.Facing": {"threshold": 20},
        "particles2d.Emitter": {"rate": 26, "lifetime": 0.8, "speed": 12, "gravity_y": -30, "size": 11,
                                "end_size": 1, "red": 255, "green": 190, "blue": 90, "alpha": 150,
                                "unlit": True, "layer": 19, "area_width": 14, "area_height": 10}},
        "parts": [{"components": part} for part in parts]}


def prefabs(bot):
    made = {"hero": hero_prefab(bot)}
    for name, spec in WEAPONS.items():
        made.update(weapon(name, spec, False))
        made.update(weapon(name, spec["becomes"], True))
    simple = {
        "hit": burst((255, 226, 170), 5, 110, 0.28, 7, 24),
        "strike": {**burst((190, 200, 255), 12, 190, 0.35, 9, 14),
                   **shine("", 96, 34, (210, 220, 255), "bolt", pivot_y=1),
                   "light2d.Light": {"radius": 150, "red": 190, "green": 205, "blue": 255},
                   "tween2d.Tween": {"field": "sprite2d.Sprite.alpha", "from": 255, "to": 0, "ticks": 13}},
        "puff": burst((110, 118, 170), 7, 70, 0.5, 13, 40, additive=False),
        "burst": burst((255, 170, 240), 40, 260, 0.9, 16, 70),
        "fall": {**burst((255, 120, 100), 90, 420, 1.6, 24, 110),
                 "light2d.Light": {"radius": 500, "red": 255, "green": 160, "blue": 130},
                 "tween2d.Tween": {"field": "light2d.Light.intensity", "from": 1, "to": 0, "ticks": 80}},
        "heal": {**pickup_prefab("heal", 40, 14, value=0, action="healed")},
        "wax": pickup_prefab("wax", 32, 12, kind="wax", value=1, action="takes_wax"),
        "magnet": pickup_prefab("magnet", 40, 14, value=0, action="pulls_all"),
        "gift": {**pickup_prefab("gift", 54, 18, value=0, action="takes_gift"),
                 "light2d.Light": {"radius": 130, "red": 255, "green": 200, "blue": 110}},
        "dark_shot": dark_shot(SHOTS["dark_shot"]), "dark_hunter": dark_hunter(SHOTS["dark_hunter"]),
        "roots": roots(SHOTS["roots"]),
        **{f"dark_ring_{i}": dark_shot(spec["ring"][3], 34, 420) for i, spec in enumerate(GIANTS.values())},
    }
    simple["wax"]["pickup.Pickup"]["kind"] = "wax"
    for name, worth in GEMS.items():
        simple[name] = {**pickup_prefab(name, 25, 10, kind="xp", value=worth), "tag.Tag": {"tag": "gem"},
                        "lifetime.Lifetime": {"ticks": 60 * 100}}
    for place, spec in PLACES.items():
        for name in creatures_used():
            elite = name.startswith("elite_")
            kind, _, tier = name.removeprefix("elite_").partition("_")
            simple[f"{place}_{name}"] = creature(kind, int(tier or 1), elite, spec["life"])
        for i, kind in enumerate(GIANTS):
            simple[f"{place}_{kind}"] = giant(i, kind, spec["life"])
        simple[f"ground_{place}"] = {
            "transform2d.Position": {}, "scatter2d.Placed": {"scatter": "ground"},
            **sprite(f"ground_{place}", 0, 642, None, -20, pivot_x=0, pivot_y=0)}
        simple[f"scenery_{place}"] = {
            "transform2d.Position": {}, "scatter2d.Placed": {"scatter": "scenery"},
            **sprite("scenery", 0, 84, None, -5)}
    made.update({name: {"components": parts} for name, parts in simple.items()})
    made["roots"]["parts"] = ROOTS_PARTS
    for place in PLACES:
        for kind in GIANTS:
            made[f"{place}_{kind}"]["parts"] = giant_parts(kind)
    return made


def creatures_used():
    names = [wave[2] for wave in WAVES] + [f"elite_{name}" for _, name in ELITES]
    names += [what for table in LEAVES.values() for what, *_ in table
              if what.partition("_")[0] in CREATURES]
    return list(dict.fromkeys(names))


# --- what is kept between two nights --------------------------------------------------------------------------

KEPT = ["wax", "best_time", "dawns", "hero", "place", *WORKSHOP]


def record(key, field, stock=True):
    made = {"key": key, "source": f"kept_{key}", "field": field, "restore": True}
    return {"records.Record": {**made, "current": True} if stock else made}


def kept_things(selling):
    """The wax, and what it bought: in the workshop (selling) they can go up; in a night they give
    their strength."""
    made = [named("kept_wax", {"tag.Tag": {"tag": "kept_wax"}, "reserve.Reserve": {
        "kind": "wax", "amount": 0, "max": 1000000}, **record("wax", "reserve.Reserve.amount")})]
    for key, (stat, gain, levels, price, more) in WORKSHOP.items():
        level = {"max": levels}
        if selling:
            level.update({"action": f"buy_{key}", "kind": "wax", "cost": price, "cost_add": more,
                          "raised": "bought"})
        parts = {"tag.Tag": {"tag": f"kept_{key}"}, "stats.Level": level,
                 **record(key, "stats.Level.level")}
        if stat and not selling:
            parts["stats.Modifier"] = {"stat": stat, **gain}
        made.append(named(f"kept_{key}", parts))
    return made


# --- the cards of a level -----------------------------------------------------------------------------------------

def at_level(spec, name, level):
    base, per = number(spec, name)
    made = base + per * (level - 1)
    return math.floor(made + 1e-4) if name in ("count", "pierce", "damage", "cooldown", "life") else made


def shown_number(name, amount, language):
    if name in ("cooldown", "life"):
        text = f"{amount / 60:.2f}".rstrip("0").rstrip(".")
        return (text.replace(".", ",") if language == 0 else text) + " s"
    if name == "size":
        return f"{round(amount * 100)} %" if language == 0 else f"{round(amount * 100)}%"
    return str(round(amount))


def weapon_text(name, spec, level):
    """What a card says of a weapon: what it does at first, then what changes."""
    made = []
    for language in (0, 1):
        if level == 1:
            lines = [("Nouvelle arme", "New weapon")[language], "", wrapped(TELLS[name][language], 25)]
        else:
            lines = [(f"Niveau {level}", f"Level {level}")[language], ""]
            for what, words in NUMBERS.items():
                if what in spec and at_level(spec, what, level) != at_level(spec, what, level - 1):
                    old, new = (shown_number(what, at_level(spec, what, n), language)
                                for n in (level - 1, level))
                    lines.append(f"{words[language]} {old} > {new}")
        made.append("\n".join(lines))
    return made


def gain_text(gain, language):
    if "share" in gain:
        return f"+{round(gain['share'] * 100)}" + (" %" if language == 0 else "%")
    text = f"+{gain['add']}"
    return text.replace(".", ",") if language == 0 else text


def cards(only=None):
    """One card for each level of each weapon and strength. Its conditions: the level before it is
    reached and, for something new, there is room."""
    made = []

    def card(key, title, texts, icon, action, weight=1.0, **conditions):
        say(f"card.{key}", *texts)
        made.append(named(f"card_{key}", {"offer.Item": {
            "set": "cards", "weight": weight, "action": action, "title": say(f"name.{title}", *NAMES[title]),
            "text": f"card.{key}", "frame": ICON[icon], **conditions}}))
        return made[-1]["components"]

    def when(tag, low, high=None):
        return {"field": "stats.Level.level", "source": tag, "min": low, "max": low if high is None else high}

    def room(kind):
        return {"and_field": "rules.Number.value", "and_source": f"{kind}_carried", "and_max": SLOTS - 1}
    for name, spec in WEAPONS.items():
        allowed = 1.0 if only is None or name in only else 0.0
        for level in range(1, LEVELS + 1):
            first = card(f"{name}_{level}", name, weapon_text(name, spec, level), name, f"up_{name}",
                         allowed * (1.0 if level == 1 else 1.25), left=1,
                         **when(f"w_{name}", level - 1), **(room("weapons") if level == 1 else {}))
            if level == 1:  # (also when the hero starts with it)
                first["rules.OnAction"] = {"action": f"up_{name}", "own": True, "field": "offer.Item.left",
                                           "value": 0}
        pair = spec["with"]
        card(f"{name}_best", f"{name}_best",
             [f"Transformation\n\n{NAMES[name][i]} et {NAMES[pair][i]}\nne font plus qu'un." if i == 0 else
              f"Transformation\n\n{NAMES[name][i]} and {NAMES[pair][i]}\nbecome one." for i in (0, 1)],
             f"{name}_best", f"best_{name}", allowed * 6, left=1, **when(f"w_{name}", LEVELS),
             and_field="stats.Level.level", and_source=f"s_{pair}", and_min=1)
        # Then without end, what it is or what it has become.
        gain = round(MORE_DAMAGE * 100)
        for key, tag, level in ((name, f"w_{name}", LEVELS), (f"{name}_best", f"w_{name}_best", 1)):
            card(f"{key}_more", key, (f"Toujours plus vive\n\nDégâts +{gain} %", f"Ever brighter\n\nDamage +{gain}%"),
                 key, f"more_{name}", allowed * 0.9, **when(tag, level))
    for name, gain in STRENGTHS.items():
        for level in range(1, LEVELS + 1):
            texts = [("Force" if i == 0 else "Strength") + f" {level}/{LEVELS}\n\n"
                     f"{wrapped(TELLS[name][i], 25)}\n{gain_text(gain, i)}" for i in (0, 1)]
            if level == 1:
                weapon_of = next(w for w, spec in WEAPONS.items() if spec["with"] == name)
                texts = [text + ("\n\nTransforme : " if i == 0 else "\n\nTransforms: ") +
                         NAMES[weapon_of][i] for i, text in enumerate(texts)]
            card(f"{name}_{level}", name, texts, name, f"up_{name}", 0.9 if level == 1 else 1.0, left=1,
                 **when(f"s_{name}", level - 1), **(room("strengths") if level == 1 else {}))
        card(f"{name}_more", name, [("Sans limite" if i == 0 else "Without end") +
                                    f"\n\n{wrapped(TELLS[name][i], 25)}\n{gain_text(MORE[name], i)}" for i in (0, 1)],
             name, f"more_{name}", 0.8, **when(f"s_{name}", LEVELS))
    NAMES.setdefault("heal", ("Flamme vive", "Bright flame"))
    NAMES.setdefault("wax", ("Cire", "Wax"))
    card("heal", "heal", (f"Rend {HEAL} points de vie.", f"Gives {HEAL} life back."), "heal", "healed", 0.01)
    card("wax", "wax", ("10 morceaux de cire\npour l'atelier.", "10 pieces of wax\nfor the workshop."),
         "wax", "wax_card", 0.01)
    return made


def draft(kit):
    """The screen of the choice: three cards, taken with a key, the pointer or a finger."""
    made = [named("draft", {"tag.Tag": {"tag": "draft"}, "toggle.Toggle": {
        "turn_on": "draft_opens", "off": "draft_closes", "pauses": True}}),
        named("offer", {"tag.Tag": {"tag": "offer"}, "offer.Offer": {
            "set": "cards", "count": 3, "start": "level_up", "opened": "draft_opens",
            "picked": "draft_closes", "reroll": "reroll"}, **active("ended", True)}),
        kit._curtain("draft_shade", (3, 4, 12, 170), 0, shown("draft")),
        kit.heading("draft_title", say("draft.title", "La lueur grandit", "The glow grows"), (0.5, 0.5),
                    -286, shown("draft")),
        kit._controller("draft")]
    for i in range(3):
        x = (i - 1) * 344
        kit.places[f"card_{i + 1}"] = (WIDTH / 2 + x, HEIGHT / 2 - 10)

        def place(what):
            return {"offer.Show": {"set": "cards", "index": i, "what": what}, "transform2d.Hidden": {}}
        made += [
            kit.picture(f"choice_{i + 1}", "card", (0.5, 0.5), x, -10, 344, 424, 20, {
                "offer.Slot": {"set": "cards", "index": i, "action": f"card_{i + 1}"},
                "ui.Button": {"menu": "draft", "order": i, "width": 320, "height": 400, "normal_frame": 0,
                              "focus_frame": 1, "disabled_frame": 2, "enabled": False}, **place(4)}),
            kit.picture(f"choice_{i + 1}_icon", "icons", (0.5, 0.5), x, -126, 120, 120, 22, place(2)),
            kit.label(f"choice_{i + 1}_title", "kit.none", (0.5, 0.5), x, -38, 30, colour=WARM,
                      font="title", extra=place(0)),
            kit.label(f"choice_{i + 1}_text", "kit.none", (0.5, 0.5), x, 76, 21, extra=place(1),
                      line_spacing=5)]
    again = {"ui.Button": {"menu": "draft", "order": 9, "action": "reroll", "width": 300, "height": 48,
                           "normal_frame": 0, "focus_frame": 1, "enabled": False}}
    made += [
        kit.picture("reroll", "kit_button", (0.5, 0.5), 0, 240, 340, 76, 20, {
            **again, **shown("draft"), **follows("offer.Offer.rerolls", "ui.Button.enabled", 0, 1, 0, 1, "offer")}),
        kit.label("reroll_label", say("draft.reroll", "Relancer ({value})", "Draw again ({value})"), (0.5, 0.5),
                  0, 240, 22, extra={**shown("draft"), **copies("offer.Offer.rerolls", "text2d.Text.value", "offer"),
                                        "tag.Tag": {"tag": "reroll_label"}}),
        named("reroll_dim", follows("offer.Offer.rerolls", "text2d.Text.alpha", 0, 1, 90, 255, "offer",
                                    "reroll_label"))]
    return made + carried_row(kit, "draft", 306)


def carried_row(kit, toggle, dy):
    """What is carried, and its levels: on the choice and on the pause."""
    made = []
    for i, name in enumerate([*WEAPONS, *STRENGTHS]):
        x = (i - 7.5) * 58
        tag = f"w_{name}" if name in WEAPONS else f"s_{name}"
        made.append(kit.picture(f"{toggle}_has_{name}", "icons", (0.5, 0.5), x, dy, 44, 44, 22, {
            **shown(toggle), **follows("stats.Level.level", "sprite2d.Sprite.alpha", 0, 1, 28, 255, tag)},
            frame=ICON[name], alpha=28))
        if name in WEAPONS:
            made.append(kit.picture(f"{toggle}_best_{name}", "icons", (0.5, 0.5), x, dy, 48, 48, 23, {
                **shown(toggle), **follows("stats.Level.level", "sprite2d.Sprite.alpha", 0, 1, 0, 255,
                                           f"w_{name}_best")}, frame=ICON[name + "_best"], alpha=0))
        for level in range(LEVELS):
            made.append(kit.picture(f"{toggle}_dot_{name}_{level}", "kit_plain", (0.5, 0.5),
                                    x + (level - 2) * 8, dy + 30, 5, 5, 22, {
                **shown(toggle), **follows("stats.Level.level", "sprite2d.Sprite.alpha", level, level + 1, 0,
                                           255, tag)}, red=255, green=206, blue=110, alpha=0))
        # How far past the last level.
        more = f"{toggle}_more_{name}"
        made.append(kit.label(more, say("hud.more", "+{value}", "+{value}"), (0.5, 0.5), x + 2, dy - 32, 15,
                              colour=(*WARM, 0), extra={**shown(toggle), "tag.Tag": {"tag": more},
                                                        **copies("stats.Level.level", "text2d.Text.value", f"m_{name}")}))
        made.append(named(f"{more}_shown", follows("stats.Level.level", "text2d.Text.alpha", 0, 1, 0, 255,
                                                   f"m_{name}", more)))
    return made


# --- the night ---------------------------------------------------------------------------------------------------

def horde(place):
    """The whole night is one wave: its groups come at their hour."""
    made = [named("night", {
        "tag.Tag": {"tag": "night"}, "transform2d.Position": {},
        "waves.WaveController": {"auto_next": True, "rest_ticks": 1, "rest": 1, "around": "hero",
                                 "ring_min": RING[0], "ring_max": RING[1], "most": CROWD,
                                 "recall": RING[1] + 320, "spawn_y": -RING[0]}})]

    def group(name, prefab, start, count, batch=1, every=1.0, arc=0, scatter=0):
        made.append(named(name, {"waves.WaveGroup": {
            "wave": 1, "prefab": f"{place}_{prefab}", "count": count, "batch": batch,
            "interval_ticks": max(round(every * 60), 1), "delay_ticks": round(start * 60), "arc": arc,
            "scatter": scatter}}))
    for kind, hours in giants_come().items():
        for hour in hours:
            group(f"wave_{kind}_{hour}", kind, hour, 1)
    for start, kind in ELITES:
        group(f"wave_elite_{start}", f"elite_{kind}", start, 1)
    first, often = ELITES_AGAIN
    for i, (_, kind) in enumerate(ELITES[-2:]):
        group(f"wave_elite_again_{i}", f"elite_{kind}", first + i * often,
              (LONGEST - first) // (2 * often), 1, 2 * often)
    for i, (start, end, kind, batch, every, arc, scatter) in enumerate(WAVES):
        group(f"wave_{i}_{kind}", kind, start, batch * max(round((end - start) / every), 1), batch, every,
              arc, scatter)
    for i, (field, share, compound, start, most) in enumerate(GROWTH):
        for j, name in enumerate([f"{field}.amount", f"{field}.max"] if field == "health.Health" else [field]):
            made.append(named(f"growth_{i}_{j}", {"waves.Growth": {
                "field": name, "share": share, "compound": compound, "every_ticks": 3600,
                "from_ticks": start * 60, "most": most}}))
    made.append(named("dread", {"stats.Modifier": {"stat": "dread"}, **follows(
        "waves.WaveController.elapsed", "stats.Modifier.share", 0, LONGEST * 60, 0, SHOTS_GROW * LONGEST / 60,
        "night")}))
    start, loses = BURNS_DOWN
    made.append(named("burns_down", {"stats.Modifier": {"stat": "mend", "flat": True}, **follows(
        "waves.WaveController.elapsed", "stats.Modifier.add", start * 60, LONGEST * 60, 0,
        -loses * (LONGEST - start) / 60, "night")}))
    return made


def giants_come():
    """The hours of each giant: its own, then each in turn after dawn."""
    first, often = GIANTS_AGAIN
    later = range(first, LONGEST, often)
    return {kind: [spec["at"], *later[i::len(GIANTS)]] for i, (kind, spec) in enumerate(GIANTS.items())}


def sky():
    """Dusk, the darkest hour, a dawn that does not last: the colour of the dark follows the night."""
    end = NIGHT * 60
    made = [named("ambient", {"tag.Tag": {"tag": "ambient"},
                              "light2d.Ambient": {"red": 84, "green": 98, "blue": 150}})]
    for name, (dusk, deep, last, dawn, after) in {
            "red": (84, 46, 62, 255, 40), "green": (98, 56, 62, 226, 40), "blue": (150, 104, 96, 190, 84)}.items():
        made.append(named(f"night_{name}", {"tween2d.Track": {
            "field": f"light2d.Ambient.{name}", "onto": "ambient", "keys": 6, "t0": 0, "v0": dusk,
            "t1": 9000, "v1": (dusk + deep) / 2, "t2": 36000, "v2": deep, "t3": end - 300, "v3": last,
            "t4": end + 170, "v4": dawn, "t5": end + 600, "v5": after}}))
    return made


def leavings(place):
    """What the creatures leave, and how many fell."""
    made = []
    for table, things in LEAVES.items():
        # The dead of a table are counted; the count becomes a share of the total.
        made.append(named(f"fallen_{table}", {
            "combat2d.DropItem": {"table": table, "prefab": "fall" if table == "giant" else
                                  "burst" if table == "elite" else "puff"},
            "stats.Modifier": {"stat": "fallen", "add": 0},
            **copies("combat2d.DropItem.times", "stats.Modifier.add")}))
        for what, chance, count, around in things:
            alive = what.partition("_")[0] in CREATURES
            made.append(named(f"leaves_{table}_{what}", {"combat2d.DropItem": {
                "table": table, "prefab": f"{place}_{what}" if alive else what, "chance": chance, "count": count, "scatter": around}}))
    made.append(named("fallen", {"tag.Tag": {"tag": "fallen"}, "rules.Number": {},
                                 **value("rules.Number.value", 0, 0, "fallen")}))
    return made


def counts(kit, place):
    """The numbers of the night and where they show."""
    hud = {"in_pause": False}
    made = [
        named("xp", {"tag.Tag": {"tag": "xp"}, "reserve.Reserve": {"kind": "xp", "amount": 0, "max": XP["first"]}}),
        named("ladder", {"tag.Tag": {"tag": "ladder"}, "reserve.Ladder": {
            "kind": "xp", "step": 1, "add": XP["add"], "grow": XP["grow"], "action": "level_up", "wait": 12},
            # The diary makes each step shorter.
            **value("reserve.Ladder.add", XP["add"], 0, "wisdom", inverse=True), **active("ended", True)}),
        named("takes_gift", {"rules.Press": {"start": "takes_gift", "action": "level_up", "ticks": 1}}),
        named("weapons_carried", {"tag.Tag": {"tag": "weapons_carried"}, "rules.Number": {},
                                  **value("rules.Number.value", 0, 0, "weapons")}),
        named("strengths_carried", {"tag.Tag": {"tag": "strengths_carried"}, "rules.Number": {},
                                    **value("rules.Number.value", 0, 0, "strengths")}),
        named("heals", on("healed", "hero", "health.Mend.carry", HEAL, add=True)),
        named("pulls_all", on("pulls_all", "hero", "pickup.Collector.pull_all", 1)),
        named("wax_card", on("wax_card", "kept_wax", "reserve.Reserve.amount", 10, add=True)),
        # The words and bars of the night.
        kit.picture("xp_back", "kit_plain", (0.5, 0), -300, 18, 600, 10, -20, red=24, green=28, blue=48,
                    alpha=200, pivot_x=0),
        kit.picture("xp_bar", "kit_plain", (0.5, 0), -300, 18, 600, 10, -19, {
            "ui.Bar": {"length": 600, "thickness": 10}, **copies("reserve.Reserve.fill", "ui.Bar.value", "xp")},
            red=120, green=214, blue=255, pivot_x=0),
        kit.label("level", say("hud.level", "Niv. {value}", "Lv. {value}"), (0.5, 0), -318, 18, 22, (1, 0.5),
                  extra=copies("reserve.Ladder.step", "text2d.Text.value", "ladder"), **hud),
        kit.label("clock", say("hud.clock", "{clock}", "{clock}"), (0.5, 0), 0, 54, 38, colour=WARM,
                  font="title", extra={"tag.Tag": {"tag": "clock"}, **follows(
                      "waves.WaveController.elapsed", "text2d.Text.value", 0, LONGEST * 60, 0, LONGEST, "night")},
                  **hud),
        kit.picture("wax_icon", "pieces", (0, 0), 34, 34, 36, 36, -20, shown("draft", True, "pause", True),
                    frame=art.PIECES["wax"]),
        kit.label("wax_count", "kit.number", (0, 0), 56, 34, 22, (0, 0.5),
                  extra=copies("reserve.Reserve.amount", "text2d.Text.value", "kept_wax"), **hud),
        kit.label("fallen_count", say("hud.fallen", "Ombres\u00a0: {value}", "Shadows: {value}"), (0, 0), 20, 66, 18,
                  (0, 0.5), colour=DIM, extra=copies("rules.Number.value", "text2d.Text.value", "fallen"), **hud),
    ]
    # What to do, said once as the night falls.
    made.append(kit.label("hint", say("hud.hint", "Marchez\u00a0: vos feux frappent seuls.\nÉvitez les orbes et les cercles rouges.",
                                      "Walk: your fires strike by themselves.\nKeep clear of the orbs and the red circles."),
                          (0.5, 0.5), 0, 190, 24, line_spacing=6, extra={"tween2d.Track": {
                              "field": "text2d.Text.alpha", "keys": 4, "t0": 0, "v0": 0, "t1": 50, "v1": 255,
                              "t2": 330, "v2": 255, "t3": 420, "v3": 0}}, **hud))
    for i, (kind, spec) in enumerate(GIANTS.items()):
        tag = f"giant_{i}"
        page, dy = shown(f"giant_{i}_here"), -44 - i * 44
        made += [
            named(f"giant_{i}_here", {"tag.Tag": {"tag": f"giant_{i}_here"}, "toggle.Toggle": {
                "turn_on": f"giant_{i}_comes", "off": f"giant_{i}_falls"}}),
            *[named(f"giant_{i}_time_{hour}", {"rules.Watch": {
                "own": False, "source": "night", "field": "waves.WaveController.elapsed",
                "min": hour * 60, "action": f"giant_{i}_comes", "once": True}}) for hour in giants_come()[kind]],
            named(f"giant_{i}_quake", on(f"giant_{i}_comes", "camera", "camera2d.CameraShake.strength", 14)),
            named(f"giant_{i}_crash", on(f"giant_{i}_falls", "camera", "camera2d.CameraShake.strength", 22)),
            kit.label(f"giant_{i}_name", say(f"name.{kind}", *NAMES[kind]), (0.5, 1), 0, dy - 18, 22,
                      colour=(255, 190, 180), font="title", extra=page, **hud),
            kit.picture(f"giant_{i}_back", "kit_plain", (0.5, 1), -260, dy, 520, 8, -20, page, red=40, green=18,
                        blue=30, alpha=220, pivot_x=0),
            kit.picture(f"giant_{i}_bar", "kit_plain", (0.5, 1), -260, dy, 520, 8, -19, {
                "ui.Bar": {"length": 520, "thickness": 8, "value": 1}, **page,
                **copies("health.Health.share", "ui.Bar.value", tag)}, red=255, green=96, blue=84, pivot_x=0)]
    return made


def dawn(kit):
    """A dawn that does not last: light comes from the hero, nothing of the dark stands it, then the
    night is back, darker, for as long as the hero holds."""
    return [
        named("dawn_comes", {"rules.Watch": {"own": False, "source": "night", "once": True,
                                             "field": "waves.WaveController.elapsed", "min": NIGHT * 60,
                                             "action": "dawn"}}),
        named("dawn_light", {
            "tag.Tag": {"tag": "dawn_light"}, "transform2d.Position": {}, "transform2d.Scale": {"factor": 0},
            "follow2d.Follow": {"target": "hero", "stiffness": 1},
            "collision2d.Collider": {"width": 100, "height": 100, "layer": ["light"], "mask": []},
            "combat2d.ContactDamage": {"amount": 1000000, "layers": ["enemy"], "round": True, "scaled": True},
            **shine("", 130, 45, (255, 226, 170), "glow", alpha=110),
            "tween2d.Track": {"field": "transform2d.Scale.factor", "start": "dawn", "keys": 4, "t0": 0, "v0": 0.1,
                              "t1": 170, "v1": 34, "t2": 230, "v2": 34, "t3": 300, "v3": 0}}),
        named("dawn_shields", on("dawn", "hero", "health.Health.safe", 360)),
        named("dawn_heals", on("dawn", "hero", "health.Mend.carry", 1000, add=True)),
        named("dawn_pays", on("dawn", "kept_wax", "reserve.Reserve.amount", DAWN_WAX, add=True)),
        kit.label("dawn_words", say("hud.dawn", "L'aube n'a fait que passer.\nLa nuit revient, et votre lumière se consume.",
                                    "Dawn only passed by.\nThe night is back, and your light burns down."),
                  (0.5, 0.5), 0, -190, 34, colour=(*WARM, 0), font="title", line_spacing=8, in_pause=False,
                  extra={"tween2d.Track": {"field": "text2d.Text.alpha", "start": "dawn", "keys": 5, "t0": 0, "v0": 0,
                                           "t1": 120, "v1": 0, "t2": 190, "v2": 255, "t3": 480, "v3": 255,
                                           "t4": 560, "v4": 0}}),
    ]


def who_plays(kit):
    """The light chosen at the camp: its weapon, its gifts, its looks."""
    made = kit.kept("hero", stock=True)
    made.append(named("night_begins", {"rules.Number": {}, "rules.Watch": {
        "field": "rules.Number.value", "min": 0, "max": 0, "action": "night_begins", "once": True}}))
    made.append(named("night_starts", {"rules.Press": {"start": "night_begins", "action": "night_starts",
                                                       "delay": 4, "ticks": 1}}))
    # With every strength known, the hero starts whole.
    made.append(named("starts_whole", {"rules.OnAction": {
        "action": "night_starts", "source": "hero", "field": "health.Health.amount", "from": "hero",
        "from_field": "health.Health.max"}}))
    made.append(named("starts_lucky", {"rules.OnAction": {
        "action": "night_starts", "source": "offer", "field": "offer.Offer.rerolls", "from": "kept_dice",
        "from_field": "stats.Level.level"}}))
    glow = ((255, 190, 110), (255, 214, 130), (190, 255, 140), (160, 214, 255))
    for i, (name, spec) in enumerate(HEROES.items()):
        made += [
            named(f"is_{name}", {"rules.Watch": {"own": False, "source": "kept_hero", "once": True,
                                                 "field": "rules.Number.value", "min": i, "max": i,
                                                 "action": f"plays_{name}"},
                                 **active("chosen")}),
            named(f"{name}_weapon", {"rules.Press": {"start": f"plays_{name}", "action": f"up_{spec['weapon']}",
                                                     "ticks": 1}}),
            named(f"{name}_look", on(f"plays_{name}", "hero", "sprite2d.SpriteAnimation.first_frame",
                                     i * art.FRAMES))]
        made += [named(f"{name}_{part}", on(f"plays_{name}", "hero", f"light2d.Light.{part}",
                                            min(tint + 24, 255)))
                 for part, tint in zip(("red", "green", "blue"), glow[i])]
        made += [named(f"{name}_glow_{part}", on(f"plays_{name}", "hero_glow", f"sprite2d.Sprite.{part}", tint))
                 for part, tint in zip(("red", "green", "blue"), glow[i])]
        made += [named(f"{name}_gives_{stat}", {
            "stats.Level": {"action": f"plays_{name}"}, "stats.Modifier": {"stat": stat, **gain}})
            for stat, gain in spec["gives"]]
    # The choice is read once what was saved is back.
    made.append(named("chosen", {"tag.Tag": {"tag": "chosen"}, "toggle.Toggle": {"turn_on": "night_begins"}}))
    return made


def land(place):
    """The ground laid out as one goes, its plants, and the walls of the causeway."""
    frames = PLACE_NAMES.index(place) * 4
    wide = PLACES[place].get("width")
    made = [named("ground", {"tag.Tag": {"tag": "ground"}, "transform2d.Position": {}, "scatter2d.Scatter": {
        "target": "hero", "cell": 640, "reach": 1500, "forget": 1900, "chance": 1, "exact": True,
        "stable": True, "seed": 3}}),
        named("ground_tile", {"scatter2d.Choice": {"scatter": "ground", "prefab": f"ground_{place}", "room": 0}}),
        named("scenery", {"tag.Tag": {"tag": "scenery"}, "transform2d.Position": {}, "scatter2d.Scatter": {
            "target": "hero", "cell": 190, "reach": 1150, "forget": 1400, "chance": 0.62, "stable": True,
            "seed": 11 + frames}}),
        named("scenery_choice", {"scatter2d.Choice": {
            "scatter": "scenery", "prefab": f"scenery_{place}", "room": 34,
            "field": "sprite2d.Sprite.frame", "low": frames, "high": frames + 3}}),
        named("centre", {"tag.Tag": {"tag": "centre"}, "transform2d.Position": {}})]
    if wide:
        for name, side in (("north", -1), ("south", 1)):
            y = side * (wide / 2 + 60)
            made += [named(f"wall_{name}", {
                "transform2d.Position": {"y": y}, "collision2d.Collider": {
                    "width": 400000, "height": 120, "layer": ["wall"], "mask": [], "solid": True}}),
                named(f"water_{name}", {
                    "transform2d.Position": {"y": y + side * 420},
                    **sprite("kit_plain", 0, 400000, 960, -8, (16, 30, 44))}),
                named(f"shore_{name}", {"transform2d.Position": {"y": side * (wide / 2 + 2)},
                                        **sprite("kit_plain", 0, 400000, 26, -7, (34, 44, 52))}),
                named(f"foam_{name}", {
                    "transform2d.Position": {"y": side * (wide / 2 + 18)},
                    **sprite("kit_plain", 0, 400000, 5, -6, (150, 190, 200), alpha=70),
                    "tween2d.Track": {"field": "transform2d.Position.y", "loop": True, "keys": 3, "t0": 0,
                                      "v0": side * (wide / 2 + 17), "t1": 150, "v1": side * (wide / 2 + 25),
                                      "t2": 300, "v2": side * (wide / 2 + 17)}})]
    return made


def view():
    return [named("camera", {
        "tag.Tag": {"tag": "camera"}, "transform2d.Position": {}, "camera2d.Camera": {},
        "camera2d.CameraFollow": {"stiffness": 0.16}, "camera2d.CameraShake": {"decay": 26},
        "postfx.Effects": {"bloom": 0.42, "vignette": 0.34, "vignette_size": 0.6, "grain": 0.04,
                           "paused_blur": 0.35}}),
        # A wound reddens the edges as life runs out.
        named("fear", follows("health.Health.share", "postfx.Effects.vignette_red", 0.45, 0.1, 0, 130, "hero",
                              "camera")),
        named("sparks_budget", {"particles2d.Budget": {"max": 900}})]


def heard():
    """The sounds of the night."""
    def when(name, action, volume=0.8, spread=0.0, sound=None):
        return named(f"hear_{name}", {"sound.Sound": {"sound": sound or name, "action": action, "volume": volume,
                                                      **({"pitch_spread": spread} if spread else {})}})
    return [
        named("hear_gem", {"sound.OnChange": {"sound": "gem", "source": "hero", "volume": 0.3,
                                              "field": "pickup.Collector.count", "pitch_spread": 0.12}}),
        named("hear_wound", {"sound.OnChange": {"sound": "wound", "source": "hero", "volume": 0.8,
                                                "field": "health.Health.hurts", "pitch_spread": 0.08}}),
        named("hear_fallen", {"sound.OnChange": {"sound": "fallen", "source": "fallen", "volume": 0.22, "at": 1,
                                                 "field": "rules.Number.value", "pitch_spread": 0.25}}),
        when("spark", "fires_spark", 0.22, 0.12), when("thunder", "fires_bolt", 0.4, 0.15),
        when("shards", "fires_shards", 0.3, 0.12), when("wings", "fires_moths", 0.25, 0.12),
        when("blaze", "fires_embers", 0.28, 0.12),
        when("grow", "draft_opens", 0.7), when("taken", "draft_closes", 0.6), when("remedy", "healed", 0.7),
        when("remedy_pull", "pulls_all", 0.7, sound="whoosh"), when("coin", "takes_wax", 0.45, 0.08),
        *[when(f"giant_{i}", f"giant_{i}_comes", 0.9, sound="roar") for i in range(len(GIANTS))],
        *[when(f"falls_{i}", f"giant_{i}_falls", 0.9, sound="explosion") for i in range(len(GIANTS))],
        when("ring", "giant_shoots", 0.3, 0.1), when("dawn", "dawn", 0.9, sound="success"),
        when("lost", "lose", 0.8, sound="failure")]


def stick():
    place = {"transform2d.Anchor": {"anchor_x": 0, "anchor_y": 1, "offset_x": 150, "offset_y": -150}}
    look = {"atlas": "aura", "screen": True, "alpha": 0, "unlit": True, "red": 190, "green": 200, "blue": 240}
    return [named("stick", {**place, "transform2d.Position": {}, "touch_controls.TouchStick": {
        "group": "stick", "action_x": "move_x", "action_y": "move_y", "radius": 74, "zone": 150, "opacity": 90},
        "sprite2d.Sprite": {**look, "width": 180, "height": 180, "layer": 800}}),
        named("knob", {"transform2d.Position": {}, "touch_controls.TouchKnob": {"group": "stick", "opacity": 140},
                       "sprite2d.Sprite": {**look, "atlas": "glow", "width": 90, "height": 90, "layer": 801}})]


def night(kit, place, only=None):
    """A whole night in a place."""
    made = view() + sky() + land(place)
    made.append({"name": "hero", "prefab": "hero", "components": {}})
    made += kept_things(False) + who_plays(kit)
    for name in WEAPONS:
        for key in (name, f"{name}_best"):
            made.append({"name": f"w_{key}", "prefab": f"weapon_{key}", "components": {}})
        # What it was goes as it becomes something else.
        made.append(named(f"{name}_becomes", on(f"best_{name}", f"w_{name}", "stats.Level.level", 0)))
    for name, gain in STRENGTHS.items():
        made.append({"name": f"s_{name}", "prefab": f"strength_{name}", "components": {}})
    made += cards(only) + draft(kit) + horde(place) + leavings(place) + counts(kit, place) + dawn(kit)
    made += heard() + stick() + kit.music("night", 0.55)
    made += kit.pause(restart=place, levels="camp") + carried_row(kit, "pause", 306)
    made += kit.level_end(restart=place, levels="camp", win=None)
    made += kit.kept("dawns", stock=True)
    made[-1]["components"]["rules.OnAction"] = {"action": "dawn", "own": True, "field": "rules.Number.value",
                                                "value": 1, "add": True}
    made.append(named("kept_best_time", {"records.Record": {
        "key": "best_time", "source": "clock", "field": "text2d.Text.value"}}))
    for i, (words, source, tag) in enumerate((("end.time", "text2d.Text.value", "clock"),
                                              ("end.fallen", "rules.Number.value", "fallen"),
                                              ("end.level", "reserve.Ladder.step", "ladder"))):
        made.append(kit.label(f"lost_{words[4:]}", words, (0.5, 0.5), (i - 1) * 230, 200, 24, colour=WARM,
                              extra={**shown("lost"), **copies(source, "text2d.Text.value", tag)}))
    return made + kit.fade_in()


# --- the camp, the workshop, the title --------------------------------------------------------------------------

def opens(spec, target, low, high):
    """Follows what was reached before: the numbers kept on the title and the camp."""
    key, needed = spec
    return follows("records.Record.best", target, needed - 1, needed, low, high, f"saved_{key}")


def choice(kit, name, key, index, x, y, atlas_look, opened, count, words):
    """One of the lights, or of the places: its frame, its picture, its words, what opens it."""
    button = {"ui.Button": {"menu": "camp", "order": words[1], "action": f"pick_{key}_{index}", "width": 264,
                            "height": 196, "normal_frame": 0, "focus_frame": 1, "disabled_frame": 2,
                            "enabled": opened is None}}
    kit.places[name] = (WIDTH / 2 + x, y)
    bright = opens(opened, "sprite2d.Sprite.alpha", 70, 255) if opened else {}
    clear = opens(opened, "text2d.Text.alpha", 0, 255) if opened else {}
    made = [kit.picture(name, "tile", (0.5, 0), x, y, 288, 220, 10, {
        **button, **(opens(opened, "ui.Button.enabled", 0, 1) if opened else {})}),
        kit.picture(f"{name}_picture", atlas_look[0], (0.5, 0), x, y - 34, atlas_look[2], atlas_look[3], 12,
                    bright, frame=atlas_look[1], alpha=70 if opened else 255),
        kit.label(f"{name}_name", say(f"name.{name}", *NAMES[name]), (0.5, 0), x, y + 42, 24, colour=WARM,
                  font="title"),
        kit.label(f"{name}_tells", say(f"tells.{name}", *TELLS[name]), (0.5, 0), x, y + 72, 15, colour=(
            *PALE, 0 if opened else 255), extra=clear)]
    made.append(named(f"{name}_picked", on(f"pick_{key}_{index}", f"kept_{key}", "rules.Number.value", index)))
    if opened:
        what, needed = opened
        texts = ((f"Tenir {needed // 60} minutes", f"Last {needed // 60} minutes") if what == "best_time" else
                 (f"Voir {needed} aube" + "s" * (needed > 1), f"See {needed} dawn" + "s" * (needed > 1)))
        made.append(kit.label(f"{name}_locked", say(f"locked.{name}", *texts), (0.5, 0), x, y + 72, 15,
                              colour=(*DIM, 255), extra=opens(opened, "text2d.Text.alpha", 255, 0)))
    return made


def camp(kit):
    """Who watches tonight, and where."""
    made = backdrop(-500, 130) + kept_things(False)[:1] + kit.kept("hero", stock=True) + kit.kept("place", stock=True)
    made += [kit._saved("best_time"), kit._saved("dawns"), kit._controller("camp", 20),
             kit.heading("camp_title", say("camp.title", "Qui veille cette nuit\u00a0?", "Who watches tonight?"),
                         (0.5, 0), 48, {}, 44)]
    for i, (name, spec) in enumerate(HEROES.items()):
        made += choice(kit, name, "hero", i, (i - 1.5) * 286, 190, ("spirits", i * art.FRAMES, 104, 104),
                       spec["opens"], len(HEROES), (None, i))
    for i, (name, spec) in enumerate(PLACES.items()):
        made += choice(kit, name, "place", i, (i - 1) * 286, 412, ("places", i, 224, 97),
                       spec["opens"], len(PLACES), (None, 10 + i))
    for key, count, y in (("hero", len(HEROES), 92), ("place", len(PLACES), 314)):
        left = -(count - 1) / 2 * 286
        made.append(kit.picture(f"{key}_mark", "kit_badge", (0.5, 0), left, y, 30, 30, 30, {
            "tag.Tag": {"tag": f"{key}_mark"}, **follows(
                "rules.Number.value", "transform2d.Anchor.offset_x", 0, count - 1, left, -left, f"kept_{key}")},
            frame=1))
    for order, (words, action, x) in enumerate((("camp.workshop", "to_workshop", -360), ("camp.go", "go", 0),
                                                ("kit.back", "back", 360))):
        made += kit.button("camp", 20 + (order + 2) % 3, words, action, (0.5, 1), x, -62)
    say("camp.workshop", "L'atelier", "The workshop")
    say("camp.go", "Affronter la nuit", "Face the night")
    made += kit.go("camp", {"go": PLACE_NAMES[0], "to_workshop": "workshop", "back": "title"})
    for item in made:
        if item["name"] == "camp_go_way":
            item["components"]["tag.Tag"] = {"tag": "camp_go_way"}
    made.append(named("goes_where", {"bind.Bind": {
        "source": "rules.Number.value", "from": "kept_place", "onto": "camp_go_way",
        "target": "scene_switch.GoToScene.scene", "low": 0, "high": len(PLACES) - 1,
        "out_low": FIRST_PLACE, "out_high": FIRST_PLACE + len(PLACES) - 1}}))
    picks = [f"pick_{key}_{i}" for key, names in (("hero", HEROES), ("place", PLACES)) for i in range(len(names))]
    made += kit._click_sounds("camp", ["go", "to_workshop", *picks])
    made.append(kit.label("camp_best", say("camp.best", "Plus longue veille\u00a0: {clock}", "Longest watch: {clock}"),
                          (0.5, 1), 0, -142, 20, colour=DIM,
                          extra=copies("records.Record.best", "text2d.Text.value", "saved_best_time")))
    return made + kit.music("calm", 0.6) + kit.fade_in()


def workshop(kit):
    """The wax of the nights buys what stays."""
    made = backdrop(-430, 350) + kept_things(True) + [
        kit._controller("workshop"),
        kit.heading("workshop_title", say("workshop.title", "L'atelier", "The workshop"), (0.5, 0), 52, {}, 44),
        kit.picture("workshop_wax", "pieces", (0.5, 0), -40, 112, 44, 44, 10, frame=art.PIECES["wax"]),
        kit.label("workshop_count", "kit.number", (0.5, 0), -10, 112, 28, (0, 0.5), colour=WARM,
                  extra=copies("reserve.Reserve.amount", "text2d.Text.value", "kept_wax"))]
    for i, (key, (stat, gain, levels, _, _)) in enumerate(WORKSHOP.items()):
        row, column = divmod(i, 4)
        x, y = (column - 1.5) * 286, 250 + row * 222
        tag = f"kept_{key}"
        kit.places[key] = (WIDTH / 2 + x, y)
        gain_words = (("Relances des cartes\n+1 par nuit", "Cards drawn again\n+1 a night") if not stat else
                      (f"{TELLS[stat][0]}\n{'-1' if stat == 'armor' else gain_text(gain, 0)}",
                       f"{TELLS[stat][1]}\n{'-1' if stat == 'armor' else gain_text(gain, 1)}"))
        made += [
            kit.picture(key, "tile", (0.5, 0), x, y, 288, 220, 10, {
                "ui.Button": {"menu": "workshop", "order": i, "action": f"buy_{key}", "width": 264, "height": 196,
                              "normal_frame": 0, "focus_frame": 1, "disabled_frame": 0}}),
            kit.picture(f"{key}_icon", "icons", (0.5, 0), x - 88, y - 50, 64, 64, 12,
                        frame=ICON[WORKSHOP_ICON[key]]),
            kit.label(f"{key}_name", say(f"name.{key}", *NAMES[key]), (0.5, 0), x - 46, y - 50, 18, (0, 0.5),
                      colour=WARM, font="title"),
            kit.label(f"{key}_gives", say(f"gives.{key}", *gain_words), (0.5, 0), x, y + 8, 17, line_spacing=3),
            # The price: bright when there is wax enough, gone when nothing is left to buy.
            kit.label(f"{key}_price", say("workshop.price", "{value} de cire", "{value} wax"), (0.5, 0), x, y + 76,
                      17, colour=(255, 206, 150), extra={**copies("stats.Level.price", "text2d.Text.value", tag),
                                                         "tag.Tag": {"tag": f"{key}_priced"}}),
            named(f"{key}_red", follows("stats.Level.ready", "text2d.Text.red", 0, 1, 130, 255, tag,
                                        f"{key}_priced")),
            named(f"{key}_green", follows("stats.Level.ready", "text2d.Text.green", 0, 1, 130, 206, tag,
                                          f"{key}_priced")),
            named(f"{key}_gone", follows("stats.Level.level", "text2d.Text.alpha", levels - 1, levels, 255, 0,
                                         tag, f"{key}_priced"))]
        for level in range(levels):
            made.append(kit.picture(f"{key}_step_{level}", "kit_badge", (0.5, 0), x + (level - (levels - 1) / 2) * 24,
                                    y + 50, 20, 20, 13, follows("stats.Level.level", "sprite2d.Sprite.frame", level,
                                                                level + 1, 0, 1, tag)))
    made += kit.button("workshop", 20, "kit.back", "back", (0.5, 1), 0, -50)
    made += kit.go("workshop", {"back": "camp"})
    made += kit._click_sounds("workshop", ["bought"])
    return made + kit.music("calm", 0.6) + kit.fade_in()


def backdrop(x=0, y=40):
    """Behind the menus: a small light in the glade, and eyes around it."""
    made = [named("camera", {"transform2d.Position": {"x": 0, "y": 60}, "camera2d.Camera": {},
                             "postfx.Effects": {"bloom": 0.5, "vignette": 0.6, "grain": 0.04}}),
            named("ambient", {"light2d.Ambient": {"red": 30, "green": 36, "blue": 66}})]
    made += land("glade")
    made += [named("flame", {"tag.Tag": {"tag": "hero"}, "transform2d.Position": {"x": x, "y": y},
                             **sprite("spirits", 0, 84, None, 20, unlit=True),
                             "sprite2d.SpriteAnimation": {"first_frame": 0, "frame_count": art.FRAMES,
                                                          "ticks_per_frame": 9},
                             "light2d.Light": {"radius": 420, "red": 255, "green": 206, "blue": 140,
                                               "flicker": 0.12},
                             "particles2d.Emitter": {"rate": 14, "lifetime": 1.8, "speed": 14, "gravity_y": -26,
                                                     "wander": 20, "size": 9, "end_size": 1, "red": 255,
                                                     "green": 190, "blue": 90, "unlit": True, "layer": 21}}),
             named("flame_glow", {"transform2d.Position": {"x": x, "y": y},
                                  **shine("", 300, 3, (255, 190, 110), "glow", alpha=110)})]
    kinds = list(CREATURES)
    for i, (x, y) in enumerate(((-520, -60), (-430, 190), (-330, 60), (380, 110), (470, 20), (560, 230),
                                (-600, 320), (250, 330), (-190, 350), (620, -190))):
        frame = kinds.index(kinds[(i * 3) % len(kinds)]) * art.FRAMES
        made.append(named(f"eyes_{i}", {
            "transform2d.Position": {"x": x, "y": y + 40}, **sprite("creatures", frame, 78, None, 8, flip_x=x > 0,
                                                                    unlit=True),
            "sprite2d.SpriteAnimation": {"first_frame": frame, "frame_count": art.FRAMES, "ticks_per_frame": 13,
                                         "elapsed": i * 7},
            "tween2d.Track": {"field": "sprite2d.Sprite.alpha", "keys": 5, "t0": 0, "v0": 0, "t1": 60 + i * 31,
                              "v1": 0, "t2": 130 + i * 31, "v2": 255, "t3": 380 + i * 31, "v3": 255,
                              "t4": 460 + i * 31, "v4": 0, "loop": True}}))
    return made


# --- everything together --------------------------------------------------------------------------------------------

SCENES = ["title", "camp", "workshop", *PLACE_NAMES]
FIRST_PLACE = SCENES.index(PLACE_NAMES[0])


def strength_prefabs():
    made = {}
    for name, gain in STRENGTHS.items():
        made[f"strength_{name}"] = {
            "components": {"tag.Tag": {"tag": f"s_{name}"}, "stats.Level": {"max": LEVELS, "action": f"up_{name}"},
                           "stats.Modifier": {"stat": name, **gain}},
            "parts": [{"components": {"stats.Modifier": {"stat": "strengths", "add": 1, "flat": True}}},
                      {"components": beyond(name, {"stat": name, **MORE[name]}, f"m_{name}")}]}
    return made


def sing(directory):
    bank = sounds.Bank(directory, seed=12, key="D", scale="minor", timbre="soft")
    bank.interface()
    bank.pickup("gem", 2)
    bank.pickup("coin", 5)
    bank.pickup("remedy", 0)
    bank.hit("wound", 1.6, 0.3)
    bank.hit("fallen", 0.7, 0.16)
    bank.hit("spark", 0.4, 0.1)
    bank.hit("ring", 1.2, 0.2)
    bank.explosion("thunder", 0.7, 0.7)
    bank.explosion("explosion", 1.8, 1.3)
    bank.explosion("roar", 1.6, 2.4)
    bank.whoosh("blaze", 0.5, 200, 1100)
    bank.whoosh("wings", 0.35, 700, 2600)
    bank.whoosh("shards", 0.25, 1500, 4200)
    bank.whoosh()
    bank.success("grow", (0, 2, 4))
    bank.success("taken", (4, 7))
    bank.success("success", (0, 2, 4, 7, 9))
    bank.failure()
    bank.ambience("calm", seconds=24, chords=((0, 2, 4), (5, 7, 9), (3, 5, 7)), bells=0.5)
    bank.ambience("night", seconds=32, chords=((0, 2, 4), (0, 3, 5), (5, 7, 9), (4, 6, 8)), octave=-2, air=0.3,
                  air_pitch=320, bells=0.25)


INPUTS = {
    "move_x": {"key:right": 1, "key:d": 1, "key:left": -1, "key:a": -1, "pad:left_x": 1, "pad:dpad_right": 1,
               "pad:dpad_left": -1},
    "move_y": {"key:down": 1, "key:s": 1, "key:up": -1, "key:w": -1, "pad:left_y": 1, "pad:dpad_down": 1,
               "pad:dpad_up": -1},
    "card_1": {"key:1": 1}, "card_2": {"key:2": 1}, "card_3": {"key:3": 1},
    "reroll": {"key:r": 1, "pad:north": 1},
    "touch_down": {"touch:down": 1}, "touch_x": {"touch:x": 1}, "touch_y": {"touch:y": 1},
}


def build(directory=GAME, bot=False, only=None, seed=9, scenarios=None, hero=None):
    """Writes the game. bot, only (the weapons offered) and seed are for tools/balance.py."""
    kit = Kit(directory, THEME, kept=KEPT,
              controls=[("options.controls.left", "move_x", True), ("options.controls.right", "move_x", False),
                        ("options.controls.up", "move_y", True), ("options.controls.down", "move_y", False)])
    say("game.name", "Dernière lueur", "Last Glow")
    say("game.tells", "Une nuit sans fin, et rien que toi.", "A night without end, and only you.")
    say("kit.lost", "La nuit t'a soufflé", "The night blew you out")
    say("kit.levels", "Le camp", "The camp")
    say("kit.new_game", "Nouvelle veille", "New watch")
    say("end.time", "Veille\u00a0: {clock}", "Watch: {clock}")
    say("end.fallen", "Ombres\u00a0: {value}", "Shadows: {value}")
    say("end.level", "Niveau\u00a0: {value}", "Level: {value}")
    for side, words in (("left", ("Gauche", "Left")), ("right", ("Droite", "Right")), ("up", ("Haut", "Up")),
                        ("down", ("Bas", "Down"))):
        say(f"options.controls.{side}", *words)
    scenes = {"title": [*backdrop(), *kit.title("camp", resume="camp", name="game.name"),
                        kit.label("title_tells", "game.tells", (0.5, 0.24), 0, 72, 26, colour=DIM,
                                  extra=kit.on_title()), *kit.music("calm", 0.6)],
              "camp": camp(kit), "workshop": workshop(kit),
              **{place: night(kit, place, only) for place in PLACES}}
    if hero is not None:
        for place in PLACES:
            for item in scenes[place]:
                if item["name"] == "kept_hero":
                    item["components"]["rules.Number"]["value"] = hero
    made = {**prefabs(bot), **strength_prefabs()}
    manifest = {
        "schema_version": 1, "name": "derniere_lueur", "title": "Dernière lueur",
        "version": "1.0.0", "icon": "art/icon.png",
        "description": "You are the last light of the night. Walk; your fires strike by themselves. Gather what "
                       "the shadows leave, choose one of three cards at each level, and hold as long as you can.",
        "window": {"width": WIDTH, "height": HEIGHT, "adapt": True},
        "simulation": {"tick_rate": 60, "seed": seed},
        "prefabs": [f"prefabs/{name}.json" for name in made]}
    everything = [part for prefab in made.values() for part in (prefab, *prefab.get("parts", []))]
    kit.merge(manifest, everything + [item for scene in scenes.values() for item in scene])
    plays = scenarios if scenarios is not None else __import__("plays").plays(kit)
    kit.save_game(manifest, scenes, WORDS, bindings=INPUTS, scenarios=plays)
    for name, prefab in made.items():
        kit.write(f"prefabs/{name}.json", {"schema_version": 1, "name": name, **prefab})
    return kit


def main():
    folder = os.path.join(GAME, "art")
    if "--no-art" not in sys.argv:
        art.draw(folder)
        fonts.save_font(folder, "font", "DejaVuSans", 44)
        fonts.save_font(folder, "title", "DejaVuSerif-Bold", 72)
    if "--no-sounds" not in sys.argv:
        sing(os.path.join(GAME, "sounds"))
    build()


if __name__ == "__main__":
    main()
