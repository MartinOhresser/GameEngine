"""What games/ilot shows over the world: what is carried, what was just gained, what is asked, what can be used, the
page of the notebook, what the castaway thinks and what is said. The look is that of tools/gamekit/hud.py; the steps and the
actions come from story.py. While the player is held still (a talk, the night, the last scene) only words stay."""

import os

import bag
import beginning
import book
import ending
import hands
import needs as hunger
import settle
import sketches
import stores
import story
import words_home
import words_needs
from gamekit import Kit, Theme, icons
from gamekit.hud import NUMBER, Hud
from kit import bind, entity, on, on_screen, press, rect, shown_while, tag, text, toggle, track, while_on


class words:
    """What is said of the whole age (words_home.py), as far as the game goes."""

    SPEAKERS, FACES = words_home.SPEAKERS, words_home.FACES
    TALKS = words_home.TALKS | words_needs.TALKS
    THOUGHTS = words_home.THOUGHTS
    CHATTER = words_home.CHATTER
    # (the talk of the house waits until all three are before it)
    MEETINGS = {("house_talks" if talk == "house" else action): talk for action, talk in words_home.MEETINGS.items()} | {
        "talk_basile_house": "basile_house", "talk_basile_waves": "basile_waves",
        "talk_salvage": "maelle_salvage", "talk_planks": "maelle_cabin_two", "talk_rainwater": "maelle_rainwater",
        "talk_dryer": "maelle_dryer", "talk_any": "maelle_settle", "asks_task": "tasks_ask"}
    GOALS = {step: [line for line in lines if step != "settle" or line[0] in settle.WORKS]
             for step, lines in words_home.GOALS.items() if step in story.NAMES}
    # Under those of the step: what the pile still lacks, for who stands by it, and the fire in the storm.
    ASIDE = {"week": [(kind, f"week_{kind}", stores.BROUGHT, many) for kind, _, _, many in words_home.GOALS["week"]],
             "storm": words_home.GOALS["storm"]}
    # Said here until words_home.py says it better: those it has come after, and win.
    MEANWHILE = {key: said for key, said in (ending.WORDS | beginning.WORDS | hands.WORDS | stores.WORDS | book.WORDS).items() if key not in words_home.WORDS["fr"]}
    # The names of things, as they are said when one picks them up: "+{value}  Bois".
    THINGS = {key[5:]: [words_home.WORDS[language][key].split("  ")[1] for language in ("fr", "en")]
              for key in words_home.WORDS["fr"] if key.startswith("gain.")}


GOLD = 0xFFD88A
ASKED, ASIDE = 200, 430             # pixels from the top, on the left: under what was just gained, under the goals of "settle"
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
    "rod": ("La canne", "The rod", "take_rod"), "book": ("Le carnet", "The notebook", "open_book"), "bag": ("Le sac", "The bag", "bag"),
    "turn": ("Tourner le plan", "Turn the plan", "turn_plan"), "eat": ("Manger, boire", "Eat, drink", "consume"),
}

kit = Kit(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."), Theme(
    font="font", text=(244, 239, 230), title_colour=(255, 236, 205), accent=(255, 207, 122), style="mark", align="left",
    title_size=118, heading_size=58, text_size=30, title_spacing=6, title_at=(0.189, 0.27), menu_at=(0.2, 0.55),
    button=(320, 52), button_gap=8, shade=(10, 14, 22, 150), panel=(24, 32, 42, 190), panel_edge=(255, 255, 255, 40),
    fade=30, fade_colour=(6, 9, 14)), options=(
        "display_mode", "display_size", "vsync", "interface_size", "mouse_speed", "volume_master", "volume_effects",
        "language"), controls=[(f"options.controls.{name}", *control) for name, (_, _, *control) in CONTROLS.items()])
FACES = os.path.join(kit.directory, "models", "portraits", "maelle_{}.png")
hud = Hud(kit, STORES.values(), sketches=sketches.SKETCHES, faces={name: FACES.format(file) for name, file in words.FACES.items()})

# step: (what is counted, on what, how many) or a line that is only said
GOALS = {
    "fire": [("logs", "logs", NUMBER, 2), ("spark", "ember", AMOUNT, 1)],
    "fish": [("fish", "fish", AMOUNT, 2), ("cook", "cooked", NUMBER, 2)],
    "water": [*words.GOALS["water"][:-1], ("wood", "wood", AMOUNT, 1), words.GOALS["water"][-1]],
    **beginning.GOALS,
    **{step: rows for step, rows in words.GOALS.items() if step not in ("water", *beginning.GOALS)},
}


# Their pictures are not known yet, or look like another: the word stays.
NAMED = {"goal.fish.fish", "goal.week.dried"}
PICTURED = {**dict.fromkeys(("logs", "storm_logs"), "wood"), "boat_planks": "plank"}    # counts of


def said(number, language):
    """Every text of one language: what a thing is made of is told by its name and how many."""
    made = {key: pair[number] for key, pair in words.MEANWHILE.items()}
    for step, rows in GOALS.items():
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
    for key in {f"goal.{step}.{name}" for step, rows in (GOALS | words.ASIDE).items() for name, *_ in rows} - NAMED:
        name, colon, count = made.get(key, "").partition(":")
        if colon and name.strip().lower().rstrip("s") in names:
            made[key] = count.strip()
    made |= {f"options.controls.{name}": line[number] for name, line in CONTROLS.items()}
    # The prompt says the key the player chose.
    return {**made, **bag.words(language), **words_needs.WORDS[language], "hud.key.use": "{key:use}"}


