"""What is around the levels: the title, the options, the pause, the choice of a level, what is kept
between two games, the names of the chapters, the sounds. The menus, the words, the fonts and the
sounds are those of tools/gamekit (docs/GAMEKIT.md); here is what makes them Lueur's."""
import copy
import os
import sys

import chapter_1
import scenes
from path import Path
from scenes import linked
from world import bind, track

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(GAME, "..", "..", "tools"))
from gamekit import Kit, Play, Theme, fonts, sounds  # noqa: E402

THEME = Theme(
    title_colour=(206, 232, 255), title_size=128, heading_size=50, text_size=30, row_text=23,
    title_spacing=10, font="font", title_font="title_font", text=(214, 224, 234),
    style="line", row_style="line", level_style="pill", radius=20, fill=(10, 16, 24, 190),
    focus_fill=(26, 52, 78, 235), edge=(92, 122, 146, 150), focus_edge=(160, 214, 255, 255),
    accent=(150, 210, 255), glow=0.6, badge="disc", shade=(2, 4, 8, 205), button=(330, 50),
    button_gap=12, level=(104, 104), level_gap=24, title_at=(0.5, 0.24), menu_at=(0.8, 0.62),
    fade=30)

WORDS = {
    "fr": {"game.name": "Lueur", "chapter.1": "La forêt", "chapter.2": "Le marais",
           "chapter.3": "Les ruines", "chapter.4": "La montagne", "chapter.end": "L'aube",
           "options.controls.left": "Aller à gauche", "options.controls.right": "Aller à droite",
           "options.controls.jump": "Sauter, planer", "options.controls.shine": "La lueur brille",
           "options.controls.stay": "La lueur se pose"},
    "en": {"game.name": "Lueur", "chapter.1": "The forest", "chapter.2": "The marsh",
           "chapter.3": "The ruins", "chapter.4": "The mountain", "chapter.end": "Dawn",
           "options.controls.left": "Go left", "options.controls.right": "Go right",
           "options.controls.jump": "Jump, glide", "options.controls.shine": "The light shines",
           "options.controls.stay": "The light stays"},
}

# A pad is named by the places of its buttons. Its names are those of the gamepad backend.
BINDINGS = {
    "move_x": {"key:right": 1, "key:d": 1, "key:left": -1, "key:a": -1, "pad:left_x": 1,
               "pad:dpad_right": 1, "pad:dpad_left": -1},
    "jump": {"key:space": 1, "key:up": 1, "key:w": 1, "pad:south": 1},
    "shine": {"key:e": 1, "key:left_shift": 1, "key:right_shift": 1, "pad:west": 1,
              "pad:right_trigger": 1, "pad:right_shoulder": 1},
    "stay": {"key:down": 1, "key:s": 1, "key:f": 1, "pad:north": 1, "pad:left_shoulder": 1},
}

# The music of each chapter, and of the levels that do not let him rest.
MUSIC = {1: "forest", 2: "marsh", 3: "ruins", 4: "peak"}
HUNTED = ("nightfall", "flood", "storm")


def played(levels):
    """The levels that are chosen and gone back to, in their order."""
    return [level.name for level in levels if not level.walker and level.name != "prologue"]


def lights(levels):
    return [f"light_{level.name}_{index + 1}" for level in levels
            if not level.walker and level.name != "prologue" for index in range(level.secrets)]


