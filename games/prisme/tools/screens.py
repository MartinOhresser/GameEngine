"""The scenes of prisme that are not levels: what is behind the title, and the ending."""
import math

import art
from scenes import GOLD, HEIGHT, LAYER, LIGHT, WHITE, WORLDS, Scene, anchor, icon, mixed, packed, piece
from scenes import rgb, sprite

# The colours white is made of, as a prism spreads them.
SPREAD = ((255, 70, 70), (255, 150, 60), (255, 226, 80), (90, 255, 130), (80, 220, 255),
          (90, 120, 255), (190, 100, 255))


PAGE = 12        # how many levels a page shows


def ray(color, angle, **more):
    return {"angle": angle, "range": 2200, "bounces": 0, "atlas": "beam", "thickness": 40,
            "white_core": 0.28, "light": 200, "color": packed(color, 235),
            "layer": LAYER["beam"], "additive": True, **more}


def stage(scene, color):
    """A view of 540 by 960 units, a backdrop and its dust."""
    add = scene.add
    add("camera", transform2d__Position={}, camera2d__Camera={},
        camera2d__CameraFit={"width": 540, "height": 960},
        light2d__Ambient=rgb((120, 130, 160)),
        postfx__Effects={"bloom": 0.6, "vignette": 0.5, "vignette_size": 0.45, "grain": 0.05})
    add("backdrop", transform2d__Position={},
        sprite2d__Sprite=sprite("facets", 0, (1350, 2400), LAYER["backdrop"], color, unlit=True),
        sprite2d__Parallax={"x": 0, "y": 0, "zoom": 0.62})
    add("dust", transform2d__Position={},
        particles2d__Emitter={"rate": 6, "lifetime": 8, "speed": 10, "speed_spread": 8,
                              "wander": 12, "area_width": 800, "area_height": 1200, "size": 4,
                              "end_size": 8, **rgb(mixed(color, WHITE, 0.5), alpha=110),
                              "unlit": True, "layer": LAYER["backdrop"] + 1, "max": 60})


def great_prism(scene, x, y, size):
    scene.add("prism", tag__Tag={"tag": "prism"}, transform2d__Position={"x": x, "y": y},
              transform2d__Rotation={"angle": -90},
              collision2d__Collider={"width": size * 0.3, "height": size * 0.3,
                                     "layer": ["solid"]},
              sprite2d__Sprite=sprite("prism", 0, size, LAYER["glow"], (214, 226, 255)))


def title(kit, levels):
    """White light goes into a prism, and comes out as every colour, swaying slowly."""
    scene = Scene("title")
    stage(scene, WORLDS[1]["back"])
    x, y = 0, -110
    great_prism(scene, x, y, 250)
    scene.add("white", transform2d__Position={"x": -700, "y": 130},
              beam2d__Beam=ray((226, 240, 255), 0, toward="prism", stops=["solid"], flare=44))
    for index, color in enumerate(SPREAD):
        low, high = 4 + index * 3.2, 7 + index * 4.4
        scene.add(f"ray_{index}", transform2d__Position={"x": x + 12, "y": y + 6},
                  beam2d__Beam=ray(color, low, thickness=30, light=150),
                  tween2d__Track={"field": "beam2d.Beam.angle", "loop": True, "keys": 3, "t0": 0,
                                  "v0": low, "t1": 420, "v1": high, "t2": 840, "v2": low})
    scene.add("glow", transform2d__Position={"x": x, "y": y},
              light2d__Light={"radius": 420, "red": 220, "green": 232, "blue": 255,
                              "intensity": 0.6})
    scene.take(kit.title(levels[0], resume=levels, name="game.name",
                         more=[("kit.levels", "to_levels")])
               + kit.go("pages", {"to_levels": "world_1"}) + kit.music("dawn"))
    # The page of levels is that of the world where the player is.
    scene.entities[-3 if kit.theme.fade else -2]["components"]["tag.Tag"] = {"tag": "pages_way"}
    scene.take([kit.thing("pages_where", {"bind.Bind": {
        "source": "records.Record.best", "from": "saved_progress", "onto": "pages_way",
        "target": "scene_switch.GoToScene.scene", "low": 0, "high": len(levels) - 1,
        **pages(len(levels))}})])
    return scene


def pages(levels):
    """The numbers of the first and of the last page of levels, for a Bind. (The place of a scene
    in the manifest is its number; a little more than the number itself, so that what is cut off
    to a whole number is never just under it.)"""
    first = levels  # (the pages follow the levels in the manifest)
    return {"out_low": first + 0.01, "out_high": first + 0.01 + (levels - 1) / PAGE}


