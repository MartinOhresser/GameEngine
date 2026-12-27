"""What games/ilot says in the whole of age 0, as its plan now is (docs/ilot/AGES.md): shellfish, water, a night under palm
leaves, then the cabin; once Maelle is home, all there is to do to settle in, in any order; then the great fire, Basile,
and the house of stone. It holds words_sea.py whole and has its shape: a game that takes this one in place of the other
has the same SPEAKERS, FACES, TALKS, THOUGHTS, CHATTER, MEETINGS, GOALS and WORDS.

    python3 games/ilot/tools/words_home.py      checks them

The steps are STEPS, each with its begin_<step>. A game may leave out shells, water, shelter and camp: the words of the
others stay true without them. The step "settle" is made of WORKS, that the player takes in any order: begin_<work> is
raised as one is begun, and nothing said there supposes that another is done.

THOUGHTS, CHATTER (on "thoughts" too, busy 1) and MEETINGS (Hud.talk) are as in words_sea.py. New here: RETURNS, what
Maelle says each time she comes back from a task (as CHATTER, but not once), AGAIN, what someone answers when one comes
back to them, and TASKS, the actions her answers raise.
LOST is for whoever has been at the same step for two minutes: rows (flag, talk), of which the first whose flag is still
off is said, once; None is said when nothing else is left to do. Its words say where to go and what to do there.

Basile comes from words_age1.py, where he used to land: that age loses its step "basile" when it is taken up again."""

import sys

import words
import words_age1 as age1
import words_sea as sea
from words import FACES, GLAD, ONCE, WORRIED, _asked, _thought, _until  # noqa: F401 (what a game reads here as in words.py)

STEPS = ("wake", "axe", "fire", "shells", "water", "rod", "fish", "shelter", "camp", "wood", "cabin", "night", "sign",
         "boat", "sail", "raft", "home", "settle", "beacon", "basile", "house", "end")
WORKS = ("salvage", "cabin_two", "rainwater", "dryer", "week", "tasks")
SPEAKERS = {**sea.SPEAKERS, "basile": age1.SPEAKERS["basile"]}

SAYS = {"line": {"hold": 2.6}}      # goes on by itself: the hands are busy
LOST = {
    step: [(flag, f"lost_{step}_{number + 1}") for number, flag in enumerate(flags)] for step, flags in (
        ("wake", ("wood_found", None)), ("axe", (None,)), ("fire", ("two_logs", None)),
        ("shells", ("shells_found", None)), ("water", ("has_pot", "spring_found", None)), ("rod", ("has_rope", None)), ("fish", ("caught_enough", None)),
        ("shelter", ("shelter_ready", None)), ("camp", ("camp_fed", None)), ("wood", (None,)), ("cabin", ("cabin_sited", None)),
        ("night", ("fire_fed", None)), ("sign", (None,)), ("boat", ("has_planks", "has_rope_wreck", None)), ("sail", (None,)),
        ("raft", (None,)), ("home", (None,)), ("settle", ("wreck_told", None)), ("beacon", ("has_logs", "has_beacon", None)),
        ("basile", (None,)), ("house", ("has_house_site", "not wants_stones", None)))}
# answer: the action it raises, for the story to send her there
TASKS = {"wood": "task_wood", "pick": "task_pick", "fish": "task_fish", "rest": "task_rest"}


def _asks(talk):
    return {"line": {"to": talk}}


def _told(tag, before=False):
    """For a line that another talk may have said already, the line tagged tag: only if so, or with before only if not."""
    return {"dialogue.Condition": {"source": tag, "field": "dialogue.Line.times", **({"min": 0, "max": 0} if before else {})}}


def _in_turn(who, keys):
    """A talk said again and again: the first of keys the first time, then the next, and the last from then on."""
    def said(key):
        return key.replace(".", "_") + "_said"

    lines = []
    for i, key in enumerate(keys):
        more = [SAYS, {"tag.Tag": {"tag": said(key)}}]
        more += [{"line": {"once": True}}] if i < len(keys) - 1 else []
        more += [_told(said(keys[i - 1]))] if i else []
        lines.insert(0, (who, key, *more))      # the later first: what is said now must not bring the next with it
    return lines, []


