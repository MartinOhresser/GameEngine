"""The sounds of a hamlet that works: earth, clay and stone, a net, goats and their gate.

As in gestures, each call gives one more take of the sound; kiln and hamlet are loops.
"""
import numpy as np

from .dsp import (RATE, around, band, bubbles, bump, curve, drift, grains, length, low_pass, noise,
                  place, ring, seconds, shaped, shower, slip, sweep, thump, voice)
from .gestures import PEBBLE, PLANK, STICK, STONE, _outside, _strike, axe, hammer
from .nature import fire, loop_length

FLINT = ((1450, 0.020, 0.8), (2380, 0.024, 1.0), (3950, 0.016, 0.8), (6100, 0.009, 0.5))
POT = ((410, 0.05, 0.4), (780, 0.07, 0.9), (1340, 0.055, 1.0), (2260, 0.035, 0.7))
MORTAR = ((640, 0.03, 0.7), (1080, 0.035, 1.0), (1910, 0.022, 0.6), (3200, 0.012, 0.3))
# A post: a trunk that a mallet hits on its end, brighter than one an axe bites.
POST = ((168, 0.05, 0.8), (290, 0.05, 1.0), (470, 0.04, 1.0), (790, 0.028, 0.8), (1310, 0.016, 0.6),
        (2200, 0.009, 0.4))
WICKER = ((720, 0.010, 1.0), (1500, 0.007, 0.7), (2700, 0.004, 0.4))


def _eased(made, most=7.0):
    """Its rare highest points rounded: none is more than most times its middle loudness."""
    top = most * np.sqrt(np.mean(made ** 2)) + 1e-12
    return top * np.tanh(made / top)


# --- stone

def flint(rng):
    """A stone struck on another to shape it: a clear knock, a flake that comes off and falls."""
    count = length(0.7)
    made = _strike(rng, count, FLINT, 0.00015) + 0.5 * _strike(rng, count, STONE, 0.0004)
    chips = bump(count, 0.012, 0.006, 0.03)
    made += shower(rng, count, grains(rng, 2500, 8000, 0.0006, 0.002), 900 * chips, 0.7) * 0.10
    falls = rng.uniform(0.22, 0.32)
    for n in range(int(rng.integers(1, 4))):
        made += _strike(rng, count, PEBBLE, 0.0002, falls + n * rng.uniform(0.04, 0.07), 0.2) * 0.12 / (n + 1)
    return _outside(rng, made, 0.18)


def stone_drag(rng, time=2.4):
    """A tall stone hauled over the ground: it grinds, sticks, goes on."""
    count = length(time)
    pull = curve(((0, 0), (0.25, 0.8), (time * 0.4, 0.55), (time * 0.6, 1), (time * 0.85, 0.5), (time, 0)), count)
    rough = pull * drift(rng, count, 11, 0.35, 1)
    made = noise(rng, count, band(90, 420)) * rough * 0.40
    made += noise(rng, count, band(420, 1900, 1)) * rough ** 1.6 * 0.28
    grit = [ring(length(0.05), [(p, 0.007, 1), (p * 1.7, 0.005, 0.6)], 0.0005) for p in rng.uniform(600, 2600, 20)]
    made += shower(rng, count, grit, 150 * rough, 0.7) * 0.20
    return made + slip(rng, count, 30 * pull, STONE, 0.6) * pull * 0.20


def stone_stands(rng):
    """A tall stone that tips into its hole and stands: a deep blow, earth that runs in after it."""
    count = length(2.0)
    lands = 0.45
    made = noise(rng, count, band(140, 900, 1)) * bump(count, lands * 0.8, 0.25, 0.05) * 0.18
    made += thump(count, 52, 0.20, lands) * 1.3 + _strike(rng, count, STONE, 0.0015, lands) * 0.30
    made += noise(rng, count, band(60, 380)) * bump(count, lands + 0.02, 0.012, 0.14) * 0.6
    late = bump(count, lands + 0.18, 0.12, 0.35)
    made += shower(rng, count, grains(rng, 700, 3800, 0.001, 0.004), 1400 * late, 0.8) * 0.12
    return _outside(rng, made, 0.3, 0.7)


