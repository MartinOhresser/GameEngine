#!/usr/bin/env python3
"""Rebuilds every file of kit_demo, the smallest complete game made with tools/gamekit: a light to
steer through a few rooms, sparks to gather, shadows to avoid.

    python3 games/kit_demo/tools/make_assets.py [--no-sounds]

What to look at to start another game: the Theme, then `level` and `main`.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "tools"))
from gamekit import Kit, Play, Theme, active, fonts, icons, pictures, recipes, shown, sounds  # noqa: E402
from gamekit.bag import Bag, Thing  # noqa: E402
from gamekit.hud import Hud  # noqa: E402

WIDTH, HEIGHT = 1280, 720
LEVELS = ["level_1", "level_2", "level_3"]
PRICE = 3  # sparks for one more step of speed

THEME = Theme(
    screen=(WIDTH, HEIGHT), title_font="title", title_colour=(255, 226, 150), title_size=104,
    style="cut", radius=12, fill=(22, 52, 60, 220), focus_fill=(38, 104, 108, 245),
    edge=(96, 170, 168, 150), focus_edge=(255, 226, 150, 255), accent=(255, 206, 92),
    badge="spark", shade=(3, 12, 16, 190), panel=(10, 30, 36, 235), panel_edge=(96, 170, 168, 120),
    fade_colour=(2, 8, 10))

WORDS = {
    "fr": {"game.name": "Petite lueur", "hud.sparks": "{value} / 3",
           "shop.sparks": "Étincelles\u00a0: {value}", "shop.speed": "Vitesse\u00a0: {value}",
           "shop.buy": f"Plus vite ({PRICE})", "shop.workshop": "Atelier",
           "stock": "{value}", "book.tools": "Outils", "book.buildings": "Bâtiments",
           "book.useful": "Utilitaires", "make.hatchet": "Hachette", "make.mallet": "Maillet",
           "make.rod": "Canne à pêche", "make.shelter": "Abri", "make.cabin": "Cabane",
           "make.fire": "Feu de camp", "make.hatchet.line": "Pour couper plus vite.",
           "make.mallet.line": "Pour enfoncer les pieux.", "make.rod.line": "Pour le poisson.",
           "make.shelter.line": "Un toit pour la nuit.", "make.cabin.line": "Quatre murs et une porte.",
           "make.fire.line": "Chaud et clair.", "gather.wood": "+2 bois", "gather.stone": "+1 pierre",
           "gather.leaf": "+2 feuilles",
           "bag.show": "Le sac",
           "bag.eat": "Manger", "bag.drink": "Boire", "bag.hold": "Tenir",
           "thing.wood": "Bois", "thing.berry": "Baies", "thing.flask": "Fiole d'eau",
           "thing.hatchet": "Hachette", "bag.fire": "{key:feed}\u00a0: nourrir le feu (3 bois)",
           "bag.how": "Marcher sur une chose la ramasse. {key:bag} ouvre le sac."},
    "en": {"game.name": "Little light", "hud.sparks": "{value} / 3",
           "shop.sparks": "Sparks: {value}", "shop.speed": "Speed: {value}",
           "shop.buy": f"Faster ({PRICE})", "shop.workshop": "Workshop",
           "stock": "{value}", "book.tools": "Tools", "book.buildings": "Buildings",
           "book.useful": "Useful", "make.hatchet": "Hatchet", "make.mallet": "Mallet",
           "make.rod": "Fishing rod", "make.shelter": "Shelter", "make.cabin": "Cabin",
           "make.fire": "Campfire", "make.hatchet.line": "To cut faster.",
           "make.mallet.line": "To drive the stakes in.", "make.rod.line": "For the fish.",
           "make.shelter.line": "A roof for the night.", "make.cabin.line": "Four walls and a door.",
           "make.fire.line": "Warm and bright.", "gather.wood": "+2 wood", "gather.stone": "+1 stone",
           "gather.leaf": "+2 leaves",
           "bag.show": "The bag",
           "bag.eat": "Eat", "bag.drink": "Drink", "bag.hold": "Hold",
           "thing.wood": "Wood", "thing.berry": "Berries", "thing.flask": "Flask of water",
           "thing.hatchet": "Hatchet", "bag.fire": "{key:feed}: feed the fire (3 wood)",
           "bag.how": "Walk over a thing to pick it up. {key:bag} opens the bag."},
}

kit = Kit(GAME, THEME, levels=len(LEVELS), kept=["sparks", "speed"],
          controls=[("options.controls.left", "move_x", True),
                    ("options.controls.right", "move_x", False),
                    ("options.controls.up", "move_y", True),
                    ("options.controls.down", "move_y", False)])
for language, sides in (("fr", ("Gauche", "Droite", "Haut", "Bas")),
                        ("en", ("Left", "Right", "Up", "Down"))):
    WORDS[language].update({f"options.controls.{side}": word for side, word in
                            zip(("left", "right", "up", "down"), sides)})


# --- the workshop's things ------------------------------------------------------------------------

STOCKS = ["wood", "stone", "leaf"]
START = {"wood": 3, "stone": 1, "leaf": 2}
GATHERED = {"wood": 2, "stone": 1, "leaf": 2}

HANDLE = icons.line([(30, 84), (64, 32)], 10, 0xA8713F)
MADE = {  # one picture a recipe, in the order of the atlas "made"
    "hatchet": HANDLE + [([(50, 16), (78, 10), (88, 40), (68, 46), (58, 32)], 0xC6CDD2)],
    "mallet": HANDLE + [([(44, 20), (64, 6), (90, 40), (70, 54)], 0x97683C)],
    "rod": icons.line([(18, 86), (78, 14)], 7, 0xC99A62) + icons.line([(78, 14), (80, 68)], 3, 0xEDE6D6)
           + icons.ring(73, 70, 7, 3, 0xC6CDD2),
    "shelter": [([(50, 12), (92, 74), (8, 74)], 0x6FA84E), ([(50, 40), (64, 74), (36, 74)], 0x2A3B2A)],
    "cabin": [([(14, 46), (86, 46), (86, 86), (14, 86)], 0xA8713F), ([(50, 10), (94, 48), (6, 48)], 0x7C5230),
              ([(42, 58), (60, 58), (60, 86), (42, 86)], 0x3A2010)],
    "fire": icons.ICONS["fire"],
}


def pen(*lines, width=2.4):
    return [shape for points in lines for shape in icons.line(points, width, 0x5E432C)]


SKETCHES = {  # the large drawing of each, in ink on the page, in a frame of 160 by 100: as MADE
    "hatchet": [([(48, 90), (92, 26), (100, 32), (56, 95)], 0xD6B98A)] + pen(
        [(48, 90), (92, 26), (100, 32), (56, 95), (48, 90)], [(26, 97), (134, 97)]) + [
        ([(78, 14), (112, 10), (124, 44), (98, 52), (86, 34)], 0xBDB3A6)] + pen(
        [(78, 14), (112, 10), (124, 44), (98, 52), (86, 34), (78, 14)]),
    "mallet": [([(42, 90), (84, 40), (92, 47), (50, 96)], 0xD6B98A)] + pen(
        [(42, 90), (84, 40), (92, 47), (50, 96), (42, 90)], [(24, 98), (136, 98)]) + [
        ([(64, 30), (92, 10), (126, 44), (98, 64)], 0xC9A06E)] + pen(
        [(64, 30), (92, 10), (126, 44), (98, 64), (64, 30)], [(78, 20), (112, 54)]),
    "rod": pen([(28, 92), (122, 12)], [(122, 12), (126, 68)], [(126, 68), (118, 76), (112, 68), (116, 63)],
               [(20, 84), (60, 84), (84, 90), (150, 90)], width=2.0),
    "shelter": [([(80, 14), (136, 86), (24, 86)], 0xA9B37A)] + pen(
        [(80, 14), (136, 86), (24, 86), (80, 14)], [(80, 46), (100, 86), (60, 86), (80, 46)], [(72, 4), (88, 26)],
        [(88, 4), (72, 26)], [(10, 90), (150, 90)]),
    "cabin": [([(30, 50), (80, 14), (130, 50)], 0xA9B37A), ([(40, 48), (120, 48), (120, 86), (40, 86)], 0xD6B98A)] + pen(
        [(40, 86), (40, 48), (120, 48), (120, 86)], [(30, 52), (80, 14), (130, 52)], [(70, 86), (70, 60), (90, 60), (90, 86)],
        [(18, 88), (146, 88)], [(55, 33), (105, 33)]),
    "fire": [([(80, 12), (102, 48), (94, 70), (66, 70), (58, 46), (72, 52)], 0xE79A4C),
             ([(80, 36), (90, 56), (80, 68), (70, 56)], 0xF6D27A)] + pen(
        [(48, 90), (112, 70)], [(48, 70), (112, 90)], [(30, 94), (44, 86)], [(130, 94), (116, 86)]),
}
RECIPES = [  # name, category, what it asks for, what opens it
    ("hatchet", "tools", {"wood": 2, "stone": 1}, None),
    ("mallet", "tools", {"wood": 4}, "hatchet"),
    ("rod", "tools", {"wood": 3, "leaf": 2}, "mallet"),
    ("shelter", "buildings", {"wood": 4, "leaf": 4}, None),
    ("cabin", "buildings", {"wood": 10, "stone": 4}, "shelter"),
    ("fire", "useful", {"wood": 3, "stone": 2}, None),
]
CATEGORIES = [("tools", "book.tools"), ("buildings", "book.buildings"), ("useful", "book.useful")]


def made_by():
    """The prefab of each recipe of the workshop."""
    order = list(MADE)
    return {name: recipes.recipe(
        name, category, [(kind, amount, STOCKS.index(kind)) for kind, amount in needs.items()],
        f"make.{name}", f"make.{name}.line", order.index(name), order.index(name), "craft",
        1 if after is None else 0, after, action=f"got_{name}") for name, category, needs, after in RECIPES}


def workshop():
    """A bench where things are made from what is gathered: the book of recipes over a plain scene."""
    made = scenery()
    made += recipes.screen(kit, CATEGORIES, "craft", places=4, lines=2, atlas="made", things="things",
                           paper=hud, sketches="hud_sketch")
    made += [{"name": name, "prefab": name} for name, *_ in RECIPES]
    for i, kind in enumerate(STOCKS):
        y = 40 + i * 46
        made.append(kit.thing(f"stock_{kind}", {
            "tag.Tag": {"tag": f"stock_{kind}"},
            "reserve.Reserve": {"kind": kind, "amount": START[kind], "max": 99},
            "rules.OnAction": {"action": f"gather_{kind}", "own": True, "field": "reserve.Reserve.amount",
                               "value": GATHERED[kind], "add": True}}))
        # (The counts are not redrawn while the game is paused: gone while the book is open, which says
        # them itself.)
        away = shown("craft_book", True)
        made.append(kit.picture(f"stock_{kind}_picture", "things", (0, 0), 40, y, 40, 40, -20, away, frame=i))
        made.append(kit.label(f"stock_{kind}_count", "stock", (0, 0), 72, y, 30, (0, 0.5), in_pause=True,
                              extra={"bind.Bind": {"source": "reserve.Reserve.amount", "from": f"stock_{kind}",
                                                   "target": "text2d.Text.value", "copy": True}, **away}))
    made.append(kit._controller("bench"))
    for i, kind in enumerate(STOCKS):
        # (Gone while the book is open: the keys are the book's then.)
        made += kit.button("bench", i, f"gather.{kind}", f"gather_{kind}", (0.5, 1), (i - 1) * 380, -70,
                           shown("craft_book", True))
    # What has been made stands on the bench.
    for i, name in enumerate(MADE):
        made.append(kit.thing(f"made_{name}", {"tag.Tag": {"tag": f"made_{name}"},
                                               "toggle.Toggle": {"turn_on": f"got_{name}"}}))
        made.append(at(f"shows_{name}", WIDTH / 2 + (i - 2.5) * 130, HEIGHT / 2 + 40, {
            "sprite2d.Sprite": {"atlas": "made", "frame": i, "width": 96, "height": 96, "layer": 10},
            **shown(f"made_{name}")}))
    made += kit.pause(levels="levels")
    return made + kit.fade_in()


# --- pictures and sounds -------------------------------------------------------------------------

def draw():
    art = os.path.join(GAME, "art")
    fonts.save_font(art, "font", "DejaVuSans", 48)
    fonts.save_font(art, "title", "DejaVuSerif-Bold", 96)
    night = pictures.Picture(320, 180).paint(lambda x, y: (
        *pictures.mix((10, 44, 52), (3, 12, 18), min(((x - 160) ** 2 + (y - 90) ** 2) ** 0.5 / 180, 1)),
        1))
    pictures.save_atlas(art, "night", night)
    glow = pictures.Picture(96, 96).paint(lambda x, y: (
        255, 255, 255, max(1 - ((x - 48) ** 2 + (y - 48) ** 2) ** 0.5 / 48, 0) ** 2.2))
    pictures.save_atlas(art, "glow", glow)
    spark = pictures.Picture(64, 64).fill(pictures.star(32, 32, 28, 4, 0.3), (255, 255, 255))
    ring = pictures.Picture(64, 64).stroke(pictures.disc(32, 32, 28), (255, 255, 255), 5)
    ball = pictures.Picture(64, 64).fill(pictures.disc(32, 32, 28), (255, 255, 255))
    pictures.save_atlas(art, "shapes", [ball, spark, ring])
    pictures.save_atlas(art, "made", [icons.draw(shapes, 96) for shapes in MADE.values()])
    pictures.save_atlas(art, "things", [icons.draw(name, 72) for name in STOCKS])


def sing():
    bank = sounds.Bank(os.path.join(GAME, "sounds"), seed=4, key="D", scale="dorian",
                       timbre="glass")
    bank.effects()
    bank.ambience("calm", seconds=16, chords=((0, 2, 4), (3, 5, 7)), bells=0.6)


# --- the game ------------------------------------------------------------------------------------

def at(name, x, y, parts):
    return {"name": name, "components": {"transform2d.Position": {"x": x, "y": y}, **parts}}


def shape(frame, size, colour, layer=10, **more):
    return {"sprite2d.Sprite": {"atlas": "shapes", "frame": frame, "width": size, "height": size,
                                "red": colour[0], "green": colour[1], "blue": colour[2],
                                "layer": layer, **more}}


def scenery():
    return [at("camera", WIDTH / 2, HEIGHT / 2, {"camera2d.Camera": {}}),
            at("night", WIDTH / 2, HEIGHT / 2, {"sprite2d.Sprite": {
                "atlas": "night", "width": 1800, "height": 1013, "layer": -10}}),
            at("motes", WIDTH / 2, HEIGHT / 2, {"particles2d.Emitter": {
                "rate": 7, "lifetime": 6, "speed": 10, "size": 8, "end_size": 3, "red": 150,
                "green": 230, "blue": 210, "alpha": 110, "area_width": WIDTH,
                "area_height": HEIGHT, "wander": 14, "max": 60}}),
            *kit.music("calm", 0.7)]


def wall(name, x, y, width, height):
    return at(name, x, y, {"collision2d.Collider": {
        "width": width, "height": height, "layer": ["wall"], "solid": True}})


def stick():
    """A stick for a finger, seen on a phone or from the first touch."""
    place = {"transform2d.Anchor": {"anchor_x": 0, "anchor_y": 1, "offset_x": 130,
                                    "offset_y": -130}}
    look = {"screen": True, "alpha": 0, "unlit": True}
    return [at("stick", 0, 0, {**place, **shape(2, 160, (150, 220, 215), 800, **look),
                               "touch_controls.TouchStick": {
                                   "group": "stick", "action_x": "move_x", "action_y": "move_y",
                                   "radius": 70, "zone": 130, "opacity": 110}}),
            at("knob", 0, 0, {**shape(0, 70, (150, 220, 215), 801, **look),
                              "touch_controls.TouchKnob": {"group": "stick", "opacity": 130}})]


def level(number, sparks, shadows, door):
    """A room: gather the sparks, then leave by the ring. shadows are (x, y, from, to) and go up
    and down."""
    name = LEVELS[number - 1]
    made = scenery() + [
        at("hero", 120, HEIGHT / 2, {
            "tag.Tag": {"tag": "hero"}, "transform2d.Velocity": {},
            "action_control.Controlled": {"speed": 240, "acceleration": 1600},
            "collision2d.Collider": {"width": 30, "height": 30, "layer": ["hero"],
                                     "mask": ["wall", "shadow"]},
            "collision2d.Body": {}, "collision2d.Contacts": {}, "pickup.Collector": {"radius": 20},
            # Touched by a shadow: the game is lost.
            "area2d.Area": {"radius": 32, "holds": ["shadow"]},
            "rules.Watch": {"field": "area2d.Area.inside", "min": 1, "action": "lose"},
            **active("ended", True),  # (won or lost, it stops)
            **shape(0, 34, (255, 236, 180)),
            "particles2d.Emitter": {"rate": 26, "lifetime": 0.7, "speed": 12, "size": 12,
                                    "end_size": 2, "red": 255, "green": 206, "blue": 110,
                                    "alpha": 130, "layer": 8}}),
        at("halo", 0, 0, {"follow2d.Follow": {"target": "hero", "stiffness": 1},
                          "sprite2d.Sprite": {"atlas": "glow", "width": 260, "height": 260,
                                              "red": 255, "green": 220, "blue": 150, "alpha": 90,
                                              "additive": True, "layer": 5}}),
        at("door", *door, {"collision2d.Collider": {"width": 40, "height": 40, "layer": ["door"],
                                                    "mask": ["hero"]},
                           "collision2d.Contacts": {}, **shape(2, 70, (130, 235, 215)),
                           "rules.Watch": {"field": "collision2d.Contacts.count", "min": 1,
                                           "action": "win"}, **active("ended", True)}),
        wall("wall_top", WIDTH / 2, -20, WIDTH + 80, 40),
        wall("wall_bottom", WIDTH / 2, HEIGHT + 20, WIDTH + 80, 40),
        wall("wall_left", -20, HEIGHT / 2, 40, HEIGHT + 80),
        wall("wall_right", WIDTH + 20, HEIGHT / 2, 40, HEIGHT + 80)]
    made += [at(f"spark_{i}", x, y, {"pickup.Pickup": {"radius": 18},
                                     **shape(1, 44, (255, 206, 92)), "transform2d.Rotation": {},
                                     "tween2d.Track": {"field": "transform2d.Rotation.angle",
                                                       "keys": 3, "t1": 60, "v1": 25, "t2": 120,
                                                       "v2": 0, "loop": True}})
             for i, (x, y) in enumerate(sparks)]
    made += [at(f"shadow_{i}", x, y, {
        "collision2d.Collider": {"width": 34, "height": 34, "layer": ["shadow"], "mask": []},
        "transform2d.Velocity": {"y": 170},
        "patrol2d.Patrol": {"patrol_x": False, "patrol_y": True, "min_y": low, "max_y": high},
        **shape(0, 46, (190, 60, 90))}) for i, (x, y, low, high) in enumerate(shadows)]

    # What the kit gives: the pause, the end of the level, what is kept.
    stars = ("hero", "pickup.Collector.count")
    following = LEVELS[number] if number < len(LEVELS) else None
    made += kit.pause(restart=name, levels="levels")
    made += kit.level_end(number, restart=name, following=following, levels="levels", stars=stars)
    made += kit.kept("sparks", stock=True)  # they add up from level to level
    made[-1]["components"]["rules.OnAction"] = {
        "action": "win", "own": True, "field": "rules.Number.value", "add": True,
        "from": stars[0], "from_field": stars[1]}
    made += kit.kept("speed", stock=True)
    made.append(kit.thing("goes_faster", {"bind.Bind": {
        "source": "rules.Number.value", "from": "kept_speed", "onto": "hero",
        "target": "action_control.Controlled.speed", "low": 0, "high": 5, "out_low": 240,
        "out_high": 440}}))
    made.append(kit.picture("hud_spark", "kit_badge", (0, 0), 40, 38, 40, 40, -20, frame=1))
    made.append(kit.label("hud_count", "hud.sparks", (0, 0), 72, 38, 30, (0, 0.5), in_pause=False,
                          extra={"bind.Bind": {"source": stars[1], "from": stars[0],
                                               "target": "text2d.Text.value", "copy": True}}))
    for sound, parts in (("pickup", {"sound.OnChange": {"sound": "pickup", "source": "hero",
                                                        "field": stars[1]}}),
                         ("success", {"sound.Sound": {"sound": "success", "action": "win"}}),
                         ("hit", {"sound.Sound": {"sound": "hit", "action": "lose"}}),
                         ("failure", {"sound.Sound": {"sound": "failure", "action": "lost_shown"}})):
        made.append(kit.thing(f"plays_{sound}", parts))
    return made + stick() + kit.fade_in()


def shop():
    """An upgrade bought with what was gathered, on the screen of the levels."""
    sparks = ("kept_sparks", "rules.Number.value")
    made = kit.kept("sparks", stock=True) + kit.kept("speed", stock=True)
    for item, words, dx in ((made[0], "shop.sparks", -300), (made[1], "shop.speed", -60)):
        tag = item["components"]["tag.Tag"]["tag"]
        made.append(kit.label(f"shows_{tag}", words, (0.5, 1), dx, -60, 26, extra={"bind.Bind": {
            "source": sparks[1], "from": tag, "target": "text2d.Text.value", "copy": True}}))
    # The button works only with enough sparks; it takes them, and gives a step of speed.
    made[0]["components"]["rules.OnAction"] = {"action": "buy_speed", "own": True,
                                               "field": sparks[1], "value": -PRICE, "add": True}
    made[1]["components"]["rules.OnAction"] = {"action": "buy_speed", "own": True,
                                               "field": sparks[1], "value": 1, "add": True}
    made += kit.button("levels", 50, "shop.buy", "buy_speed", (0.5, 1), 230, -60, also={
        "bind.Bind": {"source": sparks[1], "from": sparks[0], "target": "ui.Button.enabled",
                      "low": PRICE - 1, "high": PRICE}})
    # The way to the workshop.
    made += kit.button("levels", 60, "shop.workshop", "to_workshop", (1, 0), -200, 60)
    made += kit.go("workshop_door", {"to_workshop": "workshop"})
    return made


# --- a bag with slots ------------------------------------------------------------------------------

THINGS = {"wood": Thing("wood", "thing.wood", stack=5, drop="on_ground_wood"),
          "berry": Thing("berry", "thing.berry", stack=10, use=("bag.eat", "eats", 1),
                         drop="on_ground_berry"),
          "flask": Thing("flask", "thing.flask", stack=1, use=("bag.drink", "drinks", 1),
                         drop="on_ground_flask"),
          "hatchet": Thing("hatchet", "thing.hatchet", stack=1, use=("bag.hold", "holds", 0),
                           start=1)}  # (used, it is not spent; it cannot be left behind)
hud = Hud(kit, list(THINGS), sketches=SKETCHES)
bag = Bag(hud, THINGS, columns=5, rows=3)
for words in (Hud.WORDS, Bag.WORDS):
    for language, own in words.items():
        WORDS[language] = {**own, **WORDS[language]}


def on_ground(kind):
    """A thing that lies in the world: what is dropped, and what was there from the start."""
    sprite = hud.sprite(kind, 46)["sprite2d.Sprite"]
    return {"transform2d.Position": {}, "sprite2d.Sprite": {**sprite, "screen": False, "layer": 6},
            "inventory.Item": {"kind": kind, "max_stack": THINGS[kind].stack}}


def camp():
    """A clearing: things to pick up, a bag to put them in order, a fire that takes its wood from
    the same count, and a hunger that berries calm."""
    gauge = {"reserve.Reserve": {"kind": "hunger", "amount": 40, "max": 100}}
    made = scenery() + hud.device() + bag.stocks() + bag.screen() + [
        at("hero", 300, HEIGHT / 2, {
            "tag.Tag": {"tag": "bag_owner"}, "transform2d.Velocity": {},
            "action_control.Controlled": {"speed": 260, "acceleration": 1800},
            "inventory.Gatherer": {"container": "bag", "radius": 34, "gathered_action": "gathered",
                                   "full_action": "bag_refused"},
            **bag.closed(), **shape(0, 34, (255, 236, 180))}),
        at("fire", 640, 560, {"sprite2d.Sprite": {
            **hud.sprite("wood", 70)["sprite2d.Sprite"], "screen": False, "layer": 5}}),
        at("flames", 640, 540, {"particles2d.Emitter": {
            "rate": 4, "lifetime": 1.1, "speed": 60, "angle": 270, "spread": 40, "size": 26,
            "end_size": 4, "red": 255, "green": 170, "blue": 70, "alpha": 170, "layer": 7},
            # Fed, it burns higher.
            "rules.OnAction": {"action": "fed", "own": True, "add": True, "value": 12,
                               "field": "particles2d.Emitter.rate"}}),
        kit.thing("feeds", {"reserve.Purchase": {
            "action": "feed", "kind": "wood", "price": 3, "done_action": "fed",
            "refused_action": "bag_refused"}, **bag.closed()}),
        kit.label("fire_words", "bag.fire", (0.5, 1), 0, -84, 22, in_pause=False),
        kit.label("how", "bag.how", (0.5, 0), 0, 40, 22, in_pause=False),
        kit.thing("hunger", {"tag.Tag": {"tag": "hunger"}, **gauge})]
    for action, kind, more in (("eats", "food", 20), ("drinks", "drink", 10)):
        made.append(kit.thing(f"{kind}_calms", {"rules.OnAction": {
            "action": action, "source": "hunger", "field": "reserve.Reserve.amount", "add": True,
            "value": more}}))
    made += hud.gauge(None, "hunger", "reserve.Reserve.fill", at=(0, 0), dx=170, dy=44,
                      picture="berry")
    for i, (kind, x, y) in enumerate([
            ("wood", 420, 360), ("wood", 480, 360), ("wood", 540, 360), ("wood", 600, 360),
            ("wood", 660, 360), ("wood", 720, 360), ("berry", 800, 360), ("berry", 860, 360),
            ("flask", 940, 360)]):
        thing = at(f"{kind}_{i}", x, y, {})
        thing["components"] = {**on_ground(kind), **thing["components"]}
        made.append(thing)
    made.append(kit.thing("plays_gathered", {"sound.Sound": {"sound": "pickup", "action": "gathered"}}))
    # And a book, whose hatchet goes into the bag: of the two pages, one at a time.
    made += recipes.screen(kit, CATEGORIES[:1], "craft", places=1, lines=1, atlas="made", things="things",
                           paper=hud, sketches="hud_sketch")
    made.append({"name": "camp_hatchet", "prefab": "camp_hatchet"})
    return made + kit.pause(restart="bag") + stick() + kit.fade_in()


def camp_hatchet():
    """The one recipe of the camp: paid with the wood of the bag, and put into it."""
    return recipes.recipe("camp_hatchet", "tools", [("wood", 2, STOCKS.index("wood"))], "make.hatchet",
                          "make.hatchet.line", 0, list(MADE).index("hatchet"), "craft", 1, gives="hatchet")


# --- what a player does ----------------------------------------------------------------------------

def plays():
    here = kit.places
    won = {"progress": 1, "stars_1": 2, "sparks": 4}

    def key(play, *steps):
        for action, tick in steps:
            play.press(action, tick)
        return play
    return [
        Play("title_starts", "title", "Nothing saved: Continue is off, New game starts at once.")
        .expect("title_load_game.ui.Button.enabled == false", 20).press("accept", 30)
        .expect("scene is level_1").lasts(90),
        Play("title_continues", "title", "Something saved: Continue goes to the levels.", save=won)
        .expect("title_load_game.ui.Button.enabled == true", 20).press("accept", 30)
        .expect("scene is levels").expect("level_2.ui.Button.enabled == true")
        .expect("level_3.ui.Button.enabled == false")
        .expect("level_1_star_1.sprite2d.Sprite.frame == 1")
        .expect("level_1_star_2.sprite2d.Sprite.frame == 0").lasts(90),
        key(Play("new_game_asks", "title", "A new game asks first, then forgets what was saved.",
                 save=won), ("menu_down", 20), ("accept", 30))
        .expect("confirm.toggle.Toggle.on == true", 40).expect("scene is title", 40)
        .press("menu_down", 50).press("accept", 60).expect("scene is level_1", 120)
        .expect("kept_progress.records.Record.best == 0")
        .expect("kept_sparks.rules.Number.value == 0").lasts(130),
        Play("new_game_refused", "title", "No (or Escape) changes nothing.", save=won)
        .click(here["title_ask_new_game"], 20).click(here["confirm_back"], 40)
        .expect("confirm.toggle.Toggle.on == false").expect("scene is title")
        .expect("saved_progress.records.Record.best == 1").lasts(80),
        Play("options_with_a_pointer", "title", "The options with a mouse or a finger: an arrow "
             "for the music, a line pressed for the language, Back.")
        .click(here["title_open_options"], 20).expect("options.toggle.Toggle.on == true", 30)
        .click(here["setting_volume_music_less"], 40).click(here["setting_language"], 60)
        .click(here["options_back"], 80).expect("setting_volume_music.settings.Setting.value == 70")
        .expect("setting_language.settings.Setting.value == 1")
        .expect("options.toggle.Toggle.on == false").lasts(100),
        key(Play("options_with_keys", "title", "The same with the keys; Escape closes the page."),
            ("menu_down", 20), ("accept", 30), ("menu_down", 40), ("menu_down", 50),
            ("menu_left", 60), ("menu_down", 70), ("menu_left", 80), ("back", 100))
        .expect("setting_vsync.settings.Setting.value == 0")
        .expect("setting_volume_master.settings.Setting.value == 90")
        .expect("options.toggle.Toggle.on == false").lasts(120),
        Play("pause_stops_and_resumes", "level_1", "Escape pauses, the options open over the pause "
             "and Escape closes them alone; nothing moves meanwhile.")
        .press("pause", 30).expect("pause.toggle.Toggle.on == true", 40)
        .press("menu_down", 50, 60).press("accept", 70)
        .expect("options.toggle.Toggle.on == true", 80).press("pause", 90).press("back", 90)
        .expect("options.toggle.Toggle.on == false", 100).expect("pause.toggle.Toggle.on == true", 100)
        .hold("move_x", 110, 130).expect("hero.transform2d.Position.x == 120", 130)
        .press("pause", 140).press("back", 140).expect("pause.toggle.Toggle.on == false").lasts(160),
        Play("pause_leaves", "level_1", "The button of the corner, then the title.")
        .click(here["corner_pause"], 20).expect("pause.toggle.Toggle.on == true", 30)
        .click(here["pause_to_title"], 40).expect("scene is title").lasts(70),
        Play("pause_on_a_phone", "level_1", "On a long phone the corner is farther; it answers.",
             screen={"width": 2400, "height": 1080})
        .click((1600 - 38, 38), 20).expect("pause.toggle.Toggle.on == true").lasts(40),
        Play("wins_with_three_stars", "level_1", "Every spark, then the door: the stars, the "
             "level and the sparks are kept, and the next level is offered.")
        .hold("move_x", 10, 300).expect("ended.toggle.Toggle.on == true", 290)
        .expect("won.toggle.Toggle.on == true", 340)
        .expect("won_badge_2.sprite2d.Sprite.frame == 1", 340)
        .expect("kept_progress.records.Record.best == 1", 340)
        .expect("kept_stars_1.records.Record.best == 3", 340)
        .expect("kept_sparks.records.Record.best == 3", 340)
        .press("accept", 350).expect("scene is level_2").lasts(370),
        Play("loses_and_tries_again", "level_2", "A shadow ends the game; Try again starts over.")
        .hold("move_x", 10, 200).expect("lost.toggle.Toggle.on == true", 240)
        .expect("kept_progress.records.Record.best == 0", 240).press("accept", 250)
        .expect("scene is level_2").expect("lost.toggle.Toggle.on == false").lasts(270),
        Play("a_locked_level_stays_shut", "levels", "A click on a locked level does nothing.")
        .click(here["level_2"], 20).expect("scene is levels").lasts(70),
        Play("an_open_level_plays", "levels", "The right arrow, then Enter.", save=won)
        .press("menu_right", 20).press("accept", 30).expect("scene is level_2").lasts(80),
        Play("buys_speed", "levels", "Four sparks: one upgrade, kept, and no second one.",
             save=won)
        .click((870, 660), 20).click((870, 660), 40)
        .expect("kept_speed.records.Record.best == 1").expect("kept_sparks.records.Record.best == 1")
        .expect("levels_buy_speed.ui.Button.enabled == false").lasts(60),
        key(Play("book_crafts_and_follows", "workshop", "The book: a hatchet made with the keys opens the "
                 "mallet, which is followed; wood gathered until everything is there, then made with the pointer."),
            # (Down the list of three, then to Make under the other page.)
            ("open_book", 20), ("menu_down", 54), ("menu_down", 60), ("menu_down", 66), ("accept", 74))
        .expect("hatchet.recipes.Recipe.times == 1", 84).expect("mallet.recipes.Recipe.state == 1", 84)
        .expect("stock_wood.reserve.Reserve.amount == 1", 84)
        # (The focus stayed with the buttons: up to the mallet, chosen, then down to its Follow.)
        .press("menu_up", 94).press("menu_up", 97).press("accept", 100).press("menu_down", 106).press("menu_down", 112).press("accept", 118)
        .expect("craft_book_rules.recipes.Book.followed != 0", 134)
        .press("back", 144).press("book_close", 144).expect("craft_book.toggle.Toggle.on == false", 154)
        .expect("made_hatchet.toggle.Toggle.on == true", 154)
        .press("accept", 164).press("accept", 174)
        .expect("stock_wood.reserve.Reserve.amount == 5", 184)
        .expect("craft_book_rules.recipes.Book.ready == true", 184)
        .press("open_book", 194).click(here["craft_book_make"], 228)
        .expect("mallet.recipes.Recipe.times == 1", 248)
        .expect("craft_book_rules.recipes.Book.followed == 0", 248)
        .click(here["craft_book_close"], 258).expect("made_mallet.toggle.Toggle.on == true", 278).lasts(288),
        Play("book_escape_does_not_pause", "workshop", "Escape closes the book and nothing else.")
        .press("open_book", 20).press("pause", 40).press("back", 40).press("book_close", 40)
        .expect("craft_book.toggle.Toggle.on == false", 50).expect("pause.toggle.Toggle.on == false", 50)
        .press("pause", 60).expect("pause.toggle.Toggle.on == true", 70)
        .press("open_book", 80).expect("craft_book_rules.recipes.Book.open == false", 90).lasts(100),
        key(Play("book_with_a_pad", "workshop", "The shoulders change the category; a shelter that "
                 "cannot be made yet is followed, then let go."), ("open_book", 20), ("book_next", 54),
            ("menu_down", 60), ("menu_down", 66), ("accept", 74))
        .expect("craft_book_rules.recipes.Book.followed != 0", 84)
        .expect("shelter.recipes.Recipe.times == 0", 84)
        .press("accept", 94).expect("craft_book_rules.recipes.Book.followed == 0", 104).lasts(114),
        Play("book_on_a_phone", "workshop", "A finger opens the book from the corner and makes the hatchet.",
             screen={"width": 2400, "height": 1080})
        .click((1600 - 98, 38), 20).expect("craft_book.toggle.Toggle.on == true", 30)
        # (This view is 1600 wide where the game's is 1280: what is centred moves by 160.)
        .click((here["craft_book_place_0"][0] + 160, here["craft_book_place_0"][1]), 40)
        .click((here["craft_book_make"][0] + 160, here["craft_book_make"][1]), 60)
        .expect("hatchet.recipes.Recipe.times == 1", 80).lasts(90),
        *bag_plays(here, key),
        both_pages(),
    ]


def both_pages():
    """The bag and the book in one scene."""
    opened = "{}.toggle.Toggle.on == {}".format
    play = Play("bag_and_book", "bag", "One page at a time; what is made goes into the bag; Escape closes "
                "the page and does not pause.").hold("move_x", 10, 180)
    play.press("bag", 200).expect(opened("bag", "true"), 210)
    play.press("open_book", 220).expect(opened("craft_book", "true"), 230).expect(opened("bag", "false"), 230)
    play.press("bag", 240).expect(opened("bag", "true"), 250)
    play.expect("craft_book_rules.recipes.Book.open == false", 255)
    play.press("open_book", 260).press("menu_down", 304).press("accept", 314)
    play.expect("hatchet.reserve.Reserve.amount == 2", 329).expect("wood.reserve.Reserve.amount == 4", 329)
    escape = lambda tick: [play.press(action, tick) for action in ("back", "pause", "book_close")]
    escape(344)
    play.expect(opened("craft_book", "false"), 354).expect(opened("pause", "false"), 354)
    play.press("bag", 364)
    escape(384)
    play.expect(opened("bag", "false"), 394).expect(opened("pause", "false"), 394)
    play.press("pause", 404).expect(opened("pause", "true"), 414)
    return play.press("bag", 424).expect(opened("bag", "false"), 434).lasts(444)


def bag_plays(here, key):
    """The bag, with the keys, with the mouse, and what the rest of the game takes from it."""
    amount = "{}.reserve.Reserve.amount == {}".format
    walked = [("bag", 200)]  # six pieces of wood, two of berries, a flask
    slot = lambda column, row=0: here[f"bag_{column}_{row}"]

    def gathers(name, comment):
        return Play(name, "bag", comment).hold("move_x", 10, 180).expect(amount("wood", 6), 199)
    return [
        key(gathers("bag_with_the_keys", "Berries are eaten from their slot, a flask is moved, and "
                    "Escape closes the bag without opening the pause."), *walked, ("menu_right", 220),
            ("menu_right", 230), ("menu_right", 240), ("bag_use", 250), ("menu_right", 260),
            ("accept", 270), ("menu_down", 280), ("accept", 290), ("back", 310), ("pause", 310))
        .expect("bag.toggle.Toggle.on == true", 215)
        .expect("bag_hand.inventory.Hand.can_use == true", 245)
        .expect(amount("berry", 1), 255).expect(amount("hunger", 60), 255)
        .expect("bag_hand.inventory.Hand.holding == true", 275)
        .expect("flask.inventory.Stock.placed == 1").expect("bag_hand.inventory.Hand.on_item == false")
        .expect("bag.toggle.Toggle.on == false").expect("pause.toggle.Toggle.on == false").lasts(330),
        gathers("bag_with_the_mouse", "A stack is dragged onto another, one is dropped, and what "
                "was dropped is picked up by coming back to it.").press("bag", 200)
        .click(slot(2), 220).click(slot(1), 240).expect("wood.inventory.Stock.placed == 6", 250)
        .click(slot(1), 260).press("bag_drop_all", 280).expect(amount("wood", 1), 285)
        .press("bag", 300).hold("move_x", 310, 340, -1).hold("move_x", 340, 372)
        .expect(amount("wood", 1), 338).expect(amount("wood", 6)).lasts(390),
        gathers("the_fire_takes_from_the_bag", "The slots show what the fire left.").press("feed", 200)
        .expect(amount("wood", 3), 205).expect("wood.inventory.Stock.placed == 3", 205)
        .press("feed", 210, 220).expect(amount("wood", 0)).expect("wood.inventory.Stock.placed == 0")
        .lasts(240),
    ]


def main():
    draw()
    if "--no-sounds" not in sys.argv:
        sing()
    row = HEIGHT / 2
    scenes = {
        "title": scenery() + kit.title(
            "level_1", resume="levels", name="game.name", more=[("bag.show", "to_bag")])
        + kit.go("bag_way", {"to_bag": "bag"}),
        "bag": camp(),
        "levels": scenery() + kit.level_select(LEVELS, columns=3) + shop(),
        "workshop": workshop(),
        "level_1": level(1, [(400, row), (620, row), (840, row)], [(1000, 100, 60, 200)],
                         (1120, row)),
        "level_2": level(2, [(420, 160), (640, 560), (900, 160)], [(530, row, 340, 380)],
                         (1120, row)),
        "level_3": level(3, [(380, 600), (640, 120), (900, 600)],
                         [(510, 100, 60, 660), (770, 600, 60, 660), (1010, 100, 60, 660)],
                         (1180, 100)),
    }
    hud.save_art()
    prefabs = {**bag.prefabs(), **{THINGS[kind].drop: on_ground(kind)
                                   for kind in THINGS if THINGS[kind].drop}}
    kit.save_game({
        "schema_version": 1, "name": "kit_demo", "title": "Petite lueur", "listed": False,
        "description": "Steer a small light through three rooms: gather the sparks, avoid the "
                       "shadows, leave by the ring. The smallest complete game made with "
                       "tools/gamekit: title, options, pause, levels, saves, two languages, "
                       "sounds.",
        "window": {"width": WIDTH, "height": HEIGHT, "adapt": True},
        "simulation": {"tick_rate": 60, "seed": 5},
    }, scenes, WORDS, prefabs={**made_by(), "camp_hatchet": camp_hatchet(), **prefabs}, scenarios=plays(),
        bindings={
        **Hud.BINDINGS, **Bag.BINDINGS, "feed": {"key:f": 1, "pad:south": 1},
        "move_x": {"key:right": 1, "key:d": 1, "key:left": -1, "key:a": -1, "pad:left_x": 1,
                   "pad:dpad_right": 1, "pad:dpad_left": -1},
        "move_y": {"key:down": 1, "key:s": 1, "key:up": -1, "key:w": -1, "pad:left_y": 1,
                   "pad:dpad_down": 1, "pad:dpad_up": -1},
        "touch_x": {"touch:x": 1}, "touch_y": {"touch:y": 1}})


if __name__ == "__main__":
    main()
