"""What games/ilot shows over the world: what is carried, what was just gained, what is asked, what can be used, the
page of the notebook, what the castaway thinks and what is said. The look is that of tools/gamekit/hud.py; the steps and the
actions come from story.py. While the player is held still (a talk, the night, the last scene) only words stay."""

import os

import beginning
import ending
import hands
import needs as hunger
import settle
import stores
import story
import words_home
import words_needs
from gamekit import Kit, Theme, icons
from gamekit.hud import NUMBER, Hud
from kit import bind, entity, on, on_screen, press, rect, tag, text, toggle, track, while_on


class words:
    """What is said of the whole age (words_home.py), as far as the game goes."""

    SPEAKERS, FACES = words_home.SPEAKERS, words_home.FACES
    TALKS = {**words_home.TALKS, "think_dusk": ([(None, "think.dusk.1")], [])}
    THOUGHTS = {"evening_nears": "think_dusk"} | words_home.THOUGHTS
    TALKS = TALKS | words_needs.TALKS
    CHATTER = words_home.CHATTER
    LOST = {step: rows for step, rows in words_home.LOST.items() if step in story.NAMES}
    # (the talk of the house waits until all three are before it)
    MEETINGS = {("house_talks" if talk == "house" else action): talk for action, talk in words_home.MEETINGS.items()} | {
        "talk_basile_house": "basile_house", "talk_basile_waves": "basile_waves",
        "talk_salvage": "maelle_salvage", "talk_planks": "maelle_cabin_two", "talk_rainwater": "maelle_rainwater",
        "talk_dryer": "maelle_dryer", "talk_any": "maelle_settle", "asks_task": "tasks_ask"}
    GOALS = {step: [line for line in lines if step != "settle" or line[0] in settle.WORKS]
             for step, lines in words_home.GOALS.items() if step in story.NAMES}
    # What the house takes is counted with what is in its walls already.
    # (That it is built is asked of the house: the hands know how far any building site is, once near it.)
    GOALS["house"] = [(name, f"house_{name}", NUMBER, many) if name in ending.HOUSE else (name, "has_house", "toggle.Toggle.on", many)
                      for name, _, _, many in words_home.GOALS["house"]]
    # Under those of the step: what the pile still lacks, for who stands by it, and the fire in the storm.
    ASIDE = {"week": [(kind, f"week_{kind}", stores.BROUGHT, many) for kind, _, _, many in words_home.GOALS["week"]],
             "storm": words_home.GOALS["storm"]}
    # Said here until words_home.py says it better: those it has come after, and win.
    MEANWHILE = {key: said for key, said in (ending.WORDS | beginning.WORDS | hands.WORDS | stores.WORDS).items() if key not in words_home.WORDS["fr"]}
    # The names of things, as they are said when one picks them up: "+{value}  Bois".
    THINGS = {key[5:]: [words_home.WORDS[language][key].split("  ")[1] for language in ("fr", "en")]
              for key in words_home.WORDS["fr"] if key.startswith("gain.")}


GOLD = 0xFFD88A
LOST_AFTER = 120 * 60               # ticks
ASIDE = 330                         # pixels from the top: under the goals of "settle"
icons.ICONS["water"] = [
    ([(50, 8), (74, 44), (80, 66), (68, 86), (50, 93), (32, 86), (20, 66), (26, 44)], 0x4FA3D8),
    ([(50, 8), (26, 44), (20, 66), (32, 86), (50, 60)], 0x86CBEE), ([(50, 93), (68, 86), (80, 66), (50, 60)], 0x2F7DB4)]
icons.ICONS["canvas"] = [
    ([(14, 30), (74, 18), (88, 34), (86, 78), (26, 88), (14, 74)], 0xE9DFC4), ([(14, 30), (74, 18), (88, 34), (28, 46)], 0xF8F1DD),
    ([(28, 46), (26, 88), (14, 74), (14, 30)], 0xC9BC98), ([(50, 42), (58, 40), (56, 83), (48, 84)], 0xB08A58)]
