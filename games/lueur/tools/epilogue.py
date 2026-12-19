"""The end: the farewell at the top of the mountain (ending), and the way home (homeward). Nothing to
do in either: the child walks by himself, the black bars in."""
import copy

import chapter_1
import chapter_4
from path import Path
from scenes import DUST, SNOW, linked
from world import BLUE, GROUND_Y, LAYERS, bind, light, sprite, track

FAREWELL = 1500  # how many ticks the farewell lasts
HOMEWARD = 1300
STARS = [(0.10, 0.20), (0.17, 0.33), (0.21, 0.12), (0.28, 0.25), (0.33, 0.40), (0.38, 0.16),
         (0.43, 0.30), (0.57, 0.28), (0.61, 0.13), (0.66, 0.38), (0.71, 0.22), (0.76, 0.33),
         (0.80, 0.11), (0.84, 0.27), (0.89, 0.39), (0.92, 0.18), (0.25, 0.46), (0.74, 0.46),
         (0.14, 0.44), (0.87, 0.48), (0.48, 0.09), (0.53, 0.42), (0.05, 0.32), (0.96, 0.30)]


def clock(level, ticks, to):
    """The scene ends by itself: the dark comes, then the next scene."""
    level.things += [
        linked("clock", track("rules.Number.value", [(0, 0), (ticks, 1)], started=True,
                              end_action="leave")),
        linked("dark_leave", {"rules.OnAction": {"action": "leave", "source": "dark",
                                                 "field": "tween2d.Settle.toward",
                                                 "value": 255}}),
        linked("dark_slow", {"rules.OnAction": {"action": "leave", "source": "dark",
                                                "field": "tween2d.Settle.rate", "value": 0.045}}),
        linked("the_end", {"scene_switch.GoToScene": {"scene": to, "after_ticks": ticks + 110}}),
    ]
    level.things[-4]["components"]["rules.Number"] = {"value": 0}


def ending(secrets):
    """The farewell. He comes to the edge; the spirit circles him, then goes up, and up, until it is
    a star; every light found on the way lights one beside it; the Night behind him comes undone;
    and it is day."""
    look = chapter_4.look((118, 108, 138), (255, 236, 232), 0.7, (255, 176, 152), stars=1.0,
                          wind=(0.12, 0.2), foreground=False)
    look["sun"].update(at=(900, 520), size=1500)
    look["air"] = {"snow": dict(SNOW, rate=6, alpha=150)}
    look["comes"] = 0.03
    level = Path("ending", 4, 4200, look, top=-1700, next_scene="homeward", seed=46)
    level.walker = True
    level.flat(2000)
    level.slope(60, 400)
    level.slope(-30, 160)
    level.flat(140)
    edge = level.x  # past it, nothing but the sky
    stands = edge - 250
    level.abyss(edge, 4400, level.bottom + 60)
    level.start = (stands - 620, GROUND_Y)
    level.y = level.ground_at(stands)
    level.start = (stands - 620, level.ground_at(stands - 620))
    # He walks, slows down, stops: 80 units a second for the first while.
    level.walks = track("transform2d.Velocity.x", [(0, 80), (430, 80), (500, 0)], started=True)
    # What the spirit follows: him, then a point that climbs into the sky.
    level.spirit = {"target": "guide", "offset_x": 0, "offset_y": 0, "stiffness": 0.035}
    high = level.y - 150
    level.things += [
        {"name": "guide", "components": {
            "tag.Tag": {"tag": "guide"},
            "transform2d.Position": {"x": stands + 40, "y": high},
            **track("transform2d.Position.y", [(0, high), (720, high), (800, high - 30),
                                               (1180, high - 560), (1400, high - 800)],
                    started=True)}},
        linked("sky_rises", track("camera2d.CameraFollow.offset_y", [
            (0, -154), (760, -154), (1180, -700), (1400, -760)], onto="camera", started=True)),
        linked("spirit_shines", track("light2d.Light.radius", [
            (0, 340), (640, 340), (760, 900), (1100, 1500), (1400, 700)], onto="spirit",
            started=True)),
        linked("dawn_red", track("light2d.Ambient.red", [(0, 118), (800, 124), (1400, 232)],
                                 onto="camera", started=True)),
        linked("dawn_green", track("light2d.Ambient.green", [(0, 108), (800, 112), (1400, 206)],
                                   onto="camera", started=True)),
        linked("dawn_blue", track("light2d.Ambient.blue", [(0, 138), (800, 140), (1400, 210)],
                                  onto="camera", started=True)),
    ]
    # The Night has followed to the last; it stops where the light begins, and thins away.
    night = level.start[0] - 560
    for index in range(2):
        level.add(f"night_{index}", night + 150, level.y - 500 + 780 * (index - 0.3), {
            "sprite2d.Sprite": sprite("night_edge", 420, 840, LAYERS["front"], frame=index,
                                      unlit=True),
            "sprite2d.SpriteAnimation": {"frame_count": 4, "ticks_per_frame": 11,
                                         "elapsed": index * 14},
            **track("sprite2d.Sprite.alpha", [(0, 255), (760, 255), (1060, 0)], started=True)})
    level.add("night_body", night, level.y - 300, {
        "sprite2d.Sprite": sprite("black", 1200, 2600, LAYERS["front"], pivot_x=1.0, unlit=True),
        **track("sprite2d.Sprite.alpha", [(0, 255), (760, 255), (1060, 0)], started=True)})
    for index, (x, y, size) in enumerate([(-60, -210, 70), (-150, -60, 50), (10, -80, 40)]):
        level.add(f"night_eyes_{index}", night + x, level.y + y, {
            "sprite2d.Sprite": sprite("eyes", size, size / 2, LAYERS["front"] + 1, unlit=True),
            "sprite2d.SpriteAnimation": {"frame_count": 8, "ticks_per_frame": 12,
                                         "elapsed": index * 25},
            **track("sprite2d.Sprite.alpha", [(0, 255), (800, 255), (900, 0)], started=True)})
    # The lights found on the way: a star each.
    level.stars = secrets
    for index, key in enumerate(secrets):
        x, y = STARS[index % len(STARS)]
        level.add(f"star_{index}", stands + (x - 0.5) * 1280, level.y - 1080 + y * 560, {
            "records.Record": {"key": key, "source": "nothing", "field": "rules.Number.value"},
            "rules.Number": {"value": 0},
            "sprite2d.Sprite": sprite("spirit", 34, 34, LAYERS["stars"] + 1, alpha=0, red=255,
                                      green=240, blue=200, unlit=True),
            "sprite2d.SpriteAnimation": {"frame_count": 8, "ticks_per_frame": 11,
                                         "elapsed": index * 9},
            **bind("records.Record.best", "sprite2d.Sprite.alpha", out_high=255)})
    level.scatter(200, edge - 300, 420, chapter_4.PEAK)
    clock(level, FAREWELL, "homeward")
    return level


