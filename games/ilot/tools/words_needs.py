#!/usr/bin/env python3
"""What is said of hunger and thirst, in French and in English: when they begin, when the view blurs, when the castaway
wakes up at home after fainting, and of the sack left where it happened. For needs.py, beside words_home.py.

    python3 games/ilot/tools/words_needs.py      checks them

THOUGHTS and CHATTER are tables of a dialogue.Start by action, on "thoughts", as in words_home.py, but none is said once:
it all happens again. URGENT are those that cut what is being said (busy 2); the others wait for their turn (busy 1).
Who brings the castaway home speaks of the sack only while the toggle tagged SACK is on: there is one, left out there."""

import sys

import words
import words_home as home
from words import FACES, GLAD, WORRIED  # noqa: F401 (what a game reads here as in words.py)
from words_home import SAYS, _in_turn, _told

SPEAKERS = home.SPEAKERS
SACK = "sack_waits"
_LEFT = {"dialogue.Condition": {"source": SACK, "field": "toggle.Toggle.on"}}


def _brought(who, name, worried=()):
    """Who found the castaway: another first line from the second time on, the sack if there is one, and a kind word."""
    met = f"{name}_said"
    return [(who, f"{name}.again", SAYS, *worried, _told(met)),
            (who, f"{name}.first", SAYS, *worried, {"line": {"once": True}, "tag.Tag": {"tag": met}}),
            (who, f"{name}.heavy", SAYS, _LEFT), (who, f"{name}.left", SAYS, _LEFT),
            (who, f"{name}.rest", SAYS, *([GLAD] if worried else []))], []


TALKS = {
    "hungry": _in_turn(None, ["think.hungry.1", "think.hungry.2"]),
    "thirsty": _in_turn(None, ["think.thirsty.1", "think.thirsty.2"]),
    # The same, with something to eat in one's pockets, or a gourd that is not empty.
    "hungry_food": _in_turn(None, ["think.hungry_food.1", "think.hungry_food.2"]),
    "thirsty_gourd": ([(None, "think.thirsty_gourd.1", SAYS)], []),
    # Water from the spring: it hurts a while, and hunger comes faster.
    "belly_aches": _in_turn(None, ["think.belly_aches.1", "think.belly_aches.2", "think.belly_aches.3"]),
    "belly_rests": _in_turn(None, ["think.belly_rests.1", "think.belly_rests.2"]),
    "storm_awake": ([(None, "think.storm_awake.1", SAYS)], []),        # one lies down, and the storm is for tonight
    **{name: ([(None, f"think.{name}.{i + 1}", SAYS) for i in range(lines)], []) for name, lines in (
        ("hunger_blurs", 1), ("thirst_blurs", 1), ("woke_alone", 2), ("sack_left", 2), ("sack_taken", 1),
        ("nothing_to_eat", 1))},
    "woke_found": _brought("maelle", "found", (WORRIED,)),
}
THOUGHTS = {name: name for name in TALKS if not name.startswith("woke_found")}
CHATTER = {name: name for name in TALKS if name.startswith("woke_found")}
URGENT = ("hunger_blurs", "thirst_blurs", "woke_alone", *CHATTER)