icons.ICONS["dried"] = [
    *icons.line([(50, 4), (50, 24)], 5, 0xC39C66), ([(50, 22), (68, 46), (62, 70), (50, 76), (38, 70), (32, 46)], 0xC98A4E),
    ([(50, 22), (32, 46), (38, 70), (50, 76)], 0xE3AE70), ([(50, 74), (72, 96), (50, 90), (28, 96)], 0xA66A38),
    *icons.line([(40, 44), (60, 44)], 3, 0x8A5630), *icons.line([(41, 56), (59, 56)], 3, 0x8A5630)]


def pen(*lines, width=2.4):
    return [shape for points in lines for shape in icons.line(points, width, 0x5E432C)]


_HOUSE = pen([(40, 86), (40, 48), (120, 48), (120, 86)], [(30, 52), (80, 16), (130, 52)], [(70, 86), (70, 60), (90, 60), (90, 86)],
             [(18, 88), (146, 88)], [(55, 34), (105, 34)])
SKETCHES = {        # the drawings of the notebook, in a frame of 160 by 100
    "shelter": [([(36, 20), (112, 20), (138, 84), (16, 84)], 0xA9B37A), ([(44, 26), (72, 26), (62, 78), (28, 78)], 0xC2C98F)] + pen(
        [(36, 20), (112, 20), (138, 84), (16, 84), (36, 20)], [(62, 20), (54, 84)], [(88, 20), (100, 84)], [(26, 14), (122, 14)],
        [(8, 88), (148, 88)]),
    "cabin": [([(30, 52), (80, 16), (130, 52)], 0xA9B37A), ([(40, 50), (120, 50), (120, 86), (40, 86)], 0xD6B98A)] + _HOUSE,
    "beacon": [([(80, 6), (96, 34), (90, 52), (70, 52), (62, 34)], 0xE79A4C), ([(80, 24), (88, 40), (82, 52), (74, 50)], 0xF6D27A)] + pen(
        [(50, 88), (78, 40)], [(110, 88), (82, 40)], [(66, 90), (84, 42)], [(94, 90), (76, 42)], [(56, 78), (104, 78)],
        [(24, 92), (138, 91)], width=3),
    "cabin_two": [([(30, 52), (80, 16), (130, 52)], 0xB98F5C), ([(40, 50), (120, 50), (120, 86), (40, 86)], 0xE2CDA6)] + _HOUSE + pen(
        [(42, 58), (68, 58)], [(42, 68), (68, 68)], [(42, 77), (68, 77)], [(92, 58), (118, 58)], [(92, 68), (118, 68)], [(92, 77), (118, 77)], width=1.4),
    "rainwater": [([(34, 26), (126, 26), (90, 58), (70, 58)], 0xF1E8D0), ([(66, 62), (94, 62), (92, 88), (68, 88)], 0xB98F5C)] + pen(
        [(34, 26), (126, 26), (90, 58), (70, 58), (34, 26)], [(34, 26), (32, 88)], [(126, 26), (128, 88)],
        [(66, 62), (94, 62), (92, 88), (68, 88), (66, 62)], [(20, 90), (142, 90)]) + pen(
        [(60, 4), (57, 14)], [(80, 4), (77, 14)], [(100, 4), (97, 14)], [(70, 12), (67, 21)], [(90, 12), (87, 21)], width=1.6),
    "house": [([(26, 50), (80, 12), (134, 50)], 0xA9B37A), ([(34, 50), (126, 50), (126, 88), (34, 88)], 0xBDB3A6)] + pen(
        [(34, 88), (34, 50), (126, 50), (126, 88)], [(26, 52), (80, 12), (134, 52)], [(62, 88), (62, 62), (80, 62), (80, 88)],
        [(14, 90), (150, 90)], [(108, 30), (108, 10), (118, 10), (118, 38)]) + pen(
        [(34, 63), (56, 63)], [(86, 63), (126, 63)], [(34, 76), (56, 76)], [(86, 76), (126, 76)], [(46, 50), (46, 63)], [(98, 63), (98, 76)],
        [(112, 50), (112, 63)], [(42, 76), (42, 88)], [(116, 76), (116, 88)], [(96, 50), (96, 63)], width=1.4),
    "dryer": [shape for x in (54, 74, 94, 112) for shape in (
        ([(x, 34), (x + 7, 48), (x, 66), (x - 7, 48)], 0xC98A4E), ([(x, 64), (x + 7, 74), (x - 7, 74)], 0xA66A38))] + pen(
        [(30, 88), (42, 26), (54, 88)], [(108, 88), (120, 26), (132, 88)], [(34, 30), (128, 30)], [(18, 90), (144, 90)]),
}
AMOUNT, ON = "reserve.Reserve.amount", "toggle.Toggle.on"
LACKING = "build3d.Shortage.lacking"
STORES = {kind: kind for kind in ("wood", "stone", "leaf", "plank", "rope", "canvas", "fish", "dried", "coconut", "water", "shell")}

