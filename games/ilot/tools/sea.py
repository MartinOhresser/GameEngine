"""The rescue at sea of games/ilot: the sign in the offing, the boat of the wreck pushed out, the way to the raft, Maelle
who comes aboard, and the beach. The boat is the one of games/gestes3d (ride3d, boat3d, water3d: docs/GESTES.md),
Maelle's gestures are in maelle.py, what is said in words_sea.py, the steps in story.py.

Flags (toggles) of the story, that the screen reads too: sign_seen, boat_ready, aboard, raft_reached, maelle_aboard,
landed. rowing is on while the player sits in the boat, rows while their hands are free to row."""

import make_island as isle

import hands
import maelle
import tasks
from kit import (bind, entity, goes, on, press, rgb, tag, there_while, toggle, track, watch, while_on, xyz)

# On the way from the beach to OFFING, before the gap in the reef: alone on the horizon, and half a minute from the shore.
RAFT = (104.0, 37.0)
ON, X = "toggle.Toggle.on", "transform3d.Position.x"
GAZE = (-120, -84)      # the way to the raft from anywhere on the beach, degrees
CLOSER = 28             # the angle of view the eyes narrow to, on the yellow dot
SLIDES = 4.2            # metres, from where the boat is mended to where it floats
HEARD = 50               # the x from which the canvas of the raft is heard
HALF_WAY, HOME = 78, 58  # the x of the middle of the lagoon, and the one under which the shore is near
REACHED = 7.5           # metres from the raft: near enough to talk, and to step across
TO_BEACH = 90           # the yaw of who looks from the sea to the beach


def flag(name, turned_on, off=None, *more):
    return entity(name, tag(name), toggle(turned_on, off), *more)


def during(step, *also):
    return while_on(f"step_{step}", False, *also)


# --------------------------------------------------------------------------------------- the boat
def boat():
    """The boat of games/gestes3d, that is nowhere until it is mended, and that Maelle has a place in."""
    made = hands.gestures.boat()
    root = made["components"]
    del root["bind.Bind"]  # its oars follow `rows`: they rest while someone talks
    root |= there_while("boat_ready")
    root["boat3d.Hull"].update(aground_action="aground")
    root["boat3d.Oars"].update(stroke_action="stroke", beat_action="in_time", force=1.5, twist=68)
    root["water3d.Wake"]["full_speed"] = 3.5
    # The lagoon that is seen from the beach: past it, a current brings the boat back.
    root["boat3d.Within"] = {"x": 55, "z": 18, "radius": 88, "soft": 12, "limit_action": "turned_back"}
    parts = []
    for one in made["parts"]:
        its = one["components"]
        if one["name"] == "bench":
            its = one["components"] = {"transform3d.Position": {}, "transform3d.Attach": {**xyz(), "yaw": 180, "around": False},
                                       **maelle.boat_place()}
        elif one["name"] == "boat_drawn":
            its |= there_while("boat_ready")
        elif one["name"] == "boat_board":
            del its["bind.ShownWhen"]
            its |= while_on("boat_ready", False, "rowing", True)
        parts.append(one)
    made["parts"] = parts
    return made


def launched(at):
    """Mended, it slides from the sand into the water, its bow to the open sea."""
    x, z = at
    return [
        {"name": "boat", "prefab": "boat", "components": {
            "transform3d.Position": xyz(x, 0.1, z), "transform3d.Rotation": {"yaw": -90}}},
        flag("boat_ready", "boat_built"),
        entity("boat_slides", track("boat", X, "boat_built", [(0, x), (30, x), (140, x + SLIDES)])),
        entity(None, press("boat_built", "boat_slid", 30)), entity(None, press("boat_built", "done_boat", 170)),
        flag("aboard", "boarded"), flag("rowing", "boarded", "ashore"), flag("rows", "takes_oars", "rests_oars"),
        entity("oars_manned", bind(ON, "boat3d.Oars.manned", "rows", "boat", copy=True)),
        entity(None, press("boarded", "takes_oars")), entity(None, press("ashore", "rests_oars")),
        entity(None, press("hold_still", "rests_oars")), entity(None, press("let_go", "takes_oars"), while_on("rowing")),
        entity(None, press("boarded", "done_sail", 90), during("sail")),
        # Both hands are on the oars, whatever they held.
        entity("hands_row", goes("boarded", ["empty", "axe", "rod", "line_out", "plan", "mallet"], "boat")),
        entity("hands_free", goes("ashore", ["boat"], "axe")),
    ]


