"""The scenarios of the game: every hole reached in the real engine by the throws that solve.py
found, then one for each rule, some of them on a phone. The throws that show a rule (a fall into a
black hole, a bounce) are searched for here, so they follow the holes when these change."""

import math

import words
from flight import Sky
from scenes import DEAD, FULL
from solve import COARSE, FIRST

from gamekit import Play

PHONE = {"width": 2400, "height": 1080}  # long, held sideways: 1600 by 720 pixels of the game
TABLET = {"width": 2048, "height": 1536}  # 1280 by 960 of them


def throw(play, tick, angle, power, at=(640, 420)):
    """The hand drags the other way and lets go, so that the throw is made on the tick tick."""
    far = DEAD + (FULL - DEAD) * power
    x = at[0] - math.cos(math.radians(angle)) * far
    y = at[1] - math.sin(math.radians(angle)) * far
    play.set("pointer_x", tick - 12, at[0]).set("pointer_y", tick - 12, at[1])
    play.hold("menu_click", tick - 11, tick - 1)
    return play.set("pointer_x", tick - 6, round(x, 3)).set("pointer_y", tick - 6, round(y, 3))


def played(play, hole, at=(640, 420)):
    """Plays the throws of holes.py; returns the tick on which the comet is caught."""
    sky, end = Sky(hole), 0
    place = sky.tee()
    for tick, angle, power in hole["way"]:
        throw(play, tick, angle, power, at)
        _, end, landed = sky.throw(place, tick, angle, power)
        place = landed or place
    return end


def first_throw(hole, wanted):
    """A throw from the tee that ends as wanted (what the flight says of it)."""
    sky = Sky(hole)
    for angle, power in COARSE:
        end, at, place = sky.throw(sky.tee(), FIRST, angle, power)
        if wanted(end, at - FIRST, place, sky.bounces):
            return angle, power, at
    return None


def search(holes, wanted):
    """The first hole with such a throw: (its number, angle, power, tick of the end)."""
    for number, hole in enumerate(holes, 1):
        found = first_throw(hole, wanted)
        if found:
            return (number, *found)
    raise ValueError("no hole has such a throw")


def in_every_hole(names, holes):
    """Every hole within its par. A quick run (`gerun --quick`, the CI) plays the first of each system."""
    made = []
    by_system = len(holes) // len(words.SYSTEMS)
    for index, (name, hole, (_, title)) in enumerate(zip(names, holes, words.HOLES)):
        play = Play(f"{name}_within_the_par", name,
                    f"{title}: the throws found by solve.py reach the ring.", long=index % by_system != 0)
        end = played(play, hole)
        play.expect("comet.launch2d.Thrown.caught == true", end + 5)
        play.expect(f"comet.launch2d.Thrown.throws == {len(hole['way'])}", end + 5)
        play.expect("in_par.rules.Number.value == 1", end + 5)
        made.append(play.lasts(end + 10))
    return made


