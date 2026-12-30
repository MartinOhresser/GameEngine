"""The screens every game needs, as entities of its scenes: a title, options, a pause, the end of a
level, the choice of a level. They answer to the keyboard, the mouse, a finger and a pad. Only
components of the modules: nothing here is code of a game. See docs/GAMEKIT.md."""
import json
import math
import os

from .pictures import Picture, kept_atlas, save_atlas
from .texts import COMMON, word
from .theme import MARGIN, STYLES, Theme

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
NUMBER = "rules.Number.value"

# The options of the player (docs/SETTINGS.md): key: (its words, its choices, its default). The
# choices are (value, words) pairs, "list" (the sizes of the screen) or (min, max, step).
CONTROLS_IN_A_COLUMN = 9  # more of them make two columns

ON_OFF = [(0, "options.off"), (1, "options.on")]
OPTIONS = {
    "display_mode": ("options.display", [(0, "options.display.full"),
                                         (1, "options.display.window"),
                                         (2, "options.display.borderless")], 2),
    "display_size": ("options.size", "list", None),
    "vsync": ("options.vsync", ON_OFF, 1),
    "frame_rate": ("options.frame_rate", (30, 240, 30), 60),
    "volume_master": ("options.volume_master", (0, 100, 10), 100),
    "volume_music": ("options.volume_music", (0, 100, 10), 80),
    "volume_effects": ("options.volume_effects", (0, 100, 10), 100),
    "language": ("options.language", None, 0),
    # A game whose window follows the screen (window.adapt) only.
    "interface_size": ("options.interface_size", (80, 120, 10), 100),
    # The game's own: Kit.drives gives it to what turns the view.
    "mouse_speed": ("options.mouse_speed", (20, 200, 20), 100),
    # The share of a camera3d.Shake (its setting) the player feels: for those it makes sick.
    "camera_shake": ("options.camera_shake", [(0, "options.off"), (50, "options.half"),
                                              (100, "options.on")], 100),
}
USUAL_OPTIONS = ("display_mode", "display_size", "vsync", "volume_master", "volume_music",
                 "volume_effects", "language")

# The keys of the menus. A pad is named by the places of its buttons.
# The toggle group of what takes the screen over a game (a bag, a book): one of them is open at a
# time, and the key that closes it is not heard by the pause.
PAGE = "page"

BINDINGS = {
    "menu_up": {"key:up": 1, "key:w": 1, "key:z": 1, "pad:dpad_up": 1, "pad:left_stick_up": 1},
    "menu_down": {"key:down": 1, "key:s": 1, "pad:dpad_down": 1, "pad:left_stick_down": 1},
    "menu_left": {"key:left": 1, "key:a": 1, "key:q": 1, "pad:dpad_left": 1,
                  "pad:left_stick_left": 1},
    "menu_right": {"key:right": 1, "key:d": 1, "pad:dpad_right": 1, "pad:left_stick_right": 1},
    "accept": {"key:return": 1, "key:space": 1, "pad:south": 1},
    "back": {"key:escape": 1, "key:ac_back": 1, "pad:east": 1},
    "pause": {"key:escape": 1, "key:p": 1, "key:ac_back": 1, "pad:start": 1},
    "pointer_x": {"mouse:x": 1},
    "pointer_y": {"mouse:y": 1},
    "menu_click": {"mouse:left": 1},
}


def shown(toggle, inverse=False, also=None, also_inverse=False):
    """Components of an entity shown only while a toggle is on (off with inverse), and a second
    one too (off with also_inverse)."""
    made = {"toggle.ShownBy": _pair(toggle, inverse, also, also_inverse)}
    if not inverse:
        made["transform2d.Hidden"] = {}
    return made


def active(toggle, inverse=False, also=None, also_inverse=False):
    """The same for an entity that works only then (a sound, a rule)."""
    made = {"toggle.ActiveBy": _pair(toggle, inverse, also, also_inverse)}
    if not inverse:
        made["transform2d.Disabled"] = {}
    return made


def _pair(toggle, inverse, also, also_inverse):
    return {"toggle": toggle, **({"inverse": True} if inverse else {}),
            **({"also": also} if also else {}),
            **({"also_inverse": True} if also_inverse else {})}