# The keys the player may change, on their page of the options (a pad keeps its buttons): what the line says, in each
# language, the control it gives a key to, and True for the negative side of its axis.
CONTROLS = {
    "forward": ("Avancer", "Walk forward", "move_y", True), "back": ("Reculer", "Walk back", "move_y"),
    "left": ("Aller à gauche", "Step left", "move_x", True), "right": ("Aller à droite", "Step right", "move_x"),
    "run": ("Courir", "Run", "run"), "jump": ("Sauter", "Jump", "jump"), "use": ("Agir", "Use", "use"),
    "strike": ("Frapper, poser", "Strike, place", "act"), "leave": ("Rentrer, débarquer", "Reel in, go ashore", "home"),
    "tool": ("Outil suivant", "Next tool", "next_tool"), "axe": ("La hachette", "The hatchet", "take_axe"),
    "rod": ("La canne", "The rod", "take_rod"), "book": ("Le carnet", "The notebook", "plan"),
    "turn": ("Tourner le plan", "Turn the plan", "turn_plan"), "eat": ("Manger, boire", "Eat, drink", "consume"),
    "page_back": ("Page précédente", "Page back", "last_page"), "page_on": ("Page suivante", "Next page", "next_page"),
}

kit = Kit(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."), Theme(
    font="font", text=(244, 239, 230), title_colour=(255, 236, 205), accent=(255, 207, 122), style="mark", align="left",
    title_size=118, heading_size=58, text_size=30, title_spacing=6, title_at=(0.189, 0.27), menu_at=(0.2, 0.55),
    button=(320, 52), button_gap=8, shade=(10, 14, 22, 150), panel=(24, 32, 42, 190), panel_edge=(255, 255, 255, 40),
    fade=30, fade_colour=(6, 9, 14)), options=(
        "display_mode", "display_size", "vsync", "interface_size", "mouse_speed", "volume_master", "volume_effects",
        "language"), controls=[(f"options.controls.{name}", *control) for name, (_, _, *control) in CONTROLS.items()])
FACES = os.path.join(kit.directory, "models", "portraits", "maelle_{}.png")
hud = Hud(kit, STORES.values(), sketches=SKETCHES, faces={name: FACES.format(file) for name, file in words.FACES.items()})

