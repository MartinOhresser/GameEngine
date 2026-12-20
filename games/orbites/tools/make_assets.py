#!/usr/bin/env python3
"""Rebuilds the files of orbites: its scenes from holes.py, its menus from tools/gamekit, its
prefabs, words, sounds and scenarios, and its manifest.

    python3 games/orbites/tools/make_assets.py [--no-sounds]

The pictures of the sky are painted by art.py, on its own: they take a few minutes and rarely
change.
"""
import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "tools"))
from gamekit import Kit, Theme, fonts, sounds  # noqa: E402
from gamekit.menus import NUMBER, shown  # noqa: E402

import scenes  # noqa: E402
import words  # noqa: E402
from holes import HOLES  # noqa: E402
from plays import plays  # noqa: E402
from scenes import bind, entity, sprite  # noqa: E402

WIDTH, HEIGHT = 1280, 720
PER_SYSTEM = 9
GOLD, PALE = (255, 214, 120), (226, 234, 250)
THEME = Theme(
    screen=(WIDTH, HEIGHT), font="font", title_font="title", text=PALE,
    title_colour=(255, 232, 190), title_size=128, heading_size=50, text_size=28, row_text=23,
    title_spacing=6, style="pill", row_style="line", level_style="round", radius=22,
    fill=(24, 28, 60, 205), focus_fill=(70, 74, 148, 235), edge=(130, 146, 214, 130),
    focus_edge=(255, 224, 160, 255), accent=GOLD, badge="star", shade=(4, 5, 18, 165),
    panel=(12, 14, 38, 225), panel_edge=(130, 146, 214, 90), button=(330, 56), button_gap=12,
    row=(760, 42), row_gap=4, level=(102, 78), level_gap=16, title_at=(0.5, 0.2),
    menu_at=(0.5, 0.66), fade_colour=(3, 3, 12))
AIM_HELP = ("aim_help", "options.aim_help",
            [(0, "options.aim_help.none"), (24, "options.aim_help.short"),
             (46, "options.aim_help.usual"), (96, "options.aim_help.long")], 46)
NAMES = [f"hole_{n:02}" for n in range(1, len(HOLES) + 1)]
IN_PAR = [f"par_{n}" for n in range(1, len(HOLES) + 1)]
WORDS = words.words()

kit = Kit(GAME, THEME, levels=len(HOLES), kept=IN_PAR,
          options=("display_mode", "display_size", "vsync", "volume_master", "volume_music",
                   "volume_effects", AIM_HELP, "language"))


# --- what the player reads over a hole -----------------------------------------------------------

def hud(number, hole):
    """The hole, the strokes and the par, the stars, and a button to start again."""
    made = [
        kit.label("hud_name", f"hole.{number:02}", (0, 0), 26, 32, 28, (0, 0.5),
                  in_pause=False),
        kit.label("hud_strokes", "hud.strokes", (0.5, 0), -14, 32, 28, (1, 0.5), extra=bind(
            "launch2d.Thrown.throws", "comet", "text2d.Text.value", None), in_pause=False),
        kit.label("hud_par", "hud.par", (0.5, 0), 14, 32, 28, (0, 0.5), value=hole["par"],
                  alpha=150, in_pause=False),
        kit.picture("hud_again", "icons", (1, 0), -102, 38, 44, 44, -10, {
            "ui.Button": {"menu": "corner", "order": 1, "action": "restart", "width": 60,
                          "height": 60}, **shown("ended", True)}, alpha=190)]
    for i in range(3):
        made.append(kit.picture(f"hud_star_{i + 1}", "star", (1, 0), -262 + 40 * i, 34, 44, 44, -10,
                                bind("pickup.Collector.count", "comet", "sprite2d.Sprite.alpha",
                                     None, low=i, high=i + 1, out_low=46, out_high=255)))
    return made


def fading(stay, start=0):
    """Words that come and go by themselves."""
    return {"tween2d.Track": {"field": "text2d.Text.alpha", "keys": 4, "t0": start, "v0": 0,
                              "t1": start + 30, "v1": 255, "t2": start + 30 + stay, "v2": 255,
                              "t3": start + 80 + stay, "v3": 0}}


def told(number, hole):
    """The name of a system on its first hole, and how to play on the first ones."""
    system, made = hole["system"], []
    if (number - 1) % PER_SYSTEM == 0:
        made += [kit.label("system_name", f"system.{system}", (0.5, 1), 0, -118, 54,
                           colour=(*THEME.title_colour, 0), font="title", extra=fading(130),
                           in_pause=False),
                 kit.label("system_new", f"system.{system}.new", (0.5, 1), 0, -66, 27,
                           colour=(*PALE, 0), extra=fading(130, 20), in_pause=False)]
    if number in words.HINTS:
        made.append(kit.label(
            "hint", f"hint.{number}", (0.5, 1), 0, -26, 25, colour=(*GOLD, 255), extra=bind(
                "launch2d.Thrown.throws", "comet", "text2d.Text.alpha", None, low=0, high=1,
                out_low=255, out_high=0), in_pause=False))
    return made


