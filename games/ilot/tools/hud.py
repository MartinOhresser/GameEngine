"""What games/ilot shows over the world: what is carried, what was just gained, what is asked, what can be used, the
page of the notebook, what the castaway thinks and what is said. The look is that of tools/gamekit/hud.py; the steps and the
actions come from story.py. While the player is held still (a talk, the night, the last scene) only words stay."""

import os

import beginning
import book
import cook
import ending
import gestures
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
from kit import add, bind, entity, on, on_screen, press, rect, tag, text, toggle, track, watch, while_on


class words:
    """What is said of the whole age (words_home.py), as far as the game goes."""

    SPEAKERS, FACES = words_home.SPEAKERS, words_home.FACES
    TALKS = words_home.TALKS | words_needs.TALKS
    THOUGHTS = words_home.THOUGHTS
    CHATTER = words_home.CHATTER
    # (the talk of the house waits until all three are before it)
    MEETINGS = {("house_talks" if talk == "house" else action): talk for action, talk in words_home.MEETINGS.items()} | {
        "talk_basile_house": "basile_house", "talk_basile_waves": "basile_waves"}
    # Said here until words_home.py says it better: those it has come after, and win.
    MEANWHILE = {key: said for key, said in (ending.WORDS | beginning.WORDS | hands.WORDS | stores.WORDS | book.WORDS | story.WORDS | settle.WORDS | {
        "say.no_log": ("Il me faut un rondin", "I need a log")}).items() if key not in words_home.WORDS["fr"]}

GOLD = 0xFFD88A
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


# (the stone, as large as its picture may be, with a small one by it for the size)
icons.ICONS["big_stone"] = [([(1.18 * x - 12, 1.12 * y - 16) for x, y in points], colour) for points, colour in icons.ICONS["stone"]] + [
    ([(66, 96), (70, 82), (82, 76), (95, 84), (94, 96)], 0xDDE3E6), ([(82, 76), (95, 84), (94, 96), (80, 96)], 0xB4BCC1)]


AMOUNT, ON = "reserve.Reserve.amount", "toggle.Toggle.on"
NEEDED = "build3d.Shortage.needed"      # still to be brought, whatever is carried
STORES = {kind: kind for kind in ("wood", "stone", "big_stone", "leaf", "plank", "rope", "fish", "dried", "coconut", "shell", "stick")} | {
    "coconut_open": "coconut_open", "cooked": "grilled_fish", "shell_cooked": "shell_cooked"}