# key: (French, English). Nothing here says whether the castaway is a man or a woman.
_WORDS = {
    "think.hungry.1": ("J'ai faim. Mon ventre en parle à toute la plage.",
                       "I am hungry. My stomach is telling the whole beach."),
    "think.hungry.2": ("Mon ventre se plaint. Il a des arguments.",
                       "My stomach is complaining. It makes a good case."),
    "think.hungry_food.1": ("J'ai faim, et de quoi manger sur moi. Mon ventre ne comprend pas.",
                            "I am hungry, with food on me. My stomach fails to see the point."),
    "think.hungry_food.2": ("Mon ventre sait très bien ce que je transporte.",
                            "My stomach knows perfectly well what I am carrying."),
    "think.thirsty_gourd.1": ("J'ai soif, et la gourde clapote. Elle le fait exprès.",
                              "I am thirsty, and the gourd is sloshing. On purpose."),
    "think.thirsty.1": ("J'ai soif. La mer, ça ne compte pas.",
                        "I am thirsty. The sea does not count."),
    "think.thirsty.2": ("J'ai la gorge sèche. J'entends couler de l'eau partout.",
                        "My throat is dry. I hear running water everywhere."),
    "think.hunger_blurs.1": ("La tête me tourne. Mes jambes aussi.",
                             "My head is spinning. So are my legs."),
    "think.thirst_blurs.1": ("Je vois flou. Ma langue colle.",
                             "Everything is a blur. My tongue is sticking."),
    "think.belly_aches.1": ("Mon ventre gargouille. L'eau de la source avait des habitants.",
                            "My belly is rumbling. That spring water was inhabited."),
    "think.belly_aches.2": ("Encore la source. Mon ventre tient un registre, maintenant.",
                            "The spring again. My stomach is keeping a record now."),
    "think.belly_aches.3": ("Aïe. Une si jolie source. Et ça creuse, en plus.",
                            "Ouch. Such a pretty spring. And it makes me hungrier."),
    "think.belly_rests.1": ("Ça passe. L'eau du ciel, au moins, n'a encore croisé personne.",
                            "It is easing. Rain, at least, has not met anyone yet."),
    "think.belly_rests.2": ("Mon ventre s'est calmé. Nous sommes de nouveau en bons termes.",
                            "My belly has settled. We are on good terms again."),
    "think.storm_awake.1": ("Impossible de dormir. L'orage arrive, et il n'a pas l'air de chuchoter.",
                            "No way to sleep. The storm is coming, and it does not whisper."),
    # --- awake again, before there is anyone else
    "think.woke_alone.1": ("Je ne sais pas comment j'ai fait pour rentrer.", "I do not know how I made it back."),
    "think.woke_alone.2": ("J'ai le ventre vide, et du sable plein la bouche.",
                           "My stomach is empty, and my mouth is full of sand."),
    # --- brought back by Maëlle
    "found.first": ("Vous ouvrez les yeux… Oh, que j'ai eu peur.", "Your eyes are open… Oh, I was so frightened."),
    "found.again": ("Doucement. Je suis là. Vous m'avez encore fait peur.", "Gently. I am here. You frightened me again."),
    "found.heavy": ("Je n'ai pu porter que vous. Vos affaires étaient trop lourdes.",
                    "I could only carry you. Your things were too heavy."),
    "found.left": ("Elles sont restées là-bas, en tas. Elles vous attendront.",
                   "They are still out there, in a heap. They will wait for you."),
    "found.rest": ("Buvez, mangez un peu. Et la prochaine fois, appelez-moi.", "Drink, eat a little. And next time, call me."),
    # --- the sack
    "think.sack_left.1": ("J'ai encore mes outils.", "I still have my tools."),
    "think.sack_left.2": ("Le reste est là-bas, où mes jambes ont lâché.",
                          "The rest is out there, where my legs gave way."),
    "think.sack_taken.1": ("Mes affaires ! Elles n'ont pas bougé. Plus sages que moi.", "My things! They have not moved. They are wiser than me."),
    "think.nothing_to_eat.1": ("Je n'ai rien à manger ni à boire sur moi.",
                               "I have nothing to eat or drink on me."),
    # --- on the screen
    "do.sack": ("Reprendre mes affaires", "Take my things back"),
    # What a thing in hand does; {key:drop_item} throws it on the ground.
    "help.held_gourd": ("{key:act} : boire     {key:next_tool} : changer", "{key:act}: drink     {key:next_tool}: change"),
    "help.held_food": ("{key:act} : manger     {key:drop_item} : jeter     {key:next_tool} : changer",
                       "{key:act}: eat     {key:drop_item}: drop     {key:next_tool}: change"),
    "help.held_thing": ("{key:drop_item} : jeter, longtemps : tout jeter     {key:next_tool} : changer",
                        "{key:drop_item}: drop, held: drop them all     {key:next_tool}: change"),
    "help.saw": ("{key:act} : scier, à l'établi     {key:next_tool} : changer d'outil",
                 "{key:act}: saw, at the workbench     {key:next_tool}: change tool"),
    # (of the key to drink and of the meals at the camp, that are leaving: to go with their last use in needs.py)
    "help.gourd": ("La gourde en main, {key:act} : boire", "Gourd in hand, {key:act}: drink"),
    "do.eat_camp": ("Manger un morceau", "Have a bite"),
    "gain.ate_dried": ("Du poisson séché. On mâche, on réfléchit.", "Dried fish. Plenty of time to think while chewing."),
    "gain.ate_nut": ("Une noix de coco, bien méritée", "A coconut, well earned"),
    "gain.ate_raw": ("Du poisson cru. Il me regardait encore.", "Raw fish. It was still looking at me."),
    "gain.ate_fish": ("Du poisson grillé, avec vue sur la mer", "Grilled fish, with a view of the sea"),
    "gain.ate_shell": ("Un coquillage grillé. Il s'est ouvert tout seul.", "A grilled shellfish. It opened up by itself."),
    "gain.ate_shell_raw": ("Un coquillage cru. Il a filé sans dire un mot.", "A raw shellfish. It went down without a word."),
    "gain.ate": ("La faim s'éloigne", "Less hungry"), "gain.drank": ("La soif s'éloigne", "Less thirsty"),
}
WORDS = {language: {key: pair[number] for key, pair in _WORDS.items()} for number, language in enumerate(("fr", "en"))}


def problems():
    """What is wrong here, beside what words.py looks for in every table."""
    found = words.problems(TALKS, {**THOUGHTS, **CHATTER}, _WORDS, SPEAKERS)
    said = {key for lines, _ in TALKS.values() for _, key, *_ in lines}
    found += [f"{key} is {len(text)} letters long" for key in said for text in _WORDS[key] if len(text) > words.LONGEST]
    found += [f"nobody says {key}" for key in _WORDS if key.split(".")[0] not in ("hud", "do", "help", "gain") and key not in said]
    found += [f"{key} is in words_home.py too" for key in _WORDS if key in home.KEPT]
    found += [f"the talk {talk} is in words_home.py too" for talk in TALKS if talk in home.TALKS]
    found += [f"{action} opens a talk of words_home.py too" for action in (*THOUGHTS, *CHATTER)
              if action in {**home.THOUGHTS, **home.CHATTER, **home.RETURNS, **home.MEETINGS}]
    return found + [f"{action} is urgent, and opens nothing" for action in URGENT if action not in {**THOUGHTS, **CHATTER}]


if __name__ == "__main__":
    wrong = problems()
    print("\n".join(wrong) or f"ok: {len(_WORDS)} texts in 2 languages, {len(TALKS)} talks")
    sys.exit(bool(wrong))
