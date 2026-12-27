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
from gamekit import Kit, Play, Theme, active, fonts, pictures, sounds  # noqa: E402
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
           "shop.buy": f"Plus vite ({PRICE})", "bag.show": "Le sac",
           "bag.eat": "Manger", "bag.drink": "Boire", "bag.hold": "Tenir",
           "thing.wood": "Bois", "thing.berry": "Baies", "thing.flask": "Fiole d'eau",
           "thing.hatchet": "Hachette", "bag.fire": "{key:feed}\u00a0: nourrir le feu (3 bois)",
           "bag.how": "Marcher sur une chose la ramasse. {key:bag} ouvre le sac."},
    "en": {"game.name": "Little light", "hud.sparks": "{value} / 3",
           "shop.sparks": "Sparks: {value}", "shop.speed": "Speed: {value}",
           "shop.buy": f"Faster ({PRICE})", "bag.show": "The bag",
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
    return made


# --- a bag with slots ------------------------------------------------------------------------------

THINGS = {"wood": Thing("wood", "thing.wood", stack=5, drop="on_ground_wood"),
          "berry": Thing("berry", "thing.berry", stack=10, use=("bag.eat", "eats", 1),
                         drop="on_ground_berry"),
          "flask": Thing("flask", "thing.flask", stack=1, use=("bag.drink", "drinks", 1),
                         drop="on_ground_flask"),
          "hatchet": Thing("hatchet", "thing.hatchet", stack=1, use=("bag.hold", "holds", 0),
                           start=1)}  # (used, it is not spent; it cannot be left behind)
hud = Hud(kit, list(THINGS))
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
    return made + kit.pause(restart="bag", busy="bag") + stick() + kit.fade_in()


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
        *bag_plays(here, key),
    ]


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
    }, scenes, WORDS, prefabs=prefabs, scenarios=plays(), bindings={
        **Hud.BINDINGS, **Bag.BINDINGS, "feed": {"key:f": 1, "pad:south": 1},
        "move_x": {"key:right": 1, "key:d": 1, "key:left": -1, "key:a": -1, "pad:left_x": 1,
                   "pad:dpad_right": 1, "pad:dpad_left": -1},
        "move_y": {"key:down": 1, "key:s": 1, "key:up": -1, "key:w": -1, "pad:left_y": 1,
                   "pad:dpad_down": 1, "pad:dpad_up": -1},
        "touch_x": {"touch:x": 1}, "touch_y": {"touch:y": 1}})


if __name__ == "__main__":
    main()
