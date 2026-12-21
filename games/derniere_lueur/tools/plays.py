"""What a player does, rule by rule: the scenarios of the game."""
from gamekit import Play

WEAPONS = ("spark", "halo", "flies", "beam", "embers", "bolt", "shards", "moths")
STRENGTHS = ("haste", "vigor", "mend", "duration", "area", "power", "speed", "pull")
PHONE = {"width": 2400, "height": 1080}


def level(name, number):
    return f"{name}.stats.Level.level == {number}"


def up(play, start, *actions):
    """Raises actions one after the other, as cards would."""
    for i, action in enumerate(actions):
        play.press(action, start + 4 * i)
    return play


def plays(kit):
    here = kit.places
    return [
        # --- the menus ---
        Play("title_to_the_night", "title", "A new watch: the camp, then the night in the first place.")
        .press("accept", 30).expect("scene is camp", 80).click(here["camp_go"], 100).expect("scene is glade", 150)
        .expect(level("w_spark", 1)).lasts(190),
        Play("camp_chooses_a_light", "camp", "What was reached opens lights and places; the choice is kept.",
             save={"best_time": 620})
        .expect("lantern.ui.Button.enabled == true", 20).expect("vigil.ui.Button.enabled == false", 20)
        .expect("ruins.ui.Button.enabled == false", 20).click(here["swarm"], 30).click(here["vigil"], 50)
        .click(here["causeway"], 70).expect("kept_hero.records.Record.best == 2", 100)
        .expect("kept_place.records.Record.best == 1", 100).click(here["camp_go"], 110)
        .expect("scene is causeway").expect(level("w_flies", 1)).expect(level("w_spark", 0)).lasts(170),
        Play("camp_is_shut_at_first", "camp", "Nothing reached: one light, one place.")
        .click(here["lantern"], 20).click(here["causeway"], 40).expect("kept_hero.rules.Number.value == 0")
        .expect("kept_place.rules.Number.value == 0").lasts(60),
        Play("workshop_sells", "workshop", "Wax buys a level, which costs more each time, while there is enough.",
             save={"wax": 60})
        .click(here["oil"], 20).expect(level("kept_oil", 1), 40)
        .expect("kept_wax.records.Record.best == 40", 40).expect("kept_oil.stats.Level.price == 35", 40)
        .click(here["oil"], 50).click(here["oil"], 70).expect(level("kept_oil", 2))
        .expect("kept_wax.records.Record.best == 5").expect("kept_oil.records.Record.best == 2").lasts(90),
        Play("workshop_and_back", "camp", "The door of the workshop, and the way back.")
        .click(here["camp_to_workshop"], 20).expect("scene is workshop", 80).press("back", 90)
        .expect("scene is camp").lasts(150),
        # --- the light ---
        Play("walks", "glade", "The arrows, the keys of letters and the pad walk; nothing pushes the light.")
        .expect("hero.transform2d.Position.x == 0", 20).hold("move_x", 20, 80)
        .expect("hero.transform2d.Position.x > 150", 80).hold("move_y", 90, 150, -1)
        .expect("hero.transform2d.Position.y < -150").lasts(160),
        Play("walks_with_a_finger", "glade", "On a phone, a thumb on the left side is a stick.", screen=PHONE)
        .set("touch_x", 20, 150).set("touch_y", 20, 560).set("touch_down", 20).set("touch_x", 24, 220)
        .expect("hero.transform2d.Position.x > 100").lasts(90),
        Play("the_causeway_is_narrow", "causeway", "The water stops the light.")
        .hold("move_y", 10, 290).expect("hero.transform2d.Position.y > 470").expect("hero.transform2d.Position.y < 500")
        .lasts(300),
        Play("the_light_is_its_life", "glade", "Wounds take life, and the light shrinks with it.",
             long=True)
        .expect("hero.health.Health.amount == 100", 60).expect("hero.light2d.Light.radius == 400", 60)
        .press("card_3", *range(200, 4800, 30))
        .expect("hero.health.Health.hurts > 0").expect("hero.light2d.Light.radius < 400").lasts(4800),
        # --- the night ---
        Play("shadows_come_and_fall", "glade", "The weapon strikes by itself; what falls leaves experience, and "
             "a full bar offers a card.")
        .hold("move_x", 30, 400).expect("night.waves.WaveController.alive > 5", 600)
        .press("card_1", *range(600, 2400, 60)).expect("fallen.rules.Number.value > 15", 2400).press("pulls_all", 2300).expect("ladder.reserve.Ladder.step > 1", 2400).lasts(2400),
        Play("experience_offers_cards", "glade", "Experience fills the bar; full, the night stops for a choice.")
        .press("level_up", 60).expect("offer.offer.Offer.open == true", 70)
        .expect("draft.toggle.Toggle.on == true", 70).expect("offer.offer.Offer.shown == 3", 70)
        .expect("clock.text2d.Text.value < 2", 300).click(here["card_2"], 300)
        .expect("offer.offer.Offer.open == false").expect("offer.offer.Offer.taken == 1")
        .expect("draft.toggle.Toggle.on == false").lasts(340),
        Play("a_card_with_the_arrows", "glade", "The arrows and Enter choose too.")
        .press("level_up", 60).press("menu_right", 80, 90).press("accept", 100)
        .expect("offer.offer.Offer.taken == 1").lasts(130),
        Play("a_card_with_a_finger", "glade", "On a phone.", screen=PHONE).press("level_up", 60)
        .click((here["card_3"][0] + 160, here["card_3"][1]), 80).expect("offer.offer.Offer.taken == 1").lasts(110),
        Play("draws_again", "glade", "The dice of the workshop draw other cards, so many times a night.",
             save={"dice": 1})
        .expect("offer.offer.Offer.rerolls == 1", 30).press("level_up", 60).press("reroll", 80)
        .expect("offer.offer.Offer.rerolls == 0", 90).expect("offer.offer.Offer.open == true", 90)
        .press("reroll", 100).press("card_1", 120).expect("offer.offer.Offer.taken == 1").lasts(140),
        # --- the weapons and the strengths ---
        up(Play("weapons_grow", "glade", "Each card of a weapon makes it stronger, up to level five."), 20,
           *["up_spark"] * 6)
        .expect(level("w_spark", 5)).expect("w_spark.autofire.AutoFire.count == 3")
        .expect("w_spark.autofire.AutoFire.cooldown == 22").lasts(70),
        up(Play("every_weapon_wakes", "glade", "The first card of each weapon sets it to work."), 20,
           *[f"up_{name}" for name in WEAPONS[1:]])
        .expect("w_halo.combat2d.ContactDamage.amount == 3").expect("w_flies.rules.Number.value == 3")
        .expect("w_beam.autofire.AutoFire.cooldown == 6").expect("w_embers.autofire.AutoFire.count == 1")
        .expect("w_bolt.autofire.AutoFire.count == 1").expect("w_shards.autofire.AutoFire.count == 4")
        .expect("w_moths.autofire.AutoFire.count == 2").expect("weapons_carried.rules.Number.value == 8").lasts(80),
        up(Play("every_weapon_becomes_another", "glade", "Transformed, a weapon leaves its place to the new one."),
           20, *[f"up_{name}" for name in WEAPONS[1:]], *[f"best_{name}" for name in WEAPONS])
        .expect(level("w_spark", 0)).expect(level("w_spark_best", 1)).expect(level("w_moths", 0))
        .expect("w_halo_best.combat2d.ContactDamage.amount == 16").expect("w_flies_best.rules.Number.value == 10")
        .expect("w_shards_best.autofire.AutoFire.count == 16")
        .expect("weapons_carried.rules.Number.value == 8").lasts(120),
        up(Play("a_transformation_is_offered", "glade", "A weapon at level five and its strength: the card comes."),
           20, *["up_spark"] * 4)
        .expect("card_spark_best.offer.Item.min == 5", 50).press("up_haste", 60)
        .expect(level("w_spark", 5), 70).expect(level("s_haste", 1), 70).press("level_up", 80, 120, 160, 200, 240, 280, 320)
        .press("card_1", 100, 140, 180, 220, 260, 300, 340).press("card_2", 110, 150, 190, 230, 270, 310, 350)
        .expect("card_spark_best.offer.Item.left == 1", 70).expect(level("w_spark_best", 1))
        .expect(level("w_spark", 0)).lasts(400),
        up(Play("strengths_add_up", "glade", "Strengths change the numbers of the light and of its weapons."), 20,
           "up_vigor", "up_vigor", "up_speed", "up_pull", "up_haste", "up_haste", "up_area", "up_halo")
        .expect("hero.health.Health.max == 140").expect("hero.action_control.Controlled.speed > 190")
        .expect("hero.pickup.Collector.pull_radius == 134").expect("w_spark.autofire.AutoFire.cooldown == 25")
        .expect("w_halo.transform2d.Scale.factor > 1.09").expect("strengths_carried.rules.Number.value == 5")
        .lasts(80),
        up(Play("four_weapons_at_most", "glade", "Four weapons carried: a card never offers a fifth one."), 20,
           "up_halo", "up_beam", "up_bolt")
        .press("level_up", *range(60, 1260, 40)).press("card_1", *range(80, 1280, 40))
        .expect("weapons_carried.rules.Number.value == 4").expect("offer.offer.Offer.taken == 30").lasts(1290),
        up(Play("no_last_level", "glade", "Past the last level, a weapon and a strength still grow, without end."), 20,
           *["up_spark"] * 4, *["up_power"] * 5, *["more_spark"] * 10, *["more_power"] * 10)
        .expect(level("w_spark", 5)).expect(level("s_power", 5)).expect("pause_more_spark.text2d.Text.value == 10")
        .expect("pause_more_power.text2d.Text.value == 10").lasts(160),
        Play("cards_without_end", "glade", "With every place full and every level reached, cards are still offered.",
             long=True)
        .press("level_up", *range(60, 6060, 40)).press("card_1", *range(80, 6080, 40))
        .expect("offer.offer.Offer.taken == 150").lasts(6100),
        Play("heals_and_gathers", "glade", "A flame gives life back; a lodestone calls all that lies there.",
             long=True)
        .press("card_3", *range(200, 3600, 30)).expect("hero.health.Health.amount < 90", 3604)
        .expect("hero.pickup.Collector.count < 8", 3604).press("healed", 3605).press("pulls_all", 3605)
        .expect("hero.health.Health.amount > 80", 3607).expect("hero.pickup.Collector.count > 8").lasts(3700),
        # --- who watches ---
        Play("the_lantern_watches", "glade", "The lantern: its halo, more life, slower.", save={"hero": 1})
        .expect(level("w_halo", 1)).expect(level("w_spark", 0)).expect("hero.health.Health.max == 130")
        .expect("hero.health.Health.amount == 130").expect("hero.action_control.Controlled.speed < 170")
        .expect("hero.sprite2d.SpriteAnimation.first_frame == 4").lasts(40),
        Play("the_swarm_watches", "glade", "The swarm: fireflies, quick and frail.", save={"hero": 2})
        .expect(level("w_flies", 1)).expect("hero.health.Health.max == 85")
        .expect("hero.action_control.Controlled.speed > 198").lasts(40),
        Play("the_vigil_watches", "glade", "The vigil: the lighthouse, larger and longer fires.", save={"hero": 3})
        .expect(level("w_beam", 1)).press("up_embers", 20).expect("w_embers.autofire.AutoFire.count == 1").lasts(40),
        Play("the_workshop_helps", "glade", "What was bought counts from the start of the night.",
             save={"oil": 3, "wool": 2, "bellows": 5, "boots": 5})
        .expect("hero.health.Health.max == 130").expect("hero.health.Health.amount == 130")
        .expect("hero.health.Health.armor == 2").expect("w_spark.autofire.AutoFire.cooldown == 25")
        .expect("hero.action_control.Controlled.speed > 200").lasts(40),
        # --- how it ends ---
        Play("the_night_blows_it_out", "glade", "Standing still is not enough: the light dies, the watch is kept.",
             long=True)
        .expect("ended.toggle.Toggle.on == true").expect("lost.toggle.Toggle.on == true")
        .expect("kept_best_time.records.Record.best > 45")
        .expect("kept_dawns.rules.Number.value == 0")
        .press("card_3", *range(200, 24000, 60)).lasts(24000),
        Play("tries_again", "glade", "After the end, Enter starts another night, Escape leaves for the camp.")
        .press("lose", 30).expect("lost.toggle.Toggle.on == true", 150).press("accept", 170)
        .expect("scene is glade").expect("lost.toggle.Toggle.on == false").lasts(240),
        whole_night(kit),
    ]