# step: (what is counted, on what, how many) or a line that is only said
GOALS = {
    "wake": [("wood", "wood", AMOUNT, 3), ("stone", "stone", AMOUNT, 2)],
    "axe": [("wood", "wood", AMOUNT, 1), ("stone", "stone", AMOUNT, 2), ("knap", "knapped_axe", NUMBER, 3)],
    "fire": [("logs", "logs", NUMBER, 2), ("spark", "ember", AMOUNT, 1)],
    "rod": [("wood", "wood", AMOUNT, 1), ("rope", "rope", AMOUNT, 1), ("tie", "knapped_rod", NUMBER, 3)],
    "fish": [("fish", "fish", AMOUNT, 2), ("cook", "cooked", NUMBER, 2), ("eat", "eaten", NUMBER, 2)],
    "shelter": [("fell", "shelter_ready", ON, 1), *words.GOALS["shelter"]],
    "water": [*words.GOALS["water"][:-1], ("wood", "wood", AMOUNT, 1), words.GOALS["water"][-1]],
    "wood": [("fell", "cabin_ready", ON, 1), ("cabin_wood", "wood", AMOUNT, 10), ("leaf", "leaf", AMOUNT, 4)],
    "cabin": [("place", "cabin_sited", ON, 1), ("build", "has_cabin", ON, 1)],
    "night": [("night_logs", "night_logs", NUMBER, 2), ("sleep",)],
    **beginning.GOALS,
    **{step: rows for step, rows in words.GOALS.items() if step not in ("shelter", "water", *beginning.GOALS)},
}


# What it takes, for what has no step of its own: said from the day it is wished for until it is placed.
RECIPES = {work: [(kind, kind, AMOUNT, many) for kind, many in takes.items()] for work, takes in settle.TAKES.items()}
# Their pictures are not known yet, or look like another: the word stays.
NAMED = {"goal.fish.fish", "goal.shelter.leaf", "goal.rainwater.canvas", "goal.week.dried"}
PICTURED = {**dict.fromkeys(("logs", "camp_logs", "night_logs", "storm_logs"), "wood"), "boat_planks": "plank"}    # counts of


def said(number, language):
    """Every text of one language: what a thing is made of is told by its name and how many."""
    made = {key: pair[number] for key, pair in words.MEANWHILE.items()}
    for step, rows in (GOALS | RECIPES).items():
        for name, *counted in rows:
            if counted and counted[0] in words.THINGS and f"goal.{step}.{name}" not in made:
                made[f"goal.{step}.{name}"] = f"{words.THINGS[counted[0]][number]} : {{value}} / {counted[2]}".replace(
                    " :", ":" if language == "en" else " :")
    made |= {f"lacks.{kind}": "{value}" for kind in BUILT_OF}      # beside its picture
    # What is counted here says how many: a text that does not is an older one.
    counted = {f"goal.{step}.{name}" for step, rows in GOALS.items() for name, *what in rows if what and what[2] > 1}
    better = {key: text for key, text in words_home.WORDS[language].items()
              if key not in made or key not in counted or "{value}" in text}
    # A line that only names what its picture shows is that picture and how many.
    names = {pair[number].lower().rstrip("s") for pair in words.THINGS.values()}
    made |= better
    for key in {f"goal.{step}.{name}" for step, rows in (GOALS | RECIPES | words.ASIDE).items() for name, *_ in rows} - NAMED:
        name, colon, count = made.get(key, "").partition(":")
        if colon and name.strip().lower().rstrip("s") in names:
            made[key] = count.strip()
    made |= {f"options.controls.{name}": line[number] for name, line in CONTROLS.items()}
    # The prompt says the key the player chose.
    return {**made, **words_needs.WORDS[language], "hud.key.use": "{key:use}"}


def goals():
    """What is asked, each thing it takes with its picture and how many there are of it."""
    def line(step, name, counted):
        if not counted:
            return f"goal.{step}.{name}"
        kind = PICTURED.get(counted[0], counted[0].removeprefix("week_").removeprefix("house_"))
        return (f"goal.{step}.{name}", *counted, *([STORES[kind]] if kind in STORES else []))

    def panels(steps, toggles, titles, **where):
        return hud.goals({toggles.format(step): (titles.format(step), [line(step, name, counted) for name, *counted in rows])
                          for step, rows in steps.items()}, **where)

    top = hud.look.edge_gap     # nothing is over them: the hour is read in the sky
    return panels(GOALS, "step_{}", "goal.{}", top=top) + panels(RECIPES, "wants_{}", "plan.{}", top=ASIDE) + panels(
        {"week": words.ASIDE["week"]}, "step_{}", "goal.{}", top=ASIDE + 180) + panels(
        {"storm": words.ASIDE["storm"]}, "step_{}", "goal.{}", top=ASIDE + 180)


