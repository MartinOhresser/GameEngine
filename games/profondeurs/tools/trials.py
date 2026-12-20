"""The scenarios of Profondeurs: one for each rule of the game, played without a window.

Some are played in a bench: the real rig, its rules and its gauges, over a small block of rock where
one thing waits right under the pad, so that the rule is checked on a place that is easy to read."""
import os

from balance import LAYERS, MAX_LEVEL, SURFACE_ROWS, SURFACE_Y, UPGRADES, WIDTH
from mine import PAD_X, expedition, rock, shape, the_gate
from paint import LAYER_LOOKS
from parts import GAME, RELICS, at, write

UNDER = SURFACE_Y + 110  # where the thing of a bench is: 11 metres under the pad


# --- the benches -------------------------------------------------------------------------------------

def block(scene, layer=0):
    """A block of rock without a hollow, its sides and its bottom hard."""
    made = rock(layer, LAYERS[layer], LAYER_LOOKS[layer], LAYER_LOOKS[layer])
    made["transform2d.Position"] = at(0, 0)
    made["terrain2d.Terrain"].update(rows=110, surface=SURFACE_ROWS, amplitude=0, caves=0, tunnels=0,
                                     stacked=False, hard_rows=6)
    scene.add("rock", made)
    for name, x in (("left", 15), ("right", WIDTH - 15)):
        scene.add(f"side_{name}", shape(x, 560, width=60, height=1120, hard=True))


def bench(name, *things, layer=0, pit=None):
    """things: (name, prefab, x from the pad, y); pit: a hollow (x from the pad, y, width, height)."""
    def world(scene):
        block(scene, layer)
        if pit:
            x, y, width, height = pit
            scene.add("pit", shape(PAD_X + x, y, width=width, height=height, fill=False))
        for thing, prefab, x, y in things:
            scene.add(thing, {"transform2d.Position": at(PAD_X + x, y)}, prefab=prefab)
    return expedition(f"test_{name}", world)


def benches():
    def hall(scene):
        block(scene, 4)
        the_gate(scene, PAD_X + 500, SURFACE_Y - 30)

    return [
        bench("ores", *((f"ore_{n + 1}", "ore_coal", 60 + 46 * n, SURFACE_Y + 170) for n in range(20))),
        bench("boulder", ("boulder", "boulder", 0, UNDER), ("held", "boulder", 400, UNDER)),
        bench("water", ("pool", "spring", 0, UNDER + 60)),
        bench("lava", ("pool", "lava", 0, UNDER + 20), layer=2),
        bench("gas", ("gas", "gas", 0, UNDER), layer=3),
        bench("creatures", ("creature", "creature", 230, SURFACE_Y + 200), layer=4,
              pit=(0, SURFACE_Y + 150, 900, 300)),
        bench("relic", ("relic", "relic_seal_1", 0, UNDER), ("page", "relic_page_1", 0, UNDER + 90)),
        expedition("test_gate", hall),
    ]


# --- the scenarios ------------------------------------------------------------------------------------

def holds(*spans):
    """Inputs from (first tick, last tick, action, value)."""
    inputs = []
    for first, last, action, value in spans:
        inputs.append({"tick": first, "action": action, "value": value})
        inputs.append({"tick": last, "action": action, "value": 0})
    return sorted(inputs, key=lambda item: item["tick"])


def press(tick, action):
    return tick, tick + 3, action, 1


def down(first, last):
    """The drill, held downwards."""
    return (first, last, "move_y", 1), (first, last, "drill", 1)


def check(tick, what):
    return {"at": tick, "check": what}


BEST = {f"level_{name}": MAX_LEVEL for name in UPGRADES}
SEALS = {"seals": 5, **{name: 1 for name in RELICS if name.startswith("seal")}}
TRIALS = {}


def trial(name, scene, ticks, inputs, *expect, **more):
    TRIALS[name] = dict(scene=scene, ticks=ticks, 
                        inputs=[item for item in holds(*inputs) if item["tick"] < ticks], expect=list(expect), **more)


def right(first, last):
    return (first, last, "move_x", 1), (first, last, "drill", 1)


# --- digging, and what it costs

trial("digs_down", "mine", 600, [(10, 90, "move_x", 1), *down(95, 600)],
      check(5, "phase.phase.Phase.current == 0"),
      "phase.phase.Phase.current == 1", "depth.rules.Number.value > 50",
      "rig.reserve.Reserve.amount > 30", "fuel.reserve.Reserve.amount < 78",
      "heat.reserve.Reserve.amount > 20")
