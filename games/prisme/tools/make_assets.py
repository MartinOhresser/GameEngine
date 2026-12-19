#!/usr/bin/env python3
"""Rebuilds the generated files of prisme: pictures, sounds, scenes, scenarios, texts, manifest.

    python3 games/prisme/tools/make_assets.py [--art] [--sounds]

levels.txt holds the boards (board.py says how they are written). Each becomes a scene; the
solver finds the fewest taps that solve it, which sets its stars, its hint, and a scenario that
plays it in the engine: a level that cannot be won cannot be built. Pictures and sounds take a
minute: they are made again only with --art and --sounds, or when they are missing. The menus, the
saves and the sounds come from tools/gamekit (docs/GAMEKIT.md).
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(GAME, "..", "..", "tools"))
import art  # noqa: E402
import prefabs  # noqa: E402
import scenes  # noqa: E402
import screens  # noqa: E402
import sing  # noqa: E402
from gamekit import Kit, Play, Theme, fonts  # noqa: E402
from gamekit.menus import OPTIONS  # noqa: E402

THEME = Theme(
    screen=(scenes.WIDTH, scenes.HEIGHT), title_font="title", title_colour=(238, 246, 255),
    title_size=92, title_spacing=10, heading_size=46, text_size=26, row_text=20, style="pill",
    level_style="round", radius=18, fill=(20, 32, 58, 205), focus_fill=(52, 88, 150, 240),
    edge=(130, 164, 220, 120), focus_edge=(226, 242, 255, 255), accent=scenes.GOLD, glow=0.55,
    shade=(4, 7, 16, 205), button=(300, 52), button_gap=12, row=(500, 46), level=(116, 112),
    level_gap=24, title_at=(0.5, 0.13), menu_at=(0.5, 0.735), fade_colour=(3, 5, 12))
# (A game held upright: on a computer it starts in a window.)
LINES = [("display_mode", *OPTIONS["display_mode"][:2], 1), "display_size", "vsync",
         "volume_master", "volume_music", "volume_effects", "language"]

WORDS = {
    "game.name": ("Prisme", "Prisme"),
    "level": ("{value}", "{value}"),
    "world.1": ("Aube", "Dawn"), "world.2": ("Braise", "Ember"),
    "world.3": ("Spectre", "Spectrum"), "world.4": ("Sceaux", "Seals"),
    "world.5": ("Dérive", "Drift"),
    "ending.title": ("La lumière est entière", "The light is whole again"),
    "ending.words": ("Soixante cristaux veillent sur elle.", "Sixty crystals watch over it."),
    "ending.perfect": ("{value} / 60 niveaux parfaits", "{value} / 60 perfect levels"),
    "ending.thanks": ("Merci d’avoir joué", "Thank you for playing"),
    "moves": ("{value}", "{value}"), "par": ("/ {value}", "/ {value}"),
    "hint.price": ("+3", "+3"),
}

# Levels also played on the screens of phones and of a tablet.
PHONES = {(1, 4): ("small_phone", (720, 1280)), (2, 6): ("tall_phone", (1080, 2400)),
          (3, 11): ("phone", (1170, 2532)), (4, 12): ("long_phone", (1080, 2520)),
          (5, 10): ("tablet", (1536, 2048))}


def read_levels():
    """levels.txt: boards under "== world-number" lines; what follows a # there is a note."""
    levels, current = {}, None
    with open(os.path.join(HERE, "levels.txt"), encoding="utf-8") as lines:
        for line in lines:
            if line.startswith("=="):
                world, number = line[2:].split("#")[0].strip().split("-")
                current = levels.setdefault((int(world), int(number)), [])
            elif current is not None and line.strip():
                current.append(line)
    return {key: "".join(text) for key, text in sorted(levels.items())}


def boards():
    levels = read_levels()
    keys = list(levels)
    made = []
    for index, (world, number) in enumerate(keys):
        after = (f"level_{keys[index + 1][0]}_{keys[index + 1][1]:02d}"
                 if index + 1 < len(keys) else "ending")
        board = scenes.Board(world, number, index + 1, levels[world, number], after)
        board.build()
        made.append(board)
    return made


def pictures(again):
    """The atlases the game draws itself; the kit draws those of its menus."""
    sizes = {"pieces": (192, 192), "icons": (128, 128), "beam": (16, 64), "facets": (270, 480),
             "prism": (480, 480)}
    folder = os.path.join(GAME, "art")
    if again or not all(os.path.exists(os.path.join(folder, n + ".png")) for n in sizes):
        art.draw_all(folder)
        fonts.save_font(folder, "font", "UbuntuSans[wdth,wght]", 48)
        fonts.save_font(folder, "title", "UbuntuSans[wdth,wght]", 96)
    for name, (width, height) in sizes.items():
        KIT.write(f"art/{name}.json", {"schema_version": 1, "name": name, "image": name + ".png",
                                       "filter": "linear", "cell_width": width,
                                       "cell_height": height})


