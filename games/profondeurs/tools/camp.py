"""The scenes around the mine: the camp and its upgrades, the notebook, what comes after an
expedition, the end."""
from balance import MAX_LEVEL, UPGRADES
from noises import of_the_camp
from parts import (EMBER, INK, PALE, RED, RELICS, SEA, Scene, anchored, at, bind, button, centred,
                   comes_and_goes, copy, leave, light, menu, panel, rgb, saved, shop, sprite, text,
                   track, veil)


def evening(scene, dim):
    """The camp in the evening, behind the pages."""
    scene.add("camera", {"transform2d.Position": at(0, 0), "camera2d.Camera": {"zoom": 1},
                         "postfx.Effects": {"bloom": 0.45, "vignette": 0.6, "vignette_size": 0.35,
                                            "grain": 0.035}})
    scene.add("sky", sprite("sky", 0, 0, 1500, 900, -50))
    for name, y, height, layer in (("hills_far", 130, 400, -40), ("hills_near", 240, 360, -30)):
        scene.add(name, sprite(name, 0, y, 1400, height, layer),
                  {"sprite2d.Parallax": {"repeat_x": True}})
    scene.add("ground", sprite("dot", 0, 268, 4000, 300, -20, pivot_y=0.0, **rgb((24, 18, 26))))
    scene.add("camp", sprite("camp", -385, 276, 820, 538, -15, pivot_y=1.0))
    scene.add("rig_rests", sprite("rig", 270, 222, 150, 131, -10))
    scene.add("bit_rests", sprite("drill", 356, 226, 84, 84, -11))
    scene.add("lamp_rests", sprite("glow", 322, 196, 340, 340, -9, additive=True, alpha=90,
                                   **rgb(EMBER)))
    scene.add("embers", {"transform2d.Position": at(0, 300), "particles2d.Emitter": {
        "rate": 7, "lifetime": 7, "lifetime_spread": 2, "speed": 34, "angle": -90, "spread": 60,
        "wander": 26, "size": 4, "end_size": 1, **rgb(EMBER), "alpha": 190, "layer": -8,
        "area_width": 1300, "max": 60}})
    scene.add("shade", panel("dot", 4000, 2400, 890, (0.5, 0.5, 0, 0), colour=(10, 8, 14), alpha=dim))


def best_of(name, **more):
    """A record of the mine, to be shown."""
    return {"tag.Tag": {"tag": name}, "records.Record": {
        "key": name, "source": "nothing", "field": "rules.Number.value", **more}}


