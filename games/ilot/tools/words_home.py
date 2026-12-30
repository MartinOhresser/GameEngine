"""What games/ilot says in the whole of age 0, as its plan now is (docs/ilot/AGES.md): shellfish, water, a night under palm
leaves, then the cabin; once Maelle is home, all there is to do to settle in, in any order; then the great fire, Basile,
and the house of stone. It holds words_sea.py whole and has its shape: a game that takes this one in place of the other
has the same SPEAKERS, FACES, TALKS, THOUGHTS, CHATTER, MEETINGS, GOALS and WORDS.

    python3 games/ilot/tools/words_home.py      checks them

No thought tells what to do: each says what is felt or seen as something happens (THOUGHTS), and nothing says how to go about
it. What is asked on the screen for now, STEPS and GOALS, are lines of numbers. The step "settle" is made of WORKS, that the
player takes in any order: begin_<work> is raised once there is something to begin it with, and nothing said there supposes
that another is done.

THOUGHTS, CHATTER (on "thoughts" too, busy 1) and MEETINGS (Hud.talk) are as in words_sea.py. New here: RETURNS, what
Maelle says each time she comes back from a task (as CHATTER, but not once), AGAIN, what someone answers when one comes
back to them, and TASKS, the actions her answers raise.
Spoken to, Maelle opens "hub": her cabin, the great fire, a hand; each is asked as often as one likes, and leads back.
No thought tells what to do, but she may say what she needs, and how it is made when she is asked.
Basile comes from words_age1.py, where he used to land: that age loses its step "basile" when it is taken up again."""

import sys

import words
import words_age1 as age1
import words_sea as sea
from words import FACES, GLAD, ONCE, WORRIED, _asked, _thought, _until  # noqa: F401 (what a game reads here as in words.py)

STEPS = ("fire", "shells", "water", "fish", "boat", "sail", "raft", "home", "settle", "beacon", "basile")
WORKS = ("salvage", "cabin_two", "rainwater", "dryer", "week", "tasks")
SPEAKERS = {**sea.SPEAKERS, "basile": age1.SPEAKERS["basile"]}

SAYS = {"line": {"hold": 2.6}}      # goes on by itself: the hands are busy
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


def _while(flag, on=True):
    """For a line or an answer that is there only while this flag of the story is on, or off."""
    return {"dialogue.Condition": {"source": flag, "field": "toggle.Toggle.on", **({} if on else {"min": 0, "max": 0})}}


