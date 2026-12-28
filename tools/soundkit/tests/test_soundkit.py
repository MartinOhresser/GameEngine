"""soundkit: python3 -m unittest discover -s tools/soundkit/tests (needs numpy)."""
import os
import struct
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

from soundkit import RATE, Bank, boats, crafts, dsp, gestures, listen, measure, nature, wav  # noqa: E402


def sine(pitch, time=1.0, loud=0.5):
    return loud * np.sin(dsp.TAU * pitch * np.arange(int(time * RATE)) / RATE)


class Files(unittest.TestCase):
    def test_a_small_file_sounds_as_the_whole_one(self):
        made = np.stack([sine(440), sine(660, loud=0.3)], axis=-1)
        small, whole = wav.adpcm(made), wav.pcm(made)
        self.assertLess(len(small) * 3.9, len(whole))
        kept = wav.read(small)
        self.assertGreater(measure.noise_of(made, kept), 30)
        self.assertGreater(measure.noise_of(made, wav.read(whole)), 80)
        # Each channel keeps its own note.
        self.assertAlmostEqual(measure.pitch(kept[:, 0]), 440, delta=1)
        self.assertAlmostEqual(measure.pitch(kept[:, 1]), 660, delta=1)

    def test_a_small_file_is_whole_blocks(self):
        data = wav.adpcm(sine(300, 0.1))
        kind, channels, rate, _, align, bits, extra, each = struct.unpack_from("<HHIIHHHH", data, 20)
        self.assertEqual((kind, channels, rate, bits, extra), (0x11, 1, RATE, 4, 2))
        self.assertEqual(each, (align - 4) * 2 + 1)
        self.assertEqual(len(wav.read(data)) % each, 0)

    def test_the_length_of_a_loop_fills_its_blocks(self):
        for count in (1, 40000, 832000):
            self.assertEqual(wav.whole(count) % wav.BLOCK_SAMPLES, 0)


class Measures(unittest.TestCase):
    def test_loudness_is_that_of_the_norm(self):
        # BS.1770: a sine at 997 Hz, full scale, on one channel, is -3.01 LUFS.
        self.assertAlmostEqual(measure.loudness(sine(997, 2, 1.0), True), -3.01, delta=0.1)
        self.assertAlmostEqual(measure.loudness(sine(997, 2, 0.1), True), -23.01, delta=0.1)

    def test_a_click_at_the_seam_is_seen(self):
        self.assertLess(measure.seam(sine(100)), 1.5)
        self.assertGreater(measure.seam(sine(100.4)), 5)


class Sounds(unittest.TestCase):
    def test_loops_come_round_without_a_click(self):
        rng = np.random.default_rng(1)
        for make, numbers in ((nature.surf, {"time": 6, "waves": 1}), (nature.wind, {"time": 5}),
                              (nature.leaves, {"time": 5}), (nature.fire, {"time": 4}),
                              (nature.crickets, {"time": 4}), (nature.rain, {"time": 4}),
                              (nature.brook, {"time": 4}), (nature.rain_roof, {"time": 4}),
                              (nature.drips, {"time": 5}), (nature.boil, {"time": 4}), (nature.lapping, {"time": 4, "laps": 3}),
                              (nature.birds, {"time": 6, "calls": 3}), (gestures.reel, {}),
                              (gestures.strain, {}), (boats.hull_laps, {"time": 4, "laps": 3}),
                              (boats.cloth, {"time": 4}),
                              (crafts.kiln, {"time": 4}), (crafts.embers, {"time": 4}), (crafts.hamlet, {"time": 8, "tasks": 3})):
            with self.subTest(make.__name__):
                made = make(rng, **numbers)
                self.assertTrue(np.isfinite(made).all())
                self.assertEqual(len(made) % wav.BLOCK_SAMPLES, 0)
                self.assertLess(measure.seam(made), 1.5)

    def test_every_gesture_is_heard_then_is_silent(self):
        rng = np.random.default_rng(2)
        for make in (gestures.step_sand, gestures.step_grass, gestures.step_wood,
                     gestures.step_stone, gestures.step_water, gestures.axe, gestures.pickaxe,
                     gestures.hammer, gestures.tree_falls, gestures.stone_breaks, gestures.take,
                     gestures.pluck, gestures.put_down, gestures.page, gestures.drink,
                     gestures.eat, gestures.ignite, gestures.quench, gestures.cast,
                     gestures.splash, gestures.bite, gestures.snap, gestures.catch, gestures.swim,
                     boats.oar_in, boats.oar_pull, boats.creak, boats.hull_knock, boats.nail, boats.beached,
                     boats.flap, crafts.flint, crafts.stone_drag, crafts.stone_stands, crafts.dig,
                     crafts.plant, crafts.pour, crafts.step_earth, crafts.clay, crafts.pot,
                     crafts.post_driven, crafts.basket, crafts.grind, crafts.net_throw,
                     crafts.net_haul, crafts.goat, crafts.gate, crafts.fill, crafts.beam_set,
                     crafts.leaves_laid, crafts.stones_set, crafts.planks_fall, crafts.fire_takes,
                     crafts.log_cracks, crafts.written, crafts.saw, crafts.braid, crafts.gourd_fill, crafts.tool_breaks,
                     crafts.torn_wood, crafts.torn_stone, crafts.book_opens, crafts.book_closes, crafts.belly, boats.horn, nature.days_pass):
            with self.subTest(make.__name__):
                made = dsp.trimmed(make(rng))
                self.assertTrue(np.isfinite(made).all())
                self.assertGreater(np.abs(made).max(), 0.01)
                self.assertLess(np.abs(made[-10:]).max(), np.abs(made).max() * 0.01)

    def test_a_bank_brings_sounds_to_their_loudness_and_repeats_itself(self):
        with tempfile.TemporaryDirectory() as directory:
            files = []
            for _ in range(2):
                bank = Bank(directory, seed=3)
                bank.takes("step", gestures.step_wood, 2, loud=-25)
                bank.loop("fire", nature.fire, loud=-30, flat=True, time=3)
                bank.write(processes=2)
                self.assertEqual(set(bank.facts), {"step_1", "step_2", "fire"})
                for name, loud in (("step_1", -25), ("fire", -30)):
                    self.assertAlmostEqual(bank.facts[name]["loudness"], loud, delta=0.5)
                    self.assertLess(bank.facts[name]["peak"], -4)
                self.assertEqual(bank.facts["fire"]["channels"], 1)
                with open(os.path.join(directory, "step_2.wav"), "rb") as file:
                    files.append(file.read())
            self.assertEqual(files[0], files[1])
            out = os.path.join(directory, "page")
            facts = listen.write(directory, out, "Test", {"All": [("step", "Steps")]},
                                 {"Both": [("fire", 1, None), ("step", 1, [1, 2])]})
            self.assertLess(facts["Both"][0], 0)
            self.assertTrue(os.path.exists(os.path.join(out, "scene-1.wav")))


if __name__ == "__main__":
    unittest.main()