# --- earth

def dig(rng):
    """A hoe or a spade in soil: it bites, turns, and the clods fall."""
    count = length(0.95)
    turn = rng.uniform(0.30, 0.38)
    bite = bump(count, 0.03, 0.02, 0.05)
    made = thump(count, rng.uniform(90, 112), 0.05, 0.012) * 0.55 + noise(rng, count, band(300, 1900)) * bite * 0.40
    made += shower(rng, count, grains(rng, 900, 4500), 2600 * bite, 0.7) * 0.10
    lift = bump(count, turn, 0.12, 0.12)
    made += shower(rng, count, grains(rng, 500, 3000, 0.001, 0.005), 1900 * lift, 0.7) * 0.09
    for _ in range(int(rng.integers(2, 5))):
        made += thump(count, rng.uniform(120, 210), 0.018, turn + rng.uniform(0.10, 0.34)) * rng.uniform(0.08, 0.2)
    return made


def plant(rng):
    """A hand that closes the earth over a seed: a rustle and two pats."""
    count = length(0.9)
    made = shower(rng, count, grains(rng, 800, 3600, 0.001, 0.004), 1500 * bump(count, 0.12, 0.10, 0.10), 0.6) * 0.09
    for at in (rng.uniform(0.33, 0.37), rng.uniform(0.54, 0.60)):
        made += thump(count, rng.uniform(125, 150), 0.030, at) * 0.45
        made += noise(rng, count, band(350, 2200, 1)) * bump(count, at + 0.008, 0.008, 0.022) * 0.30
    return made


def pour(rng, time=1.8):
    """Water poured on the earth from a gourd: a thin stream that patters, then drops."""
    count = length(time + 0.5)
    flow = curve(((0, 0), (0.15, 1), (time * 0.7, 0.8), (time, 0.12), (time + 0.5, 0)), count) * drift(
        rng, count, 7, 0.6, 1)
    made = noise(rng, count, band(900, 5200, 1)) * flow * 0.16
    made += shower(rng, count, bubbles(rng, 500, 1900), 130 * flow, 0.5) * 0.12
    return made + shower(rng, count, grains(rng, 1200, 5000, 0.0008, 0.003), 800 * flow, 0.6) * 0.06


def step_earth(rng):
    """A foot on a beaten path: firm, dull, a few grains that roll."""
    count = length(0.45)
    toe = rng.uniform(0.09, 0.13)
    made = thump(count, 96, 0.030, 0.006) * 0.50
    for at, loud in ((0.012, 1.0), (toe, 0.6)):
        level = bump(count, at, 0.010, 0.026) * loud
        made += noise(rng, count, band(280, 2100, 1)) * level * 0.42
        made += shower(rng, count, grains(rng, 1300, 5200), 1500 * level, 0.4) * 0.12
    return made


# --- clay

def clay(rng):
    """Wet clay thrown and pressed: a slap, then the hands that slide."""
    count = length(0.75)
    made = thump(count, rng.uniform(135, 165), 0.032, 0.006) * 0.60
    made += noise(rng, count, band(350, 2800, 1)) * bump(count, 0.010, 0.006, 0.022) * 0.60
    slide = bump(count, rng.uniform(0.28, 0.36), 0.12, 0.11)
    pitches = curve(((0, 420), (0.3, 900), (0.75, 520)), count)
    made += sweep(rng, count, pitches, 0.5) * slide * 0.13
    return made + shower(rng, count, bubbles(rng, 380, 1300), 55 * slide, 0.6) * 0.14


def pot(rng):
    """A fired pot set down: it rings a little, hollow, and rocks to rest."""
    count = length(0.8)
    made = _strike(rng, count, POT, 0.0004)
    at, loud = rng.uniform(0.08, 0.12), 0.40
    for _ in range(3):
        made += _strike(rng, count, POT, 0.0005, at, 0.03) * loud
        at, loud = at + rng.uniform(0.05, 0.08), loud * 0.5
    return _outside(rng, made, 0.12)


