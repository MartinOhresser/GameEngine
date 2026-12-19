"""The sounds of Profondeurs, made by the kit (tools/gamekit/sounds.py), and what plays them."""
import math
import os

from balance import LAYER_HEIGHT
from gamekit import sounds
from gamekit.sounds import add, echo, hiss, level, round_hiss, tone
from parts import GAME, bind

LOW = 22050  # the rate of the long sounds


def turning(bank, name, pitch, seconds, rough, partials, peak):
    """A motor that goes round without a click: every note of it turns a whole number of times."""
    count = int(seconds * LOW)
    made = [value * rough for value in level(round_hiss(bank.chance(name), count, pitch * 9, LOW), 1)]
    for times, loud in partials:
        turns = round(pitch * times * seconds)
        step = math.tau * turns / count
        for i in range(count):
            made[i] += loud * math.sin(step * i + 0.4 * math.sin(math.tau * 8 * i / count))
    return bank.write(name, made, peak, LOW)


def make():
    bank = sounds.Bank(os.path.join(GAME, "sounds"), seed=21, key="D", scale="minor", timbre="wood")
    bank.interface()
    for step in range(3):
        bank.pickup(f"ore_{step + 1}", 2 * step)
    bank.hit("blow", 1.7, 0.35)
    bank.explosion("blast", 1.6, 1.2)
    bank.failure("lost")
    bank.success("sold", (0, 4, 7, 9))
    bank.success("relic", (0, 2, 4, 7, 11))
    rng = bank.chance("own")
    bank.write("gas_hiss", hiss(rng, 1.3, 2200, 5200, 0.5, 0.05, 0.6), 0.45)
    made = tone(bank.pitch(0, -1), 0.5, "metal", 0.002, 5)
    bank.write("bought", echo(add(made, tone(bank.pitch(4), 0.6, "metal", 0.002, 6), 0.12)), 0.6)
    made = tone(bank.pitch(4, 1), 0.14, "soft", 0.004, 2)
    bank.write("alarm", add(made, tone(bank.pitch(4, 1), 0.14, "soft", 0.004, 2), 0.2), 0.4)
    bank.write("lamp", tone(900, 0.04, "wood", 0.001, 8), 0.4)
    bank.write("gate", echo(add(tone(bank.pitch(0, -2), 2.4, "metal", 0.2, 2),
                                hiss(rng, 2.0, 200, 90, 1.2, 0.3, 2), 0, 0.5), 0.3), 0.7)
    turning(bank, "drill", 55, 2.0, 0.55, ((1, 0.5), (2, 0.35), (3.5, 0.25), (6, 0.12)), 0.5)
    turning(bank, "thruster", 42, 2.0, 0.9, ((1, 0.25), (2, 0.1)), 0.5)
    bank.ambience("camp", 24, ((0, 2, 4), (5, 7, 9), (3, 5, 7), (0, 2, 4)), bells=0.5,
                  bell_timbre="soft", air=0.2, air_pitch=700)
    bank.ambience("upper_mine", 20, ((0, 4), (3, 7)), octave=-2, bells=0.35, air=0.35,
                  air_pitch=260, bell_timbre="wood")
    bank.ambience("lower_mine", 20, ((0, 3), (1, 4)), octave=-2, timbre="metal", bells=0.2, air=0.5,
                  air_pitch=170, bell_timbre="metal")
    bank.ambience("silence", 20, ((0, 4, 8), (2, 6, 9)), octave=-1, timbre="soft", bells=0.6,
                  air=0.1, air_pitch=1200, bell_timbre="glass")


def plays(scene, sound, action, **more):
    scene.add(f"hear_{sound}", {"sound.Sound": {"sound": sound, "action": action, **more}})


def of_the_mine(scene):
    # One ambience melts into the next as the rig goes down.
    def comes(low, high, loud, **more):
        return bind("transform2d.Position.y", "sound.Loop.volume", low * LAYER_HEIGHT,
                    high * LAYER_HEIGHT, *loud, from_="camera", **more)

    def ambience(sound, *parts):
        scene.add(f"music_{sound}", {"tag.Tag": {"tag": f"music_{sound}"}, "sound.Loop": {
            "sound": sound, "music": True, "volume": 0, "fade": 2}}, *parts)

    ambience("upper_mine", comes(1.8, 2.2, (0.8, 0)))
    ambience("lower_mine", comes(1.8, 2.2, (0, 0.75)))
    ambience("silence", comes(3.8, 4.2, (0, 0.8)))
    scene.add("lower_mine_goes", bind(
        "transform2d.Position.y", "bind.Bind.out_high", 3.8 * LAYER_HEIGHT, 4.2 * LAYER_HEIGHT, 0.75,
        0, from_="camera", onto="music_lower_mine"))
    for sound, key, loud in (("drill", "drill_key", 0.5), ("thruster", "thrust", 0.45)):
        scene.add(f"hum_{sound}", {"sound.Loop": {"sound": sound, "volume": 0, "fade": 0.12}},
                  bind("toggle.Toggle.on", "sound.Loop.volume", 0, 1, 0, loud, from_=key))
    plays(scene, "ore_1", "ore", variants=3, pitch_spread=0.04)
    plays(scene, "blow", "hit", pitch_spread=0.15)
    plays(scene, "blast", "wrecked")
    plays(scene, "sold", "docked", volume=0.7)
    plays(scene, "lost", "stranded")
    plays(scene, "relic", "relic_found")
    plays(scene, "lamp", "lamp")
    plays(scene, "gate", "arrived")
    scene.add("hear_alarm", {"sound.Repeat": {
        "sound": "alarm", "source": "fuel", "field": "reserve.Reserve.fill", "low": 0.001,
        "high": 0.3, "every": 2.2, "volume": 0.6}})


def heard(sound, volume=0.8):
    """A thing that is heard once, as it appears."""
    return {"sound.Repeat": {"sound": sound, "field": "transform2d.Position.y", "low": 1,
                             "high": 1000000, "every": 1000, "volume": volume}}


def of_the_camp(scene, sound="camp"):
    scene.add(f"music_{sound}", {"sound.Loop": {"sound": sound, "music": True, "volume": 0.8,
                                                "fade": 2}})
    for side in ("up", "down", "left", "right"):
        scene.add("hear_move", {"sound.Sound": {"sound": "ui_move", "action": f"menu_{side}"}})
    for action, made in (("descend", "ui_accept"), ("open_journal", "ui_accept"),
                         ("go_on", "ui_accept"), ("close_journal", "ui_back"), ("back", "ui_back"),
                         ("bought", "bought"), ("refused", "ui_deny")):
        scene.add(f"hear_{action}", {"sound.Sound": {"sound": made, "action": action}})


__all__ = ["heard", "make", "of_the_camp", "of_the_mine"]