# The keys the player may change, on their page of the options (a pad keeps its buttons): what the line says, in each
# language, the control it gives a key to, and True for the negative side of its axis.
CONTROLS = {
    "forward": ("Avancer", "Walk forward", "move_y", True), "back": ("Reculer", "Walk back", "move_y"),
    "left": ("Aller à gauche", "Step left", "move_x", True), "right": ("Aller à droite", "Step right", "move_x"),
    "run": ("Courir", "Run", "run"), "jump": ("Sauter", "Jump", "jump"), "use": ("Agir", "Use", "use"),
    "strike": ("Utiliser l'objet tenu", "Use what is held", "act"), "leave": ("Débarquer, annuler", "Go ashore, give up", "cancel"),
    "drop": ("Jeter", "Drop", "drop_item"),
    "tool": ("Changer d'objet", "Change what is held", "next_tool"), "axe": ("La hachette", "The hatchet", "take_axe"),
    "pick": ("La pioche", "The pick", "take_pick"), "mallet": ("Le maillet", "The mallet", "take_mallet"),
    "rod": ("La canne", "The rod", "take_rod"), "saw": ("La scie", "The saw", "take_saw"), "book": ("Le carnet", "The notebook", "open_book"),
    "turn": ("Tourner le plan", "Turn the plan", "turn_plan"),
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


def said(number, language):
    """Every text of one language."""
    made = {key: pair[number] for key, pair in words.MEANWHILE.items()}
    # (what is to be done is told by the notebook and by what one looks at: no list of it is on the screen)
    made |= {key: text for key, text in words_home.WORDS[language].items() if not key.startswith("goal.")}
    made |= {f"lacks.{kind}": "{value}" for kind in BUILT_OF}      # beside its picture
    made |= {f"options.controls.{name}": line[number] for name, line in CONTROLS.items()}
    # The prompt says the key the player chose.
    return {**made, **words_needs.WORDS[language], "hud.key.use": "{key:use}", "hud.key.home": "{key:cancel}", "hud.pad.home": "B"}


def works():
    """What is being built: what is still to be brought to it, thing by thing, or that it is time to strike, and how far
    it is."""
    on = ("scout", "build3d.Bringer.share", 0, 0.9999)      # what stands before the player is not built yet
    site = hud.when("scout", "build3d.Bringer.site", high=1e30, also=on)      # (a link)
    trough, bar, _ = hud.gauge("hud.strike", "scout", "build3d.Bringer.share", at=(0.5, 0.5), dy=98, when=site)
    pill = lambda: hud.frame("pill", (16, 6), layer=hud.look.layer - 1)  # pale sand is often behind these words
    strike = kit.place("site_strike", (0.5, 0.5), 0, 68, {
        **hud.text("hud.strike", hud.look.small, pivot=(0.5, 0.5), alpha=0),
        **pill(), **bind("build3d.Bringer.site", "text2d.Text.alpha", "scout", out_high=255),
        **hud.when("scout", "build3d.Bringer.missing", 0, 0.5, on)})      # (all of this stage is there)
    lacks = lambda kind: hud.when(f"lack_{kind}", NEEDED, 0.5, also=on)
    row, back = hud.stack("site_lacks", (0.5, 0.5), 0, 136, (0.5, 0.5), {**hud.frame("pill", (16, 8), height=44), **lacks("all")}, gap=16)
    made = [back, hud.item(row, 0, hud.text("hud.site", hud.look.line), lacks("all"))]
    for order, (kind, picture) in enumerate(STORES.items(), 1):
        if kind not in BUILT_OF:
            continue
        inner, one = hud.inner(row, order, lacks(kind), gap=6)
        made += [one, hud.item(inner, 0, hud.sprite(picture, hud.look.icon), lacks(kind)),
                 hud.item(inner, 1, hud.text(f"lacks.{kind}", hud.look.line, GOLD_INK), lacks(kind),
                          bind(NEEDED, "text2d.Text.value", f"lack_{kind}", copy=True, step=1))]
    counts = [entity(f"lack_{kind}", tag(f"lack_{kind}"), {"build3d.Shortage": {
        "from": "scout", **({"kind": kind} if kind != "all" else {})}}) for kind in ("all", *BUILT_OF)]
    # A log on the workbench: how far the saw is through it.
    sawn = [entity("sawing", tag("sawing"), {"rules.Number": {}}), *hud.gauge(
        None, "sawing", NUMBER, high=story.STROKES, at=(0.5, 0.5), dy=68, when=hud.when("sawing", NUMBER, 0.5), picture="saw", size=26)]
    # What one has of it can be put down, as long as the key does nothing else.
    brings = [entity("may_bring", tag("may_bring"), {"build3d.Shortage": {"from": "carrier"}}),
              *hud.prompt("do.bring", hud.keys, "may_bring", "build3d.Shortage.held"),
              # Nothing is built yet: it can still be given up (hands.building). Under what the site asks for, above what one thinks.
              *hud.prompt("do.undo", ("hud.key.home", "hud.pad.home"), "undoes", "build3d.Bringer.site", at=(0.5, 0.5), dy=189)]
    # The last thing it asks for, put down, is said.
    ready = [entity("all_there", tag("all_there"), {"toggle.Toggle": {}}, bind(NEEDED, "toggle.Toggle.on", "lack_all", low=0.5, high=0)),
             entity(None, press("site_fed", "site_counted", 5)), entity(None, press("site_counted", "site_ready", 1), while_on("all_there", False, "site_done", True))]     # (some need no blow: they are done by then)
    return [*counts, *sawn, trough, bar, *made, strike, *brings, *ready, *[
        entity(f"why_{reason}", on_screen(0.5, 0.4), text(f"why.{reason}", 26, 0xFFBEAC), pill(), {
            "transform2d.Hidden": {}, "build3d.Ghost": {"why": i + 1}})
        for i, reason in enumerate(("ground", "uneven", "room", "neighbour", "near", "left", "fire", "taken"))]]


BUILT_OF = ("stone", "wood", "stick", "leaf", "plank", "rope")
GOLD_INK = (255, 216, 138)
TOOLS = {"axe": "hatchet", "pick": "pickaxe", "mallet": "mallet", "saw": "saw", "rod": "rod"}
WATER = (127, 184, 216)


def on_oneself():
    """What one has on oneself, in the order of the wheel (hands.HOLDS): the picture of each, how many or what is left of it,
    and whether it is in the hand."""
    return [(TOOLS[name], (f"has_{name}", ON), f"holds_{name}", (f"wear_{name}", "reserve.Wear.left", 1, None)) if name in TOOLS else
            ("gourd", ("has_gourd", ON), "holds_gourd", ("gourd_water", AMOUNT, 3, WATER)) if name == "gourd" else
            (STORES[name], (name, AMOUNT, True), f"holds_{name}", None) for name in hands.HOLDS]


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
    ]


