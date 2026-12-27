"""What age 0 of games/ilot says, in French and in English, and who says it: the thoughts of the castaway, the meeting
with Maelle, and every word on the screen. Only words and their order: nothing here knows the scene.

    python3 games/ilot/tools/words.py      checks them: the same keys in both languages, no line too long

    made += hud.thoughts() + hud.talk(advance="talk_on", closed="talked", ...)
    made += hud.speakers(words.SPEAKERS) + hud.lines(words.TALKS)
    made += [a dialogue.Start for each of words.THOUGHTS, on "thoughts"] + [one for the talk "maelle", on "talk"]

The castaway is whoever plays: no word says whether they are a man or a woman."""

import re
import sys

LONGEST = 78        # letters in one line that is said: what is read at a glance while walking

SPEAKERS = {"maelle": (255, 207, 154), "me": (191, 224, 234)}

ONCE = {"choice": {"once": True}}
# Her faces, by the names given to Hud(faces=FACES): models/portraits/maelle_<file>.png.
FACES = {"maelle": "neutre", "glad": "contente", "worried": "inquiete"}
GLAD, WORRIED = {"line": {"face": "glad"}}, {"line": {"face": "worried"}}
ASK = {"line": {"to": "maelle_ask"}}


def _thought(name, lines):
    return [(None, f"think.{name}.{number + 1}") for number in range(lines)], []


def _until(done):
    """For a line that says what to do: it is passed over once the toggle tagged done is on, for those who were
    faster than the words."""
    return {"dialogue.Condition": {"source": done, "field": "toggle.Toggle.on", "min": 0, "max": 0}}


def _asked(who, talk):
    """Who waits for a question: <talk>.ask the first time, then <talk>.more once an answer led back to it."""
    return [(who, f"{talk}.more", {"dialogue.Condition": {"source": f"{talk}_asked", "field": "dialogue.Line.times"}}),
            (who, f"{talk}.ask", {"line": {"once": True}, "tag.Tag": {"tag": f"{talk}_asked"}})]


# A thought of each step (think_<step>) as it begins, and some that wait for something to happen.
TALKS = {
    **{f"think_{name}": _thought(name, lines) for name, lines in (
        ("wake", 3), ("axe", 2), ("fish", 2), ("wood", 2), ("cabin", 2), ("night", 2),
        ("maelle", 2), ("boat", 2), ("beacon", 2), ("end", 2), ("coconut", 1), ("escaped", 1), ("wreck", 1))},
    "think_fire": ([(None, "think.fire.2", _until("fire_lit")), (None, "think.fire.1")], []),
    "think_rod": ([(None, "think.rod.1"), (None, "think.rod.2"), (None, "think.rod.3", _until("has_rope"))], []),
    # Every way through it ends with the plan for the day: the story goes on when the talk closes.
    "maelle": ([("maelle", "maelle.real", WORRIED), ("me", "me.sand"), ("maelle", "maelle.name", GLAD), ("maelle", "maelle.reef", WORRIED, ASK)],
               []),
    "maelle_ask": (_asked("maelle", "maelle"), [
        ("ask.trade", "maelle_trade", ONCE), ("ask.others", "maelle_others", ONCE), ("ask.boat", "maelle_plan")]),
    "maelle_trade": ([("maelle", "maelle.trade_1"), ("maelle", "maelle.trade_2", ASK)], []),
    "maelle_others": ([("maelle", "maelle.others_1", WORRIED), ("maelle", "maelle.others_2", ASK)], []),
    "maelle_plan": ([("maelle", "maelle.plan_1", GLAD), ("maelle", "maelle.plan_2"), ("me", "me.plan")], []),
    # What she answers when one comes back to her while the boat, then the beacon, are being made.
    "maelle_boat": ([("maelle", "maelle.boat")], []),
    "maelle_beacon": ([("maelle", "maelle.beacon", GLAD)], []),
}

# action of the story: the thought it wakes, once
THOUGHTS = {
    "wakes": "think_wake", **{f"begin_{step}": f"think_{step}" for step in (
        "axe", "fire", "rod", "fish", "wood", "cabin", "night", "maelle", "boat", "beacon", "end")},
    "got_coconut": "think_coconut", "escaped": "think_escaped",
}

