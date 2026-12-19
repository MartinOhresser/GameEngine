"""What the pieces, the rules and the interface of every level of prisme have in common."""
import art
from scenes import LAYER, piece

CENTRE = {"transform2d.Position": {}}
FILL = {"transform2d.Position": {}, "transform2d.Anchor": {"anchor_x": 0.5, "anchor_y": 0.5}}
NIGHT = {"atlas": "icons", "frame": art.ICON["plain"], "width": 3000, "height": 3000,
         "screen": True, "red": 4, "green": 6, "blue": 14}

# What was just tapped: the entity the cursor points to.
TAPPED = {"own": False, "source": "cursor", "link": "grid2d.GridCursor.pressed_on", "add": True}


def heat(target, low, high, out_low, out_high):
    """Follows how hot a crystal is (the entity the Bind names in from)."""
    return {"source": "beam2d.Heat.amount", "target": target, "low": low, "high": high,
            "out_low": out_low, "out_high": out_high}


def solid(size):
    return {"collision2d.Collider": {"width": size, "height": size, "layer": ["solid"]}}


def glass_of(half):
    """The face of a mirror, turned with it."""
    return {"collision2d.Shape": {"on": True, "round": False, "local": True, "start_x": -half,
                                  "end_x": half, "layer": ["mirror"]}}


def board():
    return {
        # The light comes on once the board is there.
        "lamp": {**CENTRE, **solid(70),
                 "tween2d.Track": {"field": "beam2d.Beam.on", "keys": 2, "t0": 34, "v0": 0,
                                   "t1": 35, "v1": 1, "smooth": False, "let_go": True}},
        "crystal": {**CENTRE, **solid(62),
                    "beam2d.Heat": {"melts": 0, "cool": 4, "max": 1, "hot_at": 0.5, "all": True,
                                    "only": True},
                    "sound.OnChange": {"sound": "crystal", "field": "beam2d.Heat.hot", "at": 0.5,
                                       "crosses": True, "volume": 0.7}},
        "lit": {**CENTRE, "bind.Bind": heat("sprite2d.Sprite.alpha", 0, 1, 0, 255)},
        "halo": {**CENTRE, "bind.Bind": heat("light2d.Light.intensity", 0, 1, 0, 0.9)},
        "motes": {**CENTRE,
                  "particles2d.Emitter": {"rate": 7, "lifetime": 1.4, "speed": 26,
                                          "speed_spread": 14, "wander": 20, "area_width": 40,
                                          "area_height": 40, "size": 6, "end_size": 2,
                                          "unlit": True, "layer": LAYER["dust"], "max": 16},
                  "bind.Bind": {"source": "beam2d.Heat.hot", "copy": True,
                                "target": "particles2d.Emitter.active"}},
        "sparks": {"transform2d.Position": {"y": -5000},
                   "particles2d.Emitter": {"rate": 16, "lifetime": 0.5, "lifetime_spread": 0.3,
                                           "speed": 60, "speed_spread": 50, "drag": 0.6,
                                           "size": 5, "end_size": 1, "unlit": True,
                                           "layer": LAYER["dust"], "max": 24},
                   "bind.Bind": {"source": "beam2d.Beam.on", "copy": True,
                                 "target": "particles2d.Emitter.active"}},
        # When the level is won, every crystal bursts into sparks.
        "burst": {**CENTRE,
                  "particles2d.Emitter": {"active": False, "rate": 0, "burst": 26, "lifetime": 1.1,
                                          "lifetime_spread": 0.6, "speed": 190,
                                          "speed_spread": 150, "drag": 0.7, "size": 9,
                                          "end_size": 2, "unlit": True, "layer": LAYER["dust"],
                                          "max": 30},
                  "bind.Bind": {"source": "phase.Phase.current", "from": "level", "copy": True,
                                "target": "particles2d.Emitter.active"}},
        "prism": {**CENTRE, **solid(60), "beam2d.Heat": {"melts": 0, "cool": 4, "max": 1}},
        "fixed_mirror": {**CENTRE, **glass_of(40)},
        "mirror": {**CENTRE, **glass_of(36), "grid2d.Press": {"action": "turn_mirror"},
                   "tween2d.Settle": {"field": "transform2d.Rotation.angle", "rate": 0.22}},
        "slider": {**CENTRE, **glass_of(36), "grid2d.Press": {"action": "slide"},
                   "rules.Number": {}},
        # A door stands in the way of light while its crystal is dark; once it is lit, the door
        # is on the layer "open" (the third one), which stops nothing.
        "door": {**CENTRE, **solid(86),
                 "bind.Bind": {"source": "beam2d.Heat.hot", "target": "collision2d.Collider.layer",
                               "out_low": 1, "out_high": 4}},
        "door_bars": {**CENTRE, "bind.Bind": heat("sprite2d.Sprite.alpha", 0.2, 0.7, 255, 0)},
        "glass": {**CENTRE, **solid(74)},
    }