_BASILE = ("basile", "basile_ask", "basile_skill", "basile_sea", "basile_come", "think_basile")
TALKS = {
    **{name: talk for name, talk in sea.TALKS.items() if name != "maelle_beacon"},
    **{name: age1.TALKS[name] for name in _BASILE},
    **{f"think_{name}": _thought(name, lines) for name, lines in (
        ("shell", 1), ("water", 2), ("spring", 1), ("pot", 1), ("drunk", 1), ("camp", 2), ("settle", 2), ("salvage", 1),
        ("bowl_two", 1), ("letter", 1), ("keel", 1), ("cabin_two", 3), ("rainwater", 3), ("drops", 1), ("storm", 1),
        ("held", 1), ("dryer", 3), ("dried", 1), ("tasks", 2), ("helped", 1), ("pile", 1), ("week", 2), ("stored", 1),
        ("beacon", 3), ("answer", 2), ("house", 3), ("wall", 1),
        ("dusk", 1))},
    # (Its line is said once: opened again, the talk is empty and closes at once.)
    **{talk: ([(None, f"think.lost.{talk[5:].replace('_', '.')}", {"line": {"once": True}})], []) for rows in LOST.values() for _, talk in rows},
    # A step may be missing, and each cuts the thought of the one before: what comes first is said by whichever is first.
    "think_shells": ([(None, "think.lit.1", {"tag.Tag": {"tag": "fire_told"}}), (None, "think.lit.2"),
                      (None, "think.shells.1")], []),
    "think_rod": ([(None, "think.rod.1", _told("fire_told", before=True)), (None, "think.rod.2", _told("fire_told", before=True)),
                   (None, "think.rod.3", _until("has_rope"))], []),
    "think_boat": ([(None, "think.boat.1"), (None, "think.boat.2"), (None, "think.boat.3")], []),
    "think_shelter": ([(None, "think.meal.1", {"tag.Tag": {"tag": "meal_told"}}), (None, "think.shelter.1"),
                       (None, "think.shelter.2", {"tag.Tag": {"tag": "notebook_told"}}),
                       (None, "think.shelter.3")], []),
    "think_wood": ([(None, "think.wood.1", _told("meal_told", before=True)), (None, "think.wood.2")], []),
    "think_cabin": ([(None, "think.cabin.1", _told("notebook_told", before=True)),
                     (None, "think.cabin.2", _told("notebook_told", before=True)),
                     (None, "think.cabin.3", _told("notebook_told"))], []),
    # From the top of the hill, for whoever climbs there: the smoke is then no news on the last evening.
    "think_summit": ([(None, "think.summit.1"), (None, "think.summit.2", {"tag.Tag": {"tag": "smoke_told"}})], []),
    "think_end": ([(None, "think.end.1"), (None, "think.end.2", _told("smoke_told", before=True)),
                   (None, "think.end.3", _told("smoke_told"))], []),
    # --- both feet on the sand
    "landing": ([("maelle", "home.land", GLAD), ("maelle", "home.fire"), ("me", "me.fires"), ("maelle", "home.first")], []),
    # --- before the first plank of the wreck, that she built
    "wreck": ([("maelle", "wreck.look", WORRIED), ("me", "me.gently"), ("maelle", "wreck.nails", _asks("wreck_ask"))], []),
    "wreck_ask": (_asked("maelle", "wreck"), [
        ("ask.wreck_sad", "wreck_sad", ONCE), ("ask.wreck_strong", "wreck_strong", ONCE),
        ("ask.wreck_start", "wreck_start")]),
    "wreck_sad": ([("maelle", "wreck.sad", _asks("wreck_ask"))], []),
    "wreck_strong": ([("maelle", "wreck.strong", _asks("wreck_ask"))], []),
    "wreck_start": ([("maelle", "wreck.deck"), ("maelle", "wreck.keel", WORRIED)], []),
    # --- her cabin
    "cabin_two_here": ([("maelle", "maelle.here", SAYS, GLAD)], []),
    "cabin_two_nail": ([("maelle", "maelle.nail", SAYS), ("me", "me.nail", SAYS), ("maelle", "maelle.holds", SAYS)], []),
    "cabin_two": ([("maelle", "maelle.straight", GLAD), ("me", "me.fault"), ("maelle", "maelle.beside"),
                   ("maelle", "maelle.stays", GLAD)], []),
    "rainwater_done": ([("maelle", "maelle.sail", SAYS)], []),
    "dryer_done": ([("maelle", "maelle.gulls", SAYS)], []),
    # --- what she is asked to do. Asked again, she goes straight to the question.
    "tasks": ([("maelle", "tasks.idle"), ("me", "me.help"), ("maelle", "tasks.wondered", GLAD, _asks("tasks_ask"))], []),
    "tasks_ask": (_asked("maelle", "tasks"), [
        (f"ask.task_{task}", f"task_{task}", {"choice": {"action": action}}) for task, action in TASKS.items()]),
    **{f"task_{task}": ([("maelle", f"tasks.{task}")], []) for task in TASKS},
    **{f"back_{task}": _in_turn("maelle", [f"back.{task}_{i}" for i in (1, 2, 3)]) for task in ("wood", "pick", "fish")},
    "back_empty": ([("maelle", "back.empty", SAYS)], []),
    "week_half": ([("maelle", "maelle.counts", SAYS)], []),
    # --- the great fire
    "beacon_high": ([("maelle", "maelle.beacon", SAYS, GLAD)], []),
    "beacon_back": ([("maelle", "maelle.brows", SAYS)], []),
    # --- three of them, and the house
    "snores": ([("maelle", "maelle.snore", SAYS), ("basile", "basile.snore", SAYS)], []),
    "house_sixty": ([("basile", "basile.sixty", SAYS)], []),
    "house_half": ([("basile", "basile.half", SAYS), ("maelle", "maelle.stone", SAYS)], []),
    "house": ([("basile", "basile.adds_up"), ("maelle", "maelle.decide", GLAD), ("me", "me.why"), ("maelle", "maelle.door", GLAD),
               ("basile", "basile.noted"), ("me", "me.dinner")], []),
    # --- when one comes back to them
    "maelle_settle": ([("maelle", "maelle.any")], []),
    "maelle_salvage": ([("maelle", "maelle.gold")], []),
    "maelle_cabin_two": ([("maelle", "maelle.planks")], []),
    "maelle_rainwater": ([("maelle", "maelle.hollow")], []),
    "maelle_dryer": ([("maelle", "maelle.high")], []),
    "basile_house": ([("basile", "basile.one")], []),
    "basile_waves": ([("basile", "basile.waves")], []),
}

# action of the story: the thought it wakes, once
THOUGHTS = {
    **sea.THOUGHTS, **{f"begin_{step}": f"think_{step}" for step in (*STEPS, *WORKS)
                        if step not in ("wake", "home")},
    "first_shell": "think_shell", 
    "evening_nears": "think_dusk",          # there is no clock on the screen: this says it, while the shelter is built
    "spring_seen": "think_spring", "pot_filled": "think_pot", "first_drink": "think_drunk",
    "found_bowl": "think_bowl_two", "found_letter": "think_letter",     # what the wreck gives, beside its planks
    "keel_reached": "think_keel",           # all that could be taken off the wreck is off
    "first_drops": "think_drops",           # the storm: it rains on the canvas for the first time,
    "fire_sinks": "think_storm", "fire_saved": "think_held",    # and on the fire
    "summit_reached": "think_summit",
    "first_dried": "think_dried",
    "task_begun": "think_helped", "task_done": "think_pile",
    "week_ready": "think_stored",
    "raft_answers": "think_answer",         # the great fire burns, a light answers
    "first_wall": "think_wall",
}
# action: what is said while the hands are busy, once
CHATTER = {
    **sea.CHATTER, "cabin_two_placed": "cabin_two_here", "cabin_two_half": "cabin_two_nail",
    "rainwater_built": "rainwater_done", "dryer_built": "dryer_done", "week_half": "week_half",
    "beacon_built": "beacon_high", "lights_beacon": "beacon_back",
    "half_the_stones": "snores", "house_placed": "house_sixty", "house_half": "house_half",
}
# action: what she says as she puts down what she brings, each time
RETURNS = {"brings_wood": "back_wood", "brings_pick": "back_pick", "brings_fish": "back_fish", "brings_nothing": "back_empty"}
# action that opens a talk held face to face, the player still
MEETINGS = {**sea.MEETINGS, "talk_wreck": "wreck", "talk_cabin_two": "cabin_two", "talk_tasks": "tasks",
            "talk_basile": "basile", "house_built": "house"}
# who: their talks when one comes back, (talk, what it goes with: a step, a work in hand, or None for always); the first
# that fits is said. "tasks" goes on once she was given a first one: from then on she always asks for the next.
AGAIN = {
    "maelle": [("tasks_ask", "tasks"), ("maelle_salvage", "salvage"), ("maelle_cabin_two", "cabin_two"),
               ("maelle_rainwater", "rainwater"), ("maelle_dryer", "dryer"), ("maelle_settle", None)],
    "basile": [("basile_house", "house"), ("basile_waves", None)],
}

