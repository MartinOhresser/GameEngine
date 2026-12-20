"""The scene of a level of prisme: the entities a board (board.py) is made of, its rules and its
interface. What the pieces of every level have in common is in prefabs.py."""
import art
from board import parse, solve, taps

CELL = 100
WIDTH, HEIGHT = 540, 960
LAYER = {"backdrop": -20, "tile": 0, "rail": 1, "base": 2, "piece": 5, "beam": 6, "glow": 7,
         "dust": 8, "mark": 9, "ghost": 10, "cursor": 11}
WHITE = (255, 255, 255)
GOLD = (255, 214, 92)

# The colours of light, by the set of red (1), green (2) and blue (4) it is made of.
LIGHT = {1: (255, 74, 80), 2: (84, 255, 128), 4: (74, 130, 255), 3: (255, 222, 70),
         5: (255, 90, 225), 6: (70, 240, 255)}
KINDS = {1: "red", 2: "green", 4: "blue"}
# Each world: its backdrop, its white light, the colour of its interface, and of its shadows.
WORLDS = {
    1: {"back": (70, 118, 190), "light": (196, 232, 255), "accent": (127, 212, 255),
        "dark": (120, 136, 168), "music": "dawn"},
    2: {"back": (190, 88, 58), "light": (255, 222, 170), "accent": (255, 172, 96),
        "dark": (164, 130, 124), "music": "ember"},
    3: {"back": (128, 84, 206), "light": (250, 246, 255), "accent": (206, 164, 255),
        "dark": (140, 128, 168), "music": "deep"},
    4: {"back": (44, 146, 116), "light": (214, 255, 232), "accent": (112, 240, 192),
        "dark": (118, 154, 144), "music": "deep"},
    5: {"back": (196, 74, 124), "light": (255, 228, 238), "accent": (255, 146, 188),
        "dark": (164, 126, 144), "music": "ember"},
}
# Each crystal of a level sings its own note when it is lit.
NOTES = (1, 1.125, 1.25, 1.5, 1.667, 2, 2.25, 2.5)


def rgb(color, **more):
    return {"red": color[0], "green": color[1], "blue": color[2], **more}


def packed(color, alpha=255):
    return color[0] << 24 | color[1] << 16 | color[2] << 8 | alpha


def mixed(a, b, share):
    return tuple(round(x + (y - x) * share) for x, y in zip(a, b))


def kinds(color):
    return [name for part, name in KINDS.items() if color & part]


def sprite(atlas, frame, size, layer, color=WHITE, **more):
    width, height = size if isinstance(size, tuple) else (size, size)
    return {"atlas": atlas, "frame": frame, "width": width, "height": height, "layer": layer,
            **rgb(color), **more}


def piece(name, layer, color=WHITE, size=CELL, **more):
    # (The pictures keep a little room at their edges: 2.1 units for the 2 of a cell.)
    return sprite("pieces", art.PIECE[name], round(size * 1.05, 2), LAYER[layer], color, **more)


def icon(name, size, layer, color=WHITE, **more):
    return sprite("icons", art.ICON[name], size, layer, color, screen=True, **more)


def anchor(x, y, dx=0, dy=0):
    return {"anchor_x": x, "anchor_y": y, "offset_x": dx, "offset_y": dy}


class Scene:
    def __init__(self, name):
        self.name, self.entities, self.names = name, [], set()

    def add(self, name, prefab=None, **components):
        """An entity. The dot in the name of a component is written as a double underscore; a
        component that is None is left out."""
        if name in self.names:
            raise ValueError(f"{self.name}: two entities are named {name}")
        self.names.add(name)
        entity = {"name": name}
        if prefab:
            entity["prefab"] = prefab
        made = {key.replace("__", "."): value for key, value in components.items()
                if value is not None}
        if made:
            entity["components"] = made
        self.entities.append(entity)

    def data(self):
        return {"schema_version": 1, "name": self.name, "entities": self.entities}

    def text(self, name, string, place, size, color, text=None, **more):
        """A line of text, its middle at a place of the window."""
        self.add(name, transform2d__Position={}, transform2d__Anchor=place,
                 text2d__Text={"string": string, "font": "font", "size": size, "pivot_x": 0.5,
                               "pivot_y": 0.5, "screen": True, **rgb(color), **(text or {})},
                 **more)

    def take(self, entities):
        """Adds entities the kit made."""
        for entity in entities:
            if entity["name"] in self.names:
                raise ValueError(f"{self.name}: two entities are named {entity['name']}")
            self.names.add(entity["name"])
            self.entities.append(entity)