def rider():
    """What the player needs to sit in it (hands.player)."""
    return {"ride3d.Rider": {
        "board": "board", "leave": "home", "seat": "boat", "range": 5, "sit": 0.05, "move_time": 0.7,
        "turned": "fps3d.Look.yaw", "step_out": 3, "drop": 1.2, "seated_action": "boarded", "left_action": "ashore",
        "refused_action": "too_deep"}}


# --------------------------------------------------------------------------------------- the sign
def sign(at):
    """A yellow dot in the offing, there from the second morning. Looked at for a second from the beach, it comes
    closer: someone is on it."""
    looks = during("sign", "on_beach")
    return [
        flag("on_beach", "comes_to_beach", "leaves_beach"),
        entity(None, watch("walker", X, "leaves_beach", -1e6, 17.5, once=False)),
        entity(None, watch("walker", X, "comes_to_beach", 18.5, once=False)),
        flag("gazing", "gaze_on", "gaze_off"), flag("sign_seen", "sees_sign"),
        entity(None, watch("walker", "fps3d.Look.yaw", "gaze_on", *GAZE, once=False), looks),
        entity(None, watch("walker", "fps3d.Look.yaw", "gaze_off", GAZE[1] + 1, once=False)),
        entity(None, watch("walker", "fps3d.Look.yaw", "gaze_off", -1e6, GAZE[0] - 1, once=False)),
        entity(None, press("gaze_on", "gazed", 50)),
        entity(None, press("gazed", "sees_sign"), while_on("gazing", False, "step_sign")),
        entity("eyes_narrow", track("eye", "camera3d.Camera.fov", "sees_sign", [
            (0, hands.FOV), (50, CLOSER), (190, CLOSER), (240, hands.FOV)])),
        entity(None, press("sees_sign", "done_sign", 240)),
    ]


# --------------------------------------------------------------------------------------- the raft
def raft():
    """It drifts there, its yellow pennant up and its canvas clapping, heard from half way."""
    x, z = RAFT
    there = there_while("raft_there")
    foam = {"water3d.Foam": {"width": 2.3, "depth": 2.6, "reach": 0.4}}
    return [
        flag("raft_there", "slept"),
        entity("her_raft", {
            "transform3d.Position": xyz(x, 0, z), "transform3d.Rotation": {"yaw": 20},
            "water3d.Floats": {"offset": -0.12}, **foam, "model3d.Model": {"model": "radeau"},
            "collision3d.Box": {"width": 2.2, "height": 0.6, "depth": 2.6}, "collision3d.Solid": {}},
            maelle.raft_place(yaw=180), there),
        entity("raft_heard", {
            "transform3d.Position": xyz(x, 2, z), "sound.Loop": {"sound": "sail", "fade": 2},
            "sound3d.Source": {"full": 4, "reach": 70}}, there),
        # How far the player is, seated or not: a seated body is no moving one, and no Sensor notices it.
        entity("raft_near", tag("raft_near"), {
            "transform3d.Position": xyz(x, 0, z), "transform3d.Rotation": {},
            "animation3d.Heading": {"turn": 0, "toward": "walker", "within": REACHED - 1.5}}),
        entity(None, watch("raft_near", "animation3d.Heading.near", "reaches_raft", 1), during("raft")),
        flag("raft_reached", "reaches_raft"),
        entity("stranger", {
            "transform3d.Position": xyz(x + 0.2, 1.15, z + 0.1), "collision3d.Sphere": {"radius": 1.1},
            "interact3d.Usable": {"prompt": "do.talk", "action": "talk", "range": REACHED}},
            during("raft", "held_still", True)),
    ]