KIT = Kit(GAME, THEME, levels=60, options=LINES)


def plays(made):
    """What a player does: each level solved, then the menus."""
    here = KIT.places
    names = [board.scene.name for board in made]
    found = [board.scenario() for board in made]
    for (world, number), (kind, screen) in PHONES.items():
        board = next(b for b in made if (b.world, b.number) == (world, number))
        found.append(board.scenario(f"on_a_{kind}", screen))
    stars = {f"stars_{b.place}": 3 for b in made[:-3]}
    far = {"progress": 14, "stars_1": 3, "stars_14": 2}
    first, second = made[0], made[1]
    miss = first.pointer((0, 2), scenes.WIDTH, scenes.HEIGHT)
    mirror = first.pointer((2, 2), scenes.WIDTH, scenes.HEIGHT)
    turns = second.pointer((0, 0), scenes.WIDTH, scenes.HEIGHT)
    hint = (scenes.WIDTH / 2 + 90, scenes.HEIGHT - 66)
    again = (scenes.WIDTH / 2 - 90, scenes.HEIGHT - 66)
    moves, left = "moves.rules.Number.value", "stars.rules.Number.value"
    done = "level.phase.Phase.current == 1"
    wasted = Play("one_star_at_least", names[0], "Turns for nothing cost stars, but the level is "
                  "still won.")
    for index in range(9):  # (nine taps: round twice, and once more)
        wasted.click(mirror, 60 + 14 * index)
    found += [play.data() for play in (
        Play("a_new_game", "title", "Nothing saved: New game goes to the first level.")
        .expect("title_load_game.ui.Button.enabled == false", 20)
        .click(here["title_ask_new_game"], 30).expect(f"scene is {names[0]}").lasts(90),
        Play("goes_on", "title", "Continue goes to the level after the last one won.", save=far)
        .expect("title_load_game.ui.Button.enabled == true", 20)
        .click(here["title_load_game"], 30).expect(f"scene is {names[14]}").lasts(90),
        Play("goes_on_to_the_last", "title", "With every level won, Continue goes to the last.",
             save={"progress": 60})
        .click(here["title_load_game"], 30).expect(f"scene is {names[59]}").lasts(90),
        Play("the_page_of_my_world", "title", "Levels opens the page of the world where the "
             "player is.", save=far)
        .click(here["title_to_levels"], 30).expect("scene is world_2").lasts(90),
        Play("chooses_a_level", "world_2", "A level not reached yet stays shut; the next one to "
             "win opens.", save=far)
        .expect("level_15.ui.Button.enabled == true", 10)
        .expect("level_16.ui.Button.enabled == false", 10)
        .click(here["level_16"], 20).expect("scene is world_2", 60)
        .click(here["level_15"], 70).expect(f"scene is {names[14]}").lasts(130),
        Play("turns_the_pages", "world_1", "The arrow goes to the next world.")
        .press("following_world", 20).expect("scene is world_2").lasts(60),
        Play("the_pause_stops_the_board", names[1], "A pause: the board does not answer, then it "
             "does again.")
        .click(here["corner_pause"], 50).expect("pause.toggle.Toggle.on == true", 60)
        .click(turns, 70).expect("pause.toggle.Toggle.on == true", 90)
        .expect(f"{moves} == 0", 90).click(here["pause_resume"], 100)
        .expect("pause.toggle.Toggle.on == false", 110).expect(f"{moves} == 0", 120)
        .click(turns, 125).expect(f"{moves} == 1").lasts(150),
        Play("with_the_keys", names[0], "The arrows choose a cell, Enter taps it, then goes on "
             "to the next level.")
        .press("menu_right", 60, 70).press("menu_down", 80, 90).press("accept", 100)
        .expect(done, 220).press("accept", 240).expect(f"scene is {names[1]}").lasts(300),
        Play("only_pieces_answer", names[0], "A tap on a lamp or on an empty cell is no move.")
        .click(miss, 60).expect(f"{moves} == 0").lasts(100),
        Play("starts_again", names[1], "The button of the level: everything back in its place.")
        .click(turns, 60).expect(f"{moves} == 1", 80).click(again, 90)
        .expect(f"{moves} == 0").expect(f"scene is {names[1]}").lasts(130),
        Play("a_hint_costs_three_moves", names[1], "The hint shows where pieces go; only the "
             "first look is paid.")
        .click(hint, 60).expect(f"{moves} == 3", 80).expect("hint.toggle.Toggle.on == true", 80)
        .click(hint, 90).click(hint, 120).expect(f"{moves} == 3").lasts(150),
        wasted.expect(f"{left} == 1").expect(done).expect("won_star_1.transform2d.Scale.factor > 0.9")
        .expect("won_star_2.transform2d.Scale.factor == 0").lasts(340),
        Play("the_ending", "ending", "The end, for a player with three stars everywhere but in "
             "the last three levels.", save=stars)
        .expect("white.beam2d.Beam.on == false", 40).expect("white.beam2d.Beam.on == true", 400)
        .expect(f"perfect.grid2d.Zone.count == {len(stars)}", 400)
        .press("accept", 410).expect("scene is title").lasts(470),
        Play("the_options", "title", "English at a touch, then back.")
        .click(here["title_open_options"], 20).expect("options.toggle.Toggle.on == true", 40)
        .click(here["setting_language"], 60)
        .expect("setting_language.settings.Setting.value == 1", 80)
        .click(here["options_back"], 130).expect("options.toggle.Toggle.on == false").lasts(160),
        Play("the_title_on_a_phone", "title", "The menu follows a long screen.",
             screen={"width": 1080, "height": 2400})
        .click((270, 1200 * THEME.menu_at[1] + here["title_ask_new_game"][1]
                - 960 * THEME.menu_at[1]), 30)
        .expect(f"scene is {names[0]}").lasts(90),
    )]
    last = made[-1].scenario("the_last_level_leads_to_the_end")
    last["inputs"] += [{"tick": last["ticks"], "action": "accept", "value": 1},
                       {"tick": last["ticks"] + 2, "action": "accept", "value": 0}]
    last["ticks"] += 60
    last["expect"] = ["scene is ending"]
    return found + [last]


