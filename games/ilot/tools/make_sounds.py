"""The sounds of the island, written in games/ilot/sounds. Needs numpy.

    python3 games/ilot/tools/make_sounds.py                 # writes them all (about a minute)
    python3 games/ilot/tools/make_sounds.py axe step_       # those whose names start so
    python3 games/ilot/tools/make_sounds.py --listen DIR    # a page to hear those written

The loudness of each one (LUFS) is the mix of the game: at volume 1, they are right together.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "tools"))

from soundkit import Bank, boats as b, crafts as c, gestures as g, listen, nature as n  # noqa: E402


def places(bank):
    # The lagoon is calm: a wave every twelve seconds, that hardly covers a footstep.
    bank.loop("surf", n.surf, -35, time=36, waves=3, calm=1.0)
    bank.loop("surf_storm", n.surf, -27, time=26, waves=4)
    bank.loop("sea_far", n.sea_far, -41)
    bank.loop("lapping", n.lapping, -34, flat=True)
    bank.loop("brook", n.brook, -33, flat=True)
    bank.loop("wind", n.wind, -34)
    bank.loop("leaves", n.leaves, -34, dry=0.3)
    bank.loop("palms", n.leaves, -34, dry=1.0)
    bank.loop("birds", n.birds, -34)
    bank.loop("crickets", n.crickets, -37)
    bank.loop("fire", n.fire, -30, flat=True)
    bank.loop("fire_big", n.fire, -27, flat=True, size=2.0)
    bank.loop("rain", n.rain, -29)
    for number, near in enumerate((0.9, 0.5, 0.15), 1):
        bank.one(f"thunder_{number}", n.thunder, -21, near=near)
    bank.loop("rain_roof", n.rain_roof, -31)
    bank.loop("drips", n.drips, -40)
    bank.loop("boil", n.boil, -33, flat=True)
    for number, cries in enumerate((1, 2, 5, 6), 1):
        bank.one(f"gull_{number}", lambda rng, cries: n.far_off(rng, n.gull(rng, cries), 0.35), -29,
                 flat=True, cries=cries)
    for name, singer in (("bird_whistle", n.whistle_bird), ("bird_warbler", n.warbler),
                         ("bird_dove", n.dove), ("bird_night", n.night_bird)):
        bank.takes(name, lambda rng, singer: n.far_off(rng, singer(rng)), 3, -31,
                   flat=True, singer=singer)


def steps(bank):
    bank.takes("step_sand", g.step_sand, 5, -32)
    bank.takes("step_wet", g.step_sand, 5, -32, wet=1.0)
    bank.takes("step_grass", g.step_grass, 5, -33)
    bank.takes("step_wood", g.step_wood, 5, -30, creaks=0.6)
    bank.takes("step_stone", g.step_stone, 5, -31)
    bank.takes("step_water", g.step_water, 5, -30)
    bank.takes("swim", g.swim, 4, -29)


def tools(bank):
    bank.takes("axe", g.axe, 4, -22)
    bank.takes("pickaxe", g.pickaxe, 4, -22.5)
    bank.takes("hammer", g.hammer, 4, -23)
    bank.one("tree_falls", g.tree_falls, -20)
    bank.takes("stone_breaks", g.stone_breaks, 2, -21)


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


def boat(bank):
    bank.takes("oar_in", b.oar_in, 4, -28)
    bank.takes("oar_pull", b.oar_pull, 4, -28)
    bank.takes("boat_creak", b.creak, 4, -32)
    bank.takes("hull_knock", b.hull_knock, 3, -27)
    bank.loop("hull_laps", b.hull_laps, -34)
    bank.takes("nail", b.nail, 4, -24)
    bank.takes("boat_sand", b.beached, 3, -24)
    bank.takes("sail_flap", b.flap, 4, -26)
    bank.loop("sail", b.cloth, -34, flat=True)


def works(bank):
    """What is built and what comes apart."""
    bank.takes("pot_fill", c.fill, 2, -27)
    bank.takes("beam_set", c.beam_set, 3, -24)
    bank.takes("leaves_laid", c.leaves_laid, 3, -27)
    bank.takes("stones_set", c.stones_set, 3, -23)
    bank.takes("planks_fall", c.planks_fall, 2, -21)
    bank.one("fire_takes", c.fire_takes, -21)
    bank.takes("log_cracks", c.log_cracks, 3, -25)
    bank.one("horn", b.horn, -27)
    bank.one("days_pass", n.days_pass, -29)
    bank.one("written", c.written, -31)
    bank.takes("saw", c.saw, 4, -26)
    bank.takes("braid", c.braid, 2, -29)
    bank.takes("gourd_fill", c.gourd_fill, 2, -28)
    bank.one("tool_breaks", c.tool_breaks, -23)
    bank.takes("torn_wood", c.torn_wood, 3, -24)
    bank.takes("torn_stone", c.torn_stone, 2, -23)
    bank.takes("book_opens", c.book_opens, 2, -29)
    bank.one("book_closes", c.book_closes, -30)
    bank.takes("belly", c.belly, 2, -31)


def hamlet(bank):
    """The age of stone."""
    bank.takes("flint", c.flint, 4, -24)
    bank.takes("dig", c.dig, 4, -25)
    bank.takes("plant", c.plant, 3, -28)
    bank.takes("pour", c.pour, 2, -29)
    bank.takes("clay", c.clay, 4, -26)
    bank.takes("pot", c.pot, 3, -26)
    bank.loop("kiln", c.kiln, -31, flat=True)
    bank.loop("embers", c.embers, -36, flat=True)
    bank.takes("net_throw", c.net_throw, 3, -24)
    bank.takes("net_haul", c.net_haul, 3, -26)
    bank.takes("goat", c.goat, 5, -27)
    bank.takes("kid", c.goat, 3, -29, small=1.0)
    bank.takes("gate", c.gate, 2, -26)
    bank.takes("post", c.post_driven, 4, -23)
    bank.takes("step_earth", c.step_earth, 5, -32)
    bank.takes("basket", c.basket, 3, -28)
    bank.takes("grind", c.grind, 3, -29)
    bank.takes("stone_drag", c.stone_drag, 3, -23)
    bank.one("stone_stands", c.stone_stands, -20)
    bank.loop("hamlet", c.hamlet, -38)


GROUPS = {
    "Ambiances": [
        ("surf", "Vagues sur la plage"), ("surf_storm", "Vagues de tempête"), ("sea_far", "La mer au loin"), ("lapping", "Clapotis"),
        ("brook", "La source"), ("wind", "Vent"), ("leaves", "Feuillages"), ("palms", "Palmes"),
        ("birds", "Oiseaux du jour"), ("crickets", "Grillons"), ("fire", "Feu de camp"),
        ("fire_big", "Le grand feu"), ("rain", "Pluie"),
        ("rain_roof", "Pluie sous un toit de palmes"), ("drips", "Ça goutte après la pluie"), ("boil", "L'eau qui bout")],
    "Bêtes et ciel": [
        ("gull", "Mouette"), ("bird_whistle", "Oiseau siffleur"), ("bird_warbler", "Fauvette"),
        ("bird_dove", "Tourterelle"), ("bird_night", "Oiseau de nuit"), ("thunder", "Tonnerre")],
    "Pas": [
        ("step_sand", "Sable"), ("step_wet", "Sable mouillé"), ("step_grass", "Herbe"),
        ("step_wood", "Bois"), ("step_stone", "Pierre"), ("step_water", "Dans l'eau"),
        ("swim", "Nager")],
    "Outils": [
        ("axe", "Hache sur bois"), ("pickaxe", "Pioche sur pierre"), ("hammer", "Maillet"),
        ("tree_falls", "L'arbre tombe"), ("stone_breaks", "Le rocher cède")],
    "Ramasser et poser": [
        ("take_wood", "Prendre du bois"), ("take_stone", "Prendre une pierre"),
        ("take_shell", "Prendre un coquillage"), ("take_fruit", "Prendre une noix de coco"),
        ("take_leaf", "Arracher des fibres"), ("put_wood", "Poser du bois"),
        ("put_stone", "Poser une pierre"), ("page", "Page du carnet"), ("drink", "Boire"),
        ("eat", "Manger"), ("ignite", "Le feu prend"), ("quench", "Éteindre")],
    "Pêche": [
        ("cast", "Lancer la ligne"), ("plop", "Le bouchon se pose"), ("bite", "Ça mord"),
        ("reel", "Mouliner"), ("strain", "La ligne tire"), ("catch", "La prise"),
        ("line_snap", "La ligne casse"), ("splash", "Plonger")],
    "Bâtir et démonter": [
        ("beam_set", "Une poutre se pose"), ("leaves_laid", "Des palmes sur le toit"),
        ("stones_set", "Un rang de pierres"), ("planks_fall", "Un bordé de l'épave tombe"),
        ("pot_fill", "Remplir la marmite"), ("fire_takes", "Le grand feu prend"),
        ("log_cracks", "Une bûche éclate dans le grand feu"), ("horn", "Du large, une conque répond"),
        ("days_pass", "Les jours filent"), ("written", "Noté dans le carnet"),
        ("torn_wood", "Démonter un ouvrage en bois"), ("torn_stone", "Démonter un ouvrage en pierre")],
    "Les gestes de l'âge 0": [
        ("saw", "Scier une planche à l'établi"), ("braid", "Tresser une corde"), ("gourd_fill", "Remplir la gourde"),
        ("tool_breaks", "L'outil casse"), ("book_opens", "Ouvrir le carnet"), ("book_closes", "Le refermer"),
        ("belly", "Le ventre gargouille")],
    "Le hameau (âge 1)": [
        ("flint", "Tailler la pierre"), ("dig", "Bêcher"), ("plant", "Planter"), ("pour", "Arroser"),
        ("clay", "Pétrir l'argile"), ("pot", "Poser une poterie"), ("kiln", "Le four d'argile"),
        ("embers", "Braises du fumoir"), ("net_throw", "Lancer le filet"),
        ("net_haul", "Remonter le filet"), ("goat", "Chèvre"), ("kid", "Chevreau"),
        ("gate", "La barrière de l'enclos"), ("post", "Enfoncer un pieu du ponton"),
        ("step_earth", "Pas sur le chemin"), ("basket", "Porter un panier"),
        ("grind", "Piler des herbes"), ("stone_drag", "Tirer une grande pierre"),
        ("stone_stands", "La pierre se dresse"), ("hamlet", "Le hameau au loin")],
    "La barque et le radeau": [
        ("oar_in", "La rame entre dans l'eau"), ("oar_pull", "La rame tire"),
        ("boat_creak", "Le bois grince"), ("hull_knock", "La coque cogne"), ("hull_laps", "Clapot contre la coque"),
        ("nail", "Clouer une planche"), ("boat_sand", "La coque racle le sable"),
        ("sail_flap", "La toile claque"), ("sail", "La toile au vent")],
}


def walk(first, many, every=0.52):
    return [round(first + every * k, 2) for k in range(many)]


SCENES = {
    "La plage à l'aube, on marche": [
        ("surf", 1, None), ("wind", 0.5, None), ("gull", 1, [3, 11.5, 19]),
        ("step_sand", 1, walk(4, 14) + walk(15, 12))],
    "Dans la forêt, on coupe un arbre": [
        ("leaves", 1, None), ("birds", 1, None), ("sea_far", 0.7, None),
        ("step_grass", 1, walk(1, 7)), ("axe", 1, [6, 7.3, 8.6, 9.9, 11.2]),
        ("tree_falls", 1, [12.4]), ("take_wood", 1, [18.5, 19.3, 20.1])],
    "La pêche au lagon": [
        ("lapping", 1, None), ("sea_far", 1, None), ("palms", 0.7, None), ("gull", 0.6, [8]),
        ("cast", 1, [2]), ("plop", 1, [3.5]), ("bite", 1, [9.5]),
        ("reel", 1, [10.3, 12.16, 14.02]), ("strain", 0.8, [11, 14.1]), ("catch", 1, [17])],
    "On répare la barque et on la pousse à l'eau": [
        ("surf", 1, None), ("wind", 0.5, None), ("put_wood", 1, [1, 8.2]),
        ("nail", 1, [2.4, 3.0, 3.6, 4.2, 9.4, 10.0, 10.6, 11.2]),
        ("boat_sand", 1, [14, 16.2, 18.4]), ("step_wet", 1, [14.3, 14.9, 16.5, 17.1, 18.7]),
        ("splash", 0.4, [20.4]), ("boat_creak", 1, [21])],
    "En barque, vers le radeau": [
        ("hull_laps", 1, None), ("sea_far", 1, None), ("wind", 0.5, None),
        ("oar_in", 1, walk(1, 7, 3.2)), ("oar_pull", 1, walk(1.2, 7, 3.2)),
        ("boat_creak", 1, [3.6, 13.2, 19.6]), ("gull", 0.6, [7]), ("sail", 0.6, None),
        ("sail_flap", 1, [15, 19.5])],
    "Le hameau au travail": [
        ("hamlet", 1, None), ("leaves", 0.6, None), ("sea_far", 0.7, None), ("birds", 0.7, None),
        ("step_earth", 1, walk(0.5, 6)), ("dig", 1, [4.5, 6.2, 7.9]), ("plant", 1, [9.4]),
        ("pour", 1, [10.8]), ("goat", 1, [3.6, 13.6]), ("kid", 1, [14.8]), ("gate", 1, [15.6]),
        ("flint", 1, [17.6, 18.5, 19.4, 20.3]), ("basket", 1, [21.6])],
    "Le ponton et le filet": [
        ("lapping", 1, None), ("sea_far", 1, None), ("post", 1, [1, 2.8, 4.6, 6.4]),
        ("step_wood", 1, walk(8.2, 6)), ("net_throw", 1, [12]), ("net_haul", 1, [16, 18.4]),
        ("basket", 1, [21])],
    "Le four, puis le cercle de pierres": [
        ("kiln", 1, None), ("wind", 0.5, None), ("clay", 1, [1, 2.3, 3.6, 4.9]), ("pot", 1, [6.8, 8]),
        ("grind", 1, [9.6]), ("stone_drag", 1, [12.5, 15.4]), ("stone_stands", 1, [19])],
    "La nuit au coin du feu": [
        ("fire", 1, None), ("crickets", 1, None), ("sea_far", 1, None),
        ("bird_night", 1, [5, 14]), ("ignite", 1, [0.5]), ("page", 1, [9, 11.5]),
        ("eat", 1, [17])],
    "L'orage arrive": [
        ("rain", 1, None), ("wind", 1.6, None), ("palms", 1, None), ("surf_storm", 1, None), ("thunder", 1, [2, 10, 17])],
    "L'orage, de l'intérieur": [
        ("rain_roof", 1, None), ("wind", 0.6, None), ("surf_storm", 0.5, None), ("thunder", 0.7, [4, 15])],
    "Après la pluie": [("drips", 1, None), ("surf", 1, None), ("leaves", 0.6, None), ("crickets", 0.6, None)],
    "À la source, puis au feu": [
        ("brook", 1, None), ("leaves", 1, None), ("pot_fill", 1, [3]), ("fire", 1, None), ("put_wood", 1, [9]), ("boil", 1, None)],
    "Le grand feu, et la réponse du large": [
        ("surf", 1, None), ("fire_big", 1, None), ("fire_takes", 1, [0.5]), ("log_cracks", 1, [5, 9.5, 14]), ("horn", 1, [11])],
    "On démonte l'épave, on bâtit": [
        ("surf", 1, None), ("axe", 1, [1, 2.1, 3.2]), ("planks_fall", 1, [4.2]), ("put_wood", 1, [9, 9.6, 10.2]),
        ("hammer", 1, [11, 11.8, 12.6]), ("beam_set", 1, [13.4]), ("leaves_laid", 1, [16]), ("stones_set", 1, [18.5]),
        ("fire_takes", 1, [21])],
    "Tout à la fois (le pire cas)": [
        (name, 1, None) for name in ("surf_storm", "wind", "leaves", "birds", "fire_big", "rain")] + [
        ("axe", 1, walk(1, 20, 1.1)), ("pickaxe", 1, walk(1, 20, 1.1)),
        ("tree_falls", 1, [6.05]), ("splash", 1, walk(1, 10, 2.2)), ("thunder", 1, [8.4]),
        ("step_wood", 1, walk(1, 40))],
}


def main():
    directory = os.path.join(HERE, "..", "sounds")
    if sys.argv[1:2] == ["--listen"]:
        for name, (peak, loud) in listen.write(directory, sys.argv[2], "Les sons d'Îlot", GROUPS,
                                               SCENES).items():
            print(f"{name:<36} peak {peak:6.1f} dB, {loud:6.1f} LUFS")
        return
    bank = Bank(directory, seed=21)
    for make in (places, steps, tools, things, fishing, boat, works, hamlet):
        make(bank)
    bank.write(only=sys.argv[1:])
    bank.report()


if __name__ == "__main__":
    main()