trial("overheats", "test_ores", 800, [*down(10, 130), *right(130, 570), *down(570, 800)],
      check(300, "rig.reserve.Reserve.amount == 60"),
      "heat.reserve.Reserve.fill > 0.9", "rig.reserve.Reserve.amount < 57")
trial("cools_down", "test_ores", 900, [*down(10, 130), *right(130, 400)],
      check(400, "heat.reserve.Reserve.amount > 25"), "heat.reserve.Reserve.amount < 5")
# Aslant, each way, from the bottom of a shaft: the hull follows the drill.
for name, x, y in (("down_right", 1, 1), ("down_left", -1, 1), ("up_right", 1, -1), ("up_left", -1, -1)):
    trial(f"drills_{name}", "test_ores", 420,
          [*down(10, 180), (190, 420, "move_x", x), (190, 420, "move_y", y), (190, 420, "drill", 1),
           (190, 420, "thrust", int(y < 0))],
          "rig.transform2d.Position.x %s %d" % ("<>"[x > 0], PAD_X + 120 * x),
          "rig.transform2d.Position.y %s %d" % ("<>"[y > 0], SURFACE_Y + 250 + 100 * y))
trial("climbs_back", "test_ores", 420, [*down(10, 120), (200, 420, "thrust", 1)],
      check(140, "rig.transform2d.Position.y > 400"), "scene is sold")
trial("runs_dry", "test_ores", 5400, [(10, 5300, "thrust", 1)],
      check(4000, "fuel.reserve.Reserve.fill < 0.3"), "scene is lost_stranded",
      "credits.reserve.Reserve.amount == 500", save={"credits": 500})

# --- the cargo, the sale, the upgrades

trial("fills_its_hold", "test_ores", 800, [*down(10, 98), *right(105, 800)],
      "cargo.reserve.Reserve.amount == 16", "cargo.reserve.Reserve.fill == 1",
      "haul.reserve.Reserve.amount == 80", "ore_20 alive")
trial("sells_its_ore", "test_ores", 1500,
      [*down(10, 98), *right(105, 330), (335, 480, "move_x", -1), (500, 900, "thrust", 1),
       (500, 900, "move_y", -1), (500, 900, "drill", 1),
       press(1300, "accept")],
      check(330, "haul.reserve.Reserve.amount > 14"), check(1200, "scene is sold"),
      check(1200, "credits.reserve.Reserve.amount > 14"), "scene is base",
      "credits.reserve.Reserve.amount > 14")
trial("loses_its_cargo", "test_lava", 1200, [*down(10, 400), press(1000, "accept")],
      check(900, "scene is lost_wrecked"), "scene is base",
      "credits.reserve.Reserve.amount == 300", "shop_tank.reserve.Purchase.count == 2",
      save={"credits": 300, "level_tank": 2})
trial("buys_upgrades", "base", 240, [press(30, "menu_up"), press(60, "accept"), press(90, "accept"),
                                     press(120, "accept")],
      "shop_lamp.reserve.Purchase.count == 2", "credits.reserve.Reserve.amount == 200",
      save={"credits": 500})
trial("keeps_its_upgrades", "base", 200, [press(40, "descend")],
      "scene is mine", "expeditions.rules.Number.value == 4",
      "fuel.reserve.Reserve.max == 460", "rig.reserve.Reserve.max == 260",
      "drill.terrain2d.Digger.rate == 693", "cargo.reserve.Reserve.max == 90",
      save={"expeditions": 3, **BEST})

# --- the dangers, one a layer

trial("water_wears", "test_water", 700, down(10, 120),
      "rig.terrain2d.Immersed.harm > 0", "rig.reserve.Reserve.amount < 57",
      "rig.reserve.Reserve.amount > 25")
trial("boulders_fall", "test_boulder", 420, down(10, 420),
      check(40, "boulder.transform2d.Position.y < 366"), "boulder.transform2d.Position.y > 420",
      "held.transform2d.Position.y < 380", "rig.reserve.Reserve.amount < 255",
      save={"level_hull": 5})
trial("lava_burns", "test_lava", 420, down(10, 420), "rig.reserve.Reserve.amount < 220",
      save={"level_hull": 5})