class Kit:
    """The menus of one game. directory is the game's; levels how many it has (0: none); kept the
    other numbers it saves (Kit.kept), which a new game forgets too; options the lines of the
    options page: keys of OPTIONS, or (key, words, choices, default) for one of the game's own;
    controls the keys the player may change: (words, action, True for the negative side)."""

    def __init__(self, directory, theme=None, levels=0, kept=(), languages=("fr", "en"),
                 options=USUAL_OPTIONS, controls=(), sounds=True):
        self.directory = os.path.abspath(directory)
        self.theme = theme or Theme()
        self.levels, self.keys = levels, list(kept)
        self.languages, self.controls, self.sounds = list(languages), list(controls), sounds
        self.options_lines = [self._option(line) for line in options]
        self.places = {}    # the middle of every button, in pixels: where a scenario clicks
        self.used = set()   # words the menus show
        self._made = []     # every entity made here
        self._later = []    # what waits for the order of the scenes
        self._panels = {}
        self._cells = {}    # other sizes of buttons, {atlas: (style, width, height)}
        self._drawn = {}    # other pictures of the pages, {atlas: cells, or (what they depend on, a function)}
        self._bindings = {}  # the controls of the pages beyond those of the menus
        self._modules = {}

    # --- small parts ------------------------------------------------------------------------

    def _option(self, line):
        key, words, choices, default = line if isinstance(line, tuple) else (line, *OPTIONS[line])
        if key == "language":
            choices = [(i, f"options.language.{name}") for i, name in enumerate(self.languages)]
        return key, words, choices, default

    def place(self, name, at, dx, dy, components):
        """An entity of the screen, dx and dy pixels from a point of the window given in shares
        (it follows the window when its shape changes)."""
        width, height = self.theme.screen
        x, y = at[0] * width + dx, at[1] * height + dy
        return self._keep({"name": name, "components": {
            "transform2d.Position": {"x": round(x, 2), "y": round(y, 2)},
            "transform2d.Anchor": {"anchor_x": at[0], "anchor_y": at[1],
                                   "offset_x": round(dx, 2), "offset_y": round(dy, 2)},
            **components}})

    def thing(self, name, components):
        """An entity without a place: a rule, a switch, a sound."""
        return self._keep({"name": name, "components": components})

    def _keep(self, entity):
        self._made.append(entity)
        return entity

    def label(self, name, words, at, dx=0, dy=0, size=None, pivot=(0.5, 0.5), colour=None,
              extra=None, **text):
        """Words on the screen; extra gives more components, text more numbers of text2d.Text."""
        theme = self.theme
        colour = colour or theme.text
        shape = {"string": words, "font": theme.font, "size": size or theme.text_size,
                 "pivot_x": pivot[0], "pivot_y": pivot[1], "screen": True, "red": colour[0],
                 "green": colour[1], "blue": colour[2], **theme.extra, **text}
        if len(colour) > 3:
            shape["alpha"] = colour[3]
        return self.place(name, at, dx, dy, {"text2d.Text": shape, **(extra or {})})

    def picture(self, name, atlas, at, dx, dy, width, height, layer=0, extra=None, **sprite):
        """A picture on the screen; layer counts from the layer of the menus."""
        return self.place(name, at, dx, dy, {"sprite2d.Sprite": {
            "atlas": atlas, "width": width, "height": height, "screen": True, "unlit": True,
            "layer": self.theme.layer + layer, **sprite}, **(extra or {})})

    def _curtain(self, name, colour, layer, extra=None, over=False):
        big = 2 * max(self.theme.screen)
        shade = {"red": colour[0], "green": colour[1], "blue": colour[2], "alpha": colour[3]}
        if over:
            shade["over_texts"] = True
        return self.picture(name, "kit_plain", (0.5, 0.5), 0, 0, big, big, layer, extra, **shade)

    @staticmethod
    def _unseen(entity):
        """Words a Track will bring: it writes nothing before its first key."""
        entity["components"]["text2d.Text"]["alpha"] = 0
        return entity

    def heading(self, name, words, at, dy, extra, size=None):
        theme = self.theme
        return self.label(name, words, at, 0, dy, size or theme.heading_size, extra=extra,
                          colour=theme.title_colour or theme.text,
                          font=theme.title_font or theme.font, spacing=theme.title_spacing)

    def _controller(self, menu, focused=0, sides=True):
        made = {"group": menu, "up": "menu_up", "down": "menu_down", "accept": "accept",
                "use_pointer": True, "pointer_x": "pointer_x", "pointer_y": "pointer_y",
                "click": "menu_click", "focused": focused}
        if sides:
            made.update({"left": "menu_left", "right": "menu_right"})
        return self.thing(f"{menu}_menu", {"ui.Menu": made})

    def button(self, menu, order, words, action, at, dx=0, dy=0, extra=None, also=None):
        """One button of a menu: its box and its words. extra goes to both, also to the box."""
        theme = self.theme
        width, height = theme.button
        name = f"{menu}_{action}"
        self.places[name] = (at[0] * theme.screen[0] + dx, at[1] * theme.screen[1] + dy)
        left = theme.align == "left"
        return [
            self.picture(name, "kit_button", at, dx, dy, width + 2 * MARGIN, height + 2 * MARGIN,
                         20, {"ui.Button": {"menu": menu, "order": order, "action": action,
                                            "width": width, "height": height, "normal_frame": 0,
                                            "focus_frame": 1, "disabled_frame": 2},
                              **(extra or {}), **(also or {})}),
            self.label(f"{name}_label", words, at, dx - (width / 2 - 24 if left else 0), dy,
                       pivot=(0 if left else 0.5, 0.5), extra=extra)]

    def column(self, menu, buttons, at, dy=0, extra=None):
        """Buttons (words, action) one under the other, the middle of them all at a point."""
        step = self.theme.button[1] + self.theme.button_gap
        top = dy - step * (len(buttons) - 1) / 2
        made = []
        for order, (words, action) in enumerate(buttons):
            made += self.button(menu, order, words, action, at, 0, top + order * step, extra)
        return made

    def _panel(self, name, width, height, dy, extra):
        """The box behind a page, when the theme has one."""
        theme = self.theme
        if not theme.panel:
            return []
        atlas = f"kit_panel_{name}"
        self._panels[atlas] = (int(width), int(height))
        return [self.picture(f"{name}_panel", atlas, (0.5, 0.5), 0, dy, width + 2 * MARGIN,
                             height + 2 * MARGIN, 5, extra)]

    def _click_sounds(self, page, actions, condition=None):
        """What a page makes heard: the focus that moves, a button pressed, a way back."""
        if not self.sounds:
            return []
        pairs = [("ui_move", "menu_up"), ("ui_move", "menu_down"), ("ui_back", "back")]
        pairs += [("ui_accept", action) for action in dict.fromkeys(actions) if action != "back"]
        return [self.thing(f"{page}_sound_{action}", {
            "sound.Sound": {"sound": sound, "action": action}, **(condition or {})})
            for sound, action in pairs]

    # --- from a scene to another --------------------------------------------------------------

    def go(self, name, ways, fade=True, fresh=False):
        """Ways out of a scene, {action: scene}: the screen darkens, then the scene changes. From
        a page that pauses the game, fade must be False (nothing moves during a pause)."""
        ticks = self.theme.fade if fade else 0
        made = []
        for action, scene in ways.items():
            way = {"scene": scene, "use_action": True, "action": action, "delay": ticks}
            if fresh:
                way["fresh"] = True
            parts = {"scene_switch.GoToScene": way}
            if ticks:
                parts["tween2d.Track"] = {
                    "field": "sprite2d.Sprite.alpha", "onto": f"{name}_curtain", "start": action,
                    "keys": 2, "t0": 0, "v0": 0, "t1": max(ticks - 1, 1), "v1": 255}
            made.append(self.thing(f"{name}_{action}_way", parts))
        if ticks:
            made.append(self._curtain(f"{name}_curtain", (*self.theme.fade_colour, 0), 100,
                                      {"tag.Tag": {"tag": f"{name}_curtain"}}, over=True))
        return made

    def fade_in(self, name="fade_in"):
        """The scene lights up as it starts."""
        if not self.theme.fade:
            return []
        return [self._curtain(name, (*self.theme.fade_colour, 255), 101, {"tween2d.Tween": {
            "field": "sprite2d.Sprite.alpha", "from": 255, "to": 0, "ticks": self.theme.fade,
            "easing": 2, "despawn_when_done": True}}, over=True)]

    def music(self, sound, volume=0.8, fade=1.5):
        """A sound that loops with the music; the next scene that wants it too lets it run on."""
        return [self.thing(f"music_{sound}", {"sound.Loop": {
            "sound": sound, "music": True, "volume": volume, "fade": fade}})]

    # --- what is kept -------------------------------------------------------------------------

    def level_keys(self):
        return (["progress"] + [f"stars_{n}" for n in range(1, self.levels + 1)]
                if self.levels else [])

    def kept(self, key, stock=False, start=0, forget=None):
        """A number saved between two runs, on an entity that answers to the tag kept_<key>: the
        game reads and writes its rules.Number.value. It keeps the highest it has been (a record,
        a level reached); with stock it is kept as it is, up or down (coins, an upgrade bought)."""
        if key not in self.keys and key not in self.level_keys():
            self.keys.append(key)
        record = {"key": key, "source": f"kept_{key}", "field": NUMBER, "restore": True}
        if stock:
            record["current"] = True
        if forget:
            record["forget"] = forget
        return [self.thing(f"kept_{key}", {
            "tag.Tag": {"tag": f"kept_{key}"}, "rules.Number": {"value": start},
            "records.Record": record})]

    def _saved(self, key, forget=False):
        """What is saved under a key, to show it (records.Record.best of the tag saved_<key>) and,
        on the title, to forget it."""
        record = {"key": key, "source": f"saved_{key}", "field": NUMBER}
        if forget:
            record["forget"] = "new_game"
        return self.thing(f"saved_{key}", {"tag.Tag": {"tag": f"saved_{key}"},
                                           "records.Record": record})

    # --- the title ----------------------------------------------------------------------------

    def title(self, start, resume=None, name="kit.title", more=(), quits=True, saved=False):
        """The title: the name of the game (words of the game) and its buttons. start is the scene
        of a new game. resume is where Continue goes: a scene (the choice of a level, a hub), or a
        list of scenes that follow each other in the manifest, the one after the levels won; none:
        a single button, Play. more adds buttons (words, action) before Quit. The game draws what
        is behind, and gives kit.on_title() to its own words that a page must hide.
        saved, in place of resume: what keeps the game keeps all of it, and is spoken to by actions. It raises
        save_found (Continue is there only then), save_unreadable, save_older or save_newer (said under the
        buttons);
        Continue raises load_game, once the screen is dark."""
        theme = self.theme
        keys = self.level_keys() + self.keys
        buttons = ([("kit.continue", "load_game"), ("kit.new_game", "ask_new_game")] if resume
                   else [("kit.continue", "continue_game"), ("kit.new_game", "ask_new_game")] if saved
                   else [("kit.play", "new_game")])
        buttons += [("kit.options", "open_options"), *more]
        buttons += [("kit.quit", "quit")] if quits else []
        page = self.on_title()
        made = [self._controller("title"),
                self.heading("title_name", name, theme.title_at, 0, page, theme.title_size),
                *self.column("title", buttons, theme.menu_at, 0, page),
                self.thing("quits", {"host.Quit": {"action": "quit"}})]
        ways = {"new_game": start}
        if resume:
            made += self._resumes(made, keys)
            ways["load_game"] = resume if isinstance(resume, str) else resume[0]
        made += self.go("title", ways)
        if saved:
            made += self._keeps_all(made, len(buttons))
        if resume and not isinstance(resume, str):
            made.append(self._goes_on(resume))
        made += [self._saved(key, forget=True) for key in keys]
        made += self.options(pauses=False)
        made += self._click_sounds("title", [action for _, action in buttons] + ["new_game"])
        return made + self.fade_in()

    def on_title(self):
        """Components of an entity of the title that its pages hide."""
        return shown("options", True, "confirm", True)

    def _resumes(self, made, keys):
        """Continue is there when something is saved; a new game then asks before it erases."""
        for item in made:
            if item["name"] == "title_load_game":
                item["components"]["ui.Button"]["enabled"] = False
                item["components"]["bind.Bind"] = {
                    "source": "toggle.Toggle.on", "from": "has_save", "target": "ui.Button.enabled"}
            elif item["name"] == "title_load_game_label":
                item["components"]["text2d.Text"]["alpha"] = 80
                item["components"]["bind.Bind"] = {
                    "source": "toggle.Toggle.on", "from": "has_save",
                    "target": "text2d.Text.alpha", "out_low": 80, "out_high": 255}
        return [
            self.thing("has_save", {"tag.Tag": {"tag": "has_save"},
                                    "toggle.Toggle": {"turn_on": "save_found"}}),
            *[self.thing(f"finds_{key}", {"rules.Watch": {
                "own": False, "source": f"saved_{key}", "field": "records.Record.best", "min": 1,
                "action": "save_found"}}) for key in keys],
            *self._confirms("has_save", "kit.erase")]

    def _keeps_all(self, made, buttons):
        """Continue is there once a saved game is found, and goes away if it cannot be read after all; a new game
        asks first as soon as there is a file, even one that cannot be read."""
        for item in made:
            if item["name"].startswith("title_continue_game"):
                item["components"].update(shown("has_save"))
        theme, ticks = self.theme, max(self.theme.fade, 1)

        def leads(start, action, **more):
            return self.thing(f"{start}_{action}", {"rules.Press": {
                "start": start, "action": action, "ticks": 1, **more}})
        curtain = {"field": "sprite2d.Sprite.alpha", "onto": "title_curtain", "keys": 2, "let_go": True}
        below = (theme.button[1] + theme.button_gap) * buttons / 2
        left = (theme.button[0] / 2 - 24) if theme.align == "left" else 0
        fails = leads("save_lost", "load_failed")
        fails["components"].update(active("loading"))
        parts = [
            self.thing("has_save", {"tag.Tag": {"tag": "has_save"}, "toggle.Toggle": {
                "turn_on": "save_found", "off": "save_lost"}}),
            self.thing("has_file", {"tag.Tag": {"tag": "has_file"}, "toggle.Toggle": {"turn_on": "file_found"}}),
            leads("save_unreadable", "save_lost"), leads("save_older", "save_lost"), leads("save_newer", "save_lost"),
            leads("save_found", "file_found"), leads("save_lost", "file_found"),
            # The screen darkens, then the game is read; it lights up again if that fails.
            leads("continue_game", "load_game", delay=ticks),
            self.thing("loading", {"tag.Tag": {"tag": "loading"}, "toggle.Toggle": {
                "turn_on": "continue_game", "off": "load_failed"}}), fails,
            *([self.thing("load_darkens", {"tween2d.Track": {
                **curtain, "start": "continue_game", "again": True, "t1": max(ticks - 1, 1), "v1": 255}}),
               self.thing("load_lights_up", {"tween2d.Track": {
                   **curtain, "start": "load_failed", "again": True, "v0": 255, "t1": ticks}})] if theme.fade else [])]
        for order, says in enumerate(("save_unreadable", "save_older", "save_newer")):
            page = shown(says, also="options", also_inverse=True)
            parts += [self.thing(says, {"tag.Tag": {"tag": says}, "toggle.Toggle": {
                "turn_on": says, "off": "ask_new_game"}}),
                self.label(f"{says}_words", ("kit.unreadable", "kit.older", "kit.newer")[order], theme.menu_at, -left,
                           below + theme.row_text * 1.2, theme.row_text, (0 if left else 0.5, 0.5), extra=page)]
        return parts + self._confirms("has_file", "kit.new_over", "kit.new_over.line")

    def _confirms(self, has, words, line=None):
        """Asks before a new game takes the place of what is kept (while the toggle has is on)."""
        page = shown("confirm")
        theme = self.theme
        step = theme.button[1] + theme.button_gap
        asked = int(theme.heading_size * 0.75)
        wide = max(asked * len(COMMON[words][0]) * 0.7, theme.row_text * len(COMMON[line][0]) * 0.6 + 80 if line else 0)
        room = theme.row_text * 2.6 if line else 0
        said = [self.label("confirm_line", line, (0.5, 0.5), 0, asked * 0.7 + theme.row_text * 0.9 - step - 20 - room / 2, theme.row_text,
                           extra=page)] if line else []
        return [
            # Nothing to erase: it starts at once.
            self.thing("starts_at_once", {"rules.Press": {
                "start": "ask_new_game", "action": "new_game", "ticks": 1},
                **active(has, True)}),
            self.thing("confirm", {"tag.Tag": {"tag": "confirm"}, "toggle.Toggle": {
                "action": "ask_new_game", "off": "back"}, **active(has)}),
            self._curtain("confirm_shade", theme.shade, 0, page),
            *self._panel("confirm", max(theme.button[0] + 160, wide), 2 * step + 150 + room, 0, page),
            self.heading("confirm_title", words, (0.5, 0.5), -step - 20 - room / 2, page, asked), *said,
            self._controller("confirm"),
            *self.column("confirm", [("kit.no", "back"), ("kit.yes", "new_game")], (0.5, 0.5),
                         step / 2 + room / 2, page)]

    def save_sign(self, at=(0.5, 0), dy=30):
        """A few quiet words over the game that goes on: it was saved (the action game_saved), or could not be
        (save_failed), which stays longer."""
        theme = self.theme
        return [self.label(name, words, at, 0, dy, theme.row_text, extra={"tween2d.Track": {
            "field": "text2d.Text.alpha", "start": action, "again": True, "keys": 4, "v0": 0, "t1": 15, "v1": high, "t2": stays,
            "v2": high, "t3": stays + 40, "v3": 0}}, alpha=0)
            for name, words, action, high, stays in (("saved_sign", "kit.saved", "game_saved", 210, 110),
                                                     ("save_failed_sign", "kit.save_failed", "save_failed", 255, 330))]

    def _goes_on(self, scenes):
        """Continue goes to the level after the last one won."""
        rule = {"source": "records.Record.best", "from": "saved_progress",
                "target": "scene_switch.GoToScene.scene", "onto": "continue_way", "low": 0,
                "high": len(scenes) - 1}

        def resolve(order):
            places = [order.index(scene) for scene in scenes]
            if places != list(range(places[0], places[0] + len(scenes))):
                raise ValueError("the scenes of resume must follow each other in the manifest")
            # (What is cut off to a whole number must not be just under it.)
            rule.update({"out_low": places[0] + 0.01, "out_high": places[-1] + 0.01})
        self._later.append(resolve)
        for item in self._made:
            if item["name"] == "title_load_game_way":
                item["components"]["tag.Tag"] = {"tag": "continue_way"}
        return self.thing("continue_where", {"bind.Bind": rule})

    # --- the options ---------------------------------------------------------------------------

    def _row(self, menu, name, order, words, dy, extra, action="option_step", also=None, dx=0, width=None):
        theme = self.theme
        width, height = width or theme.row[0], theme.row[1]
        self.places[name] = (theme.screen[0] / 2 + dx, theme.screen[1] / 2 + dy)
        return [self.picture(name, "kit_row", (0.5, 0.5), dx, dy, width + 2 * MARGIN,
                             height + 2 * MARGIN, 20, {"ui.Button": {
                                 "menu": menu, "order": 100 + order, "action": action,
                                 "width": width, "height": height, "normal_frame": 0,
                                 "focus_frame": 1}, **(also or {}), **extra}),
                self.label(f"{name}_name", words, (0.5, 0.5), dx + 24 - width / 2, dy, theme.row_text,
                           (0, 0.5), extra=extra)]

    def drives(self, key, tag, field, usual):
        """A number of the player's choice, 100 for the usual one, at work in a field of the entity tagged tag
        (mouse_speed: the fps3d.Look.sensitivity of who looks). The options must be in the scene (pause)."""
        return self.thing(f"drives_{key}", {"bind.Bind": {
            "source": "settings.Setting.value", "from": f"setting_{key}", "target": field, "onto": tag,
            "low": 0, "high": 1000, "out_low": 0, "out_high": usual * 10}})

    def _option_row(self, order, line, dy, extra):
        """One option: its line, its value, and an arrow on each side for a pointer."""
        key, words, choices, _ = line
        theme = self.theme
        name = f"setting_{key}"
        setting = {"key": key, "less": "menu_left", "more": "menu_right"}
        value = {"settings.Show": {"setting": name}}
        if choices == "list":
            setting["list"] = "display_sizes"
            value["text2d.Dynamic"] = {"list": "display_sizes", "index": 0}
        elif isinstance(choices, tuple):
            setting.update(zip(("min", "max", "step"), choices))
        made = self._row("options", name, order, words, dy, extra, also={
            "settings.Setting": setting, "tag.Tag": {"tag": name}})
        numbers = isinstance(choices, tuple)
        percent = key.startswith("volume") or key in ("interface_size", "mouse_speed")
        half = theme.row[0] / 2
        middle = half * 0.52
        made.append(self.label(f"{name}_value", "options.percent" if percent else
                               "kit.number" if numbers else "kit.none", (0.5, 0.5), middle, dy,
                               theme.row_text, extra={**value, **extra}))
        if isinstance(choices, list):
            made += [self.thing(f"{name}_{i}", {"settings.Option": {
                "setting": name, "order": i, "value": number, "string": label}})
                for i, (number, label) in enumerate(choices)]
        size = theme.row[1]
        for side, by in enumerate((-1, 1)):
            x = middle + by * (half - middle - size / 2 - 4)
            arrow = f"{name}_{'more' if side else 'less'}"
            self.places[arrow] = (theme.screen[0] / 2 + x, theme.screen[1] / 2 + dy)
            # Their numbers come before those of the lines: a pointer over both is on the arrow.
            made.append(self.picture(arrow, "kit_arrow", (0.5, 0.5), x, dy, size * 0.8,
                                     size * 0.8, 21, {
                "ui.Button": {"menu": "options", "order": 2 * order + side, "width": size + 16,
                              "height": size, "action": "option_step", "normal_frame": side,
                              "focus_frame": side},
                "settings.Step": {"setting": name, "by": by}, **extra}))
        return made

    def _page(self, menu, words, rows, extra, width=None):
        """What is under a page of lines, and where its lines go: a function from a line's number
        to its height."""
        theme = self.theme
        step = theme.row[1] + theme.row_gap
        if any(line[0] == "interface_size" for line in self.options_lines):  # the page fits at its largest, too
            largest = OPTIONS["interface_size"][1][1] / 100
            step = min(step, (theme.screen[1] / largest * 0.97 - theme.heading_size * 1.9) / rows)
        tall = rows * step
        top = -tall / 2 + step / 2 + theme.heading_size * 0.55
        panel = tall + theme.heading_size * 1.9
        return [*self._panel(menu, (width or theme.row[0]) + 72, panel, 0, extra),
                self.heading(f"{menu}_title", words, (0.5, 0.5), top - step / 2 -
                             theme.heading_size * 0.75, extra)], lambda row: top + row * step

    def options(self, pauses):
        """The page of the options, opened by the action open_options over what is there, closed
        by back; in a game that goes on (pauses), it stays paused. title and pause make it."""
        page = shown("options", also="controls", also_inverse=True) if self.controls else (
            shown("options"))
        switch = {"tag.Tag": {"tag": "options"}, "toggle.Toggle": {
            "action": "open_options", "off": "back", "pauses": pauses}}
        if self.controls:  # Escape there closes the keys only
            switch.update(active("controls", True))
        rows = len(self.options_lines) + (2 if self.controls else 1)
        under, height = self._page("options", "kit.options", rows, page)
        made = [self.thing("options", switch),
                self._curtain("options_shade", self.theme.shade, 0, shown("options")), *under,
                self._controller("options", 100, sides=False)]
        for order, line in enumerate(self.options_lines):
            made += self._option_row(order, line, height(order), page)
        if self.controls:
            made += self._row("options", "options_controls", rows - 2, "options.controls",
                              height(rows - 2), page, "open_controls")
        made += self._row("options", "options_back", rows - 1, "kit.back", height(rows - 1), page,
                          "back")
        if self.controls:
            made += self._controls(pauses)
        if self.sounds:
            made += [self.thing(f"options_sound_{action}", {
                "sound.Sound": {"sound": "ui_click", "action": action}, **active("options")})
                for action in ("menu_left", "menu_right", "option_step")]
        return made

    def _controls(self, pauses):
        """The page of the keys: a line pressed waits for the key to give to its control. Many of
        them go side by side, in two columns, so that the page stays on the screen."""
        page = shown("controls")
        theme = self.theme
        columns = 2 if len(self.controls) > CONTROLS_IN_A_COLUMN else 1
        lines = -(-len(self.controls) // columns)
        gap = 4 * theme.row_gap
        width, aside = theme.row[0], 0
        if columns == 2:  # both fit at the largest size of the interface
            largest = OPTIONS["interface_size"][1][1] / 100
            width = min(width, int((theme.screen[0] / largest - 72 - gap) / 2))
            aside = (width + gap) / 2
        rows = lines + (1 if columns == 2 else 2)  # the last keys, then back (beside each other in two)
        under, height = self._page("controls", "options.controls", rows, page, width + 2 * aside)
        made = [self.thing("controls", {"tag.Tag": {"tag": "controls"}, "toggle.Toggle": {
            "action": "open_controls", "off": "back", "pauses": pauses}}), *under,
            self._controller("controls", 100, sides=columns == 2),
            self.thing("resets_keys", {"settings.Reset": {"action": "reset_keys", "keys": True}})]
        for order, (words, action, *negative) in enumerate(self.controls):
            line, dx = order % lines, aside * (2 * (order // lines) - 1)
            made += self._row("controls", f"key_{order}", order, words, height(line), page, also={
                "settings.Rebind": {"action": action, "negative": bool(negative and negative[0]),
                                    "list": "keys", "item": order}}, dx=dx, width=width)
            made.append(self.label(f"key_{order}_value", "kit.none", (0.5, 0.5), dx + width * 0.26,
                                   height(line), theme.row_text,
                                   extra={"text2d.Dynamic": {"list": "keys", "index": order},
                                          **page}))
        for order, (name, words, action) in enumerate((("keys_reset", "options.reset_keys", "reset_keys"),
                                                       ("keys_back", "kit.back", "back"))):
            line, dx = (lines, aside * (2 * order - 1)) if columns == 2 else (lines + order, 0)
            made += self._row("controls", name, len(self.controls) + order, words, height(line), page,
                              action, dx=dx, width=width)
        return made

    # --- during a game -------------------------------------------------------------------------

    def pause(self, restart=None, levels=None, title="title", touch=True, leaves=("to_title", "to_title"),
              busy="ended"):
        """The pause, on Escape, P, Start or a button in the corner (touch), with the options.
        restart is the scene to start again, levels the one where a level is chosen.
        leaves is, for a game that saves as one goes back to the title, the action of that button (it saves) and
        the one that leaves once it is done: neither may be to_title when the game has a chapter_end, or what was
        saved while leaving would leave again as it is taken up.
        busy is the tag of a toggle that keeps the pause shut while it is on: the end of a level. A
        page of the group PAGE (a bag, a book) needs nothing here: Escape closes it and the pause does
        not hear it."""
        pressed, left = leaves
        buttons = [("kit.resume", "resume")]
        buttons += [("kit.restart", "restart")] if restart else []
        buttons += [("kit.options", "open_options")]
        buttons += [("kit.levels", "to_levels")] if levels else []
        buttons += [("kit.to_title", pressed)] if title else []
        page = shown("pause", also="options", also_inverse=True)
        theme = self.theme
        step = theme.button[1] + theme.button_gap
        tall = step * len(buttons)
        dy = theme.heading_size * 0.6
        made = [
            # Escape closes the options, not the pause, while they are open; a game that is over
            # is not paused.
            self.thing("pause", {"tag.Tag": {"tag": "pause"}, "toggle.Toggle": {
                "action": "pause", "off": "resume", "pauses": True, "unless": PAGE},
                **active("options", True, busy, True)}),
            self._curtain("pause_shade", theme.shade, 0, shown("pause")),
            *self._panel("pause", theme.button[0] + 110, tall + theme.heading_size * 2.2, 0, page),
            self.heading("pause_title", "kit.pause", (0.5, 0.5), dy - tall / 2 -
                         theme.heading_size * 0.75, page),
            self._controller("pause"), *self.column("pause", buttons, (0.5, 0.5), dy, page)]
        made += self._ways_out("pause", restart, levels, title, left)
        made += self.options(pauses=True)
        made += self._click_sounds("pause", [a for _, a in buttons], active("pause"))
        if self.sounds:
            made.append(self.thing("pause_sound", {"sound.Sound": {
                "sound": "ui_back", "action": "pause"}, **active(busy, True)}))
        if touch:
            free = shown("pause", True, busy, True)
            self.places["corner_pause"] = (theme.screen[0] - 38, 38)
            made += [self._pointer_menu("corner"),
                     self.picture("corner_pause", "kit_pause", (1, 0), -38, 38, 48, 48, -10, {
                         "ui.Button": {"menu": "corner", "action": "pause", "width": 64,
                                       "height": 64, "focus_frame": 1}, **free})]
        return made

    def _pointer_menu(self, menu):
        """A menu only a pointer uses: the keys stay those of the game."""
        return self.thing(f"{menu}_menu", {"ui.Menu": {
            "group": menu, "use_pointer": True, "pointer_x": "pointer_x",
            "pointer_y": "pointer_y", "click": "menu_click", "focused": 99}})

    def _ways_out(self, page, restart, levels, title, left="to_title"):
        ways = {"restart": restart, "to_levels": levels}
        made = self.go(page, {a: s for a, s in ways.items() if s}, fade=False)
        return made + (self.go(page, {left: title}, fade=False, fresh=True) if title else [])

    def level_end(self, level=None, restart=None, following=None, levels=None, title="title",
                  win="win", lose="lose", stars=None, delay=40, saves=True):
        """The end of a game or of a level. The game raises the action win or lose (None: it has
        no such end); delay ticks later it stops, under the screen that says so. level is the
        number of this level, from 1: winning it opens the next one. following is the scene that
        comes next, stars the (tag, field) of the number of stars won, from 0 to 3, kept with the
        level. The toggle ended is on from the first of these actions."""
        made = [self.thing("ended", {"tag.Tag": {"tag": "ended"},
                                     "toggle.Toggle": {"turn_on": "game_ended"}})]
        for end, action in (("won", win), ("lost", lose)):
            if action:
                made += [self.thing(f"{end}_ends", {"rules.Press": {
                    "start": action, "action": "game_ended", "ticks": 1}}),
                    self.thing(f"{end}_opens", {"rules.Press": {
                        "start": action, "action": f"{end}_shown", "delay": max(delay, 1),
                        "ticks": 1}})]
        back = [("kit.levels", "to_levels")] if levels else [("kit.to_title", "to_title")]
        again = [("kit.retry", "restart")] if restart else []
        if win:
            onwards = [("kit.next", "next_level")] if following else []
            made += self._end_page("won", "kit.won", onwards + again + back, stars, shown("won"))
        if lose:
            made += self._end_page("lost", "kit.lost", again + back, None,
                                   shown("lost", also="won", also_inverse=True))
        if following:
            made += self.go("won", {"next_level": following}, fade=False)
        made += self._ways_out("end", restart, levels, title)
        made += self._click_sounds("end", ["next_level", "restart", "to_levels", "to_title"],
                                   active("ended"))
        if win and level and saves:
            made += self.kept("progress")
            made[-1]["components"]["rules.OnAction"] = {
                "action": win, "own": True, "field": NUMBER, "value": level}
            if stars:
                made += self.kept(f"stars_{level}")
                made[-1]["components"]["rules.OnAction"] = {
                    "action": win, "own": True, "field": NUMBER, "from": stars[0],
                    "from_field": stars[1]}
        return made

    def interlude(self, words, line, to, seconds=3.5, name="interlude"):
        """A whole scene: a few words on the dark (the name of a chapter, and a line under it) while the next one gets
        ready, then the scene to. A key, a click or a finger goes on at once."""
        ticks = round(seconds * 60)
        rise = {"field": "text2d.Text.alpha", "keys": 4, "v0": 0, "v1": 255, "v2": 255, "v3": 0, "t3": ticks - 6}
        dark = tuple(self.theme.fade_colour)
        return [
            self._curtain(f"{name}_dark", (*dark, 255), -20),
            self._unseen(self.heading(f"{name}_words", words, (0.5, 0.45), 0, {"tween2d.Track": {
                **rise, "t0": 6, "t1": 46, "t2": ticks - 36}})),
            self._unseen(self.label(f"{name}_line", line, (0.5, 0.45), 0, self.theme.heading_size, self.theme.row_text,
                                    extra={"tween2d.Track": {**rise, "t0": 36, "t1": 76, "t2": ticks - 36}})),
            self.thing(f"{name}_ends", {"scene_switch.GoToScene": {"scene": to, "after_ticks": ticks}}),
            *[self.thing(f"{name}_{action}", {"scene_switch.GoToScene": {
                "scene": to, "use_action": True, "action": action}}) for action in ("accept", "menu_click")]]

    def chapter_end(self, action, words, line, tallies=(), buttons=(("kit.to_title", "to_title", "title"),), delay=50,
                    name="chapter", at=(0.5, 0.36), hush=()):
        """The end of a chapter, over the world that goes on living: a title, a line, what was done, and where to go.
        It comes delay ticks after the action; tallies: (words with a {value}, tag, field), one under the other;
        buttons: (words, action, scene). The toggle ended is on from then: hold the player still with it, which also
        gives the mouse back. hush: components of what must also be so for it to show."""
        theme, opens = self.theme, f"{name}_shown"
        page = {**shown("ended"), **dict(hush)}

        def comes(after, high=255, target="text2d.Text.alpha"):
            return {"tween2d.Track": {"field": target, "start": opens, "keys": 2, "t0": after, "v0": 0,
                                      "t1": after + 45, "v1": high}}
        shade = self._curtain(f"{name}_shade", (*theme.shade[:3], 0), 0, {
            **page, **comes(0, theme.shade[3] if len(theme.shade) > 3 else 150, "sprite2d.Sprite.alpha")})
        made = [
            self.thing("ended", {"tag.Tag": {"tag": "ended"}, "toggle.Toggle": {"turn_on": opens}}),
            self.thing(f"{name}_opens", {"rules.Press": {
                "start": action, "action": opens, "delay": max(delay, 1), "ticks": 1}}),
            shade, self._unseen(self.heading(f"{name}_title", words, at, 0, {**page, **comes(10)})),
            self._unseen(self.label(f"{name}_line", line, at, 0, theme.heading_size * 0.95, theme.row_text,
                                    extra={**page, **comes(40)}))]
        down = theme.heading_size * 0.95 + theme.row_text * 2.4
        for order, (said, tag, field) in enumerate(tallies):
            made.append(self._unseen(self.label(
                f"{name}_tally_{order}", said, at, 0, down, theme.row_text, extra={
                    **page, **comes(80 + 20 * order), "bind.Bind": {
                        "source": field, "from": tag, "target": "text2d.Text.value", "copy": True}})))
            down += theme.row_text * 1.55
        step = theme.button[1] + theme.button_gap
        made += [self._controller(name), *self.column(
            name, [(said, press) for said, press, _ in buttons], at,
            down + theme.row_text + step * len(buttons) / 2, page)]
        for _, press, scene in buttons:
            made += self.go(f"{name}_{press}", {press: scene}, fresh=scene == "title")
        return made + self._click_sounds(name, [press for _, press, _ in buttons], active("ended"))

    def _end_page(self, end, words, buttons, stars, page):
        theme = self.theme
        step = theme.button[1] + theme.button_gap
        badges = 96 if stars else 0
        tall = step * len(buttons) + badges
        dy = theme.heading_size * 0.6
        made = [self.thing(end, {"tag.Tag": {"tag": end}, "toggle.Toggle": {
            "turn_on": f"{end}_shown", "pauses": True}}),
            self._curtain(f"{end}_shade", theme.shade, 0, page),
            *self._panel(end, theme.button[0] + 110, tall + theme.heading_size * 2.2, 0, page),
            self.heading(f"{end}_title", words, (0.5, 0.5), dy - tall / 2 -
                         theme.heading_size * 0.75, page),
            self._controller(end),
            *self.column(end, buttons, (0.5, 0.5), dy + badges / 2, page)]
        for i in range(3 if stars else 0):
            made.append(self.picture(f"{end}_badge_{i}", "kit_badge", (0.5, 0.5), (i - 1) * 84,
                                     dy - tall / 2 + badges * 0.42, 76, 76, 20, {
                                         "bind.Bind": {
                                             "source": stars[1], "from": stars[0],
                                             "target": "sprite2d.Sprite.frame", "low": i,
                                             "high": i + 1}, **page}))
        return made

    def level_select(self, scenes, columns=5, title="title", words="kit.levels", opened=1,
                     stars=True, first=1):
        """The choice of a level: a box each, in their order, with its stars. The first opened
        ones are open, each of the others once the one before it is won. first is the number of
        the first of these levels: a game of many levels has a page for each of its worlds."""
        theme = self.theme
        width, height = theme.level
        rows = math.ceil(len(scenes) / columns)
        step_x, step_y = width + theme.level_gap, height + theme.level_gap
        top = -step_y * (rows - 1) / 2 + 10
        made = [self._controller("levels"),
                self.heading("levels_title", words, (0.5, 0.5),
                             top - height / 2 - theme.heading_size, {}),
                self._saved("progress")]
        for index, _ in enumerate(scenes):
            n = index + first
            row, column = divmod(index, columns)
            x = (column - (min(columns, len(scenes) - row * columns) - 1) / 2) * step_x
            y = top + row * step_y
            open_at = n - opened  # the levels won that open it
            made += self._level_box(index, n, x, y, open_at, stars)
        self.places["levels_back"] = (theme.screen[0] / 2, theme.screen[1] / 2 + top +
                                      rows * step_y + theme.button[1] / 2 - height / 2 + 14)
        made += self.button("levels", len(scenes), "kit.back", "back", (0.5, 0.5), 0,
                            self.places["levels_back"][1] - theme.screen[1] / 2)
        ways = {f"play_level_{i + first}": scene for i, scene in enumerate(scenes)}
        made += self.go("levels", {**ways, "back": title})
        made += self._click_sounds("levels", ways)
        return made + self.fade_in()

    def _level_box(self, index, n, x, y, open_at, stars):
        theme = self.theme
        width, height = theme.level
        name = f"level_{n}"
        self.places[name] = (theme.screen[0] / 2 + x, theme.screen[1] / 2 + y)
        locked = open_at > 0

        def opens(target, low, high):
            return {"bind.Bind": {"source": "records.Record.best", "from": "saved_progress",
                                  "target": target, "low": open_at - 1, "high": open_at,
                                  "out_low": low, "out_high": high}} if locked else {}
        button = {"menu": "levels", "order": index, "action": f"play_level_{n}", "width": width,
                  "height": height, "normal_frame": 0, "focus_frame": 1, "disabled_frame": 2}
        if locked:
            button["enabled"] = False
        up = height * 0.12 if stars else 0
        size = round(height * 0.42)
        colour = theme.title_colour or theme.text
        made = [self.picture(name, "kit_level", (0.5, 0.5), x, y, width + 2 * MARGIN,
                             height + 2 * MARGIN, 20, {"ui.Button": button,
                                                       **opens("ui.Button.enabled", 0, 1)}),
                self.label(f"{name}_number", "kit.number", (0.5, 0.5), x, y - up, size,
                           colour=(*colour[:3], 0 if locked else 255), value=n,
                           font=theme.title_font or theme.font,
                           extra=opens("text2d.Text.alpha", 0, 255))]
        if not stars:
            return made
        made.append(self._saved(f"stars_{n}"))
        small = width * 0.23
        for i in range(3):
            made.append(self.picture(f"{name}_star_{i}", "kit_badge", (0.5, 0.5),
                                     x + (i - 1) * small * 1.12, y + height * 0.32, small, small,
                                     21, {"bind.Bind": {
                                         "source": "records.Record.best", "from": f"saved_stars_{n}",
                                         "target": "sprite2d.Sprite.frame", "low": i,
                                         "high": i + 1}}))
        return made

    # --- the files of the game -------------------------------------------------------------------

    def save_art(self):
        """The pictures of the menus, in the game's art/ folder. The font is the game's to make
        (fonts.save_font)."""
        theme, art = self.theme, os.path.join(self.directory, "art")
        kept_atlas(art, "kit_button", theme, lambda: theme.cells(theme.style, *theme.button), 1)
        kept_atlas(art, "kit_row", theme, lambda: theme.cells(theme.row_style, *theme.row)[:2], 1)
        save_atlas(art, "kit_plain", Picture(4, 4).paint(lambda x, y: (255, 255, 255, 1)))
        theme.save_arrows(art)
        theme.save_badges(art)
        if any("kit_level" in json.dumps(entity) for entity in self._made):
            kept_atlas(art, "kit_level", theme, theme.level_cells)
        style = theme.style if theme.style in STYLES[:4] and theme.style != "pill" else "round"
        for atlas, (cells_style, width, height) in self._cells.items():
            kept_atlas(art, atlas, (theme, cells_style, width, height), lambda: theme.cells(cells_style, width, height), 1)
        for atlas, cells in self._drawn.items():
            if isinstance(cells, tuple):    # (what they depend on, the function that paints them)
                kept_atlas(art, atlas, *cells)
            else:
                save_atlas(art, atlas, cells)
        for atlas, (width, height) in self._panels.items():
            kept_atlas(art, atlas, (theme, style, width, height), lambda: theme._boxed(
                style, width, height, theme.panel, theme.panel_edge or theme.edge))

    def _module(self, name):
        if name not in self._modules:
            path = os.path.join(ROOT, "modules", name, "module.json")
            with open(path, encoding="utf-8") as file:
                self._modules[name] = json.load(file)
        return self._modules[name]

    def _needs(self, entities):
        """What entities use: their modules, and the names they give, by the list they belong to."""
        modules, lists = [], {}
        for entity in entities:
            for component, values in entity.get("components", {}).items():
                module, kind = component.split(".")
                if module not in modules:
                    modules.append(module)
                refs = {field["name"]: field.get("ref") or field.get("ref_set")
                        for made in self._module(module)["components"] if made["name"] == kind
                        for field in made["fields"]}
                for field, value in (values or {}).items():
                    if refs.get(field):
                        names = lists.setdefault(refs[field], {})
                        names.update(dict.fromkeys(value if isinstance(value, list) else [value]))
        for path in lists.get("field", {}):
            if path.split(".")[0] not in modules:
                modules.append(path.split(".")[0])
        return modules, {name: list(items) for name, items in lists.items()}

    def _with_depends(self, modules, wanted):
        """modules, then the wanted ones that are missing, each after those it depends on."""
        made = list(modules)

        def put(name):
            if name not in made:
                for other in self._module(name).get("depends", []):
                    put(other)
                made.append(name)
        for name in wanted:
            put(name)
        return made

    def uses(self, entities, modules=()):
        """What a game that writes its own manifest has to say of these entities: (its modules, then those they need; the names
        they give, by the list they belong to). For a few entities added to a game that does without the menus."""
        wanted, lists = self._needs(entities)
        return self._with_depends(modules, wanted), lists

    def merge(self, manifest, entities=()):
        """Gives a manifest (a dictionary) what the menus need, and what entities use: modules,
        lists, atlases, texts, defaults of the options. What it already says stays."""
        modules, lists = self._needs([*self._made, *entities])
        manifest["modules"] = self._with_depends(manifest.get("modules", []), modules)
        self.used |= set(lists.get("string", []))
        kept = manifest.setdefault("lists", {})
        lists["setting"] = [line[0] for line in self.options_lines]
        for name, items in lists.items():
            # (Built by the engine; so are the grids, when they come from files.)
            if name not in ("atlas", "string", "field", "prefab", "scene", "model", "model_animation", "model_socket",
                            *(["grid"] if manifest.get("grids") else [])):
                have = kept.setdefault(name, [])
                have += [item for item in items if item not in have]
        atlases = manifest.setdefault("atlases", [])
        named = {os.path.basename(path)[:-5] for path in atlases}
        atlases += [f"art/{name}.json" for name in lists.get("atlas", []) if name not in named]
        manifest.setdefault("strings", [f"text/{name}.json" for name in self.languages])
        manifest.setdefault("locale", self.languages[0])
        manifest.setdefault("input", "input.json")
        manifest.setdefault("window", dict(zip(("width", "height"), self.theme.screen)))
        settings = manifest.setdefault("settings", {})
        for key, _, _, default in self.options_lines:
            if default is not None:
                settings.setdefault(key, default)
        order = [os.path.basename(path)[:-5] for path in manifest.get("scenes", [])]
        for resolve in self._later:
            resolve(order)
        return manifest

    def bindings(self, own=()):
        """The bindings of input.json: the game's own, {action: {source: value}}, and those of the
        menus (an action in both gets the sources of both)."""
        made = {action: dict(sources) for action, sources in dict(own).items()}
        for action, sources in {**BINDINGS, **self._bindings}.items():
            made[action] = {**sources, **made.get(action, {})}
        return [{"action": action, "sources": sources} for action, sources in made.items()]

    def texts(self, own):
        """The words of each language, {"fr": {key: words}}: those of the menus that are used
        (after merge), then the game's, which replace them under the same key."""
        made = {}
        keys = [key for key in COMMON if key in self.used or
                (self.controls and key.startswith("input."))]
        for language in self.languages:
            made[language] = {**{key: word(key, language) for key in keys},
                              **own.get(language, {})}
            missing = sorted(self.used - set(made[language]))
            if missing:
                raise ValueError(f"no words in {language} for {', '.join(missing)}")
        return made

    def save_game(self, manifest, scenes, texts, bindings=(), prefabs=None, scenarios=()):
        """Writes a whole game: its manifest, its scenes {name: entities}, its prefabs {name:
        components}, its words, its controls, its scenarios (play.Play) and the pictures of the
        menus. The lists of the manifest are completed with every name the entities use."""
        prefabs = prefabs or {}
        manifest = dict(manifest)
        manifest.setdefault("prefabs", [f"prefabs/{name}.json" for name in prefabs])
        manifest.setdefault("scenes", [f"scenes/{name}.json" for name in scenes])
        manifest.setdefault("scenarios", [f"scenarios/{play.name}.json" for play in scenarios])
        manifest.setdefault("start_scene", next(iter(scenes)))
        entities = [entity for made in scenes.values() for entity in made]
        # (A prefab is its components, or {"components": ..., "parts": [...]}.)
        prefabs = {name: made if "components" in made else {"components": made}
                   for name, made in prefabs.items()}
        self.merge(manifest, entities + [part for made in prefabs.values()
                                         for part in [made, *made.get("parts", [])]])
        self.save_art()
        self.write("input.json", {"schema_version": 1, "bindings": self.bindings(bindings)})
        for language, words in self.texts(texts).items():
            self.write(f"text/{language}.json", {"schema_version": 1, "locale": language,
                                                 "entries": words})
        for name, made in prefabs.items():
            self.write(f"prefabs/{name}.json", {"schema_version": 1, "name": name, **made})
        for name, made in scenes.items():
            self.write(f"scenes/{name}.json", {"schema_version": 1, "name": name,
                                               "entities": made})
        for play in scenarios:
            self.write(f"scenarios/{play.name}.json", play.data(), play.comment)
        self.write("game.json", manifest)

    def write(self, path, data, comment="Generated by tools/make_assets.py: edit the script."):
        write_json(os.path.join(self.directory, path), data, comment)


def write_json(path, data, comment=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as out:
        for line in (comment or "").splitlines():
            out.write(f"// {line.strip()}\n")
        json.dump(data, out, ensure_ascii=False, indent=2)
        out.write("\n")