# --- winning --------------------------------------------------------------------------------------

def ending(number, hole, name):
    """The screen of a hole won, and what it keeps: the stars, and whether it was within the par."""
    last = number == len(HOLES)
    stars = ("comet", "pickup.Collector.count")
    made = kit.pause(restart=name, levels="levels")
    made += kit.level_end(number, restart=name, following="ending" if last else NAMES[number],
                          levels="levels", lose=None, stars=stars, delay=70)
    title = next(item for item in made if item["name"] == "won_title")
    # The words go from two under the par to three over (main gives their numbers).
    title["components"].update(bind("launch2d.Thrown.throws", "comet", "text2d.Text.string", None,
                                    low=hole["par"] - 2, high=hole["par"] + 3))
    made.append(kit.thing("in_par", {
        "tag.Tag": {"tag": "in_par"}, "rules.Number": {}, **bind(
            "launch2d.Thrown.throws", "comet", NUMBER, None, low=hole["par"], high=hole["par"] + 1,
            out_low=1, out_high=0)}))
    made += kit.kept(IN_PAR[number - 1])
    made[-1]["components"]["rules.OnAction"] = {
        "action": "win", "own": True, "field": NUMBER, "from": "in_par", "from_field": NUMBER}
    return made


def heard(system):
    made = kit.music(f"system_{system}", 0.75)
    for name, sound, action, volume in (
            ("throw", "whoosh", "thrown", 0.8), ("land", "land", "landed", 0.8),
            ("bounce", "bounce", "bounced", 0.8), ("lost", "lost", "lost", 0.8),
            ("win", "success", "win", 0.9)):
        made.append(kit.thing(f"plays_{name}", {"sound.Sound": {
            "sound": sound, "action": action, "volume": volume, "pitch_spread": 0.06}}))
    made.append(kit.thing("plays_star", {"sound.OnChange": {
        "sound": "pickup", "source": "comet", "field": "pickup.Collector.count"}}))
    return made


def hole_scene(number, hole):
    name, system = NAMES[number - 1], hole["system"]
    made = scenes.scene(hole, system, number)
    made += hud(number, hole) + told(number, hole) + ending(number, hole, name) + heard(system)
    made.append(entity("link_help", bind("settings.Setting.value", "setting_aim_help",
                                         "launch2d.Forecast.ticks", "comet")))
    return made + kit.fade_in()


# --- the other screens ------------------------------------------------------------------------------

def wanderer(name, cx, cy, radius, period, angle, flat, tilt, warm):
    """A comet that goes round for ever."""
    return entity(name, scenes.position(cx + radius, cy),
                  scenes.orbit(cx, cy, radius, period, angle, flat, tilt),
                  sprite("comet", 64, 10),
                  {"particles2d.Emitter": {
                      "rate": 90, "lifetime": 1.5, "lifetime_spread": 0.5, "speed": 8,
                      "speed_spread": 8, "size": 24, "end_size": 2, **scenes.colour(warm),
                      "alpha": 130, "layer": 9, "max": 260}})


def backdrop(system):
    return [scenes.camera(), *scenes.heavens(system)]


def great_world(x, y, width):
    return entity("great_world", scenes.position(x, y), sprite("great", width, 0))


def title():
    made = backdrop(1) + [
        great_world(-520, 330, 900),
        entity("far_world", scenes.position(560, -150), sprite("worlds", 250, -2, 2)),
        entity("small_moon", scenes.position(560, -150),
               scenes.orbit(560, -150, 215, 26, 200, 0.42, -16), sprite("homes", 54, 3, 0)),
        wanderer("comet", -520, 330, 560, 22, 250, 0.94, 0, (255, 190, 120))]
    made += kit.title(NAMES[0], resume=NAMES, name="game.name", more=[("kit.levels", "to_holes")])
    made += kit.go("title_holes", {"to_holes": "levels"}) + kit.music("system_1", 0.75)
    return made


def levels():
    """The holes, a line for each system; the number turns gold when it was made within the par."""
    made = backdrop(2) + kit.level_select(NAMES, columns=PER_SYSTEM, words="levels.choose")
    for n, key in enumerate(IN_PAR, 1):
        number = next(item for item in made if item["name"] == f"level_{n}_number")
        number["components"]["tag.Tag"] = {"tag": f"number_{n}"}
        made.append(kit.thing(f"saved_{key}", {
            "tag.Tag": {"tag": f"saved_{key}"},
            "records.Record": {"key": key, "source": f"saved_{key}", "field": NUMBER}}))
        made.append(entity(f"gilds_{n}", bind(
            "records.Record.best", f"saved_{key}", "text2d.Text.blue", f"number_{n}", low=0, high=1,
            out_low=THEME.title_colour[2] + 40, out_high=70)))
    made.append(kit.label("levels_gold", "levels.gold", (1, 1), -40, -34, 22, (1, 0.5),
                          colour=(*GOLD, 220)))
    return made + kit.music("system_1", 0.75)