def of_the_rules(names, holes):
    caught = search(holes, lambda end, at, place, b: end == "lost" and at < 200)
    landed = search(holes, lambda end, at, place, b: end == "land" and place[0] > 0 and at < 200)
    bounced = search(holes, lambda end, at, place, b: b > 0 and end != "goal" and at < 300)
    moons = next(n for n, hole in enumerate(holes, 1) if hole.get("moons"))
    first = holes[0]
    angle, power = first["way"][0][1:]
    made = []

    n, a, p, end = caught
    made.append(throw(Play("a_lost_comet_comes_back", names[n - 1], "Lost, the comet is back where "
                           "it was thrown from, and the stroke counts."), FIRST, a, p)
                .expect("comet.launch2d.Thrown.away == true", end + 3)
                .expect("comet.launch2d.Thrown.losses == 1", end + 60)
                .expect("comet.launch2d.Thrown.resting == true", end + 60)
                .expect("comet.launch2d.Thrown.throws == 1", end + 60).lasts(end + 60))
    n, a, p, end = landed
    made.append(throw(Play("a_world_is_a_stopover", names[n - 1], "Landed on a world, the comet "
                           "rests there and can be thrown again."), FIRST, a, p)
                .expect("comet.launch2d.Thrown.landings == 1", end + 3)
                .expect("comet.launch2d.Thrown.resting == true", end + 3)
                .expect("comet.launch2d.Thrown.losses == 0").lasts(end + 10))
    n, a, p, end = bounced
    made.append(throw(Play("rocks_send_the_comet_back", names[n - 1], "A rock does not stop the "
                           "comet: it bounces."), FIRST, a, p)
                .expect("comet.launch2d.Thrown.bounces >= 1").lasts(end + 5))

    aims = Play("the_path_is_shown_while_aiming", names[0], "The path is there only while the hand "
                "pulls.")
    made.append(throw(aims, FIRST, angle, power)
                .expect("comet.launch2d.Forecast.ahead == 0", FIRST - 20)
                .expect("comet.launch2d.Forecast.ahead > 10", FIRST - 3)
                .expect("halo.sprite2d.Sprite.alpha > 100", FIRST - 3)
                .expect("comet.launch2d.Forecast.ahead == 0").lasts(FIRST + 5))
    made.append(Play("a_tap_is_no_stroke", names[0], "A tap, or a pull too short, throws nothing.")
                .click((640, 420), 20).set("pointer_x", 40, 640).hold("menu_click", 41, 50)
                .set("pointer_x", 45, 650).expect("comet.launch2d.Thrown.throws == 0").lasts(80))
    made.append(throw(Play("a_throw_can_be_given_up", names[0], "The right button forgets the pull "
                           "under way."), FIRST, angle, power).press("cancel", FIRST - 3)
                .expect("comet.launch2d.Thrown.throws == 0").lasts(FIRST + 20))
    made.append(Play("moons_go_round", names[moons - 1], "A moon is not where it was.")
                .lasts(60))
    start = Sky(holes[moons - 1]).places(0)[len(holes[moons - 1]["planets"])]
    later = Sky(holes[moons - 1]).places(60)[len(holes[moons - 1]["planets"])]
    i = 0 if abs(later[0] - start[0]) > abs(later[1] - start[1]) else 1
    sign = ">" if later[i] > start[i] else "<"
    made[-1].expect(f"moon_1.transform2d.Position.{'xy'[i]} {sign} "
                    f"{round((later[i] + start[i]) / 2)}")
    return made


