"""What Profondeurs takes from the common kit (tools/gamekit): the title, the options, the pause,
the saved game it continues, and how all of them look here."""
from gamekit import Kit, Theme

from balance import UPGRADES
from camp import evening
from parts import GAME, RELICS, Scene, centred, comes_and_goes, leave, menu, button, veil

THEME = Theme(
    title_font="title", title_colour=(255, 206, 146), title_size=112, heading_size=52,
    text=(244, 232, 214), text_size=28, style="cut", radius=9,
    fill=(34, 24, 34, 225), focus_fill=(86, 50, 44, 245), edge=(150, 104, 84, 170),
    focus_edge=(255, 190, 110, 255), accent=(255, 176, 92), badge="hexagon",
    shade=(6, 4, 10, 185), panel=(24, 17, 26, 240), panel_edge=(150, 104, 84, 130),
    button=(330, 58), title_at=(0.5, 0.23), menu_at=(0.5, 0.64), fade_colour=(4, 4, 8))
SAVED = ["credits", "expeditions", "finished", "deepest", "seals", *RELICS,
         *(f"level_{name}" for name in UPGRADES)]

kit = Kit(GAME, THEME, kept=SAVED)


def give(scene, entities):
    """Entities of the kit, in a scene of the game."""
    for entity in entities:
        scene.add(entity["name"], entity["components"])


def title():
    scene = Scene("title")
    evening(scene, 60)
    give(scene, kit.title("opening", resume="base", name="end.title"))
    scene.add("subtitle", centred("title.subtitle", 0.335, 25, (214, 190, 170)), kit.on_title())
    give(scene, kit.music("camp"))
    return scene


def opening():
    """What is told before the first expedition; any button goes on."""
    scene = Scene("opening")
    evening(scene, 150)
    for number in range(3):
        scene.add(f"line_{number + 1}", centred(f"opening.{number + 1}", 0.42, 32, alpha=0),
                  comes_and_goes(40 + 260 * number, 270 if number < 2 else 100000))
    menu(scene, "result")
    button(scene, "go_on", "result", 0, "go_on", (0.5, 0.82, 0, 0), "common.continue")
    leave(scene, "go_on", "base", 30)
    give(scene, kit.music("camp"))
    veil(scene)
    return scene


def pause(scene):
    """The pause of an expedition. Giving it up loses the cargo: the camp starts afresh."""
    made = kit.pause(levels="base")
    for entity in made:
        way = entity["components"].get("scene_switch.GoToScene")
        if way:
            way["fresh"] = True
    give(scene, made)
