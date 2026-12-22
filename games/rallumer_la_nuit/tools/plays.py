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
    # What a player has, about, some time in.
    "middle": {"stars": 4_000_000, "dust": 300_000, "seconds": 1800, "reach": 4, "heat": 4, "sparks": 2, "wisps": 2,
               "chain": 4, "blaze": 4, "density": 3, "gold": 3, "giant": 1, "lanterns": 3, "lantern_reach": 2,
               "lantern_heat": 2, "nova": 1, "depth": 4, "gold_worth": 2, "abyss": 1},
    "late": {"stars": 30_000_000_000, "dust": 4_000_000_000, "seconds": 4800, "reach": 7, "heat": 6, "sparks": 5,
             "wisps": 5, "wisp_heat": 4, "spark_pace": 3, "chain": 7, "blaze": 6, "density": 6, "gold": 5, "giant": 4,
             "speed": 3, "lanterns": 7, "lantern_reach": 5, "lantern_heat": 6, "comets": 2, "comet_reach": 2, "nova": 4,
             "depth": 6, "gold_worth": 5, "abyss": 4, "giant_worth": 4, "galaxy": 3, "infinite": 1}}
EARLY = {"stars": 500, "dust": 60, "seconds": 120}


def plays(kit):
    here = kit.places
    return [
        Play("title_to_the_night", "title", "A new game goes straight to the night.")
        .press("accept", 40).expect("scene is night", 120).lasts(200),
        sweep(Play("first_minute", "night", "The flame lights stars; each one counts, and leaves its dust at once.",
                   long=True),
              30, 1260)
        .expect("kept_stars.rules.Number.value > 5", 600).expect("kept_dust.reserve.Reserve.amount > 5", 600)
        .expect("kept_seconds.reserve.Reserve.amount > 19", 1260).expect("scene is night", 1260).lasts(1260),
        Play("left_alone", "night", "Left alone, the flame still lights stars: the sky turns and brings them.", long=True)
        .set("pointer_x", 2, 640).set("pointer_y", 2, 250).expect("kept_stars.rules.Number.value > 3", 2400).lasts(2400),
        sweep(Play("middle_night", "night", "Some time in, a few dozen things bought.", save=STAGES["middle"],
                   long=True), 30, 1200)
        .lasts(1200),
        sweep(Play("late_night", "night", "Near the end: everything burns.", save=STAGES["late"], long=True), 30, 1200)
        .lasts(1200),
        Play("a_stick_leads_the_flame", "night", "A stick or the arrows lead the flame, as the mouse does.")
        .hold("move_x", 20, 50).expect("flame.transform2d.Position.x > 300", 80)
        .hold("move_y", 80, 110, -1).expect("flame.transform2d.Position.y < -200").lasts(140),
        Play("the_end", "ending", "A hundred billion stars: the last words, then the title.",
             save={**STAGES["late"], "stars": 100_000_000_000})
        .expect("ready.toggle.Toggle.on == false", 900).expect("ready.toggle.Toggle.on == true", 1000)
        .press("accept", 1010).expect("scene is title").lasts(1100),
        Play("the_map_opens_over_the_night", "night", "Tab opens the map; the night goes on behind it; Escape closes it.",
             save=EARLY)
        .press("open_map", 20).expect("sky_map.toggle.Toggle.on == true", 22)
        .expect("kept_seconds.reserve.Reserve.amount > 120.5", 80)
        .press("back", 90).press("pause", 90).expect("sky_map.toggle.Toggle.on == false", 92)
        .expect("pause.toggle.Toggle.on == false", 92).lasts(100),
        Play("a_star_of_the_map_is_bought", "night", "Dust buys a star, which opens the next one; the price goes up.",
             save=EARLY)
        .expect("star_heat.ui.Button.enabled == false", 20).expect("can_buy.rules.Number.value > 0.5", 20)
        .press("open_map", 22).click(here["reach"], 30)
        .expect("kept_reach.reserve.Purchase.count == 1", 50).expect("kept_dust.reserve.Reserve.amount < 50", 50)
        .expect("kept_reach.reserve.Purchase.cost > 100", 50).expect("star_heat.ui.Button.enabled == true", 50)
        .click(here["reach"], 60).expect("kept_reach.reserve.Purchase.count == 1").lasts(90),
        Play("what_is_bought_works_at_once", "night", "A star bought makes the flame stronger, there and then.",
             save=EARLY)
        .expect("flame.area2d.Area.radius < 37", 20).press("open_map", 22).click(here["reach"], 30)
        .expect("flame.area2d.Area.radius > 42", 60).lasts(70),
        Play("the_map_closed_buys_nothing", "night", "While the map is closed, its keys buy nothing.", save=EARLY)
        .press("accept", 30).press("menu_click", 40).expect("kept_reach.reserve.Purchase.count == 0", 60).lasts(60),
        Play("a_locked_star_cannot_be_bought", "night", "A star whose way is not open costs too much to buy.",
             save={**EARLY, "dust": 1_000_000})
        .expect("kept_heat.reserve.Purchase.affordable == false", 20)
        .expect("kept_reach.reserve.Purchase.affordable == true", 20).lasts(30),
        Play("a_whole_constellation_gives_its_power", "night", "Six stars lit: the Fox widens the flame by half.",
             save={**EARLY, "reach": 1, "heat": 1, "sparks": 1, "wisps": 1, "wisp_heat": 1, "spark_pace": 1})
        .expect("whole_fox.rules.Number.value == 6", 20).expect("flame.area2d.Area.radius > 60", 20)
        .expect("sparks.autofire.AutoFire.count == 1", 20).expect("sparks.autofire.AutoFire.shots > 0", 60).lasts(60),
        Play("the_great_breath", "night", "Bought, the great breath bursts out of the flame by itself.",
             save={**EARLY, "nova": 1})
        .expect("breath.autofire.AutoFire.count == 1", 20).expect("breath.autofire.AutoFire.shots == 0", 290).expect("breath.autofire.AutoFire.shots == 1", 306).lasts(310),
        sweep(Play("the_last_star", "night", "The hundred billionth star: the night ends on the ending.",
                   save={**STAGES["late"], "stars": 99_999_000_000}), 20, 300)
        .expect("scene is ending").lasts(560),
        sweep(Play("a_night_on_a_phone", "night", "The finger leads the flame on a long screen too.",
                   screen={"width": 2400, "height": 1080}), 20, 600, where=(800, 250, 600, 180))
        .expect("kept_stars.rules.Number.value > 15").lasts(600),
        Play("map_on_a_phone", "night", "The map is the same on a long screen.", save=EARLY,
             screen={"width": 2400, "height": 1080})
        .press("open_map", 20).click((here["reach"][0] + 160, here["reach"][1]), 30)
        .expect("kept_reach.reserve.Purchase.count == 1").lasts(60),
        Play("map_middle", "night", "The map some time in.", save=STAGES["middle"]).press("open_map", 20).lasts(120)]
