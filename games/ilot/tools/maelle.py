"""Maelle saved at sea: slumped on her raft, up and waving when the boat comes, over its side, seated facing the one
who rows, then walking up the beach.

A mood is a set of animations, an item of the game's animation_set list; an action takes her from one to the next.
Four come from the game:

    maelle_comes    she may come aboard: she takes the free place of the boat (its tag boat_place)
    maelle_leaves   the boat is home: she gets off onto the nearest dry ground (refused while there is none, and she
                    then waits for the next one), and walks to the entity tagged maelle_spot
    maelle_listens  she is spoken to on her raft: she lowers her arms
    maelle_sees     raised here when what she looks for is near: the raft can answer to it too

and four say what became of it: maelle_boards, maelle_lands, maelle_there (she has reached her spot), and maelle_stays
(she could not: no free place near enough, or no ground).

She is a prefab of two entities, both facing -Z like everything that walks here: her body (tag maelle), whose
Position is its middle, and her model (tag maelle_model), whose feet are half a body lower. Put it on the raft, with
raft_place(); the boat has a part with boat_place(). The game lists MOODS, and the modules ride3d (before fps3d)
and animation3d."""

from kit import entity, on, press, tag, watch, xyz

MOODS = ["adrift", "rises", "calls", "boards", "rides", "stands"]
SET, TURN, MOVING = "animation3d.Animator.set", "animation3d.Heading.turn", "animation3d.Animator.moving"
RISES, BOARDS = 175, 165  # ticks: the end of the gestures redresser and embarquer, 3 s and 2.8 s
TURNS = 110         # degrees a second
TALL = 1.7          # metres
SEAT = 0.36         # from her feet to the top of the bench she sits on
SIT = TALL / 2 - SEAT  # from the bench to the middle of her body
WALKS = 1.4         # metres a second
STRENGTH = 12       # her acceleration: sand takes from five all that goes over a slow walk, and she would drag herself


def prefab(player="walker", sees=45, when=None):
    """Who she is. `player` is the tag she looks for, seen from `sees` metres; `when`, the components that say when
    she is there (kit.there_while), her model included."""
    when = when or {}
    return {"schema_version": 1, "name": "maelle", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "transform3d.Velocity": {}, **tag("maelle"),
        "collision3d.Capsule": {"radius": 0.35, "height": TALL}, "collision3d.Contacts": {},
        "fps3d.Walk": {"speed": WALKS, "acceleration": STRENGTH, "braking": 8, "jump_height": 0, "sure_footed": True},
        "fps3d.WalkTo": {"target": "maelle_spot", "on": False, "stop": 0.3, "patience": 3, "arrived_action": "maelle_there"},
        "ride3d.Rider": {"board": "maelle_comes", "leave": "maelle_leaves", "seat": "boat_place",
                         "starts_on": "raft_place", "range": 14, "sit": round(SIT, 3), "step_out": 3, "drop": 1.6,
                         "turned": "transform3d.Rotation.yaw",
                         "seated_action": "maelle_boards", "left_action": "maelle_lands", "refused_action": "maelle_stays"},
        "animation3d.Heading": {"turn": TURNS, "yaw": 180, "toward": player, "within": sees}, **when},
        "parts": [entity("model", {
            "transform3d.Position": {}, "transform3d.Attach": {**xyz(0, -TALL / 2, 0), "yaw": 180},
            "model3d.Model": {"model": "maelle"}, "animation3d.Animator": {"set": MOODS[0]}},
            tag("maelle_model"), when)]}


def raft_place(x=0.2, y=0.29, z=0.1, yaw=0):
    """The place of the raft where her feet are (its socket_naufrage)."""
    return {**tag("raft_place"), "ride3d.Seat": {**xyz(x, y + SEAT, z), "yaw": yaw}}


def boat_place(x=0.0, y=0.545, z=1.05, yaw=0):
    """The bench of the boat where she sits (its socket_passager), in the frame of the entity it is put on. yaw 0
    looks to its -Z: to the stern, and the one who rows, when the model of the boat is not turned."""
    return {**tag("boat_place"), "ride3d.Seat": {**xyz(x, y, z), "yaw": yaw}}


def moods():
    def clip(mood, animation, **more):
        return entity(None, {"animation3d.Clip": {"set": mood, "animation": animation, **more}})

    def becomes(mood, action):
        return entity(None, on(action, "maelle_model", SET, MOODS.index(mood)))

    return [
        clip("adrift", "epuise"), clip("rises", "redresser", fade=0.25), clip("calls", "appeler", fade=0.25),
        clip("boards", "embarquer", fade=0.3), clip("rides", "assis", fade=0.4),
        clip("stands", "repos", fade=0.5), clip("stands", "marche", priority=1, field=MOVING, min=0.25),
        entity(None, watch("maelle", "animation3d.Heading.near", "maelle_sees", 1)),
        becomes("rises", "maelle_sees"),
        entity(None, press("maelle_sees", "maelle_calls", RISES)), becomes("calls", "maelle_calls"),
        # In the boat, her seat turns her: she no longer turns by herself.
        becomes("boards", "maelle_boards"), entity(None, on("maelle_boards", "maelle", TURN, 0)),
        entity(None, press("maelle_boards", "maelle_sits", BOARDS)), becomes("rides", "maelle_sits"),
        becomes("stands", "maelle_listens"), becomes("stands", "maelle_lands"), entity(None, on("maelle_lands", "maelle", TURN, TURNS)),
        entity(None, on("maelle_lands", "maelle", "fps3d.WalkTo.on", 1)),
    ]
