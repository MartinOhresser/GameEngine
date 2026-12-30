"""The scene "camp" of gestes3d: one gets hungry and thirsty there, faster than anywhere, days go by in a minute, and it rains at night.
There is bread to eat, a pond that upsets the stomach, a flask, a basin that catches the rain, and a tent to sleep in or to wake up in.

It is the proof of tools/gamekit/days.py, needs.py, skies.py, water.py and weather.py, and the shortest example of each: a game takes them
as they are, and says how long things last."""
from bakery import box
from gamekit import skies, weather
from gamekit.days import Days
from gamekit.entities import AMOUNT, VALUE, bind, entity, flag, held, on, on_ground, on_screen, press, rect, tag, text, track, usable, while_on, xyz
from gamekit.holding import Holding
from gamekit.needs import Gauge, Needs, sack, sack_prefab, wakes
from gamekit.stocks import Stocks
from gamekit.water import Basin, Flask
from quarry import ground

DAYS = Days(wakes_at=15, evening=17, night=19.2, morning=29.5, day=40 * 60, dark=20 * 60)
NEEDS = Needs({"hunger": Gauge(60, "hungry", "hungry_bread", "has_bread", "hunger_blurs"),
               "thirst": Gauge(40, "thirsty", "thirsty_flask", "has_water", "thirst_blurs")}, start=40)
FOODS = {"bread": ("ate_bread", {"hunger": 45})}
FLASK = Flask("flask", 3)
BASIN = Basin("rain_roof", "basin", 6, FLASK, damp=2)
GOODS, HOLDING = Stocks({"bread": 1}, carrier="bag"), Holding("eye", "player", "bag")
POND, ROOF, TENT = (-3, 1), (3, 1), (0, -4)
WALKER = while_on("held_still", True)       # what whoever walks wears more here: nobody moves while asleep


def prefabs():
    return [GOODS.carried(10), sack_prefab(["bread"], "driftwood")]