def extended():
    """Prefabs made from another one."""
    return {
        "turning_lamp": ("lamp", {
            "grid2d.Press": {"action": "turn_lamp"},
            "tween2d.Settle": {"field": "transform2d.Rotation.angle", "rate": 0.22},
            "bind.Bind": {"source": "transform2d.Rotation.angle", "target": "beam2d.Beam.angle",
                          "copy": True}}),
        "shining_crystal": ("crystal", {
            "bind.Bind": {"source": "beam2d.Heat.hot", "target": "beam2d.Beam.on",
                          "copy": True}}),
    }


def rules():
    return {
        "cursor": {"grid2d.GridCursor": {"grid": "board", "pointer_x": "pointer_x",
                                         "pointer_y": "pointer_y", "click": "click",
                                         "left": "left", "right": "right", "up": "up",
                                         "down": "down", "accept": "accept"},
                   "phase.ActiveIn": {"phases": ["playing"]}},
        "focus": {**CENTRE, "grid2d.GridPos": {"grid": "board", "glide": 0.5},
                  "bind.Bind": {"source": "grid2d.GridCursor.keyed", "from": "cursor",
                                "target": "sprite2d.Sprite.alpha", "out_high": 230}},
        "level": {"tag.Tag": {"tag": "level"}, "phase.Phase": {"current": "playing"},
                  "phase.Transition": {"action": "solved", "from": ["playing"], "from_any": False,
                                       "to": "won"}},
        # Goes to 1 while every crystal is lit, back to 0 when one goes out: the level is won once
        # it is nearly there, so light that only passes does not count.
        "charge": {"tag.Tag": {"tag": "charge"}, "rules.Number": {},
                   "tween2d.Settle": {"field": "rules.Number.value", "rate": 0.1}},
        "solved": {"rules.Watch": {"own": False, "source": "charge",
                                   "field": "rules.Number.value", "min": 0.95,
                                   "action": "solved", "once": True}},
        "do_turn_mirror": {"rules.OnAction": {"action": "turn_mirror", **TAPPED,
                                              "field": "tween2d.Settle.toward", "value": 45}},
        "do_turn_lamp": {"rules.OnAction": {"action": "turn_lamp", **TAPPED,
                                            "field": "tween2d.Settle.toward", "value": 90}},
        "do_slide": {"rules.OnAction": {"action": "slide", **TAPPED,
                                        "field": "rules.Number.value", "value": 1}},
        "counts": {"rules.OnAction": {"source": "moves", "field": "rules.Number.value",
                                      "value": 1, "add": True}},
        "past": {"rules.Watch": {"own": False, "source": "moves", "field": "rules.Number.value",
                                 "once": True}},
        "left": {"rules.OnAction": {"source": "stars", "field": "rules.Number.value"}},
        "hint": {"tag.Tag": {"tag": "hint"}, "toggle.Toggle": {"action": "hint"},
                 "phase.ActiveIn": {"phases": ["playing"]},
                 "rules.Watch": {"field": "toggle.Toggle.times", "min": 1, "action": "hint_used",
                                 "once": True}},
        "ghost": {**CENTRE, "toggle.ShownBy": {"toggle": "hint"}},
        # The finger that shows what to touch goes at the first tap.
        "touched": {"tag.Tag": {"tag": "touched"}, "toggle.Toggle": {"action": "first_tap"},
                    "rules.Watch": {"own": False, "source": "moves",
                                    "field": "rules.Number.value", "min": 1,
                                    "action": "first_tap", "once": True}},
        "finger": {**CENTRE, "sprite2d.Sprite": piece("finger", "cursor", size=92, unlit=True),
                   "tween2d.Track": {"field": "transform2d.Scale.factor", "keys": 4, "loop": True,
                                     "t0": 0, "v0": 1.12, "t1": 22, "v1": 0.92, "t2": 32,
                                     "v2": 1.12, "t3": 70, "v3": 1.12},
                   "toggle.ShownBy": {"toggle": "touched", "inverse": True}},
        "finger_ring": {**CENTRE,
                        "sprite2d.Sprite": piece("ring", "ghost", size=96, unlit=True,
                                                 additive=True, alpha=170),
                        "tween2d.Track": {"field": "transform2d.Scale.factor", "keys": 3,
                                          "loop": True, "t0": 0, "v0": 0.5, "t1": 22, "v1": 0.55,
                                          "t2": 70, "v2": 1.25},
                        "toggle.ShownBy": {"toggle": "touched", "inverse": True}},
        "won_star": {"rules.Watch": {"own": False, "source": "stars",
                                     "field": "rules.Number.value", "once": True},
                     "phase.ActiveIn": {"phases": ["won"]}, "transform2d.Disabled": {}},
        "won_counts": {"rules.OnAction": {"source": "result", "field": "rules.Number.value",
                                          "value": 1, "add": True}},
    }