def goals():
    """What is asked, each thing it takes with its picture and how many there are of it."""
    def line(step, name, counted):
        if not counted:
            return f"goal.{step}.{name}"
        kind = PICTURED.get(counted[0], counted[0].removeprefix("week_"))
        return (f"goal.{step}.{name}", *counted, *([STORES[kind]] if kind in STORES else []))

    def panels(steps, toggles, titles, **where):
        return hud.goals({toggles.format(step): (titles.format(step), [line(step, name, counted) for name, *counted in rows])
                          for step, rows in steps.items()}, **where)

    made = panels(GOALS, "step_{}", "goal.{}", top=ASKED) + panels(words.ASIDE, "step_{}", "goal.{}", top=ASIDE)
    for one in made:        # on the left: the other corner is that of the recipe that is followed
        if one["components"].get("transform2d.Anchor", {}).get("anchor_x") == 1:
            one["components"]["transform2d.Anchor"].update(anchor_x=0, offset_x=hud.look.edge_gap)
            one["components"]["ui.Stack"]["pivot_x"] = 0
    return made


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
LEARNT = {"empty": "got_book", "axe": "felled", "rod": "caught", "line_out": "caught", "plan": "placed", "boat": "in_rhythm", "mallet": "stage_done"}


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
        *great("axe_made", "axe_made"), *great("rod_made", "rod_made"), *great("mallet_made", "mallet_made"), *great("got_book", "got_book"),
        *small("learnt", "book_learnt"), *small("no_mallet", "no_mallet"), *small("site_waits", "site_waits"), *great("lit", "lights"),
        *great("shelter_built", "shelter_built"), *great("built", "cabin_built"), *great("fed_up", "well_fed"),
        *small("too_big", "too_big"), *small("big_rock", "too_heavy"), *small("too_thin", "too_thin"), *small("fish_ready", "fish_ready"), *great("boat_built", "boat_built"),
        *small("deep", "too_deep"), *great("rescued", "home_told"), *ashore(),
        *great("cabin_two_built", "cabin_two_built"), *great("keel", "keel_reached"),
        *great("boiled", "boiled"), *great("rainwater_built", "rainwater_built"), *great("dryer_built", "dryer_built"),
        *great("house_built", "house_built"), *small("cracked", "cracked"), *great("storm", "storm_comes"), *great("week", "week_ready"),
        *helps(), *beginning.screen(hud),
        # Said large for a moment, then small in a corner until it is opened.
        *hud.news("help.book", "calls_book", size=26, seconds=4, at=(0.5, 0.62)),
        entity("help_book", on_screen(0, 1, 40, -112), hud.text("help.book", 17, hud.look.gold, (0, 0.5)),
               hud.frame("pill", (16, 6), layer=hud.look.layer - 1),
               hud.when("book_calls", ON)),
        # The bag too, with the first tool that goes in it, unless it was already found.
        entity("bag_known", tag("bag_known"), toggle("bag")), entity(None, press("axe_made", "has_tool", 200)),
        entity(None, press("has_tool", "calls_bag"), while_on("bag_known", True)),
        entity("bag_calls", tag("bag_calls"), toggle("calls_bag", "bag")),
        entity("help_bag", on_screen(0, 1, 40, -148), hud.text("help.bag", 17, hud.look.gold, (0, 0.5)),
               hud.frame("pill", (16, 6), layer=hud.look.layer - 1),
               hud.when("bag_calls", ON)),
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


def not_over_the_bag(entities):
    """Words are drawn over every panel, and the game goes on while the bag is open: what is said large waits outside it."""
    for one in entities:
        if "tween2d.Track" in one["components"] and "text2d.Text" in one["components"]:
            one["components"].update(shown_while("bag", True))
    return entities


def away():
    """What puts it all away: a pause, the notebook open, and the moments the player is held still."""
    return [entity("hud_away", tag("hud_away"), toggle("hud_off", "resume", action="pause", on=True, while_paused=True)),
            entity(None, press("hold_still", "hud_off")), entity(None, press("let_go", "resume"))]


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
        *[entity(None, press(f"begin_{step}", "save_game", 30)) for step in GOALS],
        # What is made, and what happens, whatever is asked by then.
        *[entity(None, press(done, "save_game", 30)) for done in (
            "got_book", "axe_made", "mallet_made", "rod_made", "shelter_built", "cabin_built", "boat_built", "sees_sign", "all_settled", "welcomed", "age_ends", "wreck_is_told", "load_3", "load_6", "keel_reached", "cabin_two_built", "rainwater_built", "dryer_built",
            "storm_over", "tells_task", "week_half", "week_ready", "beacon_built", "house_placed", "first_wall", "house_half")],
        entity(None, press("morning_comes", "save_game", 30), while_on("held_still", True))]


def everything():
    return hud.put_away([
        *hud.device(), *hud.aim(), *not_over_the_bag(hunger.screen(hud)),
        *hud.gains({**{kind: (picture, f"gain.{kind}") for kind, picture in STORES.items()}, **bag.GAINS}, dx=hud.look.edge_gap, dy=hud.look.edge_gap),
        *goals(), *works(), *not_over_the_bag(news())]) + [
        *away(), *thoughts(), *talk(), *curtain(), *book.screen(kit, hud), *paused(), *kit.save_sign(),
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