class Finish:
    def __init__(self, levels):
        self.levels, self.names = levels, played(levels)
        self.lights = lights(levels)
        self.kit = Kit(GAME, THEME, levels=0, kept=["progress", *self.lights], controls=[
            ("options.controls.left", "move_x", True), ("options.controls.right", "move_x", False),
            ("options.controls.jump", "jump"), ("options.controls.shine", "shine"),
            ("options.controls.stay", "stay")])

    # -- the screens

    def title(self):
        """The child at the edge of the forest, and the light that goes round him."""
        look = chapter_1.look((86, 100, 124), (255, 196, 150), 0.85)
        look["comes"] = 0.03
        level = Path("title", 1, 2600, look, seed=5)
        level.walker = True
        level.walk(2800)
        level.start = (1060, level.ground_at(1060))
        level.walks = {}
        x, y = level.start[0] + 60, level.start[1] - 150
        level.spirit = {"target": "guide", "offset_x": 0, "offset_y": 0, "stiffness": 0.03}
        level.things += [
            {"name": "guide", "components": {
                "tag.Tag": {"tag": "guide"}, "transform2d.Position": {"x": x, "y": y},
                **track("transform2d.Position.x", [(0, x), (260, x + 150), (520, x + 40),
                                                   (760, x - 290), (1000, x)], loop=True,
                        started=True)}},
            linked("guide_rises", track("transform2d.Position.y", [
                (0, y), (180, y - 90), (430, y + 30), (700, y - 120), (900, y)], loop=True,
                started=True, onto="guide"))]
        chapter_1.dress(level)
        kit = self.kit
        return scenes.scene(level) + kit.title(
            "prologue", resume=self.names, name="game.name", more=[("kit.levels", "to_levels")]) + \
            kit.go("choose", {"to_levels": "levels"}) + self.music("forest") + [
                # A little dark behind the words of the menu.
                kit.picture("menu_shade", "glow", THEME.menu_at, 0, 0, 1000, 760, -5, red=0,
                            green=2, blue=6, alpha=225)]

    def choice(self):
        """The choice of a level, over the same forest; a small light under each for every one found
        there."""
        look = copy.deepcopy(chapter_1.look((46, 56, 74), (150, 170, 200), 0.5))
        look["alone"], look["comes"] = True, 0.05
        level = Path("levels", 1, 2600, look, seed=5)
        level.walker = True
        level.walk(2800)
        level.start = (300, level.ground_at(300))
        level.walks = {}
        chapter_1.dress(level)
        kit = self.kit
        made = [one for one in scenes.scene(level) if not one["name"].startswith("hero_")]
        next(one for one in made if one["name"] == "hero")["components"]["transform2d.Hidden"] = {}
        made += [kit._curtain("levels_shade", (2, 4, 8, 120), -20)]
        made += kit.level_select(self.names, columns=6, stars=False)
        for order, name in enumerate(self.names):
            mine = [key for key in self.lights if key.startswith(f"light_{name}_")]
            x, y = kit.places[f"level_{order + 1}"]
            for index, key in enumerate(mine):
                made.append(kit._saved(key))
                dx = (index - (len(mine) - 1) / 2) * 22
                made.append(kit.picture(
                    f"{key}_badge", "kit_badge", (0.5, 0.5), x - 640 + dx, y - 360 + 36, 22, 22, 22,
                    bind("records.Record.best", "sprite2d.Sprite.frame", **{"from": f"saved_{key}"})))
        return made + self.music("forest")

    # -- a level

    def music(self, name):
        """Two layers that never meet twice at the same place: their lengths differ."""
        return self.kit.music(name, 0.75, 2.5) + self.kit.music("bells", 0.5, 2.5)

    def around(self, level):
        """What a level gets besides its own things."""
        kit, name = self.kit, level.name
        made = self.music(MUSIC[level.chapter]) if name != "homeward" else self.music("dawn")
        if name == "ending":
            made = self.music("dawn")
        if name in HUNTED:
            made += kit.music("hunt", 0.8, 2)
        if level.walker:
            return made + kit.pause(title="title", touch=False) + (
                self.chapter("chapter.end", 200) if name == "homeward" else [])
        order = 0 if name == "prologue" else self.names.index(name)
        made += kit.pause(restart=name, levels="levels", touch=False)
        made += kit.kept("progress", start=order)  # this one is reached: it can be gone back to
        first = name == "prologue" or (order and level.chapter !=
                                       next(one.chapter for one in self.levels
                                            if one.name == self.names[order - 1]))
        if first:
            made += self.chapter(f"chapter.{level.chapter}", 100,
                                 "opening_done" if name == "prologue" else None)
        return made + self.heard(level)

    def chapter(self, words, delay, start=None):
        """The name of a chapter, for a moment."""
        shows = track("text2d.Text.alpha", [(0, 0), (delay, 0), (delay + 70, 235),
                                            (delay + 210, 235), (delay + 300, 0)],
                      **({"start": start} if start else {"started": True}))
        return [self.kit.label("chapter_name", words, (0.5, 0.3), 0, 0, 62, alpha=0,
                               font="title_font", spacing=6, colour=(222, 234, 246), extra=shows)]

    def heard(self, level):
        """His steps, the light, what opens, what catches."""
        made = []

        def on(sound, action, **how):
            made.append(linked(f"heard_{sound}", {"sound.Sound": {
                "sound": sound, "action": action, **how}}))

        def when(sound, source, field, name=None, **how):
            made.append(linked(f"heard_{name or sound}", {"sound.OnChange": {
                "sound": sound, "source": source, "field": field, **how}}))
        made.append(linked("heard_steps", {"sound.Repeat": {
            "sound": "step_1", "variants": 4, "source": "hero", "field": "transform2d.Velocity.x",
            "low": 60, "absolute": True, "also": "collision2d.Blocked.below", "also_low": 1,
            "every": 0.29, "first": 0.08, "volume": 0.22, "pitch_spread": 0.12}}))
        when("jump", "hero", "jump.Jumper.jumps", volume=0.3, pitch_spread=0.08)
        when("land", "hero", "collision2d.Blocked.below", at=0.5, crosses=True, volume=0.28,
             pitch_spread=0.1)
        on("caught", "died", volume=0.6)
        on("flower", "flower", volume=0.5)
        on("found", "found", volume=0.6)
        if level.gains:
            on("learns", "gain", volume=0.7)
        if "spring" in level.counts:
            when("spring", "hero", "bounce2d.Bouncer.bounces", volume=0.5, pitch_spread=0.06)
        if "leap" in level.powers:
            when("leap", "hero", "jump.Jumper.air_jumps_used", volume=0.4, pitch_spread=0.05)
        alone = level.look.get("alone")
        if "shine" in level.powers and not alone:
            made.append(linked("heard_shine", {
                "sound.Loop": {"sound": "shine", "volume": 0, "fade": 0.1},
                **bind("rules.Number.value", "sound.Loop.volume", out_high=0.4,
                       **{"from": "shine"})}))
        if "stay" in level.powers and not alone:
            when("stays", "stay", "toggle.Toggle.on", at=0.5, crosses=True, volume=0.4)
            when("returns", "stay", "toggle.Toggle.on", at=0.5, falls=True, crosses=True,
                 volume=0.35)
        if "veil" in level.powers:
            made.append(linked("heard_veil", {
                "sound.Loop": {"sound": "veil", "volume": 0, "fade": 0.1},
                **bind("rules.Number.value", "sound.Loop.volume", out_high=0.45,
                       **{"from": "veil"})}))
        return made

    # -- the files

    def scenarios(self):
        """What the menus do, in a few plays."""
        here = self.kit.places
        saved = {"progress": 5, "light_hollow_1": 1}
        return [
            Play("title_starts", "title", "Nothing saved: Continue is off, and a new game starts at "
                 "once.")
            .expect("title_load_game.ui.Button.enabled == false", 60).press("accept", 80)
            .expect("scene is prologue").lasts(150),
            Play("title_continues", "title", "A game was left in the second chapter: Continue goes "
                 "back to the level it had reached.", save=saved)
            .expect("title_load_game.ui.Button.enabled == true", 60).press("accept", 80)
            .expect("scene is reeds").lasts(150),
            Play("new_game_asks", "title", "A new game asks first; then nothing is kept.",
                 save=saved)
            .press("menu_down", 60).press("accept", 70)
            .expect("confirm.toggle.Toggle.on == true", 80).press("menu_down", 90)
            .press("accept", 100).expect("scene is prologue")
            .expect("kept_progress.rules.Number.value == 0").lasts(180),
            Play("chooses_a_level", "levels", "Only the levels reached can be chosen, and the lights "
                 "found are shown.", save=saved)
            .expect("level_6.ui.Button.enabled == true", 40)
            .expect("level_7.ui.Button.enabled == false", 40)
            .expect("light_hollow_1_badge.sprite2d.Sprite.frame == 1", 40)
            .expect("light_brambles_1_badge.sprite2d.Sprite.frame == 0", 40)
            .click(here["level_3"], 60).expect("scene is brambles").lasts(130),
            Play("a_level_is_kept", "reeds", "Coming to a level is enough to go back to it.")
            .expect("kept_progress.records.Record.best == 5").lasts(30),
            Play("pauses", "forest", "Escape stops everything, and starts it again.")
            .hold("move_x", 20, 60).press("pause", 60).expect("pause.toggle.Toggle.on == true", 70)
            .hold("move_x", 70, 130).expect("hero.transform2d.Position.x < 520", 130)
            .press("accept", 140).expect("pause.toggle.Toggle.on == false").lasts(170),
        ]

    def sing(self):
        """Every sound of the game, worked out from these numbers."""
        bank = sounds.Bank(os.path.join(GAME, "sounds"), seed=12, key="D", scale="minor",
                           timbre="glass")
        bank.interface()
        tone, hiss, add, echo = sounds.tone, sounds.hiss, sounds.add, sounds.echo
        for index in range(4):
            name = f"step_{index + 1}"
            made = hiss(bank.chance(name), 0.09, 900 + 160 * index, 420, 1.3, 0.004, 7)
            bank.write(name, add(made, tone(95 + 9 * index, 0.07, "soft", 0.002, 7, 0.7), 0, 0.5),
                       0.5)
        bank.write("jump", hiss(bank.chance("jump"), 0.2, 500, 1500, 0.9, 0.03, 4), 0.45)
        bank.write("land", add(tone(88, 0.16, "soft", 0.002, 7, 0.6),
                               hiss(bank.chance("land"), 0.12, 700, 260, 1.4, 0.002, 7), 0, 0.8), 0.6)

        def bells(name, steps, apart, seconds, octave=1, timbre="glass", peak=0.6):
            made = []
            for index, step in enumerate(steps):
                add(made, tone(bank.pitch(step, octave), seconds, timbre, 0.006, 5), apart * index)
            bank.write(name, echo(made, 0.17, 0.4, 4), peak)
        bells("leap", (4, 7, 11), 0.045, 0.5)
        bells("flower", (0, 4, 7), 0.12, 1.1, 0)
        bells("found", (7, 9, 11, 14), 0.11, 1.4)
        bells("learns", (0, 4, 7, 9, 11, 14), 0.22, 2.6, 0, peak=0.7)
        bells("opens", (2, 6), 0.06, 0.7)
        bells("stays", (7, 4), 0.09, 0.7)
        bells("returns", (4, 7), 0.07, 0.6)
        bells("lights", (4, 9), 0.1, 1.2)
        bank.write("spring", echo(tone(150, 0.4, "soft", 0.003, 4, 2.4), 0.1, 0.3, 2), 0.6)
        made = tone(bank.pitch(0, -2), 1.3, "warm", 0.02, 4, 0.8)
        add(made, hiss(bank.chance("caught"), 0.9, 1500, 120, 1.0, 0.01, 4), 0, 0.8)
        bank.write("caught", echo(made, 0.2, 0.35, 3), 0.7)
        made = hiss(bank.chance("shade"), 0.9, 300, 2600, 0.6, 0.02, 4)
        bank.write("shade", add(made, tone(bank.pitch(2, 1), 0.8, "glass", 0.05, 5), 0.05, 0.3), 0.5)
        bank.write("stone", echo(add(tone(58, 0.45, "soft", 0.002, 6, 0.6), hiss(
            bank.chance("stone"), 0.35, 420, 110, 1.6, 0.002, 7), 0, 1.1), 0.13, 0.25, 3), 0.8)
        made = []
        rng = bank.chance("crumbles")
        for index in range(9):
            add(made, hiss(rng, 0.07, rng.uniform(400, 1700), None, 1.0, 0.001, 7),
                index * 0.045 + rng.uniform(0, 0.03), rng.uniform(0.3, 1))
        bank.write("crumbles", made, 0.55)

        def loops(name, seconds, chords, air, air_pitch, bells=0.0, **more):
            bank.ambience(name, seconds, chords, air=air, air_pitch=air_pitch, bells=bells, **more)
        loops("shine", 4, ((0, 4, 7),), 0.02, 1500, octave=1, timbre="glass")
        loops("veil", 4, ((0, 4),), 0.9, 900, octave=0, timbre="soft")
        loops("night", 6, ((0, 1),), 0.8, 130, octave=-2)
        loops("wind", 8, ((0, 4),), 1.5, 700, octave=-1, timbre="soft")
        # The chapters, all in D so that the same bells ring over each of them.
        loops("forest", 23, ((0, 2, 4), (5, 7, 9), (3, 5, 7), (4, 6, 8)), 0.12, 500)
        loops("marsh", 23, ((0, 3, 4), (3, 5, 8), (0, 2, 6), (1, 4, 6)), 0.25, 260, timbre="soft")
        loops("ruins", 23, ((0, 4, 8), (-2, 2, 5), (-4, 0, 3), (-3, 1, 4)), 0.1, 180,
              octave=-2)
        loops("peak", 23, ((2, 4, 6), (4, 6, 8), (0, 4, 7), (3, 5, 9)), 0.4, 800, timbre="soft",
              octave=0)
        loops("dawn", 23, ((2, 4, 6), (5, 7, 9), (2, 6, 9), (4, 6, 9)), 0.08, 1200, octave=0)
        loops("bells", 31, ((0, 4, 7), (2, 4, 9), (0, 5, 7)), 0.0, 500, bells=0.45, octave=0,
              timbre="soft", peak=0.4)
        self.hunt(bank)

    def hunt(self, bank):
        """A heart that beats, low, under what comes behind him."""
        rate, beat, beats = 22050, 0.62, 16
        made = [0.0] * int(rate * beat * beats)
        for index in range(beats):
            for late, loud in ((0.0, 1.0), (0.19, 0.6)):
                hit = sounds.tone(62 if index % 4 else 52, 0.3, "soft", 0.004, 6, 0.7, rate)
                start = int((index * beat + late) * rate)
                for step, value in enumerate(hit):
                    made[(start + step) % len(made)] += value * loud
            if index % 8 == 6:
                low = sounds.tone(bank.pitch(1 if index > 8 else 0, -2), beat * 2, "warm", 0.3, 2,
                                  1.0, rate)
                start = int(index * beat * rate)
                for step, value in enumerate(low):
                    made[(start + step) % len(made)] += value * 0.35
        bank.write("hunt", made, 0.6, rate)

    def write_fonts(self):
        art = os.path.join(GAME, "art")
        fonts.save_font(art, "font", "DejaVuSerif", 44)
        fonts.save_font(art, "title_font", "DejaVuSerif", 96)