def homeward():
    """The first place of the game, by day: he walks home, alone; and between the trees, a light
    answers him."""
    look = copy.deepcopy(chapter_1.look((236, 232, 214), (255, 250, 236), 1.1))
    look["sun"].update(color=(255, 236, 190), at=(860, 240))
    look["sky"] = "day_sky"
    look["mist"] = ((255, 250, 232, 110), (246, 246, 226, 90), (236, 240, 220, 60))
    look["planes"] = {"ridge": (255, 255, 244)}
    look["air"] = {"leaves": chapter_1.LEAVES, "dust": dict(DUST, alpha=170)}
    look["alone"] = True
    look["comes"] = 0.03
    level = Path("homeward", 1, 3400, look, next_scene="prologue", seed=11)
    level.walker = True
    level.walk(3600)
    level.start = (2450, level.ground_at(2450))
    # He goes back the way he came, stops, looks; then goes on.
    level.walks = track("transform2d.Velocity.x", [(0, -80), (560, -80), (620, 0), (900, 0),
                                                   (960, -80)], started=True)
    x, y = 1180, GROUND_Y - 250
    level.add("answer", x, y, {
        "sprite2d.Sprite": sprite("spirit", 60, 60, LAYERS["near_trees"] + 1, alpha=0, unlit=True),
        "sprite2d.SpriteAnimation": {"frame_count": 8, "ticks_per_frame": 8},
        **track("sprite2d.Sprite.alpha", [(0, 0), (650, 0), (720, 255), (840, 255), (900, 60),
                                          (960, 255)], started=True)})
    level.add("answer_light", x, y, {
        **light(420, BLUE, 0),
        **track("light2d.Light.intensity", [(0, 0), (650, 0), (720, 0.9), (840, 0.9), (900, 0.2),
                                            (960, 0.8)], started=True)})
    chapter_1.dress(level)
    clock(level, HOMEWARD, "prologue")
    return level


def levels(before):
    secrets = [f"light_{level.name}_{index + 1}" for level in before if level.name != "prologue"
               for index in range(level.secrets)]
    return [ending(secrets), homeward()]
