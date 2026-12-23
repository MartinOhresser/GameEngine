"""What games/ilot shows over the world: what is carried, what was just gained, what is asked, what can be used, the
hour, what the castaway thinks and what is said. The look is that of tools/gamekit/hud.py; the steps and the
actions come from story.py. While the player is held still (a talk, the night, the last scene) only words stay."""

import os

import hands
import settle
import story
import words_home
import words_sea
from gamekit import Kit, Theme
from gamekit.hud import NUMBER, Hud
from kit import bind, entity, on, on_screen, press, rect, tag, text, toggle, track


class words:
    """What is said of the whole age (words_home.py), as far as the game goes: it ends with the great fire, for now."""

    SPEAKERS, FACES, TALKS = words_home.SPEAKERS, words_home.FACES, words_home.TALKS
    THOUGHTS = {action: "think_answer" if action == "begin_end" else thought
                for action, thought in words_home.THOUGHTS.items() if action != "raft_answers"}
    CHATTER = words_home.CHATTER
    # Maelle thanks once one comes to her, not from the other end of the beach.
    MEETINGS = {("talk_cabin_two" if action == "cabin_two_built" else action): talk
                for action, talk in words_home.MEETINGS.items()} | {
        "talk_salvage": "maelle_salvage", "talk_planks": "maelle_cabin_two"}
    GOALS = {step: [line for line in lines if step != "settle" or line[0] in settle.WORKS]
             for step, lines in words_home.GOALS.items() if step in story.NAMES}
    WORDS = {language: {**texts, "title.end.words": words_sea.WORDS[language]["title.end.words"]}
             for language, texts in words_home.WORDS.items()}


GOLD = 0xFFD88A
AMOUNT, ON = "reserve.Reserve.amount", "toggle.Toggle.on"
STORES = {kind: kind for kind in ("wood", "stone", "leaf", "fish", "plank", "rope")}

kit = Kit(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."), Theme(
    font="font", text=(244, 239, 230), title_colour=(255, 236, 205), accent=(255, 207, 122), style="mark", align="left",
    title_size=118, heading_size=58, text_size=30, title_spacing=6, title_at=(0.189, 0.27), menu_at=(0.2, 0.55),
    button=(320, 52), button_gap=8, shade=(10, 14, 22, 150), panel=(24, 32, 42, 190), panel_edge=(255, 255, 255, 40),
    fade=30, fade_colour=(6, 9, 14)), options=(
        "display_mode", "display_size", "vsync", "interface_size", "mouse_speed", "volume_master", "volume_effects",
        "language"))
FACES = os.path.join(kit.directory, "models", "portraits", "maelle_{}.png")
hud = Hud(kit, STORES.values(), faces={name: FACES.format(file) for name, file in words.FACES.items()})

# step: (what is counted, on what, how many) or a line that is only said
GOALS = {
    "wake": [("wood", "wood", AMOUNT, 3), ("stone", "stone", AMOUNT, 2)],
    "axe": [("knap", "knapped_axe", NUMBER, 3)],
    "fire": [("logs", "logs", NUMBER, 2), ("spark", "ember", AMOUNT, 1)],
    "rod": [("rope", "rope", AMOUNT, 1), ("tie", "knapped_rod", NUMBER, 3)],
    "fish": [("fish", "fish", AMOUNT, 2), ("eat", "cooked", "toggle.Toggle.times", 1)],
    "wood": [("cabin_wood", "wood", AMOUNT, 10), ("leaf", "leaf", AMOUNT, 4)],
    "cabin": [("place", "planner", "build3d.Builder.placed", 1), ("build", "carrier", "build3d.Bringer.share", 1)],
    "night": [("night_logs", "night_logs", NUMBER, 2), ("sleep",)],
    **words.GOALS,
}


def goals():
    return hud.goals({f"step_{step}": (f"goal.{step}", [
        (f"goal.{step}.{line}", *counted) if counted else f"goal.{step}.{line}" for line, *counted in rows])
        for step, rows in GOALS.items()})