def ending(kit, levels):
    """The three lights meet in the prism, which gives white back; around it, a crystal for each
    level, as bright as its stars."""
    scene = Scene("ending")
    add, (x, y) = scene.add, (0, -150)
    stage(scene, (96, 100, 150))
    great_prism(scene, x, y, 170)
    start = 50
    for part, turn in ((1, 150), (2, 90), (4, 30)):
        away = math.radians(turn)
        place = {"x": round(x + 152 * math.cos(away), 1), "y": round(y + 152 * math.sin(away), 1)}
        color = LIGHT[part]
        add(f"lamp_{part}", transform2d__Position=place,
            transform2d__Rotation={"angle": turn + 180},
            sprite2d__Sprite=piece("lamp", "piece", color, 64),
            light2d__Light={"radius": 130, **rgb(color), "intensity": 0.6},
            beam2d__Beam=ray(color, turn + 180, on=False, toward="prism", stops=["solid"],
                             flare=30, thickness=34),
            tween2d__Track={"field": "beam2d.Beam.on", "keys": 2, "t0": start, "v0": 0,
                            "t1": start + 1, "v1": 1, "smooth": False})
        start += 34
    whole = start + 20
    add("white", tag__Tag={"tag": "white"}, transform2d__Position={"x": x, "y": y},
        beam2d__Beam=ray((255, 252, 244), -90, on=False, thickness=86, light=420),
        tween2d__Track={"field": "beam2d.Beam.on", "keys": 2, "t0": whole, "v0": 0,
                        "t1": whole + 1, "v1": 1, "smooth": False})
    add("whole_light", transform2d__Position={"x": x, "y": y},
        light2d__Light={"radius": 700, "red": 255, "green": 248, "blue": 232, "intensity": 0},
        tween2d__Track={"field": "light2d.Light.intensity", "keys": 4, "t0": whole, "v0": 0,
                        "t1": whole + 8, "v1": 1.6, "t2": whole + 60, "v2": 0.8,
                        "t3": whole + 61, "v3": 0.8})
    add("fountain", transform2d__Position={"x": x, "y": y},
        particles2d__Emitter={"active": False, "rate": 26, "burst": 60, "lifetime": 2.4,
                              "lifetime_spread": 1, "speed": 190, "speed_spread": 140, "drag": 0.6,
                              "wander": 20, "size": 8, "end_size": 2, "red": 255, "green": 246,
                              "blue": 222, "unlit": True, "layer": LAYER["dust"], "max": 140},
        tween2d__Track={"field": "particles2d.Emitter.active", "keys": 2, "t0": whole, "v0": 0,
                        "t1": whole + 1, "v1": 1, "smooth": False})
    add("ring", transform2d__Position={"x": x, "y": y},
        grid2d__Grid={"id": "ring", "columns": len(levels), "rows": 1, "cell_width": 1,
                      "cell_height": 1})
    for index, (world, _) in enumerate(levels):
        turn = math.tau * index / len(levels) - math.pi / 2 + math.pi / len(levels)
        key = f"stars_{index + 1}"
        color = WORLDS[world]["accent"]
        add(key, tag__Tag={"tag": key}, records__Record={"key": key, "source": key,
                                                         "field": "rules.Number.value"},
            transform2d__Position={},
            grid2d__GridPos={"grid": "ring", "col": index, "row": 0})
        add(f"gem_{index + 1}",
            transform2d__Position={"x": round(x + 214 * math.cos(turn), 1),
                                   "y": round(y + 214 * math.sin(turn), 1)},
            sprite2d__Sprite=piece("gem_lit", "piece", color, 30, unlit=True, alpha=30),
            bind__Bind={"source": "records.Record.best", "from": key, "low": 0, "high": 3,
                        "target": "sprite2d.Sprite.alpha", "out_low": 30, "out_high": 255})
    add("perfect", tag__Tag={"tag": "perfect"},
        grid2d__Zone={"grid": "ring", "columns": len(levels), "rows": 1,
                      "match_field": "records.Record.best", "match_value": 3})
    lines = (("ending.title", 132, 38, WHITE), ("ending.words", 184, 25, (196, 206, 232)),
             ("ending.perfect", 246, 24, GOLD), ("ending.thanks", 292, 22, (150, 160, 190)))
    for order, (words, high, size, color) in enumerate(lines):
        at = whole + 50 + 40 * order
        bound = {"source": "grid2d.Zone.count", "from": "perfect",
                 "target": "text2d.Text.value", "copy": True}
        scene.text(words.replace(".", "_"), words, anchor(0.5, 0.5, 0, high), size, color,
                   {"alpha": 0}, bind__Bind=bound if "perfect" in words else None,
                   tween2d__Track={"field": "text2d.Text.alpha", "keys": 2, "t0": at, "v0": 0,
                                   "t1": at + 40, "v1": 255})
    way_out(scene, "leave", "to_title", anchor(0.5, 0.5, 0, 378))
    add("won_menu", "won_menu")
    add("plays_whole", sound__Sound={"sound": "whole", "action": "whole"})
    add("says_whole", rules__Watch={"own": False, "source": "white", "field": "beam2d.Beam.on",
                                    "min": 1, "action": "whole", "once": True})
    scene.take(kit.go("ending", {"to_title": "title"}) + kit.fade_in() + kit.music("dawn"))
    return scene


def way_out(scene, name, action, place, size=92, menu="won_menu", order=0, back=False):
    """A round button with an arrow, to the right, or to the left with back."""
    scene.add(name, transform2d__Position={}, transform2d__Anchor=place,
              sprite2d__Sprite=icon("button", size, 43, (190, 206, 255)),
              ui__Button={"menu": menu, "order": order, "action": action, "width": size,
                          "height": size, "normal_frame": art.ICON["button"],
                          "focus_frame": art.ICON["button_focus"]})
    scene.add(f"{name}_icon", transform2d__Position={}, transform2d__Anchor=place,
              transform2d__Rotation={"angle": 180 if back else 0},
              sprite2d__Sprite=icon("next", round(size * 0.84), 44))


def world_page(kit, world, worlds, levels, first):
    """The levels of a world; arrows go to its neighbours."""
    scene = Scene(f"world_{world}")
    stage(scene, WORLDS[world]["back"])
    scene.take(kit.level_select(levels, columns=3, words=f"world.{world}", first=first))
    ways = {}
    for name, other, x, order in (("previous_world", world - 1, 0.1, 60),
                                  ("following_world", world + 1, 0.9, 61)):
        if 1 <= other <= worlds:
            place = anchor(x, 0.5, 0, kit.places[f"level_{first}"][1] - HEIGHT / 2 - 112)
            way_out(scene, name, name, place, 64, "levels", order, back=other < world)
            ways[name] = f"world_{other}"
    scene.take(kit.go("pages", ways) + kit.music(WORLDS[world]["music"]))
    return scene