trial("gas_blows_up", "test_gas", 420, down(10, 420),
      check(10, "gas alive"), "gas gone", "rig.reserve.Reserve.amount < 200",
      save={"level_hull": 5})
trial("creatures_come_to_the_lamp", "test_creatures", 420, [],
      "creature.transform2d.Position.x < 1600", "rig.reserve.Reserve.amount < 59")
trial("creatures_lose_the_dark", "test_creatures", 240, [press(2, "lamp")],
      "lamp_key.toggle.Toggle.on == false", "creature.transform2d.Position.x > 1640",
      "rig.reserve.Reserve.amount == 60")

# --- the title, the pause, what is saved

trial("starts_a_new_game", "title", 200, [press(30, "accept"), press(120, "accept")],
      check(20, "title_load_game.ui.Button.enabled == false"), check(100, "scene is opening"),
      "scene is base", "credits.reserve.Reserve.amount == 0")
trial("continues_a_saved_game", "title", 120, [press(30, "accept")],
      check(20, "title_load_game.ui.Button.enabled == true"), "scene is base",
      "credits.reserve.Reserve.amount == 640", "shop_drill.reserve.Purchase.count == 2",
      "kept_seals.reserve.Reserve.amount == 1", save={
          "credits": 640, "level_drill": 2, "expeditions": 7, "seals": 1, "seal_1": 1})
trial("forgets_a_saved_game", "title", 320,
      [press(20, "menu_down"), press(40, "accept"), press(60, "menu_down"), press(80, "accept"),
       press(180, "accept")],
      check(55, "confirm.toggle.Toggle.on == true"), "scene is base",
      "credits.reserve.Reserve.amount == 0", "shop_drill.reserve.Purchase.count == 0",
      "kept_seals.reserve.Reserve.amount == 0",
      save={"credits": 640, "level_drill": 2, "expeditions": 7, "seals": 1, "seal_1": 1})
trial("pauses", "test_ores", 300, [*down(10, 60), press(60, "pause"), *down(70, 160),
                                   press(170, "pause")],
      check(160, "pause.toggle.Toggle.on == true"), check(160, "rig.transform2d.Position.y < 360"),
      "pause.toggle.Toggle.on == false")
trial("gives_up", "test_ores", 700,
      [*down(10, 98), *right(105, 260), press(280, "pause"), press(300, "menu_down"),
       press(320, "menu_down"), press(340, "accept")],
      check(270, "haul.reserve.Reserve.amount > 4"), "scene is base",
      "credits.reserve.Reserve.amount == 40", save={"credits": 40})

# --- the story, the end

trial("finds_relics", "test_relic", 420, down(10, 300),
      "relic gone", "page gone", "kept_seal_1.reserve.Reserve.amount == 1",
      "kept_page_1.reserve.Reserve.amount == 1", "kept_seals.reserve.Reserve.amount == 1")
trial("reads_the_notebook", "base", 260,
      [press(20, "menu_left"), press(50, "accept"), press(200, "menu_down")],
      "scene is journal", "page_page_1_words.text2d.Text.letters == 900",
      "page_seal_2_words.text2d.Text.letters == 0", "entry_page_1.ui.Button.focused == true",
      save={"seal_1": 1, "page_1": 1, "seals": 1})
trial("gate_stays_shut", "test_gate", 300, [(10, 168, "move_x", 1)],
      "scene is test_gate", "gate_text.text2d.Text.alpha == 255", save={"seals": 4})
trial("gate_opens_and_ends", "test_gate", 3600, [(10, 168, "move_x", 1), press(3450, "accept")],
      check(600, "scene is ending"), check(3400, "finished.rules.Number.value == 1"),
      check(3400, "over.toggle.Toggle.on == true"), "scene is base", save=SEALS)
# The whole way, in the real mine: expedition 13 is one that a straight shaft gets through.
trial("digs_to_the_gate", "mine", 3600, [(10, 66, "move_x", 1), *down(70, 2500), (2560, 2612, "move_x", -1)],
      check(2500, "depth.rules.Number.value > 1150"), "scene is ending",
      save={**BEST, **SEALS, "expeditions": 13}, long=True)


def write_all():
    folder = os.path.join(GAME, "scenarios")
    if os.path.isdir(folder):
        for name in os.listdir(folder):
            os.remove(os.path.join(folder, name))
    for name, fields in TRIALS.items():
        write(f"scenarios/{name}.json", {"schema_version": 1, "name": name, **fields})