def talk():
    """Maelle: at the pace of the player, who chooses what to ask her."""
    return [*hud.talk(advance="talk_on", opened="hold_still", closed="talked", speed=42), *hud.speakers(words.SPEAKERS),
            *hud.leans_in(hands.FOV, 46, "talk", "talked"),
            *[entity(f"starts_{said}", {"dialogue.Start": {"action": action, "talk": said, "on": "talk"}})
              for action, said in words.MEETINGS.items()]]


# What is said of the hands, by what they are at, until it has been done once: the phases it goes with, the first and the last,
# and what shows that it is known.
LEARNT = {
    "empty": ("empty", "empty", ["got_book"]), "axe": ("axe", "axe", ["felled"]), "rod": ("rod", "rod", ["caught"]),
    "line_out": ("line_out", "line_out", ["caught"]), "plan": ("plan", "plan", ["placed"]), "boat": ("boat", "boat", ["in_rhythm"]),
    "mallet": ("mallet", "mallet", ["stage_done"]), "pick": ("pick", "pick", ["chipped"]), "saw": ("saw", "saw", ["planks_made"]),
    "held_gourd": ("gourd", "gourd", ["drank_water"]),
    "held_nut": ("coconut", "coconut", ["nut_opens"]),      # (whole, it is not eaten)
    "held_food": (hands.FOODS[1], hands.FOODS[-1], ["drank_nut", "ate_dried", "ate_raw", "eats", "eats_shell"]),
    "held_thing": (hands.MATERIALS[0], hands.MATERIALS[-1], ["dropped"])}


def helps():
    """How to use what is in the hands, until it has been done."""
    made = []
    for name, (first, last, learnt) in LEARNT.items():
        made += [entity(f"help_{name}", tag(f"help_{name}"), on_screen(0.5, 1, 0, -24),
                        hud.text(f"help.{name}", 17, (236, 240, 242), (0.5, 0.5)),
                        hud.frame("pill", (16, 6), layer=hud.look.layer - 1),
                        hud.when("hands", "phase.Phase.current", hands.PHASES.index(first), hands.PHASES.index(last))),
                 *[entity(None, on(done, f"help_{name}", "bind.ShownWhen.max", -1)) for done in learnt]]
    return made


def ashore():
    """The way out of the boat, said only near the shore and where there is ground to step on."""
    return hud.prompt("do.ashore", ("key.leave", "key.leave_pad"), "may_step", ON)


def wearing():
    """A tool about to break says so, and which one did."""
    used = {"axe": ["axe"], "pick": ["pick"], "mallet": ["mallet"], "saw": ["saw"], "rod": ["rod", "line_out"]}
    return [one for tool, phases in used.items() for one in (
        entity(None, watch(f"wear_{tool}", "reserve.Wear.left", "tool_worn", 0.001, 0.15, once=False)),
        entity(None, press("tool_broke", f"{tool}_broke"), {"phase.ActiveIn": {"phases": phases}}))]