# What the great fire waits for. The story turns beacon_has_<what> on once there is enough of it (stored, or brought to its
# site), beacon_ready once there is enough of all.
BEACON = ("wood", "stone", "rope", "food")
_BASILE = ("basile", "basile_ask", "basile_skill", "basile_sea", "basile_come", "think_basile")
TALKS = {
    **{name: talk for name, talk in sea.TALKS.items() if name != "maelle_beacon"},
    **{name: age1.TALKS[name] for name in _BASILE},
    **{f"think_{name}": _thought(name, lines) for name, lines in (
        ("shell", 1), ("water", 1), ("spring", 1), ("nut", 1), ("pool", 1), ("settle", 2), ("bowl_two", 1), ("letter", 1), ("keel", 1),
        ("cabin_two", 2), ("rainwater", 2), ("drops", 1), ("rain_sip", 2), ("storm", 1), ("held", 1), ("out", 1), ("dryer", 2), ("dried", 1), ("tasks", 2), ("helped", 1),
        ("pile", 1), ("week", 2), ("stored", 1), ("beacon", 1), ("answer", 2), ("house", 2), ("wall", 1), ("dusk", 1), ("broken", 1), ("torn", 1))},
    **{name: ([(None, line) for line in lines], []) for name, lines in {
        "think_wake": ("think.wake.1", "think.wake.3"), "think_axe": ("think.axe.2",), "think_fire": ("think.fire.1",),
        "think_lit": ("think.rod.1", "think.rod.2"), "think_fish": ("think.fish.1", "think.fish.2"), "think_meal": ("think.wood.1",),
        "think_notebook": ("think.cabin.1",), "think_palace": ("think.shelter.2",), "think_shelter": ("think.camp.1",), "think_night": ("think.night.2",),
        "think_cabin": ("think.cabin.3",), "think_walls": ("think.night.1",),
        "think_sign": ("think.sign.1", "think.sign.2", "think.boat.1")}.items()},
    # From the top of the hill, for whoever climbs there: the smoke is then no news on the last evening.
    "think_summit": ([(None, "think.summit.1"), (None, "think.summit.2", {"tag.Tag": {"tag": "smoke_told"}})], []),
    "think_end": ([(None, "think.end.1"), (None, "think.end.2", _told("smoke_told", before=True)),
                   (None, "think.end.3", _told("smoke_told"))], []),
    # --- both feet on the sand
    # She says what she needs, and what may be used for it; how to go about it is asked at once, or later.
    "landing": ([("maelle", "home.land", GLAD), ("maelle", "home.cabin", WORRIED), ("maelle", "home.ship"), ("me", "me.sad"),
                 ("maelle", "home.second", _asks("cabin_ask"))], []),
    # --- whenever one comes to her: what she can be asked, again and again
    # The rain collector may stand long before she lands.
    "hub": ([("maelle", "maelle.rain_sip", {"line": {"once": True}}, GLAD, _while("has_rainwater")),
             ("maelle", "maelle.rack_waits", _while("fish_waits")), *_asked("maelle", "hub")], [
        ("ask.cabin", "cabin_ask", _while("has_cabin_two", False)), ("ask.beacon", "beacon", _while("beacon_lit", False)),
        ("ask.help", "tasks", _while("may_task"), {"choice": {"action": "talk_tasks"}}), ("ask.nothing", "hub_bye")]),
    "hub_bye": ([("maelle", "hub.bye", GLAD)], []),
    # Her cabin: where each thing comes from.
    "cabin_ask": (_asked("maelle", "cabin"), [
        ("ask.planks", "cabin_planks"), ("ask.rope", "cabin_rope"), ("ask.tools", "cabin_tools"), ("ask.enough", "cabin_bye")]),
    "cabin_planks": ([("maelle", "cabin.wreck"), ("maelle", "cabin.keel", {"line": {"once": True}}),
                      ("maelle", "cabin.bench", _asks("cabin_ask"))], []),
    "cabin_rope": ([("maelle", "cabin.rope", _asks("cabin_ask"))], []),
    "cabin_tools": ([("maelle", "cabin.tools"), ("maelle", "cabin.site", _asks("cabin_ask"))], []),
    "cabin_bye": ([("maelle", "cabin.thanks", GLAD), ("maelle", "cabin.after", {"line": {"once": True}})], []),
    # The great fire: why, the first time; from then on, what it still waits for.
    "beacon": ([("maelle", "beacon.high", _told("beacon_said", before=True)), ("me", "me.beacon", _told("beacon_said", before=True)),
                ("maelle", "beacon.much", _told("beacon_said", before=True)),
                ("maelle", "beacon.food", {"line": {"once": True, "to": "hub"}, "tag.Tag": {"tag": "beacon_said"}}),
                ("maelle", "beacon.stands", _while("has_beacon"), _asks("hub")), ("maelle", "beacon.ready", GLAD, _while("beacon_ready"), _asks("hub")),
                ("maelle", "beacon.look"), *[("maelle", f"beacon.no_{what}", _while(f"beacon_has_{what}", False)) for what in BEACON],
                ("maelle", "beacon.slowly", _asks("hub"))], []),
    # --- her cabin
    "cabin_two_here": ([("maelle", "maelle.here", SAYS, GLAD)], []),
    "cabin_two_nail": ([("maelle", "maelle.nail", SAYS), ("me", "me.nail", SAYS), ("maelle", "maelle.holds", SAYS)], []),
    "cabin_two": ([("maelle", "maelle.straight", GLAD), ("me", "me.fault"), ("maelle", "maelle.beside"),
                   ("maelle", "maelle.stays", GLAD)], []),
    "rainwater_done": ([("maelle", "maelle.rain", SAYS)], []),
    "dryer_done": ([("maelle", "maelle.gulls", SAYS)], []),
    "wreck_first": ([("maelle", "maelle.gold", SAYS)], []),
    # --- what she is asked to do. Asked again, she goes straight to the question.
    "tasks": ([*[(who, key, {"line": {"once": True}}, *more) for who, key, *more in (
        ("maelle", "tasks.idle"), ("me", "me.help"), ("maelle", "tasks.wondered", GLAD))], *_asked("maelle", "tasks")], [
        one for task, action in TASKS.items() for one in (
            [("ask.task_fish", "task_fish", {"choice": {"action": action}}, _while("has_dryer")), ("ask.fish_first", "no_rack", _while("has_dryer", False))]
            if task == "fish" else [(f"ask.task_{task}", f"task_{task}", {"choice": {"action": action}})])]),
    # Without a rack, a fish would not keep: she says so, and asks again.
    "no_rack": ([("maelle", "tasks.no_rack", _asks("tasks"))], []),
    **{f"task_{task}": ([("maelle", f"tasks.{task}")], []) for task in TASKS},
    **{f"back_{task}": _in_turn("maelle", [f"back.{task}_{i}" for i in (1, 2, 3)]) for task in ("wood", "pick", "fish")},
    "back_empty": ([("maelle", "back.empty", SAYS)], []),
    "back_full": ([("maelle", "back.full", SAYS)], []),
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
    "basile_house": ([("basile", "basile.one")], []),
    "basile_waves": ([("basile", "basile.waves")], []),
}

# action of the story: the thought it wakes, once
THOUGHTS = {
    **sea.ON_THE_WAY,
    "wakes": "think_wake", "got_stone": "think_axe", "axe_made": "think_fire", "first_fire": "think_lit", "rod_made": "think_fish",
    "escaped": "think_escaped", "well_fed": "think_meal", "salty": "think_water",
    "got_book": "think_notebook", "plans_shelter": "think_palace", "shelter_built": "think_shelter", "cabin_placed": "think_cabin", "cabin_built": "think_walls",
    "evening_nears": "think_dusk", "night_comes": "think_night",        # there is no clock on the screen
    "sees_sign": "think_sign", "boat_built": "think_sail", "boarded": "think_raft",
    "home_told": "think_settle", **{f"begin_{work}": f"think_{work}" for work in ("cabin_two", "dryer", "tasks")},
    "rope_made": "think_rainwater",         # with a rope, the rain can be gathered
    "she_thanked": "think_beacon", "beacon_placed": "think_week", "welcomed": "think_house", "age_ends": "think_end",
    "first_shell": "think_shell", 
    "spring_seen": "think_spring", "sips_barrel": "think_rain_sip",
    "wades": "think_pool",                  # both feet in the pool of the spring
    "bites_nut": "think_nut",               # the first whole coconut one tries to eat
    "found_bowl": "think_bowl_two", "found_letter": "think_letter",     # what the wreck gives, beside its planks
    "keel_reached": "think_keel",           # all that could be taken off the wreck is off
    "first_drops": "think_drops",           # the storm: it rains for the first time,
    "fire_sinks": "think_storm", "fire_saved": "think_held", "fire_dies": "think_out",    # and on the fire
    "summit_reached": "think_summit",
    "first_dried": "think_dried",
    "task_begun": "think_helped", "task_done": "think_pile",
    "beacon_has_food_on": "think_stored",   # a week of meals put by
    "raft_answers": "think_answer", "raft_lands": "think_basile",         # the great fire burns, a light answers
    "first_wall": "think_wall",
    "tool_broke": "think_broken",           # the first tool that wears out
    "torn_down": "think_torn",              # the first thing one built that is taken down
}
# action: what is said while the hands are busy, once
CHATTER = {
    **sea.CHATTER, "load_1": "wreck_first", "cabin_two_placed": "cabin_two_here", "cabin_two_half": "cabin_two_nail",
    "rain_for_two": "rainwater_done", "dryer_built": "dryer_done", "week_half": "week_half",
    "beacon_built": "beacon_high", "lights_beacon": "beacon_back",
    "three_wake": "snores", "house_placed": "house_sixty", "house_half": "house_half",
}
# action: what she says as she puts down what she brings, each time
RETURNS = {"brings_wood": "back_wood", "brings_pick": "back_pick", "brings_fish": "back_fish", "brings_nothing": "back_empty",
           "brings_full": "back_full"}