def kiln(rng, time=16):
    """An oven of clay that burns: a fire heard through its mouth, with a deep breath. A loop."""
    burns = fire(rng, time, 1.3)
    burns = burns if burns.ndim == 1 else burns.mean(axis=1)
    count = len(burns)
    made = _eased(shaped(burns, low_pass(2400, 1)) / (np.std(burns) + 1e-9) * 0.10, 5.0)
    breath = drift(rng, count, 0.8, 0.45, 1)
    return made + (noise(rng, count, around(170, 0.5)) * 0.07 + noise(rng, count, around(430, 0.4)) * 0.05) * breath


def embers(rng, time=16):
    """What is left of a fire, or one kept low under a rack of fish: it ticks. A loop."""
    return _eased(fire(rng, time, 0.5))


# --- wood, wicker, herbs

def post_driven(rng):
    """A post driven into the sea bed, one blow of a heavy mallet: wood, and water that shivers."""
    count = length(0.9)
    made = _strike(rng, count, POST, 0.0005)
    made += thump(count, 84, 0.05) * 0.20
    made += noise(rng, count, band(1200, 5000, 1)) * bump(count, 0.001, 0.001, 0.005) * 0.35
    late = bump(count, 0.10, 0.05, 0.14)
    made += noise(rng, count, band(500, 2800, 1)) * late * 0.07
    return _outside(rng, made + shower(rng, count, bubbles(rng, 420, 1700), 45 * late, 0.6) * 0.09, 0.25)


def basket(rng):
    """A full basket lifted or laid down: the wicker complains, what is in it shifts."""
    count = length(0.8)
    pulls = curve(((0, 0), (0.08, 34), (0.3, 58), (0.5, 24), (0.62, 0), (0.8, 0)), count)
    level = bump(count, 0.24, 0.16, 0.14)
    made = slip(rng, count, pulls, WICKER, 0.7) * level * 0.55
    made += noise(rng, count, band(600, 3600, 1)) * level * drift(rng, count, 30, 0.4, 1) * 0.10
    for _ in range(int(rng.integers(2, 5))):
        made += _strike(rng, count, STICK, 0.0012, rng.uniform(0.18, 0.55), 0.25) * rng.uniform(0.05, 0.14)
    return made + thump(count, 105, 0.035, rng.uniform(0.50, 0.56)) * 0.25


def grind(rng, turns=3):
    """Herbs crushed in a stone mortar: the pestle turns, then knocks."""
    count = length(0.42 * turns + 0.5)
    made = np.zeros(count)
    for n in range(turns):
        at = 0.18 + 0.42 * n + rng.uniform(-0.03, 0.03)
        level = bump(count, at, 0.13, 0.10) * rng.uniform(0.7, 1)
        made += noise(rng, count, around(rng.uniform(1300, 1900), 0.8)) * level * 0.16
        made += shower(rng, count, grains(rng, 1500, 5500), 800 * level, 0.7) * 0.09
    return made + _strike(rng, count, MORTAR, 0.0005, 0.42 * turns + 0.12) * 0.30


# --- a net

def net_throw(rng):
    """A net that opens in the air and falls flat on the water, all its weights together."""
    count = length(1.7)
    lands = rng.uniform(0.52, 0.60)
    pitches = curve(((0, 500), (lands * 0.6, 1500), (lands, 900), (1.7, 700)), count)
    made = sweep(rng, count, pitches, 0.7) * bump(count, lands * 0.6, 0.2, 0.10) * 0.20
    fall = curve(((0, 0), (lands - 0.02, 0), (lands + 0.03, 1), (lands + 0.16, 0.5), (lands + 0.35, 0),
                  (1.7, 0)), count)
    made += shower(rng, count, bubbles(rng, 420, 1500), 260 * fall, 0.5) * 0.17
    made += noise(rng, count, band(700, 5200, 1)) * fall * 0.26
    foam = bump(count, lands + 0.28, 0.12, 0.30)
    return made + noise(rng, count, band(1800, 6500, 1)) * foam * 0.05