def works():
    """What is being built: what is still to be fetched for it, thing by thing, or that it is time to strike, and how far
    it is."""
    on = ("scout", "build3d.Bringer.share", 0, 0.9999)      # what stands before the player is not built yet
    site = hud.when("scout", "build3d.Bringer.site", high=1e30, also=on)      # (a link)
    trough, bar, _ = hud.gauge("hud.strike", "scout", "build3d.Bringer.share", at=(0.5, 0.5), dy=112, when=site)
    pill = lambda: hud.frame("pill", (16, 6), layer=hud.look.layer - 1)  # pale sand is often behind these words
    strike = kit.place("site_strike", (0.5, 0.5), 0, 82, {
        **hud.text("hud.strike", hud.look.small, pivot=(0.5, 0.5), alpha=0),
        **pill(), **bind("build3d.Bringer.site", "text2d.Text.alpha", "scout", out_high=255),
        **hud.when("lack_all", "build3d.Shortage.lacking_now", 0, 0.5, on)})
    lacks = lambda kind: hud.when(f"lack_{kind}", LACKING, 0.5, also=on)
    row, back = hud.stack("site_lacks", (0.5, 0.5), 0, 150, (0.5, 0.5), {**hud.frame("pill", (16, 8), height=44), **lacks("all")}, gap=16)
    made = [back, hud.item(row, 0, hud.text("hud.lacks", hud.look.line), lacks("all"))]
    for order, (kind, picture) in enumerate(STORES.items(), 1):
        if kind not in BUILT_OF:
            continue
        inner, one = hud.inner(row, order, lacks(kind), gap=6)
        made += [one, hud.item(inner, 0, hud.sprite(picture, hud.look.icon), lacks(kind)),
                 hud.item(inner, 1, hud.text(f"lacks.{kind}", hud.look.line, GOLD_INK), lacks(kind),
                          bind(LACKING, "text2d.Text.value", f"lack_{kind}", copy=True, step=1))]
    counts = [entity(f"lack_{kind}", tag(f"lack_{kind}"), {"build3d.Shortage": {
        "from": "scout", **({"kind": kind} if kind != "all" else {})}}) for kind in ("all", *BUILT_OF)]
    return [*counts, trough, bar, *made, strike, *[
        entity(f"why_{reason}", on_screen(0.5, 0.4), text(f"why.{reason}", 26, 0xFFBEAC), pill(), {
            "transform2d.Hidden": {}, "build3d.Ghost": {"why": i + 1}})
        for i, reason in enumerate(("ground", "uneven", "room", "neighbour", "near", "left"))]]


BUILT_OF = ("stone", "wood", "leaf", "plank", "rope", "canvas")
GOLD_INK = (255, 216, 138)


def notebook():
    """The page of what is chosen, while the notebook is open: its drawing and what it takes."""
    wood, leaf = (lambda many, kind=kind: {kind: (kind, many)} for kind in ("wood", "leaf"))
    takes = {"shelter": wood(4) | leaf(6), "cabin": wood(10) | leaf(4), "beacon": wood(ending.BEACON_WOOD), "house": {kind: (kind, many) for kind, many in ending.HOUSE.items()},
             **{work: {kind: (kind, many) for kind, many in made.items()} for work, made in settle.TAKES.items()}}
    # Above the notebook in the hand, that shows the same drawing: neither hides the other.
    made = hud.notebook([(name, f"plan.{name}", None, needs) for name, needs in takes.items()], page="no_page",
                        at=(0, 0.31), width=280, height=272)
    for one in made:    # each is told by its own plan, not by a number
        shown = one["components"].get("bind.ShownWhen", {})
        if shown.get("from") == "no_page":
            shown.update({"from": f"plan_{list(takes)[shown['min']]}", "source": "build3d.Plan.shown", "min": 1, "max": 1})
    return made + [entity("notebook_open", tag("notebook"), {"toggle.Toggle": {}},
                          bind("build3d.Builder.plan", "toggle.Toggle.on", "planner"))]