# --------------------------------------------------------------------------------------- Maelle
def her(spot):
    """She is on her raft, comes aboard once they have talked, and gets off behind the player, near the shore."""
    x, z = RAFT
    return [
        # At the raft from the start: elsewhere, she could see the player close by before she is on it.
        {"name": "maelle", "prefab": "maelle", "components": {"transform3d.Position": xyz(x, 1, z)}},
        entity("maelle_spot", tag("maelle_spot"), {"transform3d.Position": xyz(spot[0], 0, spot[1])}, tasks.spot()),
        *maelle.moods(), flag("maelle_aboard", "maelle_boards"), flag("landed", "maelle_lands"),
        entity(None, press("talked", "let_go")),
        entity(None, press("hold_still", "maelle_listens"), during("raft")),
        entity(None, press("talked", "maelle_comes", 10), during("raft")),
        entity(None, press("talked", "done_raft"), during("raft")),
        # The boat was a little too far: she tries again.
        entity(None, press("maelle_stays", "maelle_comes", 60), while_on("raft_reached", False, "maelle_aboard", True)),
        # Home: the player gets off first.
        flag("near_shore", "comes_home", "goes_out"),
        entity(None, watch("boat", X, "comes_home", -1e6, HOME, once=False)),
        entity(None, watch("boat", X, "goes_out", HOME + 1, once=False)),
        flag("may_land", "lets_her_land", "boarded"),
        entity(None, press("ashore", "lets_her_land"), while_on("near_shore", False, "maelle_aboard")),
        entity(None, press("lets_her_land", "maelle_leaves", 40), while_on("landed", True)),
        # She gets off where she looks: to the beach, not to the open sea she was turned to.
        entity(None, on("lets_her_land", "maelle", "transform3d.Rotation.yaw", TO_BEACH)),
        # Where to get off is said near the shore only: there is ground under the raft too.
        flag("may_step", "finds_ground", "loses_ground"),
        flag("shore_found", "finds_ground", "goes_out"),  # the beach needs no mark any more
        entity(None, watch("walker", "ride3d.Rider.can_leave", "finds_ground", 1, once=False), while_on("near_shore")),
        entity(None, watch("walker", "ride3d.Rider.can_leave", "loses_ground", 0, 0, once=False)),
        entity(None, watch("maelle", "ride3d.Rider.can_leave", "maelle_leaves", 1, once=False),
               while_on("may_land", False, "landed", True)),
        entity(None, press("talked", "done_home"), during("home", "landed")),
        # She walks up the beach and turns round; in case something stops her, she speaks from there.
        entity(None, press("maelle_lands", "maelle_late", 600)),
        *[entity(None, press(action, "maelle_speaks"), during("home", "held_still", True))
          for action in ("maelle_there", "maelle_late")],
    ]


# --------------------------------------------------------------------------- what is thought on the way
def crossing():
    """The words of words_sea.ON_THE_WAY, and those of the way back, each at its place."""
    combo = "boat3d.Oars.combo"
    return [
        entity(None, watch("boat", X, "canvas_heard", HEARD), during("raft")),
        entity(None, watch("boat", combo, "in_rhythm", 3)),
        entity(None, press("aground", "touched_bottom"), during("raft")),
        entity(None, watch("boat", X, "home_half", -1e6, HALF_WAY), during("home", "maelle_aboard")),
        entity(None, watch("boat", X, "home_near", -1e6, 52), during("home", "maelle_aboard")),
    ]


def heard():
    """The oars, the water along the hull and the sand under it."""
    return [
        entity(None, {"sound.Sound": {"sound": "oar_in_1", "variants": 4, "action": "stroke", "volume": 0.8, "pitch_spread": 0.04}}),
        entity(None, press("stroke", "pulls", 12)),
        entity(None, {"sound.Sound": {"sound": "oar_pull_1", "variants": 4, "action": "pulls", "volume": 0.7, "pitch_spread": 0.04}}),
        entity("hull_heard", {"sound.Loop": {"sound": "hull_laps", "fade": 1.5}}, while_on("rowing")),
        *[entity(None, {"sound.Sound": {"sound": "boat_sand_1", "variants": 3, "action": action}})
          for action in ("boat_slid", "aground")],
        *[entity(None, {"sound.Sound": {"sound": "boat_creak_1", "variants": 4, "action": action}})
          for action in ("boarded", "maelle_boards", "in_time")],
    ]


def everything(boat_at, spot, mark):
    """boat_at: where it is mended; spot: where Maelle goes to on the beach; mark: story.mark."""
    x, z = RAFT
    def gold(radius):
        return {"mesh3d.Sphere": {"radius": radius}, "mesh3d.Material": {**rgb(0xFFD25A), "glow": 1.3}}

    return [
        *sign(boat_at), *launched(boat_at), *raft(), *her(spot), *crossing(), *heard(),
        mark("lookout", (isle.coast(27, 1.5), 27), 1.5, there_while("step_sign", False, "sign_seen", True), near=6),
        mark("board", (boat_at[0] + SLIDES, boat_at[1]), 2.4, there_while("step_sail", False, "aboard", True), near=3),
        entity("mark_raft", {"transform3d.Position": xyz(x, 5.2, z), **gold(0.3)},
               there_while("step_raft", False, "raft_reached", True)),
        entity("mark_home", {"transform3d.Position": xyz(spot[0], 3.4, spot[1]), **gold(0.22)},
               there_while("step_home", False, "shore_found", True)),
    ]