def net_haul(rng, time=1.9):
    """An armful of wet net pulled in: it drips and drags, and what is in it flaps."""
    count = length(time)
    pull = curve(((0, 0), (0.25, 0.9), (0.7, 0.35), (1.05, 1), (1.5, 0.3), (time, 0)), count)
    made = noise(rng, count, band(400, 2600, 1)) * pull * drift(rng, count, 18, 0.4, 1) * 0.28
    made += shower(rng, count, bubbles(rng, 500, 2300), 90 * pull + 14, 0.7) * 0.13
    made += slip(rng, count, 26 * pull, WICKER, 0.6) * pull * 0.12
    for _ in range(int(rng.integers(3, 7))):
        at = rng.uniform(0.5, time - 0.3)
        made += noise(rng, count, band(500, 3400, 1)) * bump(count, at, 0.004, 0.016) * rng.uniform(0.15, 0.35)
        made += thump(count, 175, 0.016, at) * 0.18
    return made * np.clip((time - seconds(count)) / 0.15, 0, 1)


# --- goats

def goat(rng, small=0.0):
    """A goat that bleats: a voice that shakes. small 1: a kid, higher and shorter."""
    lasts = rng.uniform(0.55, 0.95) * (1 - 0.35 * small)
    count = length(lasts + 0.15)
    t = seconds(count)
    base = rng.uniform(250, 320) * (1 + 0.65 * small)
    shape = curve(((0, 0.90), (lasts * 0.15, 1.06), (lasts * 0.7, 1.0), (lasts, 0.86), (lasts + 0.15, 0.84)), count)
    shake = np.sin(2 * np.pi * np.cumsum(drift(rng, count, 3, 7.5, 10.5)) / RATE)
    pitches = base * shape * (1 + 0.035 * shake) * (1 + 0.012 * noise(rng, count, low_pass(60)))
    buzz = voice(pitches, tuple(1 / n ** 0.8 for n in range(1, 15)))
    size = 1 + 0.30 * small
    mouth = (around(720 * size, 0.28), 1.0), (around(1650 * size, 0.22), 0.75), (around(2750 * size, 0.2), 0.40)
    made = sum(shaped(buzz, gain) * loud for gain, loud in mouth) + 0.12 * shaped(buzz, low_pass(500))
    made += noise(rng, count, around(1700 * size, 0.6)) * 0.05
    level = curve(((0, 0), (0.05, 0.9), (lasts * 0.5, 1), (lasts * 0.85, 0.6), (lasts, 0), (lasts + 0.15, 0)), count)
    return _outside(rng, made * level * (0.72 + 0.28 * shake) * np.minimum(t / 0.02, 1), 0.2, 0.5)


def gate(rng, time=1.3):
    """The gate of a pen: its wooden hinge turns, then it knocks on its post."""
    count = length(time)
    shut = time - 0.35
    pulls = curve(((0, 0), (0.1, 30), (shut * 0.5, 62), (shut, 26), (shut + 0.03, 0), (time, 0)), count)
    made = slip(rng, count, pulls, ((620, 0.012, 1), (1180, 0.010, 0.9), (2050, 0.007, 0.6)), 0.3)
    made *= curve(((0, 0), (0.1, 0.7), (shut * 0.6, 1), (shut, 0.4), (shut + 0.03, 0), (time, 0)), count) * 0.50
    made += _strike(rng, count, PLANK, 0.0006, shut) * 0.40 + _strike(rng, count, STICK, 0.0006, shut + 0.09) * 0.22
    return _outside(rng, made, 0.18)


# --- together

def hamlet(rng, time=32, tasks=10):
    """A few people at work a little way off: axes, mallets, a hoe, a pot, a goat, each in its
    place; none of them near. A loop."""
    count = loop_length(time)
    made = np.zeros((count, 2))
    works = ((axe, 3, 1.5), (hammer, 4, 0.7), (dig, 3, 1.7), (flint, 4, 0.8), (pot, 1, 1), (goat, 1, 1), (goat, 2, 1.6))
    for n in range(tasks):
        make, times, every = works[int(rng.integers(0, len(works)))]
        at, side = (n + rng.uniform(0.1, 0.8)) * count / RATE / tasks, rng.uniform(-0.8, 0.8)
        far, loud = rng.uniform(1300, 2600), rng.uniform(0.5, 1.0)
        for turn in range(times):
            one = make(rng)
            one = shaped(np.concatenate([one, np.zeros(length(0.2))]), low_pass(far, 1))
            one = place(_eased(one, 5.0) / (np.sqrt(np.mean(one ** 2)) + 1e-9) * 0.05 * loud, side)
            spots = (length(at + turn * every * rng.uniform(0.94, 1.06)) + np.arange(len(one))) % count
            made[spots] += one
    return made + noise(rng, count, band(120, 900, 1), 2) * 0.0015