# step: its lines, as in words_sea.py. Those with ON are flags of the story. "week" is no step: it details one line of
# "settle", for when the player is near the stores. "storm" is there while the fire has to be saved.
ON, AMOUNT, NUMBER = sea.ON, sea.AMOUNT, "rules.Number.value"
GOALS = {
    **sea.GOALS,
    "shells": [("shell", "shell", AMOUNT, 3), ("eat", "eaten_shells", NUMBER, 3)],
    "water": [("pot", "has_pot", ON, 1), ("spring", "spring_found", ON, 1), ("fill", "pot_full", ON, 1),
              ("boil", "has_drunk", ON, 1)],
    "shelter": [("wood", "wood", AMOUNT, 4), ("leaf", "leaf", AMOUNT, 6), ("build", "has_shelter", ON, 1)],
    "camp": [("logs", "camp_logs", NUMBER, 2), ("sleep",)],
    "boat": [("plank", "boat_planks", NUMBER, 12), ("rope", "rope", AMOUNT, 1), ("mend", "wreck_boat", "build3d.Site.stage", 3)],
    "settle": [("salvage", "wreck_down", ON, 1), ("cabin_two", "has_cabin_two", ON, 1), ("rainwater", "has_rainwater", ON, 1),
               ("dryer", "has_dryer", ON, 1), ("week", "has_week", ON, 1), ("tasks", "task_back", ON, 1)],
    "week": [("dried", "dried", AMOUNT, 10), ("coconut", "coconut", AMOUNT, 8), ("water", "water", AMOUNT, 14),
             ("wood", "wood", AMOUNT, 14)],
    "storm": [("logs", "storm_logs", NUMBER, 2)],
    "beacon": [("beacon_wood", "wood", AMOUNT, 20), ("beacon_place", "has_beacon", ON, 1), ("beacon_light",)],
    "basile": [("talk",)],
    "house": [("stone", "stone", AMOUNT, 60), ("plank", "plank", AMOUNT, 20), ("wood", "wood", AMOUNT, 12),
              ("leaf", "leaf", AMOUNT, 8), ("build", "has_house", ON, 1)],
}
# What each thing takes, by kind, all its stages together. A thought says it as the step begins; hud.py writes the lines that
# count it, with the names of gain.<kind>.
RECIPES = {
    "axe": {"wood": 1, "stone": 2}, "fire": {"wood": 2}, "rod": {"wood": 1, "rope": 1}, "shelter": {"wood": 4, "leaf": 6},
    "cabin": {"wood": 10, "leaf": 4}, "boat": {"plank": 12, "rope": 1},
    "cabin_two": {"plank": 24, "wood": 8, "leaf": 6, "rope": 2}, "rainwater": {"plank": 4, "canvas": 1, "rope": 1},
    "dryer": {"wood": 6, "rope": 2}, "beacon": {"wood": 20}, "house": {"stone": 60, "plank": 20, "wood": 12, "leaf": 8},
}
PLANS = ("shelter", "cabin", "cabin_two", "rainwater", "dryer", "beacon", "house")     # the pages of the notebook