def main():
    pictures("--art" in sys.argv)
    sing.make(os.path.join(GAME, "sounds"), "--sounds" in sys.argv)
    made = boards()
    names = [board.scene.name for board in made]
    worlds = sorted({board.world for board in made})
    for board in made:
        board.kept(KIT, f"world_{board.world}")
    first = {world: next(b.place for b in made if b.world == world) for world in worlds}
    pages = [screens.world_page(KIT, world, len(worlds),
                                [b.scene.name for b in made if b.world == world], first[world])
             for world in worlds]
    others = [screens.title(KIT, names),
              screens.ending(KIT, [(b.world, b.number) for b in made])]
    every = [board.scene for board in made] + pages + others
    for folder in ("scenes", "scenarios", "prefabs"):
        shutil.rmtree(os.path.join(GAME, folder), ignore_errors=True)
    common = prefabs.all_prefabs()
    for name, data in common.items():
        KIT.write(f"prefabs/{name}.json", data)
    played = plays(made)
    for scenario in played:
        KIT.write(f"scenarios/{scenario['name']}.json", scenario)
    manifest = KIT.merge({
        "schema_version": 1, "name": "prisme", "title": "Prisme", "version": "1.0.0",
        "icon": "art/icon.png",
        "description": "A puzzle of light: turn the mirrors, light every crystal.",
        "modules": [], "simulation": {"tick_rate": 60, "seed": 1},
        "window": {"width": scenes.WIDTH, "height": scenes.HEIGHT, "adapt": True},
        # (A door that is open is on the layer "open": see prefabs.py.)
        "lists": {"layer": ["solid", "mirror", "open"], "phase": ["playing", "won"],
                  "beam_kind": list(scenes.KINDS.values())},
        "prefabs": [f"prefabs/{name}.json" for name in common],
        "scenes": [f"scenes/{scene.name}.json" for scene in every],
        "scenarios": [f"scenarios/{s['name']}.json" for s in played],
        "start_scene": "title"},
        [entity for scene in every for entity in scene.entities] + list(common.values()))
    KIT.save_art()
    for scene in every:  # (after merge, which tells Continue where the scenes are)
        KIT.write(f"scenes/{scene.name}.json", scene.data())
    KIT.write("input.json", {"schema_version": 1, "bindings": KIT.bindings({
        "restart": {"key:r": 1, "pad:west": 1}, "hint": {"key:h": 1, "pad:north": 1}})})
    for language, words in KIT.texts({
            language: {key: both[index] for key, both in WORDS.items()}
            for index, language in enumerate(("fr", "en"))}).items():
        KIT.write(f"text/{language}.json", {"schema_version": 1, "locale": language,
                                            "entries": words})
    KIT.write("game.json", manifest)
    for board in made:
        print(f"{board.world}-{board.number}: {board.par} taps, {board.solution.explored} choices")


if __name__ == "__main__":
    main()