def news():
    great = lambda name, action: hud.news(f"say.{name}", action)
    # Why something is not done, long enough to be read.
    small = lambda name, action: hud.news(f"say.{name}", action, size=27, seconds=2.4, at=(0.5, 0.36),
                                          colour=(236, 232, 222))
    return [
        entity("say_bite", on_screen(0.5, 0.36), text("say.bite", 42, 0xFFECAA, 0),
               bind("reaction.Cue.open", "text2d.Text.alpha", "catcher", high=0.02, out_high=255)),
        *small("tough", "glanced"), *small("lacking", "lacking"), *small("task_given", "tells_task"), *small("no_wood", "no_wood"),
        *small("nothing_left", "nothing_left"), *small("nothing_to_store", "nothing_to_store"), *small("not_kept", "not_kept"),
        *small("snapped", "snapped"), *small("escaped", "escaped"), *small("scared", "scared"), *small("dry", "dry"),
        *small("no_spit", "no_spit"), *small("dryer_full", "rack_is_full"),
        *small("wreck_solid", "wreck_solid"), *small("salty", "salty"),
        *great("axe_made", "axe_made"), *great("rod_made", "rod_made"), *great("mallet_made", "mallet_made"), *great("saw_made", "saw_made"), *great("backpack_made", "backpack_made"), *great("spit_built", "spit_built"), *great("got_book", "got_book"),
        *small("learnt", "book_learnt"), *small("no_mallet", "no_mallet"), *small("site_waits", "site_waits"), *great("lit", "first_fire"),
        *great("shelter_built", "shelter_built"), *great("built", "cabin_built"), *great("fed_up", "well_fed"),
        *small("too_big", "too_big"), *small("big_rock", "too_heavy"), *small("too_thin", "too_thin"), *small("fish_ready", "fish_ready"), *great("boat_built", "boat_built"),
        *small("deep", "too_deep"), *great("rescued", "home_told"), *ashore(),
        *great("keel", "keel_reached"),
        *great("rainwater_built", "rainwater_built"), *great("dryer_built", "dryer_built"),
        *great("house_built", "house_built"), *great("storm", "storm_comes"), *small("too_much", "too_loaded"), *small("no_week", "no_week"), *small("no_log", "no_log"), *small("log_not_held", "log_not_held"), *small("saw_not_held", "saw_not_held"), *small("no_saw", "no_saw"),
        # (the first log only: they are many)
        entity("logs_sawn", tag("logs_sawn"), {"rules.Number": {}}), entity(None, add("planks_made", "logs_sawn", NUMBER, 1)),
        entity(None, watch("logs_sawn", NUMBER, "first_sawn", 1)), *small("sawn", "first_sawn"),
        *small("no_more", "no_more"),
        *great("pick_made", "pick_made"), *small("rope_made", "rope_made"), *great("bench_built", "bench_built"),
        *small("site_ready", "site_ready"), *small("site_hungry", "site_hungry"), *small("torn_down", "torn_down"), *small("both_go", "both_go"),
        *wearing(), *small("tool_worn", "tool_worn"), *[one for tool in TOOLS for one in small(f"{tool}_broke", f"{tool}_broke")],
        *helps(), *beginning.screen(hud),
        # Said large for a moment, then small in a corner until it is opened.
        *hud.news("help.book", "calls_book", size=26, seconds=4, at=(0.5, 0.36)),
        entity("help_book", on_screen(0, 1, 40, -112), hud.text("help.book", 17, hud.look.gold, (0, 0.5)),
               hud.frame("pill", (16, 6), layer=hud.look.layer - 1),
               hud.when("book_calls", ON)),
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


def one_at_a_time(entities):
    """What is said large takes the place of what was said there before. Changes the entities, and gives those to add: a
    number for each place, which of the words is shown there."""
    said, rules = {}, []
    for one in entities:
        if one.get("name", "").startswith("hud_news"):
            said.setdefault(one["components"]["transform2d.Anchor"]["anchor_y"], []).append(one["components"])
    for row, there in enumerate(said[at] for at in sorted(said)):
        place = f"said_{row}"
        rules.append(entity(place, tag(place), {"rules.Number": {}}))
        for number, parts in enumerate(there, 1):
            parts.update(hud.when(place, NUMBER, number, number, ("hud_away", ON, 0, 0)))
            rules.append(entity(None, on(parts["tween2d.Track"]["start"], place, NUMBER, number)))
    return rules


def away():
    """What puts it all away: a pause, the notebook open, and the moments the player is held still."""
    return [entity("hud_away", tag("hud_away"), toggle("hud_off", "resume", action="pause", on=True, while_paused=True),
                   while_on("options", True)),      # (Escape closes the options, not the pause)
            entity(None, press("hold_still", "hud_off")), entity(None, press("let_go", "resume")),
            # Whatever happened, hunger and thirst are never away while one plays. (The wait does not run in a pause.)
            entity(None, watch("hud_away", ON, "hud_lost", 1, once=False), while_on("held_still", True)),
            entity(None, press("hud_lost", "resume", 12), while_on("held_still", True))]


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
        *[entity(None, press(f"begin_{step}", "save_game", 30)) for step in (*story.NAMES, "storm")],
        # What is made, and what happens, whatever is asked by then.
        *[entity(None, press(done, "save_game", 30)) for done in (
            "got_book", "axe_made", "mallet_made", "rod_made", "shelter_built", "cabin_built", "boat_built", "sees_sign", "home_told", "welcomed", "age_ends", "wreck_is_told", "load_3", "load_6", "keel_reached", "her_cabin_built", "rainwater_built", "dryer_built",
            "storm_over", "tells_task", "week_half", "beacon_has_food_on", "beacon_built", "house_placed", "first_wall", "house_half")],
        entity(None, press("morning_comes", "save_game", 30), while_on("held_still", True))]


def everything():
    return hud.put_away([
        *hud.device(), *hud.aim(), *hunger.screen(hud),
        *hud.stores({f"stores_{kind}": STORES[kind] for kind in stores.KEPT}, at=(0.5, 0)),     # the common stores
        *hud.carried(on_oneself(), "carried"),
        *hud.gains({kind: (picture, "gain.open_nut" if kind == "coconut_open" else f"gain.{kind}") for kind, picture in STORES.items()}, dx=hud.look.edge_gap, dy=hud.look.edge_gap),
        *works(), *news()]) + [
        *away(), *thoughts(), *talk(), *curtain(), *book.screen(kit, hud), *paused(), *hud.put_away(kit.save_sign(dy=92)),      # (under the stores)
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