_WORDS = {
    # --- the first day
    "think.lit.1": words._WORDS["think.rod.1"], "think.lit.2": words._WORDS["think.rod.2"],
    "think.shells.1": ("Du feu, et rien à mettre dessus. Voyons ce que la mer a laissé.",
                       "A fire, and nothing to put on it. Let us see what the sea has left."),
    "think.dusk.1": ("Le soleil baisse. Il me faut un abri.", "The sun is going down. I need a shelter."),
    "think.shell.1": ("Il était fermé. J'ai insisté poliment, avec une pierre.",
                      "It was closed. I insisted politely, with a stone."),
    "think.meal.1": words._WORDS["think.wood.1"],
    "think.shelter.1": words._WORDS["think.cabin.1"],
    "think.shelter.2": ("Page un : un palais. Non. Des palmes sur des bâtons.", "Page one: a palace. No. Palm leaves on sticks."),
    "think.shelter.3": ("Pour l'abri : quatre bois et six palmes, sur les jeunes palmiers.",
                        "For the shelter: four wood and six leaves, from the young palms."),
    "think.boat.3": ("Il me faut douze planches et une corde. L'épave a tout ça.",
                     "I need twelve planks and a rope. The wreck has all that."),
    "think.camp.1": ("Un toit, et aucun mur. J'entendrai venir les crabes.", "A roof, and no walls. I shall hear the crabs coming."),
    "think.camp.2": ("Le feu veille, je dors. Ensuite, on échange.", "The fire keeps watch, I sleep. Then we swap."),
    "think.wood.2": ("Il me faut des murs : dix bois, quatre palmes, sur les jeunes palmiers.",
                     "I need walls: ten wood and four leaves, from the young palms."),
    "think.cabin.3": ("Page deux : une cabane. J'ai barré « palais ».", "Page two: a cabin. I crossed out 'palace'."),
    # --- water
    "think.water.1": ("J'ai soif. Et toute cette eau est salée.", "I am thirsty. And all that water is salty."),
    "think.water.2": ("La colline est bien verte. Elle doit boire quelque part.",
                      "That hill is very green. It must be drinking somewhere."),
    "think.spring.1": ("Une source ! J'ai failli pleurer. Quel gâchis d'eau ce serait.",
                       "A spring! I nearly cried. What a waste of water that would be."),
    "think.pot.1": ("Elle a l'air pure. Mon ventre demande une garantie.",
                    "It looks pure. My stomach asks for a guarantee."),
    "think.drunk.1": ("Tiède, avec un goût de fumée. Un grand cru.", "Lukewarm, with a hint of smoke. A fine vintage."),
    # --- both feet on the sand
    "home.fire": ("Votre feu m'a sauvée. Un jour, on en fera un bien plus grand.",
                  "Your fire saved me. One day, we will make a much bigger one."),
    "me.fires": ("Les feux, je sais faire. Depuis cette semaine.", "Fires, I can do. As of this week."),
    "home.first": ("Avant ça, laissez-moi vous aider : un toit, de l'eau, des vivres.",
                   "Before that, let me help you: a roof, water, food."),
    # --- settling in
    "think.settle.1": ("Nous voilà deux, avec un seul bol. Il faut s'équiper.",
                       "There are two of us now, and one bowl. We need supplies."),
    "think.settle.2": ("Tout est à faire, et rien ne presse. Je commence où je veux.",
                       "Everything needs doing, and nothing is urgent. I start where I like."),
    "maelle.any": ("Choisissez par où commencer, je vous suis. À deux, ça ira plus vite.",
                   "Choose where to start, I am with you. It will be faster with two."),
    # --- the wreck
    "think.salvage.1": ("Tout est dans l'épave. Il reste à le dire à celle qui l'a construite.",
                        "It is all in the wreck. Now to tell the one who built it."),
    "think.bowl_two.1": ("Un deuxième bol ! La vaisselle est au complet.", "A second bowl! The set is complete."),
    "think.letter.1": ("Une lettre, toute délavée. Disons qu'elle disait bonjour.",
                       "A letter, all washed out. Let us say it said hello."),
    "think.keel.1": ("Il ne reste que la quille. On dirait qu'elle dort.",
                     "Only the keel is left. It looks as if it were asleep."),
    "wreck.look": ("Trois ans de ma vie… Allez-y. Elle va nous garder au sec.",
                   "Three years of my life… Go on. It will keep us dry."),
    "me.gently": ("Je peux y aller doucement.", "I can be gentle."),
    "wreck.nails": ("C'est gentil. Frappez entre les clous, vous vous fatiguerez moins.",
                    "That is kind. Strike between the nails, it is less tiring."),
    "wreck.ask": ("Vous voulez me demander quelque chose, avant ?", "Is there anything you want to ask me first?"),
    "wreck.more": ("Quoi d'autre ? J'aime bien parler d'elle.", "What else? I like talking about it."),
    "ask.wreck_sad": ("Ça vous fait de la peine ?", "Does it make you sad?"),
    "ask.wreck_strong": ("C'est solide, au moins ?", "Is it sturdy, at least?"),
    "ask.wreck_start": ("Par où commencer ?", "Where do I start?"),
    "wreck.sad": ("Un peu. Mais une deuxième vie, tous les bateaux n'y ont pas droit.",
                  "A little. But not every ship is given a second life."),
    "wreck.strong": ("Très. J'avais pensé à tout. Sauf aux rochers.", "Very. I had thought of everything. Except rocks."),
    "wreck.deck": ("Le pont d'abord, la coque ensuite. Je vous montrerai où taper.",
                   "The deck first, then the hull. I will show you where to strike."),
    "wreck.keel": ("Laissons la quille, s'il vous plaît. C'est bête, mais j'y tiens.",
                   "Let us leave the keel, please. It is silly, but I am fond of it."),
    "maelle.gold": ("Gardez les clous, je les redresserai. J'aime m'occuper les mains.",
                    "Keep the nails, I will straighten them. I like to keep busy."),
    # --- her cabin
    "think.cabin_two.1": ("Maëlle veut dormir sous la barque, par politesse. Il lui faut un toit.",
                          "Maëlle would sleep under the boat, to be polite. She needs a roof."),
    "think.cabin_two.2": ("Bâtir avec une charpentière. Mes murs vont avoir honte.",
                          "Building with a shipwright. My walls will be ashamed."),
    "think.cabin_two.3": ("Vingt-quatre planches, huit bois, six palmes et deux cordes.",
                          "Twenty-four planks, eight wood, six leaves and two ropes."),
    "maelle.here": ("Ici ? Avec la vue sur la mer ? Vous me gâtez.", "Here? With a view of the sea? You are spoiling me."),
    "maelle.nail": ("Attendez, je tiens la planche. Attention à vos doigts.",
                    "Wait, I will hold the plank. Mind your fingers."),
    "me.nail": ("Ils ont déjà bâti une cabane. Ils se méfient.", "They have built a cabin already. They are wary."),
    "maelle.holds": ("Et sans aucune aide ! Moi, mon premier bateau a coulé.",
                     "And with no help at all! My own first boat sank."),
    "maelle.straight": ("C'est pour moi, tout ça ?", "Is all this for me?"),
    "me.fault": ("Quatre murs et une porte. Elle ferme, j'ai vérifié.", "Four walls and a door. It shuts, I checked."),
    "maelle.beside": ("Je n'ai pas dormi au sec depuis la tempête.", "I have not slept in the dry since the storm."),
    "maelle.stays": ("Merci. Vraiment. On n'avait jamais rien bâti pour moi.",
                     "Thank you. Truly. Nobody had ever built anything for me."),
    "maelle.planks": ("Attendez, je prends l'autre bout. À deux, c'est moins lourd.",
                      "Wait, I will take the other end. It is lighter with two."),
    # --- the rain
    "think.rainwater.1": ("La colline, la marmite, la colline. Mes jambes ont une idée.",
                          "The hill, the pot, the hill. My legs have an idea."),
    "think.rainwater.2": ("Cette eau tombe aussi du ciel. Tendons-lui une toile.",
                          "Water also falls from the sky. Let us hold out a canvas."),
    "think.rainwater.3": ("Il faut quatre planches, une corde et la toile de l'épave.",
                          "It takes four planks, a rope, and the canvas of the wreck."),
    "think.drops.1": ("Il pleut. C'est la première fois que j'applaudis.", "It is raining. I have never clapped for that before."),
    "think.storm.1": ("Le feu baisse. Vite, du bois ! J'applaudis moins.",
                      "The fire is sinking. Wood, quick! I am clapping less."),
    "think.held.1": ("Il a tenu. Moi aussi, à peu près.", "It held. So did I, more or less."),
    "maelle.sail": ("Ma grand-voile attrape la pluie ! Quelle bonne idée vous avez eue.",
                    "My mainsail is catching rain! What a good idea you had."),
    "maelle.hollow": ("Creusez bien la toile, elle en gardera plus. Je tiens ce coin.",
                      "Let the canvas sag, it will hold more. I have this corner."),
    # --- the dried fish
    "think.dryer.1": ("Un poisson se mange le jour même, ou se regrette le lendemain.",
                      "Fish is eaten the same day, or regretted the next."),
    "think.dryer.2": ("Du vent, du soleil, une corde à linge. Pour poissons.", "Wind, sun, a washing line. For fish."),
    "think.dryer.3": ("Il faut six bois et deux cordes. Et du poisson, bien sûr.",
                      "It takes six wood and two ropes. And fish, of course."),
    "think.dried.1": ("Dur comme une semelle. Donc, il se garde.", "Tough as a boot. Therefore, it keeps."),
    "maelle.gulls": ("Bravo ! Je surveille les mouettes. Elles me connaissent, maintenant.",
                     "Well done! I will watch the gulls. They know me by now."),
    "maelle.high": ("Plus haut que les crabes. J'ai déjà perdu un déjeuner comme ça.",
                    "Higher than the crabs. I once lost a lunch that way."),
    # --- the first tasks
    "think.tasks.1": ("Maëlle a balayé la plage. La plage. Elle cherche à aider.",
                      "Maëlle has swept the beach. The beach. She wants to help."),
    "think.tasks.2": ("Accepter de l'aide. Ça doit s'apprendre aussi.",
                      "Accepting help. One must be able to learn that too."),
    "think.helped.1": ("Elle va moins vite que moi. Elle trébuche moins, aussi.",
                       "She is slower than me. She also trips less."),
    "think.pile.1": ("Le tas a grandi pendant que je regardais ailleurs.", "The pile grew while I was looking elsewhere."),
    "tasks.idle": ("Vous faites tout depuis le début. Laissez-moi vous aider.",
                   "You have done everything so far. Let me help you."),
    "me.help": ("Vous sortez à peine de l'eau.", "You are barely out of the water."),
    "tasks.wondered": ("Oui, et grâce à vous. Je peux bien porter un peu de bois.",
                       "Yes, and thanks to you. I can surely carry some wood."),
    "tasks.ask": ("De quoi avez-vous besoin, d'abord ?", "What do you need first?"),
    "tasks.more": ("Autre chose ? Dites-moi, ça me fait plaisir.", "Something else? Tell me, I am glad to."),
    "ask.task_wood": ("Du bois.", "Wood."), "ask.task_pick": ("Des noix de coco et des palmes.", "Coconuts and palm leaves."),
    "ask.task_fish": ("Du poisson.", "Fish."), "ask.task_rest": ("Rien. Reposez-vous.", "Nothing. Have a rest."),
    "tasks.wood": ("J'y vais. Si je tarde, c'est que je parle à un arbre.",
                   "On my way. If I am late, I am talking to a tree."),
    "tasks.pick": ("J'y vais. Les noix de coco et moi, on se surveille.",
                   "On my way. The coconuts and I keep an eye on each other."),
    "tasks.fish": ("Je pêche très mal, mais j'ai de la patience. Comptez sur moi.",
                   "I fish very badly, but I am patient. Count on me."),
    "tasks.rest": ("C'est gentil. Mais vous aussi, reposez-vous. Promis ?",
                   "That is kind. But you get some rest too. Promise?"),
    "back.wood_1": ("Du bois sec. Un crabe voulait le garder, nous avons discuté.",
                    "Dry wood. A crab wanted to keep it. We talked it over."),
    "back.wood_2": ("Voilà du bois. J'ai gardé le plus beau pour vous.", "Here is some wood. I kept the best for you."),
    "back.wood_3": ("Voilà du bois. Et vous, ça va ?", "Here is some wood. And you, are you all right?"),
    "back.pick_1": ("Une noix de coco m'a visée. Je l'ai ramassée quand même.",
                    "A coconut aimed at me. I picked it up all the same."),
    "back.pick_2": ("J'ai goûté une baie rouge. Ne faites pas comme moi.", "I tried a red berry. Do not do as I did."),
    "back.pick_3": ("Voilà ! La plus grosse est pour vous.", "Here you are! The biggest one is for you."),
    "back.fish_1": ("Du poisson. Nous nous sommes longtemps regardés, avant.",
                    "Fish. We looked at each other for a long time first."),
    "back.fish_2": ("J'en ai relâché un. Il avait l'air d'avoir des projets.",
                    "I let one go. It looked as if it had plans."),
    "back.fish_3": ("Du poisson ! Je progresse. Ne me demandez pas comment.",
                    "Fish! I am getting better. Do not ask me how."),
    "back.empty": ("Rien, cette fois. Je suis désolée. J'y retournerai.",
                   "Nothing, this time. I am sorry. I will try again."),
    # --- a week of stores
    "think.week.1": ("Sept jours de feu, d'eau et de poisson. Ensuite, on respire.",
                     "Seven days of fire, water and fish. Then we can breathe."),
    "think.week.2": ("Compter, c'est moins drôle que pêcher. Mais on dort mieux.",
                     "Counting is less fun than fishing. But one sleeps better."),
    "think.stored.1": ("Une semaine d'avance. Je n'ai jamais été si riche.", "A week ahead. I have never been so rich."),
    "maelle.counts": ("Déjà la moitié ! Vous devriez vous asseoir un moment.",
                      "Half way already! You should sit down for a while."),
    # --- the great fire
    "think.beacon.1": ("Des gens dérivent encore, là-bas. Ils cherchent une lumière.",
                       "There are still people adrift out there. They are looking for a light."),
    "think.beacon.3": ("Il me faut vingt morceaux de bois. Rien que ça.", "I need twenty pieces of wood. No less."),
    "maelle.brows": ("Reculez, s'il vous plaît ! Je tiens à vous.", "Step back, please! I would like to keep you."),
    "think.answer.1": words._WORDS["think.end.1"], "think.answer.2": words._WORDS["think.end.2"],
    # --- Basile
    "basile.count": ("Un feu, deux cabanes, deux personnes. Je compte juste ?",
                     "One fire, two cabins, two people. Do I count right?"),
    "maelle.snore": ("Basile, est-ce que je ronfle ?", "Basile, do I snore?"),
    "basile.snore": ("Régulièrement.", "Regularly."),
    "basile.waves": ("Je compte les vagues. Il en manque une.", "I am counting the waves. There is one missing."),
    # --- the house of stone
    "think.house.1": ("Le vent entre chez moi sans frapper. Il faut du solide.",
                      "The wind walks in without knocking. We need something solid."),
    "think.house.2": ("Des murs en pierre. Il faudra juste soulever l'île.", "Stone walls. We only have to lift the island."),
    "think.house.3": ("Soixante pierres, vingt planches, douze bois et huit palmes.",
                      "Sixty stones, twenty planks, twelve wood and eight leaves."),
    "think.wall.1": ("Une pierre, puis une autre. C'est lent, ce qui dure.", "One stone, then another. What lasts is slow."),
    "basile.sixty": ("Soixante pierres. J'ai compté, je n'ai pas porté.", "Sixty stones. I counted them. I did not carry them."),
    "basile.half": ("La moitié des murs. L'autre moitié est plus haute.", "Half the walls. The other half is higher."),
    "maelle.stone": ("Une maison qui coule à pic. C'est nouveau, pour moi.", "A house that would sink like a stone. That is new to me."),
    "basile.one": ("Je peux porter une pierre. Une.", "I can carry a stone. One."),
    "basile.adds_up": ("Une maison, deux cabanes, trois personnes. Le compte est bon.",
                       "One house, two cabins, three people. It adds up."),
    "maelle.decide": ("Il faut quelqu'un pour veiller sur nous. Vous le faites déjà.",
                      "Someone has to look after us. You already do."),
    "me.why": ("Pourquoi moi ?", "Why me?"),
    "maelle.door": ("Vous avez allumé le feu. Nous, nous l'avons suivi.", "You lit the fire. We followed it."),
    "basile.noted": ("Chef de famille. C'est noté dans le carnet.", "Head of the family. It is in the notebook."),
    "me.dinner": ("Alors, à table.", "Dinner, then."),
    "think.end.1": ("Elle ne penche pas. J'ai même claqué la porte.", "It does not lean. I even slammed the door."),
    "think.end.2": ("De la fumée, au nord. Il va falloir une plus grande table.",
                    "Smoke, up north. We are going to need a bigger table."),
    "think.end.3": ("La fumée du nord est toujours là. Il va falloir une plus grande table.",
                    "The smoke up north is still there. We are going to need a bigger table."),
    # --- the top of the hill
    "think.summit.1": ("Voilà toute mon île. J'en fais le tour sans bouger les pieds.",
                       "There is my whole island. I can walk around it without moving my feet."),
    "think.summit.2": ("Une fumée, au nord. Quelqu'un d'autre a froid.", "Smoke, up north. Someone else is cold."),
    "title.end.words": ("Trois personnes, une maison en pierre, et de la place autour.",
                        "Three people, a house of stone, and room all around."),
    # --- what there is to do
    "goal.shells": ("Un premier repas", "A first meal"),
    "goal.shells.shell": ("Coquillages sur la plage : {value} / 3", "Shellfish on the beach: {value} / 3"),
    "goal.water": ("De l'eau douce", "Fresh water"),
    "goal.water.pot": ("La marmite, près de l'épave", "The pot, near the wreck"),
    "goal.water.spring": ("Trouver la source, sur la colline", "Find the spring, up the hill"),
    "goal.water.fill": ("Y remplir la marmite", "Fill the pot there"),
    "goal.water.boil": ("La faire bouillir sur le feu, puis boire", "Boil it on the fire, then drink"),
    "goal.shelter": ("Un abri pour ce soir", "A shelter for tonight"),
    "goal.shelter.wood": ("Bois : {value} / 4", "Wood: {value} / 4"),
    "goal.shelter.leaf": ("Palmes : {value} / 6", "Palm leaves: {value} / 6"),
    "goal.shelter.build": ("Le poser avec le carnet, puis frapper", "Place it with the notebook, then strike"),
    "goal.camp": ("La première nuit", "The first night"),
    "goal.camp.logs": ("Nourrir le feu : {value} / 2", "Feed the fire: {value} / 2"),
    "goal.camp.sleep": ("Dormir sous l'abri", "Sleep under the shelter"),
    "goal.night": ("La nuit", "The night"),
    "goal.shells.eat": ("Les manger près du feu : {value} / 3", "Eat them by the fire: {value} / 3"),
    "goal.boat.mend": ("Réparer la coque : {value} / 3", "Mend the hull: {value} / 3"),
    "goal.boat.plank": ("Planches de l'épave : {value} / 12", "Planks from the wreck: {value} / 12"),
    "goal.settle": ("S'installer", "Settling in"),
    "goal.settle.salvage": ("Démonter l'épave, si Maëlle veut bien", "Take the wreck apart, if Maëlle agrees"),
    "goal.settle.cabin_two": ("Une cabane pour Maëlle", "A cabin for Maëlle"),
    "goal.settle.rainwater": ("Recueillir la pluie, pour boire", "Collect the rain, to drink"),
    "goal.settle.dryer": ("Un séchoir, pour garder le poisson", "A rack, to keep the fish"),
    "goal.settle.week": ("Une semaine de réserves, sous l'abri", "A week of stores, under the shelter"),
    "goal.settle.tasks": ("Un coup de main de Maëlle", "A hand from Maëlle"),
    "goal.storm": ("L'orage", "The storm"),
    "goal.storm.logs": ("Sauver le feu : {value} / 2", "Save the fire: {value} / 2"),
    "goal.week": ("Une semaine de réserves", "A week of stores"),
    "goal.week.dried": ("Poissons séchés : {value} / 10", "Dried fish: {value} / 10"),
    "goal.week.coconut": ("Noix de coco : {value} / 8", "Coconuts: {value} / 8"),
    "goal.week.water": ("Eau : {value} / 14", "Water: {value} / 14"),
    "goal.week.wood": ("Bois : {value} / 14", "Wood: {value} / 14"),
    "goal.beacon.beacon_wood": ("Bois : {value} / 20", "Wood: {value} / 20"),
    "goal.house": ("La maison en pierre", "The house of stone"),
    "goal.house.stone": ("Pierres : {value} / 60", "Stones: {value} / 60"),
    "goal.house.plank": ("Planches : {value} / 20", "Planks: {value} / 20"),
    "goal.house.wood": ("Bois : {value} / 12", "Wood: {value} / 12"),
    "goal.house.leaf": ("Palmes : {value} / 8", "Palm leaves: {value} / 8"),
    "goal.house.build": ("Bâtir la maison", "Build the house"),
    # --- two minutes at the same step: where to go, and what to do there
    "think.lost.wake.1": ("Du bois flotté, il y en a tout le long de la plage.", "There is driftwood all along the beach."),
    "think.lost.wake.2": ("Il me faut des pierres. Le sable en est plein, il suffit de se baisser.",
                          "I need stones. The sand is full of them, I only have to bend down."),
    "think.lost.axe.1": ("Un point doré brille au-dessus de la pierre plate. Allons voir.",
                         "A golden point glows over the flat stone. Let us have a look."),
    "think.lost.fire.1": ("Deux morceaux de bois, sous le point doré, et je tiens un feu.",
                          "Two pieces of wood, under the golden point, and I have a fire."),
    "think.lost.fire.2": ("Frotter vite, et sans s'arrêter. La braise n'attend pas.",
                          "Rub fast, and do not stop. Embers do not wait."),
    "think.lost.shells.1": ("Des coquillages, sur le sable, entre le feu et l'épave. Ils se croient cachés.",
                            "Shellfish, on the sand, between the fire and the wreck. They think they hide well."),
    "think.lost.shells.2": ("Près du feu, je les ouvre avec une pierre. Puis je ferme les yeux.",
                            "By the fire, I open them with a stone. Then I close my eyes."),
    "think.lost.water.1": ("Une marmite a roulé près de l'épave. C'est par là, le long de l'eau.",
                           "A pot has rolled near the wreck. That way, along the water."),
    "think.lost.water.2": ("On passe entre les arbres, vers la colline. J'entends couler, là-haut.",
                           "There is a way between the trees, up the hill. I can hear water, up there."),
    "think.lost.water.3": ("L'eau de la source, puis un bois sous la marmite, et je pourrai boire.",
                           "Water from the spring, then wood under the pot, and I can drink."),
    "think.lost.rod.1": ("La mer a rejeté une corde. Elle brille, au bord de l'eau.",
                         "The sea has thrown up a rope. It glows, by the water."),
    "think.lost.rod.2": ("Un bâton, la corde, et retour à la pierre plate.", "A stick, the rope, and back to the flat stone."),
    "think.lost.fish.1": ("Face à la mer, je lance loin. Et j'attends que ça morde.",
                          "Facing the sea, I cast far. Then I wait for a bite."),
    "think.lost.fish.2": ("Les poissons vont sur le feu, un par un. Ensuite, on les regarde dorer.",
                          "The fish go on the fire, one by one. Then we watch them brown."),
    "think.lost.shelter.1": ("Les jeunes palmiers sont au bord du sable. Ceux-là, ma hachette les coupe.",
                             "The young palms stand by the sand. Those, my hatchet can cut."),
    "think.lost.shelter.2": ("J'ouvre le carnet, je choisis l'endroit, puis je frappe pour assembler.",
                             "I open the notebook, choose the place, then strike to put it together."),
    "think.lost.camp.1": ("Le feu a faim : deux morceaux de bois, et il passera la nuit.",
                          "The fire is hungry: two pieces of wood will see it through the night."),
    "think.lost.camp.2": ("Le feu est prêt. Il ne manque que moi, sous l'abri.",
                          "The fire is ready. All it lacks is me, under the shelter."),
    "think.lost.wood.1": ("Encore quelques jeunes palmiers. Ils donnent le bois et les palmes.",
                          "A few more young palms. They give both the wood and the leaves."),
    "think.lost.cabin.1": ("Le carnet, un coin de sable bien plat, et la cabane a son adresse.",
                           "The notebook, a nice flat bit of sand, and the cabin has its address."),
    "think.lost.cabin.2": ("J'apporte le bois devant la cabane, puis je frappe.", "I bring the wood to the cabin, then I strike."),
    "think.lost.night.1": ("Deux morceaux de bois au feu, avant de dormir.", "Two pieces of wood on the fire, before sleeping."),
    "think.lost.night.2": ("Le feu est nourri. Ma porte est par là, et mon lit derrière.",
                           "The fire is fed. My door is that way, and my bed behind it."),
    "think.lost.sign.1": ("C'est tout petit, et tout jaune. Je regarde bien la mer, depuis le sable.",
                          "It is very small, and very yellow. I look hard at the sea, from the sand."),
    "think.lost.boat.1": ("Des planches dépassent du sable, près de l'épave. Un coup de hachette…",
                          "Planks stick out of the sand, near the wreck. A blow of the hatchet…"),
    "think.lost.boat.2": ("Une corde traîne encore, tout près de l'épave.", "There is still a rope lying about, close to the wreck."),
    "think.lost.boat.3": ("J'ai tout. Il reste à frapper sur la barque, gentiment.",
                          "I have it all. Now to strike the boat, kindly."),
    "think.lost.sail.1": ("La barque est à l'eau. Il suffit de monter dedans, et d'y croire.",
                          "The boat is in the water. I only have to climb in, and believe."),
    "think.lost.raft.1": ("Le fanion jaune, droit devant. On tire, on souffle.", "The yellow pennant, straight ahead. Pull, breathe."),
    "think.lost.home.1": ("On l'aide à monter, puis cap sur le feu de la plage.",
                          "Help her aboard, then make for the fire on the beach."),
    "think.lost.settle.1": ("Maëlle regarde son bateau. Allons lui parler, avant d'y toucher.",
                            "Maëlle is looking at her ship. Let us talk to her, before we touch it."),
    "think.lost.settle.2": ("L'épave donne les planches et les cordes. Le carnet dit quoi en faire.",
                            "The wreck gives planks and ropes. The notebook says what to do with them."),
    "think.lost.beacon.1": ("Les jeunes palmiers repoussent, et la mer rapporte du bois chaque matin.",
                            "The young palms grow back, and the sea brings wood every morning."),
    "think.lost.beacon.2": ("Le carnet, un coin de plage, et tout ce bois en un seul tas.",
                            "The notebook, a bit of beach, and all this wood in a single pile."),
    "think.lost.beacon.3": ("Il faut attendre la nuit pour l'allumer. Lui et moi, nous patientons.",
                            "It must be lit at night. We are waiting, the two of us."),
    "think.lost.basile.1": ("Quelqu'un attend sur la plage, au nord du feu. Allons lui dire bonjour.",
                            "Someone is waiting on the beach, north of the fire. Let us say hello."),
    "think.lost.house.1": ("Au sud de la plage, il y a de la place. J'y pose la maison, avec le carnet.",
                           "There is room south of the beach. The house goes there, with the notebook."),
    "think.lost.house.2": ("Des pierres ? Les rochers fendus de la plage, au sud, et ma hachette.",
                           "Stones? The cracked rocks of the beach, to the south, and my hatchet."),
    "think.lost.house.3": ("Je reste près de la maison, j'y apporte tout, puis je frappe.",
                           "I stay by the house, bring everything there, then strike."),
    # --- what the hands can do
    "do.eat_shell": ("Ouvrir un coquillage et le manger", "Open a shellfish and eat it"),
    "do.shell": ("Ramasser le coquillage", "Pick up the shellfish"), "do.pot": ("Prendre la marmite", "Take the pot"),
    "do.take_coconut": ("Ramasser la noix de coco", "Pick up the coconut"),
    "do.fill": ("Remplir la marmite", "Fill the pot"), "do.boil": ("Mettre la marmite sur le feu", "Put the pot on the fire"),
    "do.drink": ("Boire", "Drink"), "do.draw": ("Puiser l'eau de pluie", "Draw some rainwater"),
    "do.salvage": ("Démonter l'épave", "Take the wreck apart"), "do.hang": ("Suspendre un poisson", "Hang up a fish"),
    "do.unhook": ("Décrocher le poisson séché", "Take down the dried fish"),
    "do.enter": ("Entrer dans la maison", "Go into the house"),
    "gain.shell": ("+{value}  Coquillage", "+{value}  Shellfish"),
    "gain.coconut": ("+{value}  Noix de coco", "+{value}  Coconut"),
    "gain.water": ("+{value}  Eau", "+{value}  Water"), "gain.canvas": ("+{value}  Toile", "+{value}  Canvas"),
    "gain.dried": ("+{value}  Poisson séché", "+{value}  Dried fish"),
    # --- what just happened
    "hud.lacks": ("Il manque", "Still missing"),
    "say.fish_ready": ("C'est cuit, et presque pas brûlé.", "It is done, and hardly burnt."),
    "say.too_big": words._WORDS["say.tough"],
    "goal.fish": ("Un repas chaud", "A hot meal"),
    "goal.fish.fish": ("Poissons, à pêcher dans la mer : {value} / 2", "Fish, to catch in the sea: {value} / 2"),
    "goal.fish.cook": ("Les griller sur le feu : {value} / 2", "Grill them on the fire: {value} / 2"),
    "goal.cabin": ("Des murs avant la nuit", "Walls before night"),
    "goal.cabin.place": ("Choisir sa place, avec le carnet", "Choose its place, with the notebook"),
    "goal.wood.cabin_wood": ("Bois : {value} / 10", "Wood: {value} / 10"),
    "goal.wood.leaf": ("Palmes : {value} / 4", "Palm leaves: {value} / 4"),
    "goal.night": ("Une nuit au sec", "A night in the dry"),
    "goal.fish.eat": ("Les manger bien chauds : {value} / 2", "Eat them while they are hot: {value} / 2"),
    "goal.shelter.fell": ("Abattre de jeunes palmiers", "Fell young palm trees"),
    "goal.wood.fell": ("Abattre de jeunes palmiers", "Fell young palm trees"),
    "goal.water.wood": ("Bois pour le feu : {value} / 1", "Wood for the fire: {value} / 1"),
    "do.lift": ("Soulever le rocher", "Lift the rock"),
    "say.too_thin": ("Rien que des feuilles. Il en faut un avec un tronc.", "Nothing but leaves. I need one with a trunk."),
    "say.big_rock": ("Trop lourd pour moi. Une plus petite fera l'affaire.", "Too heavy for me. A smaller one will do."),
    "say.shells": ("De quoi tenir jusqu'à midi", "Enough to last until noon"),
    "say.hull_1": ("Le fond est refait. Au tour des flancs.", "The bottom is whole. Now for the sides."),
    "say.hull_2": ("Plus un trou. Restent les bancs et la corde.", "Not a hole left. Now the benches and the rope."),
    "say.cracked": ("Fendu, mais trop lourd. À la hachette, il fera de belles pierres.",
                    "Cracked, but too heavy. With the hatchet, it will make fine stones."),
    "say.salty": ("Salée. Évidemment.", "Salty. Of course."),
    "say.raw": ("Il faut d'abord la faire bouillir.", "It has to be boiled first."),
    "say.boiled": ("L'eau est bonne à boire", "The water is fit to drink"),
    "say.quenched": ("Ça fait du bien.", "That feels good."), 
    "say.no_pot": ("Il me faut la marmite, restée près de l'épave.", "I need the pot, back near the wreck."),
    "say.no_wood": ("Il me faut du bois. La plage en donne, les jeunes palmiers aussi.",
                    "I need wood. The beach has some, and so do the young palms."),
    "say.lacking": ("Je n'en ai plus sur moi.", "I have none left on me."),
    "say.nothing_left": ("Il me manque de quoi bâtir.", "I am short of something to build with."),
    "say.her_ship": ("C'est le bateau de Maëlle. Parlons-lui d'abord.", "This is Maëlle's ship. Let us ask her first."),
    "say.wreck_solid": ("Cette coque est trop solide. Les planches tombées suffiront.",
                        "This hull is too solid. The fallen planks will do."),
    "say.keel": ("La quille reste.", "The keel stays."),
    "say.shelter_built": ("L'abri est prêt", "The shelter is ready"), "say.storm": ("Un orage arrive.", "A storm is coming."),
    "say.cabin_two_built": ("La cabane de Maëlle est debout", "Maëlle's cabin stands"),
    "say.rainwater_built": ("Le récupérateur de pluie est prêt", "The rain collector is ready"),
    "say.dryer_built": ("Le séchoir est prêt", "The drying rack is ready"),
    "say.dryer_full": ("Le séchoir est plein.", "The drying rack is full."),
    "say.task_given": ("Maëlle est au travail", "Maëlle is at work"),
    "say.week": ("Une semaine de réserves", "A week of stores"),
    "say.house_built": ("La maison est debout", "The house stands"),
    # --- the notebook
    "plan.shelter": ("Abri de palmes", "Palm shelter"),
    "plan.shelter.words": ("Un toit. Les murs sont en option.", "A roof. Walls are optional."),
    "plan.cabin_two": ("Cabane de Maëlle", "Maëlle's cabin"),
    "plan.cabin_two.words": ("Comme la première, mais droite.", "Like the first one, but straight."),
    "plan.rainwater": ("Récupérateur de pluie", "Rain collector"),
    "plan.rainwater.words": ("Une toile, un baril, un peu de patience.", "A canvas, a barrel, a little patience."),
    "plan.dryer": ("Séchoir à poisson", "Drying rack"),
    "plan.dryer.words": ("Du vent, du soleil, et loin des lits.", "Wind, sun, and far from the beds."),
    "plan.house": ("Maison en pierre", "House of stone"),
    "plan.house.words": ("Pour longtemps.", "To last."),
}