def works():
    """What is being built: what it still lacks, or that it is time to strike, and how far it is."""
    on = ("building", ON, 1, 1)
    trough, bar, lacks = hud.gauge("hud.missing", "carrier", "build3d.Bringer.share", at=(0.5, 0.5), dy=112,
                                   value=("carrier", "build3d.Bringer.missing"),
                                   when=hud.when("carrier", "build3d.Bringer.site", high=1e30, also=on))  # a link
    lacks["components"].update(hud.when("carrier", "build3d.Bringer.missing", also=on))
    pill = lambda: hud.frame("pill", (16, 6), layer=hud.look.layer - 1)  # pale sand is often behind these words
    lacks["components"].update(pill())
    strike = kit.place("site_strike", (0.5, 0.5), 0, 82, {
        **hud.text("hud.strike", hud.look.small, pivot=(0.5, 0.5), alpha=0),
        **pill(), **bind("build3d.Bringer.site", "text2d.Text.alpha", "carrier", out_high=255),
        **hud.when("carrier", "build3d.Bringer.missing", 0, 0.5, on)})
    return [trough, bar, lacks, strike, *[
        entity(f"why_{reason}", on_screen(0.5, 0.4), text(f"why.{reason}", 26, 0xFFBEAC), pill(), {
            "transform2d.Hidden": {}, "build3d.Ghost": {"why": i + 1}})
        for i, reason in enumerate(("ground", "uneven", "room", "neighbour", "near", "left"))]]


# ------------------------------------------------------------------------------------- what is said
def thoughts():
    """What goes through the castaway's head, once each, while the game goes on; silent as soon as someone speaks."""
    return [
        *hud.thoughts(), *hud.lines(words.TALKS),
        *[entity(f"starts_{thought}", {"dialogue.Start": {"action": action, "talk": thought, "on": "thoughts",
                                                          "once": True, "busy": 2}})
          for action, thought in words.THOUGHTS.items()],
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
LEARNT = {"empty": "done_wake", "axe": "felled", "rod": "caught", "line_out": "caught", "plan": "placed", "boat": "in_rhythm"}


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
    small = lambda name, action: hud.news(f"say.{name}", action, size=27, seconds=1.4, at=(0.5, 0.36),
                                          colour=(236, 232, 222))
    return [
        entity("say_bite", on_screen(0.5, 0.36), text("say.bite", 42, 0xFFECAA, 0),
               bind("reaction.Cue.open", "text2d.Text.alpha", "catcher", high=0.02, out_high=255)),
        *small("tough", "glanced"), *small("lacking", "lacking"), *small("nothing_left", "nothing_left"),
        *small("snapped", "snapped"), *small("escaped", "escaped"), *small("scared", "scared"), *small("dry", "dry"),
        *small("coconut", "got_coconut"),
        *great("axe_made", "axe_made"), *great("rod_made", "rod_made"), *great("lit", "lights"),
        *great("built", "cabin_built"), *great("fed_up", "eats"), *great("boat_built", "boat_built"),
        *small("deep", "too_deep"), *great("rescued", "done_home"), *ashore(),
        *great("cabin_two_built", "cabin_two_built"), *great("keel", "keel_reached"),
        *helps(),
        entity("help_book", on_screen(0.5, 0.62), hud.text("help.book", 24, hud.look.gold, (0.5, 0.5)),
               hud.frame("pill", (20, 9), layer=hud.look.layer - 1),
               hud.when("may_plan", ON, also=("hands", "phase.Phase.current", 0, 2))),
    ]


def curtain():
    """The dark the scenes begin and end in, and the titles."""
    black = lambda: rect(6000, 4000, 0x000000, 0)
    titles = [
        entity("subtitle", tag("subtitle"), on_screen(0.5, 0.42), text("title.age", 44, 0xFFF4DC, 0)),
        entity(None, track("subtitle", "text2d.Text.alpha", None, [(0, 0), (90, 0), (160, 255), (260, 255), (340, 0)])),
    ]
    return [
        entity("dark", tag("dark"), on_screen(0.5, 0.5), black()),
        entity(None, track("dark", "debug_draw.Rect.alpha", None, [(0, 255), (50, 255), (170, 0)])),
        entity(None, track("dark", "debug_draw.Rect.alpha", "go_dark", [(0, 0), (60, 255), (61, 255)])),
        entity(None, track("dark", "debug_draw.Rect.alpha", "go_light", [(0, 255), (20, 255), (100, 0)])),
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
            "wreck_is_told", "load_3", "load_6", "keel_reached", "cabin_two_built")]]


def everything():
    return hud.put_away([
        *hud.device(), *hud.aim(), *hud.stores(STORES),
        *hud.gains({kind: (picture, f"gain.{kind}") for kind, picture in STORES.items()}),
        *hud.time("day", "blend.Blend.now"), *goals(), *works(), *news()]) + [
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
        "action": "load_game", "found": "save_found", "unreadable": "save_unreadable", "newer": "save_newer"}})]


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
    return kit.texts({language: {**Hud.WORDS[language], **own} for language, own in words.WORDS.items()})