# (the older tellings thought more, and at other moments)
TALKS = {name: talk for name, talk in TALKS.items() if not name.startswith("think_") or name in THOUGHTS.values()}
# action that opens a talk held face to face, the player still
MEETINGS = {**sea.MEETINGS, "small_talk": "hub", "talk_cabin_two": "cabin_two",
            "talk_basile": "basile", "house_built": "house"}
# who: their talks when one comes back, (talk, what it goes with: a work in hand, or None for always); the first that fits
# is said.
AGAIN = {
    "maelle": [("hub", None)],
    "basile": [("basile_house", "house"), ("basile_waves", None)],
}

# step: its lines, as in words_sea.py. Those with ON are flags of the story. "week" is no step: it details one line of
# "settle", for when the player is near the stores. "storm" is there while the fire has to be saved.
ON, AMOUNT, NUMBER = sea.ON, sea.AMOUNT, "rules.Number.value"
GOALS = {
    **sea.GOALS,
    "shells": [("shell", "shell", AMOUNT, 3), ("eat", "eaten_shells", NUMBER, 3)],
    "water": [("spring", "spring_found", ON, 1), ("rain", "has_rainwater", ON, 1)],
    "boat": [("plank", "boat_planks", NUMBER, 12), ("rope", "rope", AMOUNT, 1), ("mend", "wreck_boat", "build3d.Site.stage", 3)],
    "settle": [("salvage", "wreck_down", ON, 1), ("cabin_two", "has_cabin_two", ON, 1), ("rainwater", "has_rainwater", ON, 1),
               ("dryer", "has_dryer", ON, 1), ("week", "has_week", ON, 1), ("tasks", "task_back", ON, 1)],
    "week": [("dried", "dried", AMOUNT, 10), ("coconut", "coconut", AMOUNT, 8), ("wood", "wood", AMOUNT, 14)],
    "storm": [("logs", "storm_logs", NUMBER, 2)],
    "beacon": [("beacon_place", "has_beacon", ON, 1), ("beacon_light",)],
    "basile": [("talk",)],
}
# What a line of GOALS counts for something that is made, by kind (what the notebook makes says it itself: book.COSTS).
RECIPES = {"fire": {"wood": 2}, "boat": {"plank": 12, "rope": 1}}
PLANS = ("shelter", "cabin", "rainwater", "dryer", "beacon", "house")     # the pages of the notebook