_LANDS = ("basile.", "name.basile", "think.basile.", "ask.basile", "me.three", "me.about", "goal.basile", "do.talk_basile")
_LATER = ("basile.works", "basile.season", "basile.thirteen")       # what he says in age 1 only
KEPT = {**sea.KEPT, **{key: pair for key, pair in age1._WORDS.items() if key.startswith(_LANDS) and key not in _LATER},
        **_WORDS}
WORDS = {language: {key: pair[number] for key, pair in KEPT.items()} for number, language in enumerate(("fr", "en"))}


def problems():
    """What is wrong here, beside what words.py looks for in every table."""
    tables = (THOUGHTS, CHATTER, RETURNS, MEETINGS)
    opened = {action: talk for table in tables for action, talk in table.items()}
    found = words.problems(TALKS, opened, KEPT, SPEAKERS)
    if len(opened) < sum(len(table) for table in tables):
        found.append("an action opens two talks at once")
    said = {key for lines, answers in TALKS.values() for key in [line[1] for line in lines] + [answer[0] for answer in answers]}
    found += [f"{key} is {len(text)} letters long" for key in said & set(_WORDS) for text in _WORDS[key]
              if len(text) > words.LONGEST]
    shown = ("goal", "do", "gain", "say", "plan", "title", "hud")
    found += [f"nobody says {key}" for key in _WORDS if key.split(".")[0] not in shown and key not in said]
    found += [f"goal.{step} is not there, and one is lost in it" for step in LOST if step not in STEPS]
    reached = set(opened.values()) | {talk for rows in LOST.values() for _, talk in rows} | {talk for talks in AGAIN.values() for talk, _ in talks} | {
        to for lines, answers in TALKS.values() for to in [answer[1] for answer in answers] + [
            one["line"]["to"] for _, _, *more in lines for one in more if "to" in one.get("line", {})]}
    found += [f"nothing opens {talk}" for talk in TALKS if talk not in reached and talk in _OWN]
    found += [f"goal.{step}{line} has no words" for step, lines in GOALS.items()
              for line in ("", *(f".{name}" for name, *_ in lines)) if f"goal.{step}{line}" not in KEPT]
    # What a line counts is what the recipe takes.
    found += [f"goal.{step}.{name} counts {most[2]}, its recipe is another" for step, lines in GOALS.items()
              for name, *most in lines if most and RECIPES.get(step, {}).get(name, most[2]) != most[2]]
    found += [f"plan.{plan}{more} has no words" for plan in PLANS for more in ("", ".words")
              if f"plan.{plan}{more}" not in KEPT]
    found += [f"goal.settle has no line {work}" for work in WORKS if work not in [name for name, *_ in GOALS["settle"]]]
    found += [f"{step} has no goal" for step in STEPS if step != "end" and f"goal.{step}" not in KEPT]
    # Age 1 is added to the same game: nothing may be there twice but the landing of Basile, which it will lose.
    found += [f"{key} is in age 1 too" for key in _WORDS if key in age1._WORDS and key != "basile.count"]
    found += [f"the talk {talk} is in age 1 too" for talk in _OWN if talk in age1.TALKS]
    return found


_OWN = set(TALKS) - set(sea.TALKS) - set(_BASILE)

if __name__ == "__main__":
    wrong = problems()
    print("\n".join(wrong) or f"ok: {len(KEPT)} texts in 2 languages ({len(_WORDS)} here), {len(TALKS)} talks")
    sys.exit(bool(wrong))