# --- what is built, what comes apart

def fill(rng, time=2.2):
    """An iron pot held under a spring: the stream rings on the bottom, then its note rises as the pot fills."""
    count = length(time + 0.35)
    flow = curve(((0, 0), (0.12, 1), (time * 0.9, 0.9), (time, 0), (time + 0.35, 0)), count) * drift(rng, count, 8, 0.7, 1)
    rises = curve(((0, 330), (time * 0.6, 620), (time, 1150), (time + 0.35, 1150)), count)
    made = sweep(rng, count, rises, 0.22) * flow * 0.55 + noise(rng, count, band(900, 5200, 1)) * flow * 0.10
    made += shower(rng, count, bubbles(rng, 420, 1500), 120 * flow, 0.5) * 0.13
    empty = curve(((0, 1), (0.5, 0.35), (time * 0.6, 0), (time + 0.35, 0)), count)
    made += shower(rng, count, [ring(length(0.09), POT, 0.0004)], 34 * flow * empty, 0.5) * 0.16
    return _outside(rng, made, 0.12)


def beam_set(rng):
    """A beam put up: it knocks into its place, is driven home, and the frame takes the weight."""
    count = length(1.5)
    home = rng.uniform(0.24, 0.30)
    made = _strike(rng, count, POST, 0.0010) * 0.7 + thump(count, 92, 0.05) * 0.2
    made += _strike(rng, count, POST, 0.0006, home) + thump(count, 82, 0.06, home) * 0.3
    made += _strike(rng, count, PLANK, 0.0008, home + rng.uniform(0.17, 0.22)) * 0.7
    settles = bump(count, home + 0.42, 0.10, 0.16)
    made += slip(rng, count, 34 * settles, PLANK, 0.4) * settles * 0.22
    return _eased(_outside(rng, made, 0.22, 0.5), 9)


def leaves_laid(rng):
    """Armfuls of palm leaves thrown on a roof and spread: two rustles, a pat."""
    count = length(1.4)
    made, dry = np.zeros(count), grains(rng, 900, 5200, 0.001, 0.005)
    for at, loud in ((0.10, 1.0), (rng.uniform(0.48, 0.58), 0.8)):
        level = bump(count, at, 0.07, 0.13) * loud
        made += noise(rng, count, band(700, 5200, 1)) * level * drift(rng, count, 28, 0.35, 1) * 0.42
        made += shower(rng, count, dry, 1100 * level, 0.8) * 0.12 + noise(rng, count, band(180, 600)) * level * 0.16
    return made + thump(count, 118, 0.04, rng.uniform(0.86, 0.94)) * 0.35


def stones_set(rng, many=3):
    """A course of a stone wall: heavy stones that land one on the other, grate and sit."""
    count = length(1.9)
    made, at = np.zeros(count), 0.02
    for n in range(many):
        made += _strike(rng, count, STONE, 0.0009, at, 0.12) + thump(count, rng.uniform(70, 90), 0.06, at) * 0.35
        made += noise(rng, count, band(200, 1300, 1)) * bump(count, at + 0.01, 0.006, 0.05) * 0.5
        rub = bump(count, at + 0.16, 0.05, 0.06)
        made += noise(rng, count, band(500, 2600, 1)) * rub * drift(rng, count, 40, 0.2, 1) * 0.20
        at += rng.uniform(0.38, 0.48)
    level = bump(count, 0.3, 0.2, 0.5)
    made += shower(rng, count, grains(rng, 1200, 5200, 0.0008, 0.003), 260 * level, 0.8) * 0.06
    return _eased(_outside(rng, made, 0.25, 0.6), 9)