def found(name, prompt, action, model, scale, z, **more):
    return entity(name, on_ground((0, z), 0.04), {"model3d.Model": {"model": model, "scale": scale}, "collision3d.Sphere": {"radius": 0.4},
                                                  "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, "vanish": True, **more}})


def placed(at, parts):
    """These boxes, once and for all around this point of the ground."""
    for one in parts:
        off = one["components"].pop("transform3d.Attach")
        one["components"]["transform3d.Position"] = xyz(at[0] + off["x"], off["y"], at[1] + off["z"])
    return parts


def stands():
    """The pond, the roof over its basin, and the tent."""
    roof = [box(f"pole_{i + 1}", (x, 0.8, z), (0.08, 1.6, 0.08), 0x5C4430) for i, (x, z) in enumerate(((-0.8, -0.8), (0.8, -0.8), (-0.8, 0.8), (0.8, 0.8)))]
    return [
        *placed(POND, [box("pond", (0, 0.02, 0), (2.4, 0.04, 2.4), 0x4C8CB0)]), *FLASK.spring((POND[0], 0.1, POND[1]), (2.4, 0.3, 2.4), "drinks_spring"),
        *placed(ROOF, [*roof, box("leaves", (0, 1.6, 0), (1.9, 0.06, 1.9), 0x5E7A34), box("basin", (0, 0.35, 0), (0.8, 0.7, 0.8), 0x8A6A48, True)]),
        *placed(ROOF, BASIN.drinks((0, 0.8, 0))), *BASIN.stock(), *BASIN.rules(up=True),
        *placed(TENT, [box("cloth", (0, 1.7, 0), (3, 0.1, 2.6), 0xC8B48C), box("side_left", (-1.5, 0.85, 0), (0.1, 1.7, 2.6), 0xB8A47C, True),
                       box("side_right", (1.5, 0.85, 0), (0.1, 1.7, 2.6), 0xB8A47C, True), box("mat", (0, 0.06, -0.6), (0.9, 0.1, 1.2), 0x8C5A4A)]),
        usable("sleep", "rests", (TENT[0], TENT[1] - 0.6), while_on("may_rest")), wakes("wake_in_the_tent", (TENT[0], TENT[1] + 0.6), 1), wakes("wake_outside", (0, 6), 0),
    ]


def lives():
    """What the body asks for, the hours, the rain."""
    return [
        *NEEDS.gauges({"hunger": ["bread"], "thirst": [FLASK.water]}), *NEEDS.meals(FOODS, "hunger"), FLASK.drunk(),
        *NEEDS.gives([(drink, {"thirst": 35}) for drink in ("drank_water", "drinks", "drinks_spring")]), *FLASK.rules("flask_found", raw=["drinks_spring"]),
        flag("belly_hurts", "belly_aches", "belly_rests"), entity(None, press("raw_drunk", "belly_aches", 30), while_on("belly_hurts", True)),
        *NEEDS.upsets("belly", "hunger", ["raw_drunk", "belly_aches"], "belly_aches", "belly_rests", seconds=5, times=3),
        *NEEDS.blurs("hunger", "thirst"), *NEEDS.fainting(who="player", hours=2), *sack("player"), *NEEDS.takes("rested", {"hunger": 6, "thirst": 9}),
        DAYS.clock(), *DAYS.turns(), *DAYS.may_rest(), *DAYS.sleeps(), entity(None, press("rested", "rain_stops")),
        *weather.rules(300, [("evening_comes", "may_rain")]), *weather.front(DAYS.night, sounds=False), *weather.seen("player", sounds=False),
        entity(None, press("rain_falls", "basin_fills", 120)), flag("held_still", "hold_still", "let_go"),
    ]


def screen():
    shown = lambda i, name, source, field, **more: entity(None, on_screen(0, 0, 24, 24 + 28 * i), text(f"hud.{name}", 21, pivot=(0, 0)), bind(field, "text2d.Text.value", source, copy=True, **more))
    said = lambda name, action: [entity(f"say_{name}", tag(f"say_{name}"), on_screen(0.5, 0.36), text(f"say.{name}", 30, alpha=0)),
                                 entity(None, track(f"say_{name}", "text2d.Text.alpha", action, [(0, 0), (6, 255), (80, 255), (110, 0)]))]
    numbers = (("hunger", "hunger", AMOUNT), ("thirst", "thirst", AMOUNT), ("bread", "bread", AMOUNT), ("flask", FLASK.water, AMOUNT), ("basin", BASIN.water, AMOUNT), ("hour", "turn", VALUE))
    return [
        entity(None, on_screen(0, 0, 130, 100), rect(236, 180, 0x101A22, 120)), *[shown(i, *one, step=1) for i, one in enumerate(numbers)],
        entity("prompt", on_screen(0.5, 0.58), text("do.pick_up", 28, alpha=0), {"interact3d.Prompt": {}}), entity("point", on_screen(0.5, 0.5), rect(4, 4, 0xFFFFFF, 170)),
        entity(None, on_screen(0.5, 1, 0, -28), rect(1130, 34, 0x101A22, 120)), entity(None, on_screen(0.5, 1, 0, -28), text("help.camp", 20, alpha=190)),
        *said("hungry", "hungry"), *said("thirsty", "thirsty"), *said("belly", "belly_aches"), *said("not_hungry", "not_hungry"), *said("sack", "sack_left"),
        entity("dark", tag("dark"), on_screen(0.5, 0.5), rect(4000, 3000, 0x000000, 0), {"tween2d.Settle": {"field": "debug_draw.Rect.alpha", "toward": 0, "rate": 0.1}}),
        entity(None, on("go_dark", "dark", "tween2d.Settle.toward", 255)), entity(None, on("go_light", "dark", "tween2d.Settle.toward", 0)),
    ]


def entities():
    earth = [one for one in ground() if one.get("name") != "sky"]
    in_hand = {"flask": ("gourd_in_hand", 1.0), "bread": ("bread", 0.4)}
    return [
        *weather.named(skies.sky(DAYS.wakes_at, DAYS.sky())), *earth, entity("hands", tag("hands"), {"phase.Phase": {"current": "empty"}}), {"name": "bag", "prefab": "bag"},
        *HOLDING.carries(["bread"]), *HOLDING.choosing({"flask": "has_flask", "bread": "carries_bread"}, uses="act"),
        *[entity(f"{thing}_in_hand", held(thing), {
            "model3d.Model": {"model": "hand_open_a"}, "model3d.InView": {"x": 0.16, "y": -0.2, "z": -0.6, "yaw": 6, "pitch": 4, "roll": 0, "fov": 50},
            "model3d.Held": {"model": model, "scale": scale, "socket": "palm"}}) for thing, (model, scale) in in_hand.items()],
        *lives(), *stands(), *skies.fire((3, -4)),
        *[found(f"bread_{i + 1}", "pick_up", "got_bread", "bread", 1, z, **GOODS.taken("bread")) for i, z in enumerate((4.4, 3.4))],
        found("flask_lies", "pick_up", "flask_found", "gourd_in_hand", 1.6, 2.4), *screen(),
    ]


MODELS = ["gourd_in_hand", "bread"]
BINDINGS = {}
TEXTS = {
    "fr": {"help.camp": "E : prendre, boire, remplir, dormir   Tab : changer ce qu'on tient   Clic : manger, boire", "do.flask": "Remplir la gourde", "do.drink": "Boire", "do.sleep": "Dormir",
           "do.sack": "Reprendre ses affaires", "hud.hunger": "Faim : {value}", "hud.thirst": "Soif : {value}", "hud.flask": "Gourde : {value}", "hud.basin": "Eau de pluie : {value}",
           "hud.hour": "Heure : {value}", "say.hungry": "J'ai faim.", "say.thirsty": "J'ai soif.", "say.belly": "Cette eau me fait mal au ventre.", "say.not_hungry": "Je n'ai plus faim.",
           "say.sack": "Mes affaires sont restées là-bas."},
    "en": {"help.camp": "E: take, drink, fill, sleep   Tab: change what is held   Click: eat, drink", "do.flask": "Fill the flask", "do.drink": "Drink", "do.sleep": "Sleep",
           "do.sack": "Take one's things back", "hud.hunger": "Hunger: {value}", "hud.thirst": "Thirst: {value}", "hud.flask": "Flask: {value}", "hud.basin": "Rain water: {value}",
           "hud.hour": "Hour: {value}", "say.hungry": "I am hungry.", "say.thirsty": "I am thirsty.", "say.belly": "This water hurts my stomach.", "say.not_hungry": "I am not hungry any more.",
           "say.sack": "My things were left over there."},
}


def scenarios():
    return []       # (they are played: play_yards.py)