def interface():
    button = art.ICON["button"]
    return {
        "play_button": {**CENTRE, "ui.Button": {"menu": "play_menu", "normal_frame": button,
                                                "focus_frame": button},
                        "phase.ShowIn": {"phases": ["playing"]}},
        "won_button": {**CENTRE, "ui.Button": {"menu": "won_menu", "normal_frame": button,
                                               "focus_frame": art.ICON["button_focus"]},
                       "phase.ShowIn": {"phases": ["won"]}},
        "won_part": {**CENTRE, "phase.ShowIn": {"phases": ["won"]}},
        "won_veil": {**FILL, "sprite2d.Sprite": {**NIGHT, "layer": 40, "alpha": 0},
                     "tween2d.Track": {"field": "sprite2d.Sprite.alpha", "start": "solved",
                                       "keys": 3, "t0": 0, "v0": 0, "t1": 30, "v1": 0, "t2": 55,
                                       "v2": 70}},
        "won_band": {**FILL, "phase.ShowIn": {"phases": ["won"]},
                     "tween2d.Track": {"field": "sprite2d.Sprite.alpha", "start": "solved",
                                       "keys": 3, "t0": 0, "v0": 0, "t1": 30, "v1": 0, "t2": 50,
                                       "v2": 205}},
        "play_menu": {"ui.Menu": {"group": "play_menu", "use_pointer": True,
                                  "pointer_x": "pointer_x", "pointer_y": "pointer_y",
                                  "click": "click"}},
        "won_menu": {"ui.Menu": {"group": "won_menu", "focused": 1, "left": "left",
                                 "right": "right", "accept": "accept", "use_pointer": True,
                                 "pointer_x": "pointer_x", "pointer_y": "pointer_y",
                                 "click": "click"}},
        "leave": {"scene_switch.GoToScene": {"use_action": True, "delay": 18}},
        "fade_in": {**FILL, "sprite2d.Sprite": {**NIGHT, "layer": 90},
                    "tween2d.Tween": {"field": "sprite2d.Sprite.alpha", "from": 255, "to": 0,
                                      "ticks": 22, "despawn_when_done": True}},
        "fade_out": {**FILL, "sprite2d.Sprite": {**NIGHT, "layer": 91, "alpha": 0},
                     "bind.Bind": {"source": "scene_switch.GoToScene.waited",
                                   "target": "sprite2d.Sprite.alpha", "high": 18,
                                   "out_high": 255}},
    }


def all_prefabs():
    """{name: the data of its file}."""
    made = {name: {"components": parts}
            for name, parts in {**board(), **rules(), **interface()}.items()}
    for name, (base, parts) in extended().items():
        made[name] = {"extends": base, "components": parts}
    return {name: {"schema_version": 1, "name": name, **data} for name, data in made.items()}