def planks_fall(rng, time=3.0):
    """A side of a ship that gives way: it groans, tears off its nails, and its planks come down one on the other."""
    count = length(time)
    gives = 0.75
    pulls = curve(((0, 6), (gives * 0.7, 34), (gives, 80), (gives + 0.05, 0), (time, 0)), count)
    made = slip(rng, count, pulls, POST, 0.5) * curve(((0, 0.15), (gives, 0.7), (gives + 0.06, 0), (time, 0)), count)
    made += shower(rng, count, grains(rng, 1200, 6000, 0.001, 0.006), 420 * bump(count, gives, 0.02, 0.08), 0.9) * 0.26
    at = gives + 0.22
    for n in range(int(rng.integers(6, 9))):
        loud = rng.uniform(0.5, 1.0) * 0.86 ** n
        made += _strike(rng, count, PLANK, 0.0009, at, 0.22) * loud + thump(count, rng.uniform(70, 110), 0.07, at) * 0.7 * loud
        at += rng.uniform(0.05, 0.24)
    dust = bump(count, gives + 0.35, 0.12, 0.5)
    made += noise(rng, count, band(60, 320)) * dust * 0.35
    made += shower(rng, count, grains(rng, 800, 4200, 0.001, 0.005), 380 * dust, 1.0) * 0.12
    return _eased(_outside(rng, made, 0.3, 0.8), 9)


def fire_takes(rng, time=3.4):
    """A great pile of wood that takes at once: the crackle runs up it, then the flames roar."""
    count = length(time)
    climbs = curve(((0, 0.05), (0.7, 0.35), (1.5, 1), (2.2, 0.8), (time, 0)), count)
    made = noise(rng, count, band(45, 300, 1)) * climbs * drift(rng, count, 8, 0.5, 1) * 1.0
    made += noise(rng, count, band(350, 2400, 1)) * climbs ** 1.6 * drift(rng, count, 13, 0.5, 1) * 0.34
    snaps = grains(rng, 800, 5200, 0.0006, 0.004)
    return made + shower(rng, count, snaps, curve(((0, 14), (0.9, 90), (2.0, 60), (time, 6)), count), 1.0) * 0.30


def log_cracks(rng, time=1.5):
    """In a great fire, a log that bursts and sinks, and the sparks that go up."""
    count = length(time)
    made = shower(rng, count, grains(rng, 700, 4200, 0.001, 0.006), 700 * bump(count, 0.03, 0.004, 0.03), 0.9) * 0.6
    made += _strike(rng, count, STICK, 0.0006, 0.02) * 0.8
    for at in 0.16 + np.sort(rng.random(2)) * 0.25:
        made += _strike(rng, count, POST, 0.0012, at, 0.2) * 0.4
    puff = bump(count, 0.12, 0.08, 0.4)
    made += noise(rng, count, band(120, 900, 1)) * puff * 0.22
    return _eased(made + shower(rng, count, grains(rng, 1500, 6000, 0.0005, 0.002), 130 * puff, 1.0) * 0.2, 6)


def written(rng, strokes=11):
    """A pencil on thick paper: a few words, then the line drawn under them."""
    count = length(strokes * 0.13 + 1.3)
    made, at = np.zeros(count), 0.05
    for n in range(strokes + 1):
        last = n == strokes
        lasts = 0.55 if last else rng.uniform(0.05, 0.12)
        at += 0.16 if last else 0.0
        speed = bump(count, at + lasts * 0.4, lasts * 0.35, lasts * 0.35)
        made += noise(rng, count, around(rng.uniform(2300, 3400), 0.7)) * speed * drift(rng, count, 60, 0.35, 1) * (1.0 if last else 0.7)
        made += _strike(rng, count, ((420, 0.006, 1.0), (900, 0.004, 0.6)), 0.0008, at) * 0.10
        at += lasts + rng.uniform(0.02, 0.07) + (0.12 if n % 4 == 3 else 0)
    return made