def card(scene, number, name):
    """An upgrade: what it does, its level, its price."""
    x, y = (number % 3 - 1) * 398, (number // 3 - 0.5) * 212 - 10

    def place(dx, dy):
        return 0.5, 0.5, x + dx, y + dy

    button(scene, f"card_{name}", "camp", number, f"buy_{name}", place(0, 0), atlas="card",
           size=(372, 190))
    scene.add(f"icon_{name}", panel("icon", 44, 44, 901, place(-146, -56), ICONS[name], EMBER))
    scene.add(f"name_{name}", text(f"shop.{name}", place(-112, -56), 34))
    scene.add(f"about_{name}", text(f"shop.{name}.text", place(-166, 4), 22, PALE))
    scene.add(f"shop_{name}", shop(name))
    for level in range(MAX_LEVEL):
        scene.add(f"pip_{name}", panel("pip", 30, 15, 901, place(-150 + 32 * level, 62), 0, EMBER),
                  bind("reserve.Purchase.count", "sprite2d.Sprite.frame", level, level + 1,
                       from_=f"shop_{name}"))
    scene.add(f"price_{name}", text("hud.credits", place(166, 62), 30, pivot=(1, 0.5)),
              {"tag.Tag": {"tag": f"price_{name}"}},
              copy("reserve.Purchase.cost", "text2d.Text.value", from_=f"shop_{name}"))
    scene.add(f"price_{name}_goes", bind("reserve.Purchase.sold_out", "text2d.Text.alpha", 0, 1, 255,
                                         0, from_=f"shop_{name}", onto=f"price_{name}"))
    for index, channel in enumerate(("red", "green", "blue")):
        scene.add(f"price_{name}_{channel}", bind(
            "reserve.Purchase.affordable", f"text2d.Text.{channel}", 0, 1, (150, 122, 116)[index],
            EMBER[index], from_=f"shop_{name}", onto=f"price_{name}"))
    scene.add(f"full_{name}", text("shop.sold_out", place(166, 62), 24, SEA, (1, 0.5), 0),
              bind("reserve.Purchase.sold_out", "text2d.Text.alpha", 0, 1, 0, 255,
                   from_=f"shop_{name}"))


ICONS = dict(drill=0, tank=1, hold=2, hull=3, lamp=4, thruster=5)


def base():
    scene = Scene("base")
    evening(scene, 70)
    saved(scene)
    scene.add("deepest", best_of("deepest"))
    scene.add("run_depth", {"records.Record": {"key": "run_depth", "source": "nothing",
                                               "field": "rules.Number.value", "forget": "descend"}})
    scene.add("title", text("base.title", (0, 0, 46, 58), 62))
    for number, (key, tag, field) in enumerate((
            ("base.expedition", "expeditions", "rules.Number.value"),
            ("base.deepest", "deepest", "records.Record.best"),
            ("base.seals", "kept_seals", "reserve.Reserve.amount"))):
        scene.add(f"line_{tag}", text(key, (0, 0, 340 + 235 * number, 62), 23, PALE),
                  copy(field, "text2d.Text.value", from_=tag))
    scene.add("money_icon", panel("icon", 34, 34, 901, (1, 0, -50, 56), 8, EMBER))
    scene.add("money", text("hud.credits", (1, 0, -78, 56), 44, EMBER, (1, 0.5)),
              copy("reserve.Reserve.amount", "text2d.Text.value", from_="credits"))
    menu(scene, "camp", 6)
    for number, name in enumerate(UPGRADES):
        card(scene, number, name)
    button(scene, "descend", "camp", 6, "descend", (0.5, 1, 0, -64), "base.descend", colour=EMBER)
    button(scene, "open_journal", "camp", 7, "open_journal", (0.5, 1, -290, -64), "base.journal")
    button(scene, "leave_camp", "camp", 8, "back", (0.5, 1, 290, -64), "kit.to_title")
    leave(scene, "back", "title", 24)
    scene.when("next_expedition", "descend", "expeditions", "rules.Number.value", 1, add=True)
    leave(scene, "descend", "mine", 34)
    leave(scene, "open_journal", "journal", 24)
    veil(scene)
    return scene


# --- after an expedition --------------------------------------------------------------------------------

def brought_back(scene):
    """The cargo and what it is worth: the ones of the mine, kept from it, stand in for these."""
    for name in ("cargo", "haul"):
        scene.add(name, {"tag.Tag": {"tag": name}, "reserve.Reserve": {
            "kind": name, "amount": 0, "max": 100000000}})


def result(scene, y):
    menu(scene, "result")
    button(scene, "go_on", "result", 0, "go_on", (0.5, y, 0, 0), "common.continue")
    leave(scene, "go_on", "base", 24, fresh=True)
    veil(scene)


def sold():
    scene = Scene("sold")
    evening(scene, 120)
    saved(scene)
    brought_back(scene)
    scene.add("run_depth", best_of("run_depth"))
    scene.add("sale", {"tag.Tag": {"tag": "sale"},
                       "reserve.Transfer": {"from": "haul", "to": "credits"}})
    # The credits are there at once; the number shown runs after them.
    scene.add("purse", {"tag.Tag": {"tag": "purse"}, "rules.Number": {},
                        "tween2d.Settle": {"field": "rules.Number.value", "rate": 0.07}},
              copy("reserve.Reserve.amount", "tween2d.Settle.toward", from_="credits"))
    scene.add("title", centred("sold.title", 0.2, 62))
    for number, (key, tag, field) in enumerate((
            ("sold.depth", "run_depth", "records.Record.best"),
            ("sold.ores", "cargo", "reserve.Reserve.amount"),
            ("sold.haul", "sale", "reserve.Transfer.moved"))):
        scene.add(f"line_{tag}", centred(key, 0.36 + 0.07 * number, 30, PALE),
                  copy(field, "text2d.Text.value", from_=tag))
    scene.add("money", centred("sold.credits", 0.64, 78, EMBER),
              copy("rules.Number.value", "text2d.Text.value", from_="purse"))
    scene.add("night", centred("sold.night", 0.75, 22, (190, 166, 156)))
    result(scene, 0.87)
    return scene


def lost(reason):
    scene = Scene(f"lost_{reason}")
    evening(scene, 190)
    saved(scene)
    brought_back(scene)
    scene.add("title", centred("lost.title", 0.24, 62, RED))
    scene.add("why", centred(f"lost.{reason}", 0.38, 32))
    scene.add("cargo_lost", centred("lost.cargo", 0.48, 32, (230, 180, 160)),
              copy("reserve.Reserve.amount", "text2d.Text.value", from_="haul"))
    scene.add("stays", centred("lost.kept", 0.62, 26, PALE))
    result(scene, 0.82)
    return scene


# --- the notebook ---------------------------------------------------------------------------------------

def journal():
    scene = Scene("journal")
    evening(scene, 200)
    saved(scene)
    scene.add("title", text("journal.title", (0, 0, 46, 56), 54))
    menu(scene, "pages")
    all_letters = 900
    for number, name in enumerate(RELICS):
        y = 134 + number * 46
        button(scene, f"entry_{name}", "pages", number, "read_page", (0, 0, 250, y), atlas="row",
               size=(400, 40))

        def known(yes, **more):
            """Written out once the relic is found (or only until then)."""
            return bind("reserve.Reserve.amount", "text2d.Text.letters", 0, 1,
                        0 if yes else all_letters, all_letters if yes else 0, from_=f"kept_{name}",
                        **more)

        for yes, key, colour in ((True, f"relic.{name}", INK),
                                 (False, "journal.unknown", (140, 122, 120))):
            scene.add(f"entry_{name}_{'known' if yes else 'unknown'}",
                      text(key, (0, 0, 72, y), 24, colour, letters=0), known(yes))
        # On the right, the page of the entry that is chosen.
        for yes, part, key, size, dy, colour in (
                (True, "name", f"relic.{name}", 40, -110, EMBER),
                (True, "words", f"relic.{name}.text", 25, 20, INK),
                (False, "none", "journal.missing", 28, 0, (160, 140, 136))):
            tag = f"page_{name}_{part}"
            scene.add(tag, text(key, (0, 0.5, 510, dy), size, colour, alpha=0, letters=0,
                                line_spacing=8), {"tag.Tag": {"tag": tag}},
                      bind("ui.Button.focused", "text2d.Text.alpha", 0, 1, 0, 255,
                           from_=f"entry_{name}"))
            scene.add(f"{tag}_known", known(yes, onto=tag))
    scene.add("help", text("journal.help", (0, 1, 510, -60), 20, (180, 160, 152)))
    button(scene, "close", "pages", 10, "close_journal", (0, 1, 180, -60), "common.back")
    leave(scene, "close_journal", "base", 20)
    veil(scene)
    return scene


# --- the end --------------------------------------------------------------------------------------------

def carve(x, y, **more):
    return {"transform2d.Position": at(x, y), "terrain2d.Shape": {"fill": False, **more}}


def ending():
    """The heart of the mine. Nothing is played: the rig comes down, its lamp goes out, it gives
    the seals back, then its drill, and daylight reaches the bottom."""
    scene = Scene("ending")
    saved(scene)
    scene.add("clock", {"tag.Tag": {"tag": "clock"}, "transform2d.Position": {},
                        "transform2d.Velocity": {"x": 60}})  # one unit a tick
    scene.watch("is_reached", "clock", "transform2d.Position.x", "reached", 5)
    scene.when("is_finished", "reached", "finished", "rules.Number.value", 1)
    scene.add("camera", {
        "tag.Tag": {"tag": "camera"}, "transform2d.Position": at(0, -60),
        "camera2d.Camera": {"zoom": 1}, "light2d.Ambient": rgb((10, 22, 34)),
        "postfx.Effects": {"bloom": 0.7, "vignette": 0.6, "vignette_size": 0.3, "grain": 0.04,
                           "letterbox": 0.1}},
        track("transform2d.Position.y", (1, -60), (2100, 0), (2900, -700)))
    the_cavern(scene)
    # The rig comes down the shaft, stops, and goes dark.
    scene.add("rig", {"tag.Tag": {"tag": "rig"}}, sprite("rig", -420, -520, 78, 68, 10),
              track("transform2d.Position.y", (20, -520), (260, 182)))
    scene.add("rig_comes", track("transform2d.Position.x", (250, -420), (420, -300), onto="rig"))
    scene.add("rig_bit", {"tag.Tag": {"tag": "rig_bit"}}, sprite("drill", 0, 0, 44, 44, 9),
              {"follow2d.Follow": {"target": "rig", "offset_x": 44, "offset_y": 2, "stiffness": 1}})
    scene.add("rig_lamp", {"transform2d.Position": {}, "follow2d.Follow": {
        "target": "rig", "offset_x": 60, "stiffness": 1}}, light(300, (255, 226, 180), 0.9),
        track("light2d.Light.intensity", (1, 0.9), (1500, 0.9), (1560, 0)))
    scene.add("bit_given", track("sprite2d.Sprite.alpha", (1640, 255), (1740, 0), onto="rig_bit"))
    for number in range(5):
        scene.add("given_seal", sprite("relic", -170 + number * 24, 204, 30, 30, 11, frame=number,
                                       alpha=0, unlit=True),
                  track("sprite2d.Sprite.alpha", (1580 + 24 * number, 0), (1620 + 24 * number, 255)))
    scene.add("daylight", sprite("glow", -420, -900, 700, 1300, 4, additive=True, unlit=True, alpha=0,
                                 red=255, green=220, blue=170),
              track("sprite2d.Sprite.alpha", (2000, 0), (2500, 255)))
    for number, (start, hold) in enumerate(((380, 250), (660, 280), (960, 270), (1250, 300),
                                            (1570, 240), (1980, 280), (2320, 280)), 1):
        scene.add(f"line_{number}", centred(f"end.{number}", 0.9, 30, alpha=0, line_spacing=6),
                  comes_and_goes(start, hold))
    for name, size, y, start, colour in (("title", 100, 0.42, 2760, INK),
                                         ("thanks", 28, 0.56, 2840, EMBER)):
        scene.add(f"end_{name}", centred(f"end.{name}", y, size, colour, alpha=0),
                  track("text2d.Text.alpha", (start, 0), (start + 70, 255)))
    scene.watch("is_over", "clock", "transform2d.Position.x", "can_leave", 2960)
    scene.add("over", {"tag.Tag": {"tag": "over"}, "toggle.Toggle": {"action": "can_leave"}})
    menu(scene, "result")
    button(scene, "go_on", "result", 0, "go_on", (0.5, 0.82, 0, 0), "common.continue",
           more={"toggle.ShownBy": {"toggle": "over"}})
    leave(scene, "go_on", "base", 40, fresh=True)
    veil(scene)
    return scene


def the_cavern(scene):
    scene.add("wall", sprite("dot", 0, 0, 4000, 3000, -50, unlit=True, **rgb((8, 18, 28))))
    scene.add("rock", {"transform2d.Position": at(-900, -1300), "terrain2d.Terrain": {
        "columns": 180, "rows": 180, "cell": 10, "layer": ["ground"], "filled": True, "smooth": 3,
        "seed": 5}, "terrain2d.Look": {
            "layer": 5, "pixels": 4, "red": 12, "green": 24, "blue": 34, "top_red": 70,
            "top_green": 180, "top_blue": 180, "lip": 10, "smooth": 3, "grain": 0.1, "veins": 0.2,
            "vein_size": 90, "vein_red": 40, "vein_green": 170, "vein_blue": 160}})
    for name, place in (("chamber", carve(0, 10, radius=420)), ("left", carve(-330, 60, radius=230)),
                        ("right", carve(330, 60, radius=230)),
                        ("shaft", carve(-420, -660, width=110, height=1300))):
        scene.add(f"hollow_{name}", place)
    scene.add("floor", {"transform2d.Position": at(0, 340),
                        "terrain2d.Shape": {"width": 1600, "height": 240}})
    scene.add("heart_light", {"transform2d.Position": at(0, -10)}, light(640, SEA, 1.0))
    scene.add("heart", {"tag.Tag": {"tag": "heart"}, "transform2d.Scale": {}},
              sprite("heart", 0, 10, 430, 430, 2, unlit=True),
              track("transform2d.Scale.factor", (1, 1), (30, 1.05), (60, 1), (84, 1.03), (220, 1),
                    loop=True))
    scene.add("heart_glow", sprite("glow", 0, 10, 1100, 1100, 1, additive=True, unlit=True, alpha=80,
                                   **rgb(SEA)),
              bind("transform2d.Scale.factor", "sprite2d.Sprite.alpha", 1, 1.05, 70, 170,
                   from_="heart"))
    scene.add("old_rig", {"transform2d.Rotation": {"angle": 5}},
              sprite("rig", 250, 194, 78, 68, 6, flip_x=True, red=120, green=150, blue=160))
    for x, size in ((296, 90), (-260, 70), (-180, 46), (400, 60)):
        scene.add("plants", sprite("decor", x, 220, size, size, 7, frame=4, pivot_y=1.0, unlit=True))
    scene.add("motes", {"transform2d.Position": at(0, -60), "particles2d.Emitter": {
        "rate": 22, "lifetime": 6, "lifetime_spread": 2, "speed": 18, "angle": -90, "spread": 120,
        "wander": 16, "size": 5, "end_size": 1, **rgb(SEA), "alpha": 200, "unlit": True, "layer": 20,
        "area_width": 1100, "area_height": 500, "max": 160}})


def scenes():
    made = [base(), sold(), lost("wrecked"), lost("stranded"), journal(), ending()]
    for scene in made:
        of_the_camp(scene, "silence" if scene.name == "ending" else "camp")
    return made


__all__ = ["scenes", "anchored"]
