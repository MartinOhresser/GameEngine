"""What a player does, rule by rule: the scenarios of the game."""
import math

from gamekit import Play


def sweep(play, start, end, every=4, where=(640, 232, 480, 168)):
    """The hand goes over the whole sky, in waves, as a player's would: its middle, how far it goes."""
    x, y, wide, high = where
    for tick in range(start, end, every):
        t = (tick - start) / 60
        play.set("pointer_x", tick, round(x + wide * math.sin(t * 1.15), 1))
        play.set("pointer_y", tick, round(y + high * math.sin(t * 2.9 + 0.6), 1))
    return play


STAGES = {
    # What a player has, about, after some nights.
    "middle": {"stars": 4_000_000, "dust": 300_000, "nights": 41, "reach": 4, "heat": 4, "oil": 2, "wisps": 2, "chain": 4,
               "blaze": 4, "density": 3, "gold": 3, "giant": 1, "lanterns": 3, "lantern_reach": 2, "lantern_heat": 2,
               "nova": 1, "depth": 4, "gold_worth": 2, "abyss": 1},
    "late": {"stars": 30_000_000_000, "dust": 4_000_000_000, "nights": 60, "reach": 7, "heat": 7, "oil": 5, "wisps": 5, "wisp_heat": 4,
             "refill": 3, "chain": 7, "blaze": 7, "density": 6, "gold": 5, "giant": 4, "speed": 3, "lanterns": 7,
             "lantern_reach": 5, "lantern_heat": 6, "comets": 2, "comet_reach": 2, "nova": 4, "depth": 6,
             "gold_worth": 5, "abyss": 4, "giant_worth": 4, "galaxy": 3, "infinite": 1}}


def plays(kit):
    here = kit.places
    return [
        Play("title_to_the_night", "title", "A new game goes straight to the first night.")
        .press("accept", 40).expect("scene is night", 120).lasts(200),
        sweep(Play("first_night", "night", "A whole first night: the flame lights stars, the oil runs out."), 30, 1260)
        .expect("tonight.rules.Number.value > 5", 600).expect("over.toggle.Toggle.on == true", 1260)
        .expect("dawn.toggle.Toggle.on == true").lasts(1420),
        sweep(Play("middle_night", "night", "A night with a few dozen things bought.", save=STAGES["middle"]), 30, 1200)
        .lasts(1200),
        sweep(Play("late_night", "night", "A night near the end: everything burns.", save=STAGES["late"]), 30, 1200)
        .lasts(1200),
        Play("a_stick_leads_the_flame", "night", "A stick or the arrows lead the flame, as the mouse does.")
        .hold("move_x", 20, 50).expect("flame.transform2d.Position.x > 300", 80)
        .hold("move_y", 80, 110, -1).expect("flame.transform2d.Position.y < -200").lasts(140),
        Play("the_end", "ending", "A hundred billion stars: the last words, then the title.",
             save={**STAGES["late"], "stars": 100_000_000_000, "nights": 64})
        .expect("ready.toggle.Toggle.on == false", 900).expect("ready.toggle.Toggle.on == true", 1000)
        .press("accept", 1010).expect("scene is title").lasts(1100),
        Play("a_star_of_the_map_is_bought", "map", "Dust buys a star, which opens the next one; the price goes up.",
             save={"stars": 500, "dust": 60, "nights": 2})
        .expect("star_heat.ui.Button.enabled == false", 20).click(here["reach"], 30)
        .expect("kept_reach.reserve.Purchase.count == 1", 50).expect("kept_dust.reserve.Reserve.amount == 45", 50)
        .expect("kept_reach.reserve.Purchase.cost > 100", 50).expect("star_heat.ui.Button.enabled == true", 50)
        .click(here["reach"], 60).expect("kept_reach.reserve.Purchase.count == 1")
        .expect("kept_dust.reserve.Reserve.amount == 45").lasts(90),
        Play("a_bought_star_serves_the_next_night", "map", "What is bought makes the next night stronger.",
             save={"stars": 500, "dust": 60, "nights": 2})
        .click(here["reach"], 30).click(here["map_next_night"], 60).expect("scene is night", 130)
        .expect("flame.area2d.Area.radius > 42", 160).expect("kept_nights.rules.Number.value == 3", 160).lasts(170),
        sweep(Play("dust_falls_at_dawn", "night", "At dawn, each star of the night leaves its dust, once.",
                   save={"stars": 500, "dust": 60, "nights": 2}), 20, 1250)
        .expect("kept_dust.reserve.Reserve.amount == 60", 1200).expect("kept_dust.reserve.Reserve.amount > 80", 1420)
        .expect("tonight.rules.Number.value > 20", 1420).press("accept", 1430).expect("scene is map").lasts(1500),
        Play("a_whole_constellation_gives_its_power", "night", "Six stars lit: the Fox widens the flame by half.",
             save={"stars": 5000, "nights": 9, "reach": 1, "heat": 1, "oil": 1, "wisps": 1, "wisp_heat": 1, "refill": 1})
        .expect("whole_fox.rules.Number.value == 6", 20).expect("flame.area2d.Area.radius > 60", 20)
        .expect("oil.reserve.Reserve.max == 24", 20).lasts(30),
        sweep(Play("the_last_star", "night", "The hundred billionth star: the night ends on the ending.",
                   save={**STAGES["late"], "stars": 99_999_000_000}), 20, 300)
        .expect("scene is ending").lasts(560),
        sweep(Play("a_night_on_a_phone", "night", "The finger leads the flame on a long screen too.",
                   screen={"width": 2400, "height": 1080}), 20, 600, where=(800, 250, 600, 180))
        .expect("tonight.rules.Number.value > 15").lasts(600),
        Play("map_on_a_phone", "map", "The map is the same on a long screen.", save={"stars": 500, "dust": 60, "nights": 2},
             screen={"width": 2400, "height": 1080})
        .click((here["reach"][0] + 160, here["reach"][1]), 30).expect("kept_reach.reserve.Purchase.count == 1").lasts(60),
        Play("map_middle", "map", "The map after some nights.", save=STAGES["middle"]).lasts(120)]
