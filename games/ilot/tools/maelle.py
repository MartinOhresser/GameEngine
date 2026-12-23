"""How Maelle holds herself while she is saved at sea: slumped on her raft, up and waving when the boat comes,
over its side, seated facing the one who rows, then standing on the beach.

A mood is a set of animations, an item of the game's animation_set list; an action takes her from one to the
next. Three come from the game, which moves her from the raft to the boat and to the beach:

    maelle_boards   the player takes her aboard: she steps over the side and sits down
    maelle_lands    the boat is home and she is on the sand
    maelle_sees     raised here, when what she looks for is near: the raft can answer to it too

Her entity needs the tag maelle and the components of `body()`."""

from kit import entity, on, press, watch

MOODS = ["adrift", "rises", "calls", "boards", "rides", "ashore"]
SET, TURN, MOVING = "animation3d.Animator.set", "animation3d.Heading.turn", "animation3d.Animator.moving"
RISES, BOARDS = 175, 165  # ticks: the end of the gestures redresser and embarquer, 3 s and 2.8 s
TURNS = 110  # degrees a second
SEAT = 0.36  # metres from her feet, where her entity is, to the top of the bench she sits on


def body(player="walker", sees=45):
    """What makes her live: she looks for `player`, and sees them `sees` metres away."""
    return {"animation3d.Animator": {"set": MOODS[0]},
            "animation3d.Heading": {"turn": TURNS, "toward": player, "within": sees}}


def moods():
    def clip(mood, animation, **more):
        return entity(None, {"animation3d.Clip": {"set": mood, "animation": animation, **more}})

    def becomes(mood, action):
        return entity(None, on(action, "maelle", SET, MOODS.index(mood)))

    return [
        clip("adrift", "epuise"), clip("rises", "redresser", fade=0.25), clip("calls", "appeler", fade=0.25),
        clip("boards", "embarquer", fade=0.3), clip("rides", "assis", fade=0.4),
        clip("ashore", "repos", fade=0.5), clip("ashore", "marche", priority=1, field=MOVING, min=0.25),
        entity(None, watch("maelle", "animation3d.Heading.near", "maelle_sees", 1)),
        becomes("rises", "maelle_sees"),
        entity(None, press("maelle_sees", "maelle_calls", RISES)), becomes("calls", "maelle_calls"),
        # In the boat, her seat turns her: she no longer turns by herself.
        becomes("boards", "maelle_boards"), entity(None, on("maelle_boards", "maelle", TURN, 0)),
        entity(None, press("maelle_boards", "maelle_sits", BOARDS)), becomes("rides", "maelle_sits"),
        becomes("ashore", "maelle_lands"), entity(None, on("maelle_lands", "maelle", TURN, TURNS)),
    ]
