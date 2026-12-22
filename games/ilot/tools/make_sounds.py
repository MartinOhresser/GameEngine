"""The sounds of the island, written in games/ilot/sounds. Needs numpy.

    python3 games/ilot/tools/make_sounds.py [directory]

The loudness of each one (LUFS) is the mix of the game: at volume 1, they are right together.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "tools"))

from soundkit import Bank, gestures as g, nature as n  # noqa: E402


def places(bank):
    bank.loop("surf", n.surf, -27, time=26, waves=4)
    bank.loop("sea_far", n.sea_far, -36)
    bank.loop("lapping", n.lapping, -34)
    bank.loop("brook", n.brook, -33)
    bank.loop("wind", n.wind, -34)
    bank.loop("leaves", n.leaves, -34, dry=0.3)
    bank.loop("palms", n.leaves, -34, dry=1.0)
    bank.loop("birds", n.birds, -34)
    bank.loop("crickets", n.crickets, -37)
    bank.loop("fire", n.fire, -30)
    bank.loop("fire_big", n.fire, -26, size=2.0)
    bank.loop("rain", n.rain, -29)
    for number, near in enumerate((0.9, 0.5, 0.15), 1):
        bank.one(f"thunder_{number}", n.thunder, -20, near=near)
    for number, cries in enumerate((1, 2, 5, 6), 1):
        bank.one(f"gull_{number}", lambda rng, cries: n.far_off(rng, n.gull(rng, cries), 0.35), -29,
                 cries=cries)
    for name, singer in (("bird_whistle", n.whistle_bird), ("bird_warbler", n.warbler),
                         ("bird_dove", n.dove), ("bird_night", n.night_bird)):
        bank.takes(name, lambda rng, singer: n.far_off(rng, singer(rng)), 3, -31, singer=singer)


def steps(bank):
    bank.takes("step_sand", g.step_sand, 5, -32)
    bank.takes("step_wet", g.step_sand, 5, -32, wet=1.0)
    bank.takes("step_grass", g.step_grass, 5, -33)
    bank.takes("step_wood", g.step_wood, 5, -30, creaks=0.6)
    bank.takes("step_stone", g.step_stone, 5, -31)
    bank.takes("step_water", g.step_water, 5, -30)
    bank.takes("swim", g.swim, 4, -29)


def tools(bank):
    bank.takes("axe", g.axe, 4, -20)
    bank.takes("pickaxe", g.pickaxe, 4, -20)
    bank.takes("hammer", g.hammer, 4, -21)
    bank.one("tree_falls", g.tree_falls, -18)
    bank.takes("stone_breaks", g.stone_breaks, 2, -19)


def things(bank):
    bank.takes("take_wood", g.take, 3, -26)
    bank.takes("take_stone", g.take, 3, -26, what=g.STONE)
    bank.takes("take_shell", g.take, 3, -27, what=g.SHELL)
    bank.takes("take_fruit", g.take, 3, -26, what=g.HUSK, contact=0.0015)
    bank.takes("take_leaf", g.pluck, 3, -27)
    bank.takes("put_wood", g.put_down, 3, -23)
    bank.takes("put_stone", g.put_down, 3, -23, what=g.STONE, contact=0.0006)
    bank.takes("page", g.page, 3, -29)
    bank.takes("drink", g.drink, 2, -27)
    bank.takes("eat", g.eat, 3, -27)
    bank.one("ignite", g.ignite, -23)
    bank.one("quench", g.quench, -25)


def fishing(bank):
    bank.takes("cast", g.cast, 3, -25)
    bank.takes("plop", g.splash, 3, -27, size=0.05)
    bank.takes("bite", g.bite, 3, -22)
    bank.loop("reel", g.reel, -29)
    bank.loop("strain", g.strain, -30)
    bank.takes("catch", g.catch, 3, -21)
    bank.one("line_snap", g.snap, -22)
    bank.takes("splash", g.splash, 3, -22, size=0.9)


def main():
    directory = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "sounds")
    bank = Bank(directory, seed=21)
    for make in (places, steps, tools, things, fishing):
        make(bank)
    bank.write()
    bank.report()
    return bank


if __name__ == "__main__":
    main()