# key: (French, English)
_WORDS = {
    # --- the castaway
    "think.wake.1": ("Aïe. Bon. Je respire.", "Ow. Right. I am breathing."),
    "think.wake.2": ("Pour une hachette, il me faut un bâton et deux pierres.",
                     "For a hatchet, I need a stick and two stones."),
    "think.wake.3": ("Le bateau, lui, a eu moins de chance que moi.", "The ship was less lucky than me."),
    "think.axe.1": ("Cette pierre plate ferait un bon établi.", "That flat stone would make a good workbench."),
    "think.axe.2": ("Je n'ai jamais taillé un caillou. Il n'a pas à le savoir.",
                    "I have never carved a stone. It does not need to know."),
    "think.fire.1": ("Elle est laide, cette hachette. Je l'aime déjà.", "What an ugly hatchet. I love it already."),
    "think.fire.2": ("J'ai froid. Pour un feu, il me faut deux morceaux de bois.",
                     "I am cold. For a fire, I need two pieces of wood."),
    "think.rod.1": ("Un feu. J'ai fait un feu. Il faut que je le dise à quelqu'un.",
                    "A fire. I made a fire. I have to tell someone."),
    "think.rod.2": ("À qui, c'est une autre question.", "Whom, that is another question."),
    "think.rod.3": ("Pour une canne : un bâton, et la corde échouée au bord de l'eau.",
                    "For a rod: a stick, and the rope washed up by the water."),
    "think.fish.1": ("Un bâton, une corde, beaucoup d'espoir.", "A stick, a rope, a lot of hope."),
    "think.fish.2": ("Je crois que c'est ça, la pêche.", "I believe that is what fishing is."),
    "think.wood.1": ("Le meilleur repas de l'île. Il y avait peu de concurrence.",
                     "The best meal on the island. There was little competition."),
    "think.wood.2": ("Un toit, maintenant : dix bois, quatre palmes, sur les jeunes palmiers.",
                     "Now, a roof: ten wood and four leaves, from the young palms."),
    "think.cabin.1": ("Le carnet du bord ! À peine mouillé.", "The ship's notebook! Hardly wet."),
    "think.cabin.2": ("Page un : un palais. Non. Une cabane.", "Page one: a palace. No. A cabin."),
    "think.night.1": ("Elle penche un peu. Je n'ose pas claquer la porte.",
                      "It leans a little. I dare not slam the door."),
    "think.night.2": ("La nuit vient. Si le feu tient, je tiens aussi.",
                      "Night is coming. If the fire holds, so do I."),
    "think.maelle.1": ("J'ai rêvé que quelqu'un appelait.", "I dreamt that someone was calling."),
    "think.maelle.2": ("Je ne rêve plus, et ça appelle encore.", "I am awake now, and they still are."),
    "think.boat.1": ("Quelqu'un. Il y a quelqu'un sur mon île.", "Someone. There is someone on my island."),
    "think.boat.2": ("Notre île. Il va falloir s'y faire.", "Our island. That will take some getting used to."),
    "think.beacon.1": ("Elle a de nouveau un fond. Personne ne respire.", "It has a bottom again. Nobody breathe."),
    "think.beacon.2": ("Et maintenant, le plus grand feu de ma vie.", "And now, the biggest fire of my life."),
    "think.end.1": ("Une lumière, là-bas. Elle répond.", "A light, out there. It answers."),
    "think.end.2": ("Il va nous falloir plus de poisson.", "We are going to need more fish."),
    "think.coconut.1": ("Mon premier voisin. Il avait la tête dure.", "My first neighbour. A hard-headed one."),
    "think.escaped.1": ("Il était énorme. Personne ne dira le contraire.", "It was huge. Nobody can say otherwise."),
    "think.wreck.1": ("Salut, vieux. Je viens pour les planches.", "Hello, old friend. I am here for the planks."),
    # --- the meeting
    "name.maelle": ("Maëlle", "Maëlle"), "name.me": ("Moi", "Me"),
    "maelle.real": ("Vous existez ! Dites-moi que je ne rêve pas.", "You are real! Tell me I am not dreaming."),
    "me.sand": ("J'ai du sable dans les deux oreilles.", "I have sand in both ears."),
    "maelle.name": ("Alors, c'est bien vrai. Moi, c'est Maëlle.", "So it is true. I am Maëlle."),
    "maelle.reef": ("Votre feu m'a guidée toute la nuit. Ma barque, elle, a trouvé le récif.",
                    "Your fire guided me all night. My boat found the reef."),
    "ask.trade": ("Vous faites quoi, dans la vie ?", "What do you do for a living?"),
    "ask.others": ("Il y en a d'autres ?", "Are there others?"),
    "ask.boat": ("On la répare, cette barque ?", "Shall we mend that boat?"),
    "maelle.ask": ("Demandez-moi tout. J'ai le temps, grâce à vous.", "Ask me anything. I have time, thanks to you."),
    "maelle.more": ("Autre chose ?", "Anything else?"),
    "maelle.trade_1": ("Charpentière de marine. Votre épave, c'est moi qui l'ai construite.",
                       "Shipwright. I built that wreck of yours."),
    "maelle.trade_2": ("Elle flottait très bien, avant les rochers.", "She floated very well, before the rocks."),
    "maelle.others_1": ("J'ai entendu des voix, au large.", "I heard voices, out at sea."),
    "maelle.others_2": ("Elles cherchaient une lumière. Il n'y avait que la vôtre.",
                        "They were looking for a light. There was only yours."),
    "maelle.plan_1": ("Avec joie. Trouvez les planches, je m'occupe du reste.",
                      "Gladly. You find the planks, I will see to the rest."),
    "maelle.plan_2": ("Et ce soir, un feu qu'on verra jusqu'à l'horizon.",
                      "And tonight, a fire they will see from the horizon."),
    "me.plan": ("Les feux, je sais faire. Depuis hier.", "Fires, I can do. Since yesterday."),
    "maelle.boat": ("Six planches et de la corde. Prenez votre temps, je prépare la coque.",
                    "Six planks and some rope. Take your time, I will get the hull ready."),
    "maelle.beacon": ("Plus haut ! Encore ! Oh, qu'il est beau.", "Higher! Higher! Oh, how beautiful."),
    # --- titles
    "title.game": ("ÎLOT", "ÎLOT"), "title.age": ("Âge 0 : le naufrage", "Age 0: the shipwreck"),
    "title.end": ("Chef de famille", "Head of the family"),
    "title.end.words": ("Quelqu'un a vu le feu. L'île n'est plus déserte.",
                        "Someone saw the fire. The island is deserted no more."),
    # --- what there is to do
    "goal.wake": ("Pour une hachette et un feu", "For a hatchet and a fire"),
    "goal.wake.wood": ("Bois flotté, sur la plage : {value} / 3", "Driftwood, on the beach: {value} / 3"),
    "goal.wake.stone": ("Pierres, sur la plage : {value} / 2", "Stones, on the beach: {value} / 2"),
    "goal.axe": ("Une hachette", "A hatchet"),
    "goal.axe.knap": ("La tailler sur la pierre plate", "Carve it on the flat stone"),
    "goal.fire": ("Un feu de camp", "A campfire"),
    "goal.fire.logs": ("Bois dans le foyer : {value} / 2", "Wood on the hearth: {value} / 2"),
    "goal.fire.spark": ("Frotter vite les bâtons", "Rub the sticks, fast"),
    "goal.rod": ("Une canne à pêche", "A fishing rod"),
    "goal.rod.rope": ("Corde, au bord de l'eau : {value} / 1", "Rope, by the water: {value} / 1"),
    "goal.rod.tie": ("La nouer sur la pierre plate", "Tie it on the flat stone"),
    "goal.fish": ("Manger", "Eat"),
    "goal.fish.fish": ("Poissons : {value} / 2", "Fish: {value} / 2"),
    "goal.fish.eat": ("Griller, puis manger", "Grill, then eat"),
    "goal.wood": ("Pour bâtir une cabane", "To build a cabin"),
    "goal.wood.cabin_wood": ("Bois des jeunes palmiers : {value} / 10", "Wood from the young palms: {value} / 10"),
    "goal.wood.leaf": ("Palmes des jeunes palmiers : {value} / 4", "Leaves from the young palms: {value} / 4"),
    "goal.cabin": ("Un toit avant la nuit", "A roof before night"),
    "goal.cabin.place": ("Choisir l'endroit dans le carnet", "Choose the place, with the notebook"),
    "goal.cabin.build": ("Apporter le bois, puis frapper", "Bring the wood, then hammer"),
    "goal.night": ("La première nuit", "The first night"),
    "goal.night.night_logs": ("Nourrir le feu : {value} / 2", "Feed the fire: {value} / 2"),
    "goal.night.sleep": ("Dormir dans la cabane", "Sleep in the cabin"),
    "goal.maelle": ("Quelqu'un sur la plage", "Someone on the beach"),
    "goal.maelle.talk": ("Aller lui parler", "Go and talk to them"),
    "goal.boat": ("La barque de Maëlle", "Maëlle's boat"),
    "goal.boat.plank": ("Planches de l'épave : {value} / 6", "Planks from the wreck: {value} / 6"),
    "goal.boat.rope": ("Corde, près de l'épave : {value} / 1", "Rope, near the wreck: {value} / 1"),
    "goal.boat.mend": ("Réparer la coque sur la plage", "Mend the hull on the beach"),
    "goal.beacon": ("Le grand feu", "The great fire"),
    "goal.beacon.beacon_wood": ("Bois : {value} / 8", "Wood: {value} / 8"),
    "goal.beacon.beacon_place": ("Le dresser sur la plage", "Raise it on the beach"),
    "goal.beacon.beacon_light": ("L'allumer à la nuit tombée", "Light it at nightfall"),
    # --- what the hands can do
    "do.wood": ("Ramasser du bois flotté", "Pick up driftwood"), "do.stone": ("Ramasser des pierres", "Pick up stones"),
    "do.coconut": ("Boire l'eau de coco", "Drink the coconut"), "do.rope": ("Prendre la corde", "Take the rope"),
    "do.knap": ("Tailler la hachette", "Carve the hatchet"), "do.tie": ("Nouer la canne à pêche", "Tie the fishing rod"),
    "do.feed": ("Mettre du bois au feu", "Put wood on the fire"),
    "do.rub": ("Frotter les bâtons, vite !", "Rub the sticks, fast!"),
    "do.grill": ("Griller le poisson", "Grill the fish"), "do.eat": ("Manger", "Eat"), "do.eats": ("Manger", "Eat"),
    "do.sleep": ("Dormir jusqu'à l'aube", "Sleep until dawn"), "do.talk": ("Parler à l'inconnue", "Talk to the stranger"),
    "do.talk_maelle": ("Parler à Maëlle", "Talk to Maëlle"), "do.light": ("Allumer le grand feu", "Light the great fire"),
    "gain.wood": ("+{value}  Bois", "+{value}  Wood"), "gain.stone": ("+{value}  Pierre", "+{value}  Stone"),
    "gain.leaf": ("+{value}  Palmes", "+{value}  Palm leaves"), "gain.fish": ("+{value}  Poisson", "+{value}  Fish"),
    "gain.plank": ("+{value}  Planches", "+{value}  Planks"), "gain.rope": ("+{value}  Corde", "+{value}  Rope"),
    # --- what just happened
    "say.bite": ("Ça mord !", "A bite!"), "say.tough": ("Trop gros pour cette hachette. Un plus jeune fera l'affaire.",
                                                        "Too big for this hatchet. A younger one will do."),
    "say.lacking": ("Il n'y en a plus.", "None left."),
    "say.nothing_left": ("Il manque de quoi bâtir.", "Not enough to build with."),
    "say.snapped": ("Le fil a cassé.", "The line snapped."), "say.escaped": ("Il s'est échappé.", "It got away."),
    "say.scared": ("Trop tôt…", "Too soon…"), "say.dry": ("Il faut viser l'eau.", "Aim at the water."),
    "say.coconut": ("Fraîche et sucrée.", "Cool and sweet."), "say.axe_made": ("Hachette de pierre", "Stone hatchet"),
    "say.rod_made": ("Canne à pêche", "Fishing rod"), "say.lit": ("Le feu a pris", "The fire has caught"),
    "say.built": ("La cabane est debout", "The cabin stands"), "say.fed_up": ("Ça va mieux.", "That is better."),
    "say.boat_built": ("La barque est réparée", "The boat is mended"),
    "hud.missing": ("Il manque encore : {value}", "Still missing: {value}"),
    "hud.strike": ("Frapper pour assembler", "Strike to put it together"),
    "why.ground": ("Pas de sol ici.", "No ground here."), "why.uneven": ("Trop en pente.", "Too steep."),
    "why.room": ("Il y a quelque chose ici.", "Something is in the way."),
    "why.neighbour": ("Trop près d'un autre bâtiment.", "Too close to another building."),
    "why.near": ("Trop loin.", "Too far."), "why.left": ("Déjà bâti.", "Already built."),
    # --- the notebook, and the fish
    "plan.cabin": ("Cabane", "Cabin"),
    "plan.cabin.words": ("Quatre murs, une porte, vue sur la mer.", "Four walls, a door, a view of the sea."),
    "plan.beacon": ("Grand feu", "Great fire"),
    "plan.beacon.words": ("Assez haut pour qu'on le voie du large.", "Tall enough to be seen from the open sea."),
    "fish.sardine": ("Sardine, {value} g", "Sardine, {value} g"),
    "fish.dorade": ("Dorade, {value} g", "Sea bream, {value} g"),
    "fish.rouget": ("Rouget, {value} g", "Red mullet, {value} g"),
    "fish.maquereau": ("Maquereau, {value} g", "Mackerel, {value} g"), "fish.bar": ("Bar, {value} g", "Sea bass, {value} g"),
    # --- how to
    "help.empty": ("{key:move_y-}, {key:move_x-}, {key:move_y}, {key:move_x} : marcher     Souris : regarder     {key:use} : agir     {key:run} : courir     {key:jump} : sauter",
                   "{key:move_y-}, {key:move_x-}, {key:move_y}, {key:move_x}: walk     Mouse: look     {key:use}: use     {key:run}: run     {key:jump}: jump"),
    "help.axe": ("{key:act} : frapper, en rythme     {key:next_tool} : changer d'outil",
                 "{key:act}: strike, in rhythm     {key:next_tool}: change tool"),
    "help.rod": ("{key:act} : tenir pour armer, lâcher pour lancer     {key:next_tool} : changer d'outil",
                 "{key:act}: hold to draw back, let go to cast     {key:next_tool}: change tool"),
    "help.line_out": ("{key:act} : ferrer quand ça mord, puis garder l'aiguille dans le vert     {key:home} : rentrer",
                      "{key:act}: strike when it bites, then keep the needle in the green     {key:home}: reel in"),
    "help.plan": ("{key:act} : poser     Molette ou {key:turn_plan} : tourner     {key:plan} : fermer le carnet",
                  "{key:act}: place     Wheel or {key:turn_plan}: turn     {key:plan}: close the notebook"),
    "help.book": ("{key:plan} : ouvrir le carnet", "{key:plan}: open the notebook"),
}