class Board:
    """The scene of a level."""

    def __init__(self, world, number, place, text, after):
        self.world, self.number, self.after = world, number, after
        self.place = place  # from 1, all worlds together
        self.level = parse(text)
        self.solution = solve(self.level, 400000)
        if self.solution is None:
            raise ValueError(f"level {world}-{number} has no solution")
        self.par = self.solution.par
        self.two = self.par + max(2, (self.par + 1) // 2)  # the most taps for two stars
        self.scene = Scene(f"level_{world}_{number:02d}")
        self.colors = WORLDS[world]
        self.accent = self.colors["accent"]
        self.pale = mixed(self.accent, WHITE, 0.55)
        self.beams = 0

    def light_of(self, color):
        return LIGHT.get(color, self.colors["light"])

    def at(self, cell):
        return {"x": (cell[0] - (self.level.columns - 1) / 2) * CELL,
                "y": (cell[1] - (self.level.rows - 1) / 2) * CELL}

    def build(self):
        self.view()
        self.floor()
        for kind, make in (("crystal", self.crystal), ("lamp", self.lamp),
                           ("prism", self.prism), ("mirror", self.mirror),
                           ("fixed", self.mirror), ("slider", self.slider), ("door", self.door),
                           ("filter", self.glass)):
            for index, one in enumerate(self.level.of(kind)):
                make(index, one)
        self.cursor()
        self.hint()
        self.rules()
        self.interface()
        return self.scene

    # --- the board ---------------------------------------------------------------------------

    def area(self):
        return self.level.columns * CELL + 30, self.level.rows * CELL + 30

    def view(self):
        add = self.scene.add
        wide, high = self.area()
        add("camera", transform2d__Position={}, camera2d__Camera={},
            camera2d__CameraFit={"width": wide, "height": high, "margin_top": 130,
                                 "margin_bottom": 130, "margin_left": 8, "margin_right": 8,
                                 "max_zoom": 1.1},
            light2d__Ambient=rgb(self.colors["dark"]),
            postfx__Effects={"bloom": 0.55, "vignette": 0.55, "vignette_size": 0.45,
                             "grain": 0.05})
        add("backdrop", transform2d__Position={},
            sprite2d__Sprite=sprite("facets", 0, (1350, 2400), LAYER["backdrop"],
                                    self.colors["back"], unlit=True),
            sprite2d__Parallax={"x": 0, "y": 0, "zoom": 0.62})
        add("dust", transform2d__Position={},
            particles2d__Emitter={"rate": 5, "lifetime": 7, "speed": 9, "speed_spread": 7,
                                  "wander": 12, "area_width": 900, "area_height": 1500,
                                  "size": 4, "end_size": 7, **rgb(self.accent, alpha=90),
                                  "unlit": True, "layer": LAYER["backdrop"] + 1, "max": 48})

    def floor(self):
        add, level = self.scene.add, self.level
        add("board", transform2d__Position={},
            grid2d__Grid={"id": "board", "columns": level.columns, "rows": level.rows,
                          "cell_width": CELL, "cell_height": CELL})
        half_w, half_h = level.columns * CELL / 2, level.rows * CELL / 2
        for name, x, y in (("left", -1, 0), ("right", 1, 0), ("top", 0, -1), ("bottom", 0, 1)):
            add("edge_" + name,
                transform2d__Position={"x": x * (half_w + 10), "y": y * (half_h + 10)},
                collision2d__Collider={"width": 20 if x else half_w * 2 + 40,
                                       "height": 20 if y else half_h * 2 + 40,
                                       "layer": ["solid"]})
        walls = {p["at"] for p in level.of("wall")}
        for row in range(level.rows):
            for col in range(level.columns):
                self.cell(col, row, (col, row) in walls)

    def cell(self, col, row, wall):
        """A cell of the floor, or a block: they come in one after the other from the middle."""
        away = (abs(col - (self.level.columns - 1) / 2) + abs(row - (self.level.rows - 1) / 2))
        color = self.colors["back"]
        self.scene.add(
            f"cell_{col}_{row}", transform2d__Position=self.at((col, row)),
            transform2d__Scale={"factor": 0},
            tween2d__Tween={"field": "transform2d.Scale.factor", "from": 0, "to": 1,
                            "delay": round(1.6 * away), "ticks": 20, "easing": 4 if wall else 2},
            sprite2d__Sprite=piece("wall", "tile", mixed(color, WHITE, 0.45)) if wall
            else piece("tile", "tile", color),
            collision2d__Collider={"width": 88, "height": 88, "layer": ["solid"]}
            if wall else None)

    def grid_pos(self, cell, **more):
        return {"grid": "board", "col": cell[0], "row": cell[1], **more}

    # --- light -------------------------------------------------------------------------------

    def beam(self, color, direction):
        """The light of a lamp, of a crystal or of a prism; something turns it on."""
        return {"on": False, "angle": direction * 90, "range": 6000, "bounces": 60,
                "mirrors": ["mirror"], "stops": ["solid"], "heat": 6, "kinds": kinds(color),
                "atlas": "beam", "thickness": 46, "white_core": 0.3, "flare": 34, "glint": 26,
                "light": 190, "color": packed(self.light_of(color), 235),
                "layer": LAYER["beam"], "additive": True}

    def sparks(self, source, color):
        """Sparks where the beam of the entity tagged source ends."""
        name = f"sparks_{self.beams}"
        self.beams += 1
        self.scene.add(name, "sparks", tag__Tag={"tag": name},
                       particles2d__Emitter=rgb(self.light_of(color)),
                       bind__Bind={"from": source})
        for axis in "xy":
            self.scene.add(f"{name}_{axis}", bind__Bind={
                "source": f"beam2d.Beam.end_{axis}", "from": source, "onto": name,
                "target": f"transform2d.Position.{axis}", "copy": True})

    def lamp(self, index, lamp):
        add, tag = self.scene.add, f"lamp_{index}"
        turns = "mover" in lamp
        heading = lamp["start"] if turns else lamp["dir"]
        color = self.light_of(lamp["color"])
        if turns:
            add(f"{tag}_base", transform2d__Position=self.at(lamp["at"]),
                sprite2d__Sprite=piece("turning_base", "base", self.accent))
        add(tag, "turning_lamp" if turns else "lamp", tag__Tag={"tag": tag},
            transform2d__Position=self.at(lamp["at"]),
            transform2d__Rotation={"angle": heading * 90},
            grid2d__GridPos=self.grid_pos(lamp["at"]),
            sprite2d__Sprite=piece("lamp", "piece", color),
            light2d__Light={"radius": 230, **rgb(color), "intensity": 0.55},
            beam2d__Beam=self.beam(lamp["color"], heading),
            tween2d__Settle={"toward": heading * 90} if turns else None)
        self.sparks(tag, lamp["color"])

    def crystal(self, index, crystal):
        add, tag = self.scene.add, f"crystal_{index}"
        color, place = self.light_of(crystal["color"]), self.at(crystal["at"])
        shines = crystal["emits"] is not None
        kind = "relay" if shines else "gem"
        turned = {"angle": crystal["emits"] * 90} if shines else None
        add(tag, "shining_crystal" if shines else "crystal", tag__Tag={"tag": tag},
            transform2d__Position=place, transform2d__Rotation=turned,
            grid2d__GridPos=self.grid_pos(crystal["at"]),
            sprite2d__Sprite=piece(kind, "piece", color),
            beam2d__Heat={"takes": kinds(crystal["color"])},
            sound__OnChange={"pitch": NOTES[index % len(NOTES)]},
            beam2d__Beam=self.beam(crystal["color"], crystal["emits"]) if shines else None)
        add(f"{tag}_lit", "lit", transform2d__Position=place, transform2d__Rotation=turned,
            sprite2d__Sprite=piece(kind + "_lit", "glow", mixed(color, WHITE, 0.25), unlit=True,
                                   alpha=0),
            bind__Bind={"from": tag})
        add(f"{tag}_halo", "halo", transform2d__Position=place,
            light2d__Light={"radius": 250, **rgb(color), "intensity": 0},
            bind__Bind={"from": tag})
        add(f"{tag}_motes", "motes", transform2d__Position=place,
            particles2d__Emitter=rgb(color), bind__Bind={"from": tag})
        add(f"{tag}_burst", "burst", transform2d__Position=place,
            particles2d__Emitter=rgb(color))
        if crystal["label"]:
            self.mark(f"{tag}_mark", crystal["at"], crystal["label"])
        if shines:
            self.sparks(tag, crystal["color"])

    def mark(self, name, cell, label):
        """The sign that a door shares with the crystal that opens it."""
        place = self.at(cell)
        self.scene.add(name, transform2d__Position={"x": place["x"] + 33, "y": place["y"] + 33},
                       sprite2d__Sprite=piece(f"mark{'abcd'.index(label)}", "mark", self.accent,
                                              36, unlit=True))

    def prism(self, index, prism):
        add, tag, place = self.scene.add, f"prism_{index}", self.at(prism["at"])
        add(tag, "prism", tag__Tag={"tag": tag}, transform2d__Position=place,
            transform2d__Rotation={"angle": prism["dir"] * 90},
            sprite2d__Sprite=piece("prism", "piece"))
        for part, side in ((1, 3), (2, 0), (4, 1)):
            name = f"{tag}_{KINDS[part]}"
            add(f"{name}_tip", transform2d__Position=place,
                transform2d__Rotation={"angle": (prism["dir"] + side) % 4 * 90},
                sprite2d__Sprite=piece("tip", "glow", LIGHT[part], unlit=True, alpha=210))
            add(name, tag__Tag={"tag": name}, transform2d__Position=place,
                beam2d__Beam=self.beam(part, (prism["dir"] + side) % 4),
                bind__Bind={"source": "beam2d.Heat.kinds", "from": tag, "mask": part,
                            "target": "beam2d.Beam.on", "copy": True})
            self.sparks(name, part)

    # --- what light meets --------------------------------------------------------------------

    def mirror(self, _, mirror):
        turns = mirror["kind"] == "mirror"
        angle = 45 * (mirror["start"] if turns else mirror["state"])
        self.scene.add(f"mirror_{mirror['at'][0]}_{mirror['at'][1]}",
                       "mirror" if turns else "fixed_mirror",
                       transform2d__Position=self.at(mirror["at"]),
                       transform2d__Rotation={"angle": angle},
                       grid2d__GridPos=self.grid_pos(mirror["at"]),
                       sprite2d__Sprite=piece("mirror" if turns else "fixed", "piece", self.pale),
                       tween2d__Settle={"toward": angle} if turns else None)

    def slider(self, index, slider):
        """A mirror on a rail: each tap takes it to the next stop. Its number says which; a track
        read at that number gives the cell, and it glides there."""
        add, stops = self.scene.add, slider["stops"]
        along = 0 if stops[0][1] == stops[1][1] else 1  # 0: the rail is level, 1: upright
        for step in range(min(stops)[along], max(stops)[along]):
            place = self.at((step + 0.5, stops[0][1]) if along == 0 else (stops[0][0], step + 0.5))
            add(f"rail_{index}_{step}", transform2d__Position=place,
                transform2d__Rotation={"angle": along * 90},
                sprite2d__Sprite=sprite("pieces", art.PIECE["rail"], (CELL * 1.05, CELL * 1.05),
                                        LAYER["rail"], self.accent))
        for number, stop in enumerate(stops):
            add(f"stop_{index}_{number}", transform2d__Position=self.at(stop),
                sprite2d__Sprite=piece("rail_stop", "rail", self.accent))
        track = {"field": "grid2d.GridPos." + ("col", "row")[along], "smooth": False,
                 "loop": True, "clock": "rules.Number.value", "keys": len(stops) + 1}
        for number, stop in enumerate(stops + stops[:1]):
            track[f"t{number}"], track[f"v{number}"] = number, stop[along]
        tag = f"slider_{index}"
        add(tag, "slider", tag__Tag={"tag": tag}, transform2d__Position=self.at(stops[0]),
            transform2d__Rotation={"angle": 45 * slider["state"]},
            grid2d__GridPos=self.grid_pos(stops[0], glide=0.25), tween2d__Track=track,
            sprite2d__Sprite=piece("slider_mirror", "piece", self.pale))
        axis = "transform2d.Position." + "xy"[along]
        add(f"{tag}_base", transform2d__Position=self.at(stops[0]),
            transform2d__Rotation={"angle": along * 90},
            sprite2d__Sprite=piece("slider_base", "base", self.accent),
            bind__Bind={"source": axis, "from": tag, "target": axis, "copy": True})

    def door(self, index, door):
        """Closed while its crystal is dark (see prefabs.py for how)."""
        add, place = self.scene.add, self.at(door["at"])
        keys = [f"crystal_{i}" for i, c in enumerate(self.level.of("crystal"))
                if c["label"] == door["label"]]
        if len(keys) != 1:
            raise ValueError(f"{self.scene.name}: the door {door['label']} needs one crystal")
        add(f"door_{index}", "door", transform2d__Position=place,
            sprite2d__Sprite=piece("door_open", "base", self.accent),
            bind__Bind={"from": keys[0]})
        add(f"door_{index}_bars", "door_bars", transform2d__Position=place,
            sprite2d__Sprite=piece("door", "piece", mixed(self.accent, WHITE, 0.3)),
            bind__Bind={"from": keys[0]})
        self.mark(f"door_{index}_mark", door["at"], door["label"])

    def glass(self, index, glass):
        color = LIGHT[glass["lets"]]
        self.scene.add(f"glass_{index}", "glass", transform2d__Position=self.at(glass["at"]),
                       sprite2d__Sprite=piece("glass", "glow", color, unlit=True, alpha=200),
                       beam2d__Filter={"lets": kinds(glass["lets"]), "tint": packed(color)})

    # --- playing -----------------------------------------------------------------------------

    def cursor(self):
        """The cell under the pointer; a frame shows it when the keys or a pad move it."""
        add = self.scene.add
        add("cursor", "cursor", tag__Tag={"tag": "cursor"})
        add("focus", "focus", tag__Tag={"tag": "focus"},
            sprite2d__Sprite=piece("cursor", "cursor", self.accent, unlit=True, alpha=0))
        for axis in ("col", "row"):
            add(f"focus_{axis}", bind__Bind={"source": f"grid2d.GridCursor.{axis}",
                                             "from": "cursor", "onto": "focus",
                                             "target": f"grid2d.GridPos.{axis}", "copy": True})
        if self.number == 1:  # the first board of a world shows what to touch
            first = taps(self.level, self.solution.states)[0][0]
            place = self.at(first["stops"][0] if first["kind"] == "slider" else first["at"])
            add("finger_ring", "finger_ring", transform2d__Position=place)
            add("finger", "finger",
                transform2d__Position={"x": place["x"] + 6, "y": place["y"] + 12})

    def hint(self):
        """Where each piece that matters has to be, shown over the board."""
        for mover, state in zip(self.level.movers, self.solution.states):
            if state is None:
                continue
            cell, name, angle = mover["at"], "slider_mirror", 45 * state
            if mover["kind"] == "slider":
                cell, angle = mover["stops"][state], 45 * mover["state"]
            elif mover["kind"] == "lamp":
                name, angle = "lamp", 90 * state
            self.scene.add(f"ghost_{mover['mover']}", "ghost", transform2d__Position=self.at(cell),
                           transform2d__Rotation={"angle": angle},
                           sprite2d__Sprite=piece(name, "ghost", self.accent, 124, unlit=True,
                                                  alpha=190))

    def rules(self):
        add, crystals = self.scene.add, len(self.level.of("crystal"))
        add("level", "level")
        add("lit", tag__Tag={"tag": "lit"},
            grid2d__Zone={"grid": "board", "columns": self.level.columns,
                          "rows": self.level.rows, "match_field": "beam2d.Heat.hot",
                          "match_value": 1})
        add("charge", "charge")
        add("charge_goal", bind__Bind={"source": "grid2d.Zone.count", "from": "lit",
                                       "onto": "charge", "target": "tween2d.Settle.toward",
                                       "low": crystals - 1, "high": crystals})
        add("solved", "solved")
        add("moves", tag__Tag={"tag": "moves"}, rules__Number={})
        for action in ("turn_mirror", "turn_lamp", "slide"):
            add(action, "do_" + action)
            add(f"{action}_counts", "counts", rules__OnAction={"action": action})
        add("stars", tag__Tag={"tag": "stars"}, rules__Number={"value": 3})
        for left, most in ((2, self.par), (1, self.two)):
            add(f"past_{left + 1}", "past", rules__Watch={"min": most + 1,
                                                          "action": f"lose_{left + 1}"})
            add(f"left_{left}", "left", rules__OnAction={"action": f"lose_{left + 1}",
                                                         "value": left})
        add("hint", "hint")
        add("hint_counts", "counts", rules__OnAction={"action": "hint_used", "value": 3})
        add("touched", "touched")
        for count in (1, 2, 3):
            add(f"won_{count}", "won_star",
                rules__Watch={"min": count, "action": f"star_{count}"})
        for action, sound, more in (("turn_mirror", "turn", {"pitch_spread": 0.06}),
                                    ("turn_lamp", "turn", {"pitch": 0.75}),
                                    ("slide", "slide", {}), ("hint", "hint", {}),
                                    ("solved", "success", {}), ("star_1", "star", {}),
                                    ("star_2", "star", {"pitch": 1.125}),
                                    ("star_3", "star", {"pitch": 1.25})):
            add(f"plays_{action}", sound__Sound={"sound": sound, "action": action, **more})

    def kept(self, kit, page):
        """What the kit gives to a level: the pause, what is saved, the ways out."""
        place, name = self.place, self.scene.name
        made = kit.pause(restart=name, levels=page)
        made.append(kit.thing("ended", {"tag.Tag": {"tag": "ended"},
                                        "toggle.Toggle": {"turn_on": "solved"}}))
        made += kit.kept("progress")
        made[-1]["components"]["rules.OnAction"] = {
            "action": "solved", "own": True, "field": "rules.Number.value", "value": place}
        made += kit.kept(f"stars_{place}")
        made[-1]["components"]["rules.OnAction"] = {
            "action": "solved", "own": True, "field": "rules.Number.value", "from": "stars",
            "from_field": "rules.Number.value"}
        self.scene.take(made + kit.go("won", {"next_level": self.after}) + kit.fade_in()
                        + kit.music(WORLDS[self.world]["music"]))

    # --- the interface -----------------------------------------------------------------------

    def interface(self):
        add, text, accent = self.scene.add, self.scene.text, self.accent
        text("title", "level", anchor(0, 0, 24, 46), 42, self.pale,
             {"value": self.place, "pivot_x": 0})
        text("world", f"world.{self.world}", anchor(0, 0, 24, 82), 20, accent, {"pivot_x": 0})
        text("moves_text", "moves", anchor(0.5, 0, -8, 92), 30, self.pale, {"pivot_x": 1},
             bind__Bind={"source": "rules.Number.value", "from": "moves",
                         "target": "text2d.Text.value", "copy": True})
        text("par_text", "par", anchor(0.5, 0, 0, 93), 22, accent,
             {"value": self.par, "pivot_x": 0})
        for count in (1, 2, 3):
            place = anchor(0.5, 0, (count - 2) * 44, 46)
            add(f"top_back_{count}", transform2d__Position={}, transform2d__Anchor=place,
                sprite2d__Sprite=icon("star_empty", 42, 20, accent))
            add(f"top_star_{count}", transform2d__Position={}, transform2d__Anchor=place,
                sprite2d__Sprite=icon("star", 42, 21, GOLD),
                bind__Bind={"source": "rules.Number.value", "from": "stars", "low": count - 1,
                            "high": count, "target": "sprite2d.Sprite.alpha", "out_high": 255})
        for order, (name, x) in enumerate((("restart", -90), ("hint", 90))):
            self.button(f"button_{name}", "play_button", order, anchor(0.5, 1, x, -66), 76, name,
                        name, "playing")
        text("hint_price", "hint.price", anchor(0.5, 1, 90, -16), 17, accent,
             phase__ShowIn={"phases": ["playing"]})
        add("play_menu", "play_menu")
        add("won_menu", "won_menu")
        add("won_veil", "won_veil")
        add("won_band", "won_band", transform2d__Anchor=anchor(0.5, 0.5, 0, 8),
            sprite2d__Sprite=icon("plain", (3000, 330), 40, mixed((4, 6, 14), self.colors["back"],
                                                                 0.12), alpha=0))
        for side in (-1, 1):
            add(f"won_edge_{side + 1}", "won_part",
                transform2d__Anchor=anchor(0.5, 0.5, 0, 8 + side * 165),
                sprite2d__Sprite=icon("plain", (3000, 2), 41, accent, alpha=170))
        for count in (1, 2, 3):
            size, high = (134, -64) if count == 2 else (106, -40)
            place, at = anchor(0.5, 0.5, (count - 2) * 128, high), 24 + 16 * count
            add(f"won_back_{count}", "won_part", transform2d__Anchor=place,
                sprite2d__Sprite=icon("star_empty", size, 41, accent))
            add(f"won_star_{count}", "won_part", transform2d__Anchor=place,
                transform2d__Scale={"factor": 0},
                sprite2d__Sprite=icon("star", size, 42, GOLD),
                tween2d__Track={"field": "transform2d.Scale.factor", "start": f"star_{count}",
                                "keys": 4, "t0": 0, "v0": 0, "t1": at, "v1": 0, "t2": at + 9,
                                "v2": 1.35, "t3": at + 18, "v3": 1})
        for order, (name, x, size, action) in enumerate((("restart", -128, 76, "restart"),
                                                         ("next", 0, 108, "next_level"),
                                                         ("levels", 128, 76, "to_levels"))):
            self.button(f"won_{name}", "won_button", order, anchor(0.5, 0.5, x, 96), size, name,
                        action, "won")

    def button(self, name, prefab, order, place, size, picture, action, phase):
        add = self.scene.add
        add(name, prefab, transform2d__Anchor=place,
            sprite2d__Sprite=icon("button", size, 43, self.accent),
            ui__Button={"order": order, "action": action, "width": size, "height": size})
        add(f"{name}_icon", transform2d__Position={}, transform2d__Anchor=place,
            sprite2d__Sprite=icon(picture, round(size * 0.86), 44),
            phase__ShowIn={"phases": [phase]})

    # --- a player who knows the answer -------------------------------------------------------

    def scenario(self, name=None, screen=None, extra=None):
        """The taps the solver found, made with the pointer: the level must be won with three
        stars. extra: cells to tap before, for nothing."""
        inputs, tick = [], 60
        for cell in self.tapped(extra):
            x, y = self.pointer(cell, *(screen or (WIDTH, HEIGHT)))
            inputs += [{"tick": tick, "action": "pointer_x", "value": x},
                       {"tick": tick, "action": "pointer_y", "value": y},
                       {"tick": tick + 1, "action": "menu_click", "value": 1},
                       {"tick": tick + 3, "action": "menu_click", "value": 0}]
            tick += 14
        # A crystal takes a quarter of a second to light, and may wait for another.
        end = tick + 70 + 22 * len(self.level.of("crystal"))
        made = {"schema_version": 1, "name": name or f"solve_{self.world}_{self.number:02d}",
                "scene": self.scene.name, "ticks": end}
        if screen:
            made["screen"] = {"width": screen[0], "height": screen[1]}
        made["inputs"] = inputs
        made["expect"] = [{"at": 58, "check": "level.phase.Phase.current == 0"},
                          "level.phase.Phase.current == 1",
                          f"moves.rules.Number.value == {self.par}",
                          f"kept_stars_{self.place}.records.Record.best == 3",
                          f"kept_progress.records.Record.best == {self.place}"]
        return made

    def tapped(self, extra=None):
        cells = list(extra or ())
        for mover, count in taps(self.level, self.solution.states):
            for step in range(count):
                cells.append(mover["stops"][step % len(mover["stops"])]
                             if mover["kind"] == "slider" else mover["at"])
        return cells

    def pointer(self, cell, width, height):
        """Where a cell is in the window (as camera2d.CameraFit puts it), whose width stays and
        whose height follows the shape of the screen."""
        width, height = WIDTH, round(WIDTH / min(max(width / height, 0.4), 0.8))
        wide, high = self.area()
        zoom = min((width - 16) / wide, (height - 260) / high, 1.1)
        place = self.at(cell)
        return round(width / 2 + place["x"] * zoom, 1), round(height / 2 + place["y"] * zoom, 1)