_WORDS = {
    # --- the first day
    "think.dusk.1": ("Le soleil baisse. Le sable est déjà froid.",
                     "The sun is going down. The sand is cold already."),
    "think.shell.1": ("Il était fermé. J'ai insisté poliment, avec une pierre.",
                      "It was closed. I insisted politely, with a stone."),
    "think.shelter.2": ("Page un : un palais. Non. Des palmes sur des bâtons.", "Page one: a palace. No. Palm leaves on sticks."),
    "think.camp.1": ("Un toit, et aucun mur. J'entendrai venir les crabes.", "A roof, and no walls. I shall hear the crabs coming."),
    "think.cabin.3": ("Page deux : une cabane. J'ai barré « palais ».", "Page two: a cabin. I crossed out 'palace'."),
    # --- water
    "think.water.1": ("Toute cette eau, et rien à boire. La colline est bien verte, elle.",
                      "All that water, and nothing to drink. That hill is very green, though."),
    "think.spring.1": ("Une source ! J'ai failli pleurer. Quel gâchis d'eau ce serait.",
                       "A spring! I nearly cried. What a waste of water that would be."),
    "think.pool.1": ("De l'eau jusqu'aux mollets. C'est aussi celle que je bois. Bon.",
                     "Water up to my calves. It is also what I drink. Right."),
    # --- the first coconut
    "think.nut.1": ("Ça clapote, là-dedans. Il faudrait lui ouvrir l'esprit.",
                    "Something sloshes in there. It could do with an open mind."),
    # --- both feet on the sand
    "home.cabin": ("Il me faut absolument une cabane. J'ai encore la mer dans les os.",
                   "I absolutely need a cabin. I still have the sea in my bones."),
    "home.ship": ("Servez-vous de mon bateau, l'épave, là-bas. Démontez-le sans remords.",
                  "Use my ship, the wreck over there. Take it apart without regrets."),
    "me.sad": ("Ça ne vous fait pas de peine ?", "Does it not make you sad?"),
    "home.second": ("Un peu. Mais une deuxième vie, tous les bateaux n'y ont pas droit.",
                    "A little. But not every ship is given a second life."),
    # --- what she can be asked
    "hub.ask": ("Demandez-moi tout ce que vous voulez. J'aime bien qu'on me parle.", "Ask me anything. I like being talked to."),
    "hub.more": ("Je vous écoute.", "I am listening."),
    "hub.bye": ("Alors, bonjour quand même. Ça me fait plaisir.", "Then hello all the same. I am glad you came."),
    "ask.cabin": ("Comment bâtir votre cabane ?", "How do I build your cabin?"),
    "ask.beacon": ("Et ce grand feu ?", "What about that great fire?"),
    "ask.help": ("Vous me donnez un coup de main ?", "Will you lend me a hand?"),
    "ask.nothing": ("Rien. Je passais.", "Nothing. I was passing by."),
    "cabin.ask": ("Je suis du métier. Demandez-moi comment faire, si vous voulez.", "It is my trade. Ask me how it is done, if you like."),
    "cabin.more": ("Autre chose, pour la cabane ?", "Anything else, about the cabin?"),
    "ask.planks": ("Où trouver assez de planches ?", "Where do I find enough planks?"),
    "ask.rope": ("Et la corde ?", "And the rope?"),
    "ask.tools": ("Avec quels outils ?", "With what tools?"),
    "ask.enough": ("Je crois que j'ai compris.", "I think I have got it."),
    "cabin.wreck": ("Mon bateau en est plein. Frappez à la hachette, entre les clous.",
                    "My ship is full of them. Strike with the hatchet, between the nails."),
    "cabin.keel": ("Laissez-moi juste la quille. C'est bête, mais j'y tiens.",
                   "Just leave me the keel. It is silly, but I am fond of it."),
    "cabin.bench": ("Sinon, un établi et une scie : un rondin, trois planches, et de la sciure.",
                    "Or a workbench and a saw: one log, three planks, and some sawdust."),
    "cabin.rope": ("Des feuilles de palmier, bien tressées. Mes nœuds tiennent, c'est promis.",
                   "Palm leaves, tightly braided. My knots hold, I promise."),
    "cabin.tools": ("La hachette pour le bois, le maillet pour bâtir. Et vos deux mains.",
                    "The hatchet for wood, the mallet for building. And your two hands."),
    "cabin.site": ("Apportez tout en plusieurs fois. Personne ne porte une cabane d'un coup.",
                   "Lay it all down there, bit by bit. Nobody carries a cabin in one go."),
    "cabin.thanks": ("Merci. Je n'ose pas vous dire à quel point.", "Thank you. I dare not tell you how much."),
    "cabin.after": ("Et après, si vous voulez bien, on parlera d'un grand feu.",
                    "And afterwards, if you like, we will talk about a great fire."),
    "beacon.high": ("Le vôtre m'a sauvée. Un feu dix fois plus grand ferait venir du secours.",
                    "Yours saved me. A fire ten times bigger would bring help."),
    "me.beacon": ("Dix fois ? J'ai déjà mis une heure pour le petit.", "Ten times? The small one took me an hour."),
    "beacon.much": ("Il faut beaucoup de rondins, des pierres pour le caler, et de la corde.",
                    "It takes a lot of logs, stones to prop it up, and some rope."),
    "beacon.food": ("Et de quoi manger une semaine, en réserve. Le secours, ça se fait attendre.",
                    "And a week of food, put by. Help takes its time."),
    "beacon.look": ("Je suis allée voir ce que nous avons.", "I went to see what we have."),
    "beacon.no_wood": ("Il manque des rondins. Beaucoup. Pardon pour les palmiers.", "We are short of logs. Very short. I am sorry for the palms."),
    "beacon.no_stone": ("Il n'y a pas assez de pierres pour qu'il tienne debout.", "There are not enough stones to keep it standing."),
    "beacon.no_rope": ("De la corde, aussi. J'en tresse dans ma tête.", "Rope, too. I am braiding some in my head."),
    "beacon.no_food": ("Et nous n'avons pas une semaine de repas devant nous.", "And we do not have a week of meals ahead of us."),
    "beacon.slowly": ("On y arrivera. Tout le reste, vous l'avez bien fait.", "We will get there. You managed all the rest."),
    "beacon.ready": ("Tout est là. J'ai recompté deux fois, tellement j'y croyais peu !",
                     "It is all here. I counted twice, I could hardly believe it!"),
    "beacon.stands": ("Il est debout, et il est immense. Il n'attend plus qu'une flamme.",
                      "It stands, and it is huge. All it is waiting for is a flame."),
    # --- settling in
    "think.settle.1": ("Nous voilà deux, avec un seul bol.",
                       "There are two of us now, and one bowl."),
    "think.settle.2": ("Quelqu'un à qui dire bonjour, le matin. Je vais devoir m'entraîner.",
                       "Someone to say good morning to. I will have to practise."),
    # --- the wreck
    "think.bowl_two.1": ("Un deuxième bol ! La vaisselle est au complet.", "A second bowl! The set is complete."),
    "think.letter.1": ("Une lettre, toute délavée. Disons qu'elle disait bonjour.",
                       "A letter, all washed out. Let us say it said hello."),
    "think.keel.1": ("Il ne reste que la quille. On dirait qu'elle dort.",
                     "Only the keel is left. It looks as if it were asleep."),
    "maelle.gold": ("Gardez les clous, je les redresserai. J'aime m'occuper les mains.",
                    "Keep the nails, I will straighten them. I like to keep busy."),
    # --- her cabin
    "think.cabin_two.1": ("D'un bateau, faire une cabane. La mer n'avait pas prévu ça.",
                          "A cabin out of a ship. The sea did not plan for that."),
    "think.cabin_two.2": ("Bâtir avec une charpentière. Mes clous ont le trac.",
                          "Building with a shipwright. My nails have stage fright."),
    "maelle.here": ("Ici ? Avec la vue sur la mer ? Vous me gâtez.", "Here? With a view of the sea? You are spoiling me."),
    "maelle.nail": ("Attendez, je tiens la planche. Attention à vos doigts.",
                    "Wait, I will hold the plank. Mind your fingers."),
    "me.nail": ("Ils ont déjà bâti une cabane. Ils se méfient.", "They have built a cabin already. They are wary."),
    "maelle.holds": ("Et sans aucune aide ! Moi, mon premier bateau a coulé.",
                     "And with no help at all! My own first boat sank."),
    "maelle.straight": ("C'est pour moi, tout ça ?", "Is all this for me?"),
    "me.fault": ("Quatre murs et une porte. Elle ferme, j'ai vérifié.", "Four walls and a door. It shuts, I checked."),
    "maelle.beside": ("Ce soir, je dors au sec. Je vais peut-être ronfler, je vous préviens.",
                      "Tonight I sleep in the dry. I may snore, be warned."),
    "maelle.stays": ("Merci. Vraiment. On n'avait jamais rien bâti pour moi.",
                     "Thank you. Truly. Nobody had ever built anything for me."),
    # --- the rain
    "think.rainwater.1": ("De l'eau, le ciel en jette par-dessus bord. Et moi, je m'abrite.",
                          "The sky throws water overboard. And I run for cover."),
    "think.rainwater.2": ("Avec quelques feuilles et de la corde, on pourrait s'entendre.",
                          "With some leaves and rope, we could come to terms."),
    "think.rain_sip.1": ("Fraîche, avec un goût de feuille. Cueillie du matin.", "Cool, with a hint of leaf. Freshly picked."),
    "think.rain_sip.2": ("Mon ventre ne dit rien. C'est son plus beau compliment.",
                         "My stomach says nothing. That is its finest compliment."),
    "think.drops.1": ("Il pleut. C'est la première fois que j'applaudis.", "It is raining. I have never clapped for that before."),
    "think.storm.1": ("Le feu baisse. La nuit devient très grande, autour.",
                      "The fire is sinking. The night grows very large around it."),
    "think.out.1": ("Plus de feu. La pluie, elle, est restée.", "No more fire. The rain, on the other hand, has stayed."),
    "think.held.1": ("Il a tenu. Moi aussi, à peu près.", "It held. So did I, more or less."),
    "maelle.rain": ("De l'eau qui vient toute seule ! Quelle bonne idée vous avez eue.",
                    "Water that comes by itself! What a good idea you had."),
    "maelle.rain_sip": ("J'ai goûté votre eau de pluie. Après la mer, c'est un festin.",
                        "I tried your rainwater. After the sea, it is a feast."),
    # --- the dried fish
    "think.dryer.1": ("Un poisson se mange le jour même, ou se regrette le lendemain.",
                      "Fish is eaten the same day, or regretted the next."),
    "think.dryer.2": ("Du vent, du soleil, une corde à linge. Pour poissons.", "Wind, sun, a washing line. For fish."),
    "think.dried.1": ("Dur comme une semelle. Donc, il se garde.", "Tough as a boot. Therefore, it keeps."),
    "maelle.gulls": ("Bravo ! Je surveille les mouettes. Elles me connaissent, maintenant.",
                     "Well done! I will watch the gulls. They know me by now."),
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
    "ask.task_fish": ("Du poisson.", "Fish."), "ask.fish_first": ("Du poisson.", "Fish."),
    "ask.task_rest": ("Rien. Reposez-vous.", "Nothing. Have a rest."),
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
    "tasks.no_rack": ("J'irais bien. Mais sans séchoir, il ne tiendrait pas jusqu'à demain.",
                      "I would gladly go. But without a rack, it would not keep until tomorrow."),
    "maelle.rack_waits": ("Le séchoir est plein. Dès qu'il y a une place, j'y retourne.",
                          "The rack is full. As soon as there is room, I will go back."),
    "back.full": ("Le séchoir affiche complet. J'ai prévenu les suivants.", "The rack is fully booked. I told the next ones."),
    "back.empty": ("Rien, cette fois. Je suis désolée. J'y retournerai.",
                   "Nothing, this time. I am sorry. I will try again."),
    # --- a week of stores
    "think.week.1": ("Sept jours de repas d'avance. Ensuite, on respire.",
                     "Seven days of meals ahead. Then we can breathe."),
    "think.week.2": ("Compter, c'est moins drôle que pêcher. Mais on dort mieux.",
                     "Counting is less fun than fishing. But one sleeps better."),
    "think.stored.1": ("Une semaine d'avance. Je n'ai jamais été si riche.", "A week ahead. I have never been so rich."),
    "maelle.counts": ("Déjà la moitié ! Vous devriez vous asseoir un moment.",
                      "Half way already! You should sit down for a while."),
    # --- the great fire
    "think.beacon.1": ("Des gens dérivent encore, là-bas. Ils cherchent une lumière.",
                       "There are still people adrift out there. They are looking for a light."),
    "maelle.brows": ("Reculez, s'il vous plaît ! Je tiens à vous.", "Step back, please! I would like to keep you."),
    "think.answer.1": words._WORDS["think.end.1"], "think.answer.2": words._WORDS["think.end.2"],
    # --- Basile
    "basile.count": ("Un feu, deux cabanes, deux personnes. Je compte juste ?",
                     "One fire, two cabins, two people. Do I count right?"),
    "maelle.snore": ("Basile, est-ce que je ronfle ?", "Basile, do I snore?"),
    "basile.snore": ("Régulièrement.", "Regularly."),
    "basile.waves": ("Je compte les vagues. Il en manque une.", "I am counting the waves. There is one missing."),
    # --- the house of stone
    "think.house.1": ("Le vent entre chez moi sans frapper.",
                      "The wind walks in without knocking."),
    "think.house.2": ("Des murs en pierre. Il faudra juste soulever l'île.", "Stone walls. We only have to lift the island."),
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
    "goal.water.spring": ("Trouver la source, sur la colline", "Find the spring, up the hill"),
    "goal.water.rain": ("Recueillir la pluie", "Collect the rain"),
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
    "goal.week.wood": ("Bois : {value} / 14", "Wood: {value} / 14"),
    # --- what the hands can do
    "do.eat_shell": ("Ouvrir un coquillage et le manger", "Open a shellfish and eat it"),
    "do.shell": ("Ramasser le coquillage", "Pick up the shellfish"),
    "do.take_coconut": ("Ramasser la noix de coco", "Pick up the coconut"),
    "do.drink": ("Boire", "Drink"),
    "do.hang": ("Suspendre un poisson", "Hang up a fish"),
    "do.unhook": ("Décrocher le poisson séché", "Take down the dried fish"),
    "do.enter": ("Entrer dans la maison", "Go into the house"),
    "gain.shell": ("+{value}  Coquillage", "+{value}  Shellfish"),
    "gain.coconut": ("+{value}  Noix de coco", "+{value}  Coconut"),
    "gain.dried": ("+{value}  Poisson séché", "+{value}  Dried fish"),
    # --- what just happened
    "hud.lacks": ("Il manque", "Still missing"),
    "say.fish_ready": ("C'est cuit, et presque pas brûlé.", "It is done, and hardly burnt."),
    "say.too_big": ("Trop gros pour cette hachette. Un plus jeune fera l'affaire.", "Too big for this hatchet. A younger one will do."),
    "say.no_week": ("Pas sans une semaine de repas dans la réserve. Le secours prend son temps.",
                    "Not without a week of meals in the stores. Help takes its time."),
    "plan.fire.words": ("Quelques bâtons, et beaucoup de frottement.", "A few sticks, and a lot of rubbing."),
    "goal.fish": ("Un repas chaud", "A hot meal"),
    "goal.fish.fish": ("Poissons, à pêcher dans la mer : {value} / 2", "Fish, to catch in the sea: {value} / 2"),
    "goal.fish.cook": ("Les griller sur le feu : {value} / 2", "Grill them on the fire: {value} / 2"),
    "goal.water.wood": ("Bois pour le feu : {value} / 1", "Wood for the fire: {value} / 1"),
    "do.lift": ("Examiner le rocher", "Examine the rock"),
    "say.too_thin": ("Rien que des feuilles. Il en faut un avec un tronc.", "Nothing but leaves. I need one with a trunk."),
    "say.big_rock": ("Trop lourd pour moi. Une plus petite fera l'affaire.", "Too heavy for me. A smaller one will do."),
    "say.shells": ("De quoi tenir jusqu'à midi", "Enough to last until noon"),
    "say.hull_1": ("Le fond est refait. Il y avait surtout du vide.", "The bottom is whole. It was mostly a hole."),
    "say.hull_2": ("Plus un trou. L'eau va être déçue.", "Not a hole left. The water will be disappointed."),
    "say.cracked": ("Fendu, mais trop lourd. En morceaux, il fera de belles pierres.",
                    "Cracked, but too heavy. In pieces, it will make fine stones."),
    "say.salty": ("Salée. Évidemment.", "Salty. Of course."),
    "say.quenched": ("Ça fait du bien.", "That feels good."), 
    "say.no_wood": ("Il me faut un bâton. Le feu n'accepte pas les promesses.",
                    "I need a stick. The fire does not take promises."),
    "say.lacking": ("Je n'en ai plus sur moi.", "I have none left on me."),
    "say.nothing_left": ("Il me manque de quoi bâtir.", "I am short of something to build with."),
    "say.wreck_solid": ("Cette coque est trop solide. Les planches tombées suffiront.",
                        "This hull is too solid. The fallen planks will do."),
    "say.keel": ("La quille reste.", "The keel stays."),
    "say.shelter_built": ("L'abri est prêt", "The shelter is ready"), "say.storm": ("Un orage arrive.", "A storm is coming."),
    "say.rainwater_built": ("Le récupérateur de pluie est prêt", "The rain collector is ready"),
    "say.dryer_built": ("Le séchoir est prêt", "The drying rack is ready"),
    "say.dryer_full": ("Le séchoir est plein.", "The drying rack is full."),
    "say.task_given": ("Maëlle est au travail", "Maëlle is at work"),
    "say.house_built": ("La maison est debout", "The house stands"),
    # --- what one carries, and what is put by
    "do.stick": ("Ramasser un bâton", "Pick up a stick"), "gain.stick": ("+{value}  Bâton", "+{value}  Stick"),
    "do.deposit": ("Déposer ce que je porte", "Put down what I carry"), "do.withdraw": ("Prendre dans le stock", "Take from the store"),
    "say.too_much": ("Je porte déjà trop. Mes bras ont voté, et c'est non.", "I am carrying too much already. My arms voted, and it is no."),
    "say.not_kept": ("Ce ne sont pas des aliments qui sont stockables sur le long terme.", "This is not food that can be stored for the long term."),
    "say.no_store": ("Nulle part où ranger. Il faudrait d'abord un toit.", "Nowhere to put things. That would take a roof."),
    "say.stores_moved": ("Les réserves ont déménagé. Elles préfèrent le nouveau toit.",
                         "The stores have moved. They like the new roof better."),
    "say.stores_back": ("Les réserves ont changé de toit. Elles ne m'en veulent pas trop.",
                        "The stores are under another roof. They bear me no great grudge."),
    "make.backpack": ("Sac à dos", "Backpack"),
    "make.backpack.line": ("Des cordes nouées autour du vide. C'est tout le principe.", "Ropes tied around nothing. That is the whole idea."),
    "say.backpack_made": ("Un sac à dos. Enfin de la place pour mes mauvaises idées.",
                          "A backpack. Room for my bad ideas, at last."),
    "say.one_backpack": ("Un seul dos, un seul sac.", "One back, one pack."),
    # --- drinking and eating
    "do.gourd": ("Remplir la gourde", "Fill the gourd"),
    "say.raw_water": ("Bien fraîche. Mon ventre, lui, se méfie.", "Nice and cool. My stomach has its doubts."),
    "say.raw_again": ("Je connais cette eau. Mon ventre aussi.", "I know this water. So does my stomach."),
    "say.gourd_raw": ("La gourde est pleine d'eau de source. Mon ventre a tout vu.", "The gourd is full of spring water. My stomach saw it all."),
    "say.gourd_safe": ("La gourde est pleine d'eau saine. Mon ventre approuve.", "The gourd is full of safe water. My stomach approves."),
    "say.gourd_empty": ("La gourde est vide. J'ai vérifié en la secouant.", "The gourd is empty. I shook it to make sure."),
    "do.grill": ("Mettre à la broche", "Put it on the spit"), "do.cook": ("Poser au bord du feu", "Put it by the fire"),
    "do.take_cooked": ("Reprendre, c'est cuit", "Take it back, it is done"),
    "say.no_spit": ("Le poisson et le feu se regardent. Il manque une broche entre eux.",
                    "The fish and the fire look at each other. A spit is missing in between."),
    "say.nut_whole": ("Entière, elle ne se mange pas. Mes dents sont formelles.", "Whole, it is not food. My teeth are quite clear on that."),
    "say.nut_open": ("Ouverte d'un coup. Au fond, c'était une tendre.", "Open in one blow. Deep down, it was a softie."),
    "do.take_open_nut": ("Ramasser la noix ouverte", "Pick up the open coconut"),
    "do.lay_fish_bare": ("Tendre le poisson au feu", "Hold the fish out to the fire"),
    "gain.cooked": ("+{value}  Poisson grillé", "+{value}  Grilled fish"),
    "gain.shell_cooked": ("+{value}  Coquillage grillé", "+{value}  Grilled shellfish"),
    "say.not_hungry": ("Plus une miette. Mon ventre affiche complet.", "Not a crumb more. My stomach is fully booked."),
    "gain.open_nut": ("+{value}  Noix ouverte", "+{value}  Open coconut"),
    # --- the tools
    "say.axe_on_stone": ("La hachette rebondit. La pierre n'a rien senti.", "The hatchet bounces off. The stone felt nothing."),
    "say.pick_made": ("Pioche", "Pickaxe"), "say.saw_made": ("Scie", "Saw"), "say.gourd_made": ("Gourde", "Gourd"),
    "say.tool_worn": ("Il ne tiendra plus longtemps, cet outil.", "This tool will not last much longer."),
    "say.axe_broke": ("La hachette a cassé. Elle a bien travaillé.", "The hatchet broke. It worked well."),
    "say.pick_broke": ("La pioche a cassé. La pierre a gagné, cette fois.", "The pickaxe broke. The stone won, this time."),
    "say.mallet_broke": ("Le maillet a cassé. Il était convaincu.", "The mallet broke. It had been persuaded."),
    "say.saw_broke": ("La scie a cassé. Elle a perdu ses dents au travail.", "The saw broke. It lost its teeth on the job."),
    "say.rod_broke": ("La canne a cassé. Les poissons sont au courant.", "The rod broke. The fish have heard."),
    "think.broken.1": ("Rien ne dure, ici. À part le sable dans mes poches.", "Nothing lasts here. Except the sand in my pockets."),
    # --- the sites, and what is taken down
    "do.bring": ("Déposer sur le chantier", "Put it down on the site"),
    "do.undo": ("Tout reprendre", "Take it all back"),
    "hud.site": ("Le chantier attend", "The site is waiting for"),
    "say.site_ready": ("Tout est là. Il n'y a plus qu'à taper.", "It is all here. Now for the hammering."),
    "say.site_hungry": ("Le maillet tape dans le vide. Il manque des matériaux.", "The mallet hits thin air. Materials are missing."),
    "say.torn_down": ("Il n'en reste qu'un tas. J'en ai sauvé un peu.", "Only a heap is left. I saved some of it."),
    "think.torn.1": ("Une journée pour bâtir, deux minutes pour défaire. C'est injuste.",
                     "A day to build, two minutes to undo. It is not fair."),
    # --- the work of the age, on its own page of the notebook
    "aim.0": ("Le grand feu", "The great fire"),
    "aim.0.words": ("Assez haut pour qu'on le voie de l'horizon. Quelqu'un viendrait nous chercher.",
                    "Tall enough to be seen from the horizon. Someone would come for us."),
    "aim.0.food": ("De quoi manger une semaine, dans le stock", "A week of food, in the store"),
    "aim.kept": ("À avoir, pas à donner", "To have, not to give"),
    # --- the notebook: what is made at once (make), what is built (plan)
    "make.pick": ("Pioche", "Pickaxe"),
    "make.pick.line": ("La hachette, mais pour les gens têtus.", "A hatchet, for stubborn people."),
    "make.gourd": ("Gourde", "Gourd"),
    "make.gourd.line": ("Une noix de coco qui a trouvé sa vocation.", "A coconut that found its calling."),
    "make.rope": ("Corde", "Rope"),
    "make.rope.line": ("Des feuilles, tressées serré. Comme des cheveux, en plus calme.", "Leaves, tightly braided. Like hair, only calmer."),
    "make.saw": ("Scie", "Saw"),
    "make.saw.line": ("Des dents de pierre, et un solide appétit.", "Teeth of stone, and a healthy appetite."),
    "plan.bench": ("Établi", "Workbench"),
    "plan.bench.words": ("Une table qui aime les rondins, et les coups de scie.", "A table that likes logs, and the teeth of a saw."),
    "plan.spit": ("Broche", "Spit"),
    "plan.spit.words": ("Un feu qui monte en grade. Le poisson n'a plus d'excuse.", "A fire gets promoted. The fish has run out of excuses."),
    "say.spit_built": ("Le feu a sa broche", "The fire has its spit"),
    "why.fire": ("Il faut un feu en dessous.", "It needs a fire underneath."),
    "why.taken": ("Ce feu en a déjà une.", "This fire has one already."),
    "say.bench_built": ("L'établi est prêt", "The workbench is ready"),
    "do.lay_log": ("Poser un rondin", "Lay a log"), "do.saw": ("Scier", "Saw"), "do.takes_saw": ("Prendre la scie", "Take the saw"),
    "say.no_saw": ("Un établi, un rondin, et pas de scie. On se regarde.", "A workbench, a log, and no saw. We look at each other."),
    "say.no_log": ("Rien à scier. À part l'établi, et il m'en voudrait.", "Nothing to saw. Except the bench, and it would mind."),
    "say.sawn": ("Trois planches. Et de la sciure jusque dans les oreilles.", "Three planks. And sawdust all the way into my ears."),
    "plan.cabin": ("Cabane", "Cabin"),
    "plan.cabin.words": ("Quatre murs de planches, une porte, vue sur la mer.", "Four plank walls, a door, a view of the sea."),
    "plan.beacon": ("Grand feu", "Great fire"),
    "plan.beacon.words": ("Assez haut pour qu'on le voie de l'horizon.", "Tall enough to be seen from the horizon."),
    "plan.shelter": ("Abri de palmes", "Palm shelter"),
    "plan.shelter.words": ("Des bâtons debout, des palmes dessus. Les murs sont en option.", "Sticks standing, palm leaves on top. Walls are optional."),
    "plan.rainwater": ("Récupérateur de pluie", "Rain collector"),
    "plan.rainwater.words": ("Un toit à l'envers, et un peu de patience.", "A roof upside down, and a little patience."),
    "plan.dryer": ("Séchoir à poisson", "Drying rack"),
    "plan.dryer.words": ("Du vent, du soleil, et loin des lits.", "Wind, sun, and far from the beds."),
    "plan.house": ("Maison en pierre", "House of stone"),
    "plan.house.words": ("Pour longtemps.", "To last."),
}