# ------------------------------------------------------------------------------------- what is said
def thoughts():
    """What goes through the castaway's head, once each, while the game goes on; silent as soon as someone speaks."""
    return [
        *hud.thoughts(), *hud.lines(words.TALKS),
        *[entity(f"starts_{thought}", {"dialogue.Start": {"action": action, "talk": thought, "on": "thoughts",
                                                          "once": True, "busy": 2}})
          for action, thought in words.THOUGHTS.items()],
        *[entity(f"starts_{said}", {"dialogue.Start": {"action": action, "talk": said, "on": "thoughts", "busy": 1}})
          for action, said in words_home.RETURNS.items()],
        # At the same step for two minutes, and nothing being said: the first of its rows that is still to be done.
        *[one for step, rows in words.LOST.items() for one in (
            entity(None, press("wakes" if step == "wake" else f"begin_{step}", f"lost_{step}", LOST_AFTER)),
            entity(None, press(f"lost_{step}", f"lost_{step}", LOST_AFTER), while_on(f"step_{step}")),
            *[entity(f"starts_{said}", while_on(f"step_{step}", False, "held_still", True), {
                "dialogue.Start": {"action": f"lost_{step}", "talk": said, "on": "thoughts", "priority": len(rows) - i},
                **({"dialogue.Condition": {"source": flag.removeprefix("not "), "field": ON, **dict.fromkeys(
                    ("min", "max"), int(flag.startswith("not ")))}} if flag else {})})
              for i, (flag, said) in enumerate(rows)])],
        *hunger.said(words_needs),
        # What is said while one rows home: each waits for the one before.
        *[entity(f"starts_{said}", {"dialogue.Start": {"action": action, "talk": said, "on": "thoughts", "once": True,
                                                       "busy": 1}}) for action, said in words.CHATTER.items()],
        entity("hush", {"dialogue.Line": {"talk": "hush", "text": "hud.space", "hold": 0.02}}),
        *[entity(f"hush_{said}", {"dialogue.Start": {"action": action, "talk": "hush", "on": "thoughts", "busy": 2}})
          for action, said in words.MEETINGS.items()],
    ]


def talk():
    """Maelle: at the pace of the player, who chooses what to ask her."""
    return [*hud.talk(advance="talk_on", opened="hold_still", closed="talked", speed=42), *hud.speakers(words.SPEAKERS),
            *hud.leans_in(hands.FOV, 46, "talk", "talked"),
            *[entity(f"starts_{said}", {"dialogue.Start": {"action": action, "talk": said, "on": "talk"}})
              for action, said in words.MEETINGS.items()]]


# What the hands do for the first time: from then on, how to do it is no longer said.
LEARNT = {"empty": "done_wake", "axe": "felled", "rod": "caught", "line_out": "caught", "plan": "placed", "boat": "in_rhythm", "mallet": "stage_done"}


def helps():
    """How to use what is in the hands, until it has been done."""
    made = []
    for number, (phase, learnt) in enumerate(LEARNT.items()):
        made += [entity(f"help_{phase}", tag(f"help_{phase}"), on_screen(0.5, 1, 0, -24),
                        hud.text(f"help.{phase}", 17, (236, 240, 242), (0.5, 0.5)),
                        hud.frame("pill", (16, 6), layer=hud.look.layer - 1),
                        hud.when("hands", "phase.Phase.current", number, number)),
                 entity(None, on(learnt, f"help_{phase}", "bind.ShownWhen.max", -1))]
    return made