# --- what is made by hand, and what comes apart

def saw(rng, time=0.62):
    """One stroke of a saw through a log: it bites, its teeth run along the wood, and dust falls."""
    count = length(time + 0.3)
    push = bump(count, time * 0.55, time * 0.45, time * 0.14)
    teeth = curve(((0, 40), (time * 0.55, rng.uniform(92, 118)), (time, 50), (time + 0.3, 40)), count)
    made = slip(rng, count, teeth, ((330, 0.012, 0.8), (720, 0.010, 1.0), (1380, 0.006, 0.7), (2300, 0.004, 0.35)), 0.25) * push * 0.6
    made += noise(rng, count, band(600, 3600, 1)) * push * drift(rng, count, 45, 0.45, 1) * 0.22
    dust = bump(count, time * 0.8, 0.12, 0.10)
    return _outside(rng, made + shower(rng, count, grains(rng, 1500, 5000), 260 * dust, 0.8) * 0.05, 0.12)


def braid(rng, twists=3):
    """Fibres rolled and pulled tight in the hands, a few times; the knot creaks at the end."""
    count = length(0.34 * twists + 0.6)
    made = np.zeros(count)
    for n in range(twists):
        at = 0.10 + 0.34 * n + rng.uniform(-0.03, 0.03)
        rolls = bump(count, at + 0.06, 0.09, 0.07)
        made += noise(rng, count, band(700, 3200, 1)) * rolls * drift(rng, count, 50, 0.35, 1) * 0.20
        made += shower(rng, count, grains(rng, 1000, 4200, 0.001, 0.004), 420 * rolls, 0.7) * 0.10
    pulled = bump(count, 0.34 * twists + 0.14, 0.12, 0.07)
    made += slip(rng, count, np.full(count, rng.uniform(48, 62)), ((520, 0.010, 1.0), (1150, 0.007, 0.7), (2100, 0.004, 0.3)), 0.35) * pulled * 0.45
    return made + noise(rng, count, band(500, 2200, 1)) * pulled * 0.12


def gourd_fill(rng, time=1.6):
    """A small gourd held under water: it swallows, bubble after bubble, on a note that rises, and it is full."""
    count = length(time + 0.4)
    made = shower(rng, count, bubbles(rng, 500, 1700), 26 * bump(count, time * 0.5, time * 0.45, time * 0.25), 0.4) * 0.12
    at = 0.12
    while at < time:
        full = at / time
        size = 250 + 330 * full ** 1.4
        glug = bump(count, at, 0.018, 0.045)
        bends = curve(((0, size * 0.8), (at, size * 0.85), (at + 0.07, size * 1.25), (time + 0.4, size)), count)
        made += voice(bends, (1, 0.25, 0.08)) * glug * rng.uniform(0.35, 0.5) * (1 - 0.4 * full)
        made += noise(rng, count, band(400, 1800, 1)) * glug * 0.05
        at += rng.uniform(0.13, 0.19) * (1 - 0.35 * full)
    return _outside(rng, made, 0.10)


def tool_breaks(rng):
    """The handle of a tool gives way under the blow: a dry crack, splinters, and its head that falls."""
    count = length(1.3)
    crack = bump(count, 0.012, 0.004, 0.018)
    made = _strike(rng, count, STICK, 0.0003, 0.01, 0.1) * 0.9 + noise(rng, count, band(900, 6000, 1)) * crack * 0.8
    made += _strike(rng, count, PLANK, 0.0006, 0.045, 0.15) * 0.5
    made += shower(rng, count, grains(rng, 1200, 5200, 0.001, 0.005), 420 * bump(count, 0.07, 0.03, 0.07), 0.9) * 0.16
    falls = rng.uniform(0.42, 0.50)
    made += _strike(rng, count, STONE, 0.0012, falls, 0.2) * 0.30 + thump(count, rng.uniform(95, 120), 0.05, falls) * 0.35
    made += _strike(rng, count, STICK, 0.0012, falls + rng.uniform(0.10, 0.16), 0.2) * 0.16
    return _eased(_outside(rng, made, 0.18), 9)