WORDS = {language: {key: pair[number] for key, pair in _WORDS.items()} for number, language in enumerate(("fr", "en"))}


def problems(TALKS=TALKS, THOUGHTS=THOUGHTS, _WORDS=_WORDS, SPEAKERS=SPEAKERS):
    """What is wrong with the words: a line that is missing, too long, or that nobody says; a talk that leads nowhere."""
    found, said = [], set()
    for name, (lines, answers) in TALKS.items():
        said.update(key for _, key, *_ in lines)
        said.update(key for key, *_ in answers)
        ways = [to for _, to, *_ in answers] + [one["line"]["to"] for _, _, *more in lines for one in more if "to" in one.get("line", {})]
        found += [f"{name} leads to {to}, which is no talk" for to in ways if to not in TALKS]
        found += [f"{name}: nobody is called {who}" for who, *_ in lines if who and who not in SPEAKERS]
    found += [f"{key} has no words" for key in sorted(said - set(_WORDS))]
    found += [f"{talk} is no talk" for talk in THOUGHTS.values() if talk not in TALKS]
    for key, pair in _WORDS.items():
        if key.split(".")[0] in ("think", "ask", "raft", "home", *SPEAKERS):
            found += [f"{key} is {len(words)} letters long" for words in pair if len(words) > LONGEST]
            if key not in said:
                found.append(f"nobody says {key}")
        if re.findall(r"{\w+}", pair[0]) != re.findall(r"{\w+}", pair[1]):
            found.append(f"{key}: not the same numbers in both languages")
    return found


if __name__ == "__main__":
    wrong = problems()
    print("\n".join(wrong) or f"ok: {len(_WORDS)} texts in 2 languages, {len(TALKS)} talks")
    sys.exit(bool(wrong))