def ashore():
    """The way out of the boat, said only near the shore and where there is ground to step on."""
    seen = lambda: hud.when("may_step", ON)
    stack, pill = hud.stack("ashore", (0.5, 1), 0, -66, (0.5, 0.5), {**hud.frame("pill", (12, 8), height=46), **seen()}, gap=12)
    return [pill, *hud.key(stack, 0, "key.leave", "key.leave_pad", also=("may_step", ON, 1, 1)),
            hud.item(stack, 1, hud.text("do.ashore", hud.look.prompt), seen())]


def news():
    great = lambda name, action: hud.news(f"say.{name}", action)
    # Why something is not done, long enough to be read.
    small = lambda name, action: hud.news(f"say.{name}", action, size=27, seconds=2.4, at=(0.5, 0.36),
                                          colour=(236, 232, 222))
    return [
        entity("say_bite", on_screen(0.5, 0.36), text("say.bite", 42, 0xFFECAA, 0),
               bind("reaction.Cue.open", "text2d.Text.alpha", "catcher", high=0.02, out_high=255)),
        *small("tough", "glanced"), *small("lacking", "lacking"), *small("task_given", "tells_task"), *small("no_wood", "no_wood"),
        *small("nothing_left", "nothing_left"), *small("nothing_to_store", "nothing_to_store"),
        *small("snapped", "snapped"), *small("escaped", "escaped"), *small("scared", "scared"), *small("dry", "dry"),
        *small("no_pot", "no_pot"), *small("quenched", "drinks"), *small("dryer_full", "rack_is_full"),
        *small("her_ship", "not_yet"), *small("wreck_solid", "wreck_solid"), *small("raw", "raw"), *small("salty", "salty"),
        *great("axe_made", "axe_made"), *great("rod_made", "rod_made"), *great("lit", "lights"),
        *great("shelter_built", "shelter_built"), *great("built", "cabin_built"), *great("fed_up", "well_fed"),
        *small("too_big", "too_big"), *small("big_rock", "too_heavy"), *small("too_thin", "too_thin"), *small("fish_ready", "fish_ready"), *great("boat_built", "boat_built"),
        *small("deep", "too_deep"), *great("rescued", "done_home"), *ashore(),
        *great("cabin_two_built", "cabin_two_built"), *great("keel", "keel_reached"),
        *great("boiled", "boiled"), *great("rainwater_built", "rainwater_built"), *great("dryer_built", "dryer_built"),
        *great("house_built", "house_built"), *small("cracked", "cracked"), *great("storm", "storm_comes"), *great("week", "week_ready"),
        *helps(), *beginning.screen(hud),
        # Said large for a moment, then small in a corner until something is placed.
        *hud.news("help.book", "calls_book", size=26, seconds=4, at=(0.5, 0.62)),
        entity("help_book", on_screen(0, 1, 40, -24), hud.text("help.book", 17, hud.look.gold, (0, 0.5)),
               hud.frame("pill", (16, 6), layer=hud.look.layer - 1),
               hud.when("book_calls", ON, also=("hands", "phase.Phase.current", 0, 2))),
    ]


def curtain():
    """The dark the scenes begin and end in, and the titles."""
    titles = [
        entity("subtitle", tag("subtitle"), on_screen(0.5, 0.42), text("title.age", 44, 0xFFF4DC, 0)),
        entity(None, track("subtitle", "text2d.Text.alpha", None, [(0, 0), (90, 0), (160, 255), (260, 255), (340, 0)])),
    ]
    return [
        # (it falls and rises as often as it takes: a Track plays only once)
        entity("dark", tag("dark"), on_screen(0.5, 0.5), rect(6000, 4000, 0x000000, 255), {
            "tween2d.Settle": {"field": "debug_draw.Rect.alpha", "toward": 0, "rate": 0.05}}),
        entity(None, on("go_dark", "dark", "tween2d.Settle.toward", 255)), entity(None, on("go_dark", "dark", "tween2d.Settle.rate", 0.1)),
        entity(None, on("go_light", "dark", "tween2d.Settle.toward", 0)), entity(None, on("go_light", "dark", "tween2d.Settle.rate", 0.05)),
        # Getting up: the sky first, then the beach.
        entity(None, track("walker", "fps3d.Look.pitch", None, [(0, 38), (70, 38), (230, -5)])),
        *titles,
    ]