_LANDS = ("basile.", "name.basile", "think.basile.", "ask.basile", "me.three", "me.about", "goal.basile", "do.talk_basile")
_BEFORE = ("home.fire", "me.fires")       # what she said on the sand in words_sea.py
_LATER = ("basile.works", "basile.season", "basile.thirteen")       # what he says in age 1 only
_SAID = {key for lines, answers in TALKS.values() for key in [line[1] for line in lines] + [answer[0] for answer in answers]}
# (what the older tellings thought, and that is thought no more, is left out)
KEPT = {key: pair for key, pair in {**sea.KEPT, **{key: pair for key, pair in age1._WORDS.items() if key.startswith(_LANDS) and key not in _LATER},
                                    **_WORDS}.items() if key not in _BEFORE and (not key.startswith("think.") or key in _SAID)}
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
    shown = ("goal", "do", "why", "gain", "say", "plan", "make", "aim", "title", "hud")
    found += [f"nobody says {key}" for key in _WORDS if key.split(".")[0] not in shown and key not in said]
    reached = set(opened.values()) | {talk for talks in AGAIN.values() for talk, _ in talks} | {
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
    found += [f"{step} has no goal" for step in STEPS if f"goal.{step}" not in KEPT]
    # Age 1 is added to the same game: nothing may be there twice but the landing of Basile, which it will lose.
    found += [f"{key} is in age 1 too" for key in _WORDS if key in age1._WORDS and key != "basile.count"]
    found += [f"the talk {talk} is in age 1 too" for talk in _OWN if talk in age1.TALKS]
    return found


_OWN = set(TALKS) - set(sea.TALKS) - set(_BASILE)

if __name__ == "__main__":
    wrong = problems()
    print("\n".join(wrong) or f"ok: {len(KEPT)} texts in 2 languages ({len(_WORDS)} here), {len(TALKS)} talks")
    sys.exit(bool(wrong))
