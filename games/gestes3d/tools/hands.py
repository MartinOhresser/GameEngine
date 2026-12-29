"""The scene "hands" of gestes3d: seven things hands do, each on its key, over the water of the jetty. The poses are
to be copied and tuned in a game (tools/gamekit/moves.py, docs/GESTES.md)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools"))
from gamekit.moves import Move, lowered, moves, relays  # noqa: E402

GONE = dict(x=0.3, y=-0.85, z=-0.5)  # below the view

LANDED = Move("landed", "lands", "hand_open_a", [
    # Down to the water, then up with a fish that still wriggles.
    (0, dict(GONE, yaw=0, pitch=-20, roll=0)), (14, dict(x=0.08, y=-0.31, z=-0.82, pitch=-28)),
    (30, dict(x=0.06, y=-0.12, z=-0.62, pitch=6, roll=-8)), (38, dict(roll=11)), (46, dict(roll=-10)),
    (54, dict(y=-0.13, roll=8)), (64, dict(y=-0.15, roll=0)), (84, dict(GONE, pitch=20))],
    holds="fish", socket="across", scale=0.62, held=(13, 84), cues={10: "wet", 24: "flaps"})

SCOOPED = Move("scooped", "scoops", "gourd_in_hand", [
    # The mouth goes under, tilted to the side, and comes up level.
    (0, dict(GONE, yaw=0, pitch=0, roll=0)), (18, dict(x=0.26, y=-0.2, z=-0.8, pitch=-24, roll=52)),
    (34, dict(x=0.22, y=-0.3, z=-0.84, pitch=-34, roll=66)), (54, dict(x=0.12, y=-0.05, z=-0.62, pitch=-6, roll=4)),
    (66, dict(y=-0.07, pitch=0, roll=0)), (86, dict(GONE, pitch=0))], cues={22: "wet", 30: "fills"})

DRUNK = Move("drunk", "drinks", "gourd_in_hand", [
    # Up to the mouth, head back twice, and away.
    (0, dict(GONE, yaw=0, pitch=0, roll=0)), (18, dict(x=0.06, y=-0.1, z=-0.5, pitch=26)),
    (32, dict(x=0.0, y=-0.1, z=-0.42, pitch=74)), (44, dict(y=-0.11, pitch=66)), (56, dict(y=-0.08, pitch=88)),
    (84, dict(GONE, pitch=0))], cues={30: "gulps"})

EATEN = Move("eaten", "eats", "hand_open_a", [
    # Two bites; the second finishes it.
    (0, dict(GONE, yaw=0, pitch=0, roll=0)), (16, dict(x=0.1, y=-0.14, z=-0.5, pitch=10)),
    (28, dict(x=0.02, y=-0.12, z=-0.36, pitch=26)), (38, dict(x=0.05, y=-0.14, z=-0.46, pitch=12)),
    (50, dict(x=0.02, y=-0.12, z=-0.36, pitch=26)), (60, dict(x=0.06, y=-0.15, z=-0.46, pitch=8)),
    (80, dict(GONE, pitch=0))],
    holds={"eats_coconut": "coconut", "eats_fish": "fish"}, socket="across", scale={"coconut": 0.42, "fish": 0.4},
    held=(0, 52), cues={26: "bites", 48: "bites_again"})

CRAFTED = [
    Move("crafted_on", "crafts", "hand_open_b", [
        # The left hand holds the stone that is worked.
        (0, dict(x=-0.3, y=-0.85, z=-0.5, yaw=0, pitch=0, roll=0)), (16, dict(x=-0.06, y=-0.16, z=-0.56, pitch=8)),
        (20, dict(y=-0.16)), (23, dict(y=-0.175)), (34, dict(y=-0.16)), (37, dict(y=-0.175)), (48, dict(y=-0.16)),
        (68, dict(x=-0.3, y=-0.85, z=-0.5, pitch=0))],
        holds="pebble", socket="across", scale=0.6),
    Move("crafted_with", "crafts", "hand_grip", [
        # The right one strikes it three times with another, goes out of view, and comes back with what is made.
        (0, dict(GONE, yaw=0, pitch=0, roll=0)), (14, dict(x=0.12, y=0.02, z=-0.54, pitch=20, roll=20)),
        (21, dict(x=0.0, y=-0.07, pitch=-10, roll=50)), (28, dict(x=0.1, y=0.01, pitch=16, roll=22)),
        (35, dict(x=0.0, y=-0.07, pitch=-10, roll=50)), (42, dict(x=0.1, y=0.01, pitch=16, roll=22)),
        (49, dict(x=0.0, y=-0.07, pitch=-10, roll=50)), (57, dict(x=0.12, y=-0.5, pitch=0, roll=0)),
        (68, dict(x=0.04, y=-0.13, z=-0.6, yaw=30)), (76, dict(y=-0.12, yaw=40)), (89, dict(GONE, yaw=0))],
        holds={"crafts": "pebble", "crafted": "stone_axe"}, socket="handle", grip="grip",
        scale={"pebble": 0.6, "stone_axe": 0.6}, cues={20: "taps", 34: "taps_again", 48: "taps", 56: "crafted"})]

PICKED_UP = Move("picked_up", "picks_up", "hand_open_a", [
    # Down to the ground, up to be looked at, and into the bag.
    (0, dict(GONE, yaw=0, pitch=-20, roll=0)), (16, dict(x=0.1, y=-0.31, z=-0.8, pitch=-34)),
    (34, dict(x=0.1, y=-0.13, z=-0.54, pitch=12)), (46, dict(x=0.11, y=-0.14, z=-0.52)), (66, dict(GONE, pitch=20))],
    holds="shell", socket="palm", scale=0.8, held=(17, 66), cues={17: "takes"})

PUT_DOWN = Move("put_down", "puts_down", "hand_open_a", [
    # Out of the bag, forwards and down, and back empty.
    (0, dict(GONE, yaw=0, pitch=20, roll=0)), (20, dict(x=0.1, y=-0.13, z=-0.56, pitch=8)),
    (28, dict(y=-0.13)), (44, dict(x=0.06, y=-0.32, z=-0.86, pitch=-38)), (54, dict(x=0.1, y=-0.28, z=-0.74, pitch=-20)),
    (72, dict(GONE, pitch=0))],
    holds="driftwood", socket="palm", scale=0.2, held=(0, 45), cues={45: "lays"})

ALL = [LANDED, SCOOPED, DRUNK, EATEN, *CRAFTED, PICKED_UP, PUT_DOWN]
KEYS = ["lands", "scoops", "drinks", "eats_coconut", "crafts", "picks_up", "puts_down", "eats_fish"]  # 1 to 8
BINDINGS = {f"hand_{i + 1}": {f"key:{i + 1}": 1} for i in range(len(KEYS))}
SOUNDS = {"flaps": "catch_1", "wet": "splash_1", "fills": "pour_1", "gulps": "drink_1", "bites": "eat_1", "bites_again": "eat_2",
          "taps": "knap_1", "taps_again": "knap_2", "crafted": "knock_1", "takes": "take_shell_1", "lays": "put_stone_1"}
MODELS = ["hand_open_a", "hand_open_b", "hand_grip", "gourd_in_hand", "fish", "shell", "pebble", "coconut", "driftwood",
          "stone_axe", "hatchet_haft", "hatchet_untied", "hatchet_head"]
ACTIONS = sorted({*KEYS, *SOUNDS, *[move.action for move in ALL], *[move.done for move in ALL]})


AXE = [("axe_y", "bind.Bind.out_low"), ("axe_y", "bind.Bind.out_high")]  # what says how high it is held


def entities():
    made = moves(ALL) + lowered(AXE, ALL) + relays(["eats_coconut", "eats_fish"], "eats")
    made += [entity for i, action in enumerate(KEYS) for entity in relays([f"hand_{i + 1}"], action)]
    drops = {"rate": 0, "gravity": 9, "red": 221, "green": 244, "blue": 246, "end_red": 221, "end_green": 244,
             "end_blue": 246, "end_size": 0.02}
    made.append({"name": "drips", "components": {
        "transform3d.Position": {}, "fps3d.Carried": {"eye": "eye", "x": 0.12, "y": -0.42, "z": 0.95},
        "particles3d.Emitter": {"action": "wet", "burst": 22, "lifetime": 0.6, "speed": 1.6, "speed_spread": 0.8,
                                "spread": 60, "size": 0.03, **drops}}})
    return made + [{"name": f"heard_{action}", "components": {
        "sound.Sound": {"sound": sound, "action": action, "pitch_spread": 0.06}}} for action, sound in SOUNDS.items()]


def scenario(name, comment, key, expect):
    """One press, a look aside meanwhile, and the hand is gone in less than a second and a half."""
    return {"schema_version": 1, "name": name, "description": comment, "scene": "hands", "ticks": 160, "inputs": [
        {"tick": 60, "action": f"hand_{key}", "value": 1}, {"tick": 61, "action": f"hand_{key}", "value": 0},
        {"tick": 62, "action": "turn_x", "value": 1}, {"tick": 92, "action": "turn_x", "value": 0}],
        "expect": expect}


def scenarios():
    made = []
    for i, action in enumerate(KEYS):
        hands = [move for move in ALL if move.action == action or action.startswith(f"{move.action}_")]
        checks = [{"at": 59, "check": f"{move.name}_on.toggle.Toggle.on == false"} for move in hands]
        checks += [{"at": 96, "check": f"{move.name}_on.toggle.Toggle.on == true"} for move in hands]
        checks += [{"at": 152, "check": f"{move.name}_on.toggle.Toggle.on == false"} for move in hands]
        # The look stays free, and the tool comes back where it was.
        checks += [{"at": 96, "check": "player.fps3d.Look.yaw != 0"},
                   {"at": 96, "check": "axe_held.model3d.InView.y < -0.6"}, "axe_held.model3d.InView.y > -0.4"]
        made.append(scenario(f"hands_{action}", "One of the things hands do: shown, heard, over in less than 1.5 s, "
                             "while the player looks round.", i + 1, checks))
    again = scenario("hands_start_over", "Asked again meanwhile, a hand starts from its first pose, and is over once.", 3, [
        {"at": 160, "check": "drunk_on.toggle.Toggle.on == true"}, "drunk_on.toggle.Toggle.on == false",
        "drunk_on.toggle.Toggle.times == 1"])
    again["inputs"] += [{"tick": 100, "action": "hand_3", "value": 1}, {"tick": 101, "action": "hand_3", "value": 0}]
    again["ticks"] = 200
    made.append(again)
    return made