def walks_in_squares(play, start, end):
    """It never stands still, and takes the first card each time."""
    for at in range(start, end, 480):
        for i, (action, way) in enumerate((("move_x", 1), ("move_y", 1), ("move_x", -1), ("move_y", -1))):
            play.hold(action, at + i * 120, at + i * 120 + 118, way)
    return play.press("card_1", *range(250, end, 30))


def whole_night(kit):
    """From dusk to past dawn with everything, and far more than a night gives: dawn comes, is kept,
    and the night goes on."""
    play = up(Play("a_whole_night", "glade", "With everything: the giants come at their hours and fall; dawn burns "
                   "what is left, is kept, and the night goes on.", long=True), 20,
              *[f"up_{name}" for name in STRENGTHS for _ in range(5)], *[f"best_{name}" for name in WEAPONS],
              *[f"more_{name}" for name in ("power", "vigor", "mend") for _ in range(40)])
    walks_in_squares(play, 700, 57000)
    return (play.expect("fallen_giant.combat2d.DropItem.times >= 3").expect("lost.toggle.Toggle.on == false")
            .expect("kept_dawns.records.Record.best == 1")
            .expect("night.waves.WaveController.alive > 20").expect("clock.text2d.Text.value > 930")
            .expect("growth_1_0.waves.Growth.factor > 1.05").expect("kept_wax.records.Record.best > 150").lasts(57600))