def torn_wood(rng, time=1.5):
    """Something small made of wood, taken down: a joint tears, and three or four pieces drop."""
    count = length(time)
    pulls = curve(((0, 14), (0.20, 70), (0.24, 0), (time, 0)), count)
    made = slip(rng, count, pulls, POST, 0.5) * curve(((0, 0.1), (0.2, 0.6), (0.25, 0), (time, 0)), count)
    made += shower(rng, count, grains(rng, 1200, 5600, 0.001, 0.005), 380 * bump(count, 0.22, 0.02, 0.06), 0.9) * 0.2
    at = 0.34
    for n in range(int(rng.integers(3, 5))):
        loud = rng.uniform(0.55, 1.0) * 0.82 ** n
        made += _strike(rng, count, PLANK, 0.001, at, 0.25) * loud + thump(count, rng.uniform(80, 115), 0.05, at) * 0.4 * loud
        at += rng.uniform(0.09, 0.22)
    return _eased(_outside(rng, made, 0.22, 0.5), 9)


def torn_stone(rng, time=1.6):
    """A low wall that comes down: it slips, then its stones roll on each other."""
    count = length(time)
    slides = bump(count, 0.18, 0.15, 0.10)
    made = noise(rng, count, band(180, 1500, 1)) * slides * drift(rng, count, 40, 0.4, 1) * 0.30
    at = 0.22
    for n in range(int(rng.integers(5, 8))):
        loud = rng.uniform(0.5, 1.0) * 0.85 ** n
        made += _strike(rng, count, STONE, 0.0007, at, 0.25) * loud * 0.8 + thump(count, rng.uniform(80, 120), 0.05, at) * 0.45 * loud
        at += rng.uniform(0.06, 0.18)
    grit = bump(count, 0.5, 0.2, 0.25)
    return _eased(_outside(rng, made + shower(rng, count, grains(rng, 1500, 5000), 300 * grit, 1.0) * 0.08, 0.22, 0.5), 9)


def book_opens(rng):
    """A thick notebook: its leather gives, the cover falls back, and a few leaves follow."""
    count = length(0.95)
    gives = bump(count, 0.09, 0.07, 0.05)
    made = slip(rng, count, np.full(count, rng.uniform(34, 46)), ((260, 0.012, 1.0), (560, 0.009, 0.7), (1100, 0.005, 0.3)), 0.4) * gives * 0.28
    made += _strike(rng, count, ((165, 0.03, 1.0), (330, 0.02, 0.7), (640, 0.010, 0.3)), 0.003, 0.24, 0.1) * 0.35
    leaves = 0.6 * bump(count, 0.33, 0.07, 0.05) + bump(count, 0.52, 0.10, 0.07)
    made += noise(rng, count, band(900, 5500, 1)) * leaves * drift(rng, count, 60, 0.15, 1) * 0.26
    return made + shower(rng, count, grains(rng, 1500, 6000), 380 * leaves, 0.9) * 0.07


def book_closes(rng):
    """Its leaves come together, and the cover with a soft clap."""
    count = length(0.6)
    leaves = bump(count, 0.13, 0.10, 0.03)
    made = noise(rng, count, band(800, 5000, 1)) * leaves * drift(rng, count, 60, 0.2, 1) * 0.22
    claps = ((150, 0.035, 1.0), (290, 0.022, 0.8), (600, 0.012, 0.4))
    made += _strike(rng, count, claps, 0.002, 0.17, 0.1) * 0.6
    return made + noise(rng, count, band(200, 1600, 1)) * bump(count, 0.175, 0.01, 0.03) * 0.25


def belly(rng, time=1.5):
    """A stomach that complains: a low gurgle that wanders and gives up."""
    count = length(time + 0.2)
    level = bump(count, time * 0.45, time * 0.35, time * 0.22) * drift(rng, count, 7, 0.2, 1)
    note = 92 + 75 * drift(rng, count, 3.5, 0, 1)
    made = voice(note, (1, 0.7, 0.4, 0.25)) * level * 0.45
    return made + shower(rng, count, bubbles(rng, 150, 520), 48 * level, 0.6) * 0.30