def finale():
    """After the last hole: the comet goes home, round a world in the light, and the game ends."""
    made = backdrop(5) + [
        great_world(0, 560, 1150),
        wanderer("comet", 0, 560, 560, 16, 200, 0.97, 0, (150, 255, 210)),
        wanderer("friend_1", 0, 560, 640, 21, 330, 0.96, 0, (255, 190, 120)),
        wanderer("friend_2", 0, 560, 700, 27, 80, 0.95, 0, (150, 190, 255))]

    def coming(name, key, dy, size, start, **more):
        return kit.label(name, key, (0.5, 0.5), 0, dy, size, extra={"tween2d.Track": {
            "field": "text2d.Text.alpha", "keys": 2, "t0": start, "v0": 0, "t1": start + 60,
            "v1": 255}}, **more)
    made += [coming("end_title", "end.title", -230, 66, 60, font="title",
                    colour=(*THEME.title_colour, 0)),
             coming("end_journey", "end.journey", -160, 29, 180, colour=(*PALE, 0)),
             coming("end_more", "end.more", -118, 29, 300, colour=(*PALE, 0)),
             coming("end_thanks", "end.thanks", -62, 29, 420, colour=(*GOLD, 0)),
             kit._controller("end")]
    made += kit.button("end", 0, "kit.to_title", "to_title", (0.5, 1), 0, -60)
    made += kit.go("end", {"to_title": "title"}) + kit.music("system_5", 0.8)
    made += kit._click_sounds("end", ["to_title"])
    return made + kit.fade_in()


# --- sounds -------------------------------------------------------------------------------------------

def sing():
    """Each system has its own key, its own air: from a warm dawn to the cold of the chasms."""
    folder = os.path.join(GAME, "sounds")
    bank = sounds.Bank(folder, seed=45, key="D", scale="lydian", timbre="glass")
    bank.interface()
    bank.pickup()
    bank.success(steps=(0, 2, 4, 6, 7))
    bank.whoosh(seconds=0.6, low=260, high=1500)
    bank.hit("land", weight=1.7, seconds=0.3)
    bank.hit("bounce", weight=0.8, seconds=0.16)
    bank.explosion("lost", seconds=1.1, weight=1.9)
    for system, key, scale, air, bells, chords in (
            (1, "D", "lydian", 0.10, 0.5, ((0, 2, 4), (1, 3, 5), (4, 6, 8), (0, 2, 6))),
            (2, "B", "minor", 0.12, 0.7, ((0, 2, 4), (5, 7, 9), (3, 5, 7), (4, 6, 8))),
            (3, "C", "phrygian", 0.22, 0.2, ((0, 4, 7), (1, 5, 8), (0, 2, 4), (6, 8, 10))),
            (4, "G", "dorian", 0.14, 0.4, ((0, 2, 4), (3, 5, 7), (6, 8, 10), (0, 2, 4))),
            (5, "E", "major", 0.30, 0.6, ((0, 2, 4), (3, 5, 7), (5, 7, 9), (4, 6, 8)))):
        layer = sounds.Bank(folder, seed=45 + system, key=key, scale=scale, timbre="glass")
        layer.ambience(f"system_{system}", seconds=20, chords=chords, air=air,
                       air_pitch=900 if system == 5 else 400, bells=bells)


# --- the game --------------------------------------------------------------------------------------------

def main():
    if "--no-sounds" not in sys.argv:
        sing()
    art = os.path.join(GAME, "art")
    fonts.save_font(art, "font", "Ubuntu-R", 46)
    fonts.save_font(art, "title", "Ubuntu-L", 104)
    made = {"title": title(), "levels": levels()}
    made.update({NAMES[n - 1]: hole_scene(n, hole) for n, hole in enumerate(HOLES, 1)})
    made["ending"] = finale()
    manifest = {
        "schema_version": 1, "name": "orbites", "title": "Orbites",
        "description": "A golf of the stars: drag back, aim and let go of a comet whose way is bent "
                       "by the pull of the worlds, over forty-five holes in five systems.",
        "modules": [], "simulation": {"tick_rate": 60, "seed": 45},
        "window": {"width": WIDTH, "height": HEIGHT, "adapt": True}, "input": "input.json",
        "lists": {"layer": ["comet", "world", "rock", "void", "ring"]},
    }
    # A score is the text whose number is that of score.0 plus the strokes over it.
    trial = copy.deepcopy(manifest)
    kit.merge({**trial, "scenes": [f"scenes/{name}.json" for name in made]},
              [item for items in made.values() for item in items])
    first = list(kit.texts(WORDS)["fr"]).index("score.0") + 0.25
    for items in made.values():
        for item in items:
            if item["name"] == "won_title":
                item["components"]["bind.Bind"].update(out_low=first,
                                                       out_high=first + len(words.SCORES) - 1)
    kit.save_game(manifest, made, WORDS,
                  bindings={"restart": {"key:r": 1}, "cancel": {"mouse:right": 1}},
                  prefabs=scenes.PREFABS, scenarios=plays(kit, NAMES, HOLES))


if __name__ == "__main__":
    main()