def away():
    """What puts it all away: a pause, and the moments the player is held still."""
    return [entity("hud_away", tag("hud_away"), toggle("hold_still", "resume", action="pause", on=True, while_paused=True)),
            entity(None, press("let_go", "resume"))]


def paused():
    """The pause of the kit; to go back to the title is to save first, and to leave once it is written."""
    made = kit.pause(touch=False)
    # An action of its own: the end of the chapter leaves on to_title too, and a play saved while it does would
    # leave again as soon as it is taken up.
    for one in made:
        parts = one["components"]
        for part in ("ui.Button", "sound.Sound"):
            if parts.get(part, {}).get("action") == "to_title":
                parts[part]["action"] = "leave"
        if one["name"] == "pause_to_title_way":
            parts["scene_switch.GoToScene"]["action"] = "left"
    return made + [
        # What was saved behind the menu is taken up without it, and the picture lights up.
        entity("saves_and_leaves", {"saved_game.Save": {
            "action": "leave", "saved": "left", "failed": "left", "taken_up": "resume"}}),
        entity("saves", {"saved_game.Save": {
            "action": "save_game", "saved": "game_saved", "failed": "save_failed", "taken_up": "go_light"}}),
        *[entity(None, press(f"begin_{step}", "save_game", 30)) for step in GOALS if step != "wake"],
        # Settling in is long: each thing done there is kept.
        *[entity(None, press(done, "save_game", 30)) for done in (
            "wreck_is_told", "load_3", "load_6", "keel_reached", "cabin_two_built", "rainwater_built", "dryer_built",
            "storm_over", "tells_task", "week_half", "week_ready", "beacon_built", "house_placed", "first_wall", "house_half")],
        entity(None, press("morning_comes", "save_game", 30), while_on("held_still", True))]


def everything():
    return hud.put_away([
        *hud.device(), *hud.aim(), *hud.stores(STORES), *hunger.screen(hud),
        *hud.gains({kind: (picture, f"gain.{kind}") for kind, picture in STORES.items()}),
        *goals(), *works(), *notebook(), *news()]) + [
        *away(), *thoughts(), *talk(), *curtain(), *paused(), *kit.save_sign(),
        kit.drives("mouse_speed", "walker", "fps3d.Look.sensitivity", 0.12),
        *kit.chapter_end("title_end", "title.end", "title.end.words", delay=20)]


def title(scene):
    # Dark behind the words, in three steps so that no edge shows.
    dark = [kit.place(f"title_dark_{step}", (0.16, 0.64), 0, 0, {
        **hud.text("hud.space", 20, pivot=(0.5, 0.5)), **kit.on_title(),
        **hud.frame("veil", (0, 0), width=300 + 130 * step, height=260 + 90 * step, layer=1, alpha=120)})
        for step in range(3)]
    return [*dark, *kit.title(scene, name="title.game", saved=True), entity("saved_game", {"saved_game.Load": {
        "action": "load_game", "found": "save_found", "unreadable": "save_unreadable", "older": "save_older", "newer": "save_newer"}})]


def bindings(own):
    """Those of the game, with those the menus and the screen need."""
    return kit.bindings({**own, **Hud.BINDINGS, "talk_on": {
        "key:e": 1, "key:space": 1, "key:return": 1, "mouse:left": 1, "pad:south": 1, "pad:west": 1}})


def finish(manifest, entities):
    """The pictures, and what the manifest needs: modules, lists, atlases."""
    made = kit.merge(manifest, entities)
    kit.save_art()
    hud.save_art()
    return made


def texts():
    return kit.texts({language: {**Hud.WORDS[language], **own} for language, own in (
        (language, said(number, language)) for number, language in enumerate(("fr", "en")))})