def of_the_game(kit, names, holes):
    here, first = kit.places, holes[0]
    won = {"progress": 2, "stars_1": 2, "par_1": 1, "stars_2": 1}
    made = [
        Play("a_new_game_starts", "title", "Nothing saved: Enter starts the first hole.")
        .press("accept", 30).expect(f"scene is {names[0]}").lasts(100),
        Play("continue_goes_on", "title", "Two holes won: Continue opens the third.", save=won)
        .press("accept", 30).expect(f"scene is {names[2]}").lasts(100),
        Play("the_title_opens_the_holes", "title", "The button Holes.", save=won)
        .click(here["title_to_holes"], 20).expect("scene is levels").lasts(90),
        Play("holes_open_one_by_one", "levels", "Two holes won: the third is open, not the fourth. "
             "Gold for the par, stars gathered.", save=won)
        .expect("level_3.ui.Button.enabled == true").expect("level_4.ui.Button.enabled == false")
        .expect("level_1_star_1.sprite2d.Sprite.frame == 1")
        .expect("level_1_star_2.sprite2d.Sprite.frame == 0")
        .expect("level_1_number.text2d.Text.blue == 70")
        .expect("level_2_number.text2d.Text.blue > 200").lasts(30),
        Play("a_locked_hole_stays_shut", "levels", "A click on a locked hole does nothing.",
             save=won).click(here["level_4"], 20).expect("scene is levels").lasts(90),
    ]
    play = Play("a_hole_won_opens_the_next", names[0], "Within the par: kept, with its stars, and "
                "Enter goes on.")
    end = played(play, first)
    made.append(play.expect("won.toggle.Toggle.on == true", end + 90)
                .expect("kept_progress.records.Record.best == 1", end + 90)
                .expect("kept_par_1.records.Record.best == 1", end + 90)
                .press("accept", end + 100).expect(f"scene is {names[1]}").lasts(end + 120))

    # Tries again and again, then reaches the ring: over the par, and not gilded.
    angle, power, flown = first_throw(first, lambda end, at, place, b: end == "lost" and at < 260)
    play, at = Play("over_the_par_is_not_gold", names[0], "Too many strokes: the hole is won, not "
                    "its par."), FIRST
    for _ in range(first["par"]):
        throw(play, at, angle, power)
        at += flown - FIRST + 60
    (_, angle, power), = first["way"]
    throw(play, at, angle, power)
    end = at + Sky(first).throw(Sky(first).tee(), FIRST, angle, power)[1] - FIRST
    made.append(play.expect("won.toggle.Toggle.on == true")
                .expect(f"comet.launch2d.Thrown.throws == {first['par'] + 1}")
                .expect("kept_progress.records.Record.best == 1")
                .expect("kept_par_1.records.Record.best == 0").lasts(end + 100))

    play = throw(Play("again_at_once", names[0], "R starts the hole again, strokes forgotten."),
                 FIRST, angle, power)
    made.append(play.expect("comet.launch2d.Thrown.throws == 1", FIRST + 10)
                .press("restart", FIRST + 15).expect("comet.launch2d.Thrown.throws == 0")
                .expect("comet.launch2d.Thrown.resting == true").lasts(FIRST + 40))
    made.append(throw(Play("a_pause_stops_the_flight", names[0], "Nothing moves during a pause, and "
                           "the flight goes on after."), FIRST, angle, power)
                .press("pause", FIRST + 10).expect("pause.toggle.Toggle.on == true", FIRST + 20)
                .expect("comet.launch2d.Thrown.flown < 0.3", FIRST + 80)
                .press("pause", FIRST + 85).expect("comet.launch2d.Thrown.flown > 0.3")
                .lasts(FIRST + 130))
    made.append(Play("aiming_help_can_be_cut", names[0], "The option of the aiming path, changed in "
                     "a pause, is followed at once.")
                .press("pause", 20).click(here["pause_open_options"], 30)
                .click(here["setting_aim_help_more"], 45).click(here["options_back"], 60)
                .press("pause", 75).expect("comet.launch2d.Forecast.ticks == 96").lasts(90))

    last = holes[-1]
    play = Play("the_last_hole_ends_the_journey", names[-1], "After the last hole, the comet goes "
                "home, then the title.")
    end = played(play, last)
    made.append(play.press("accept", end + 100).expect("scene is ending", end + 120)
                .press("accept", end + 200).expect("scene is title").lasts(end + 250))
    made.append(Play("the_end_leads_to_the_title", "ending", "The words of the end come one after "
                     "the other; Enter leaves.")
                .expect("end_title.text2d.Text.alpha == 255", 150)
                .expect("end_thanks.text2d.Text.alpha == 255", 500)
                .press("accept", 510).expect("scene is title").lasts(560))
    return made


def on_a_phone(names, holes):
    """The drawing area takes the shape of the screen: the buttons of the corners follow."""
    first, made = holes[0], []
    for where, screen, wide in (("phone", PHONE, 1600), ("tablet", TABLET, 1280)):
        play = Play(f"a_finger_wins_on_a_{where}", names[0], "The same drag makes the same throw, "
                    "whatever the shape of the screen.", screen=screen)
        end = played(play, first, (wide - 500, 520))
        made.append(play.expect("comet.launch2d.Thrown.caught == true", end + 5)
                    .expect("won.toggle.Toggle.on == true").lasts(end + 100))
    angle, power = first["way"][0][1:]
    play = throw(Play("again_with_a_finger", names[0], "The round arrow of the corner, on a long "
                      "phone.", screen=PHONE), FIRST, angle, power)
    made.append(play.expect("comet.launch2d.Thrown.throws == 1", FIRST + 10)
                .click((1600 - 102, 38), FIRST + 15).expect("comet.launch2d.Thrown.throws == 0")
                .lasts(FIRST + 45))
    made.append(Play("a_finger_pauses", names[0], "The button of the corner, on a long phone.",
                     screen=PHONE).click((1600 - 38, 38), 20)
                .expect("pause.toggle.Toggle.on == true").lasts(40))
    made.append(Play("holes_on_a_phone", "levels", "The boxes of the holes answer to a finger.",
                     screen=PHONE, save={"progress": 1}))
    return made


def plays(kit, names, holes):
    made = [*in_every_hole(names, holes), *of_the_rules(names, holes),
            *of_the_game(kit, names, holes), *on_a_phone(names, holes)]
    x, y = kit.places["level_2"]
    made[-1].click((x + 160, y), 20).expect(f"scene is {names[1]}").lasts(90)
    return made
