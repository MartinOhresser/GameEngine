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
    **{name: ([(None, f"think.{name}.{i + 1}", SAYS) for i in range(lines)], []) for name, lines in (
        ("hunger_blurs", 1), ("thirst_blurs", 1), ("woke_alone", 2), ("sack_left", 2), ("sack_taken", 1),
        ("nothing_to_eat", 1))},
    "woke_found": _brought("maelle", "found", (WORRIED,)),
    "woke_found_basile": _brought("basile", "carried"),
}
THOUGHTS = {name: name for name in TALKS if not name.startswith("woke_found")}
CHATTER = {name: name for name in TALKS if name.startswith("woke_found")}
URGENT = ("hunger_blurs", "thirst_blurs", "woke_alone", *CHATTER)

# key: (French, English). Nothing here says whether the castaway is a man or a woman.
_WORDS = {
    "think.hungry.1": ("J'ai faim. Un poisson grillé me ferait du bien.", "I am hungry. A grilled fish would do me good."),
    "think.hungry.2": ("Mon ventre se plaint. Un poisson, une noix de coco, il prend tout.",
                       "My stomach is complaining. Fish or coconut, it will take either."),
    "think.thirsty.1": ("J'ai soif. La mer, ça ne compte pas. Une noix de coco, si.",
                        "I am thirsty. The sea does not count. A coconut does."),
    "think.thirsty.2": ("J'ai la gorge sèche. De l'eau, ou une noix de coco, vite.", "My throat is dry. Water, or a coconut, quick."),
    "think.hunger_blurs.1": ("La tête me tourne. Il faut que je mange, vite.", "My head is spinning. I must eat, quickly."),
    "think.thirst_blurs.1": ("Je vois flou. Il faut que je boive, vite.", "Everything is a blur. I must drink, quickly."),
    # --- awake again, before there is anyone else
    "think.woke_alone.1": ("Je ne sais pas comment j'ai fait pour rentrer.", "I do not know how I made it back."),
    "think.woke_alone.2": ("D'abord, boire et manger. Ensuite, le reste.", "First, drink and eat. Then, the rest."),
    # --- brought back by Maëlle
    "found.first": ("Vous ouvrez les yeux… Oh, que j'ai eu peur.", "Your eyes are open… Oh, I was so frightened."),
    "found.again": ("Doucement. Je suis là. Vous m'avez encore fait peur.", "Gently. I am here. You frightened me again."),
    "found.heavy": ("Je n'ai pu porter que vous. Vos affaires étaient trop lourdes.",
                    "I could only carry you. Your things were too heavy."),
    "found.left": ("Elles sont restées là-bas, dans un sac. Elles vous attendront.",
                   "They are still out there, in a sack. They will wait for you."),
    "found.rest": ("Buvez, mangez un peu. Et la prochaine fois, appelez-moi.", "Drink, eat a little. And next time, call me."),
    # --- by Basile
    "carried.first": ("Vous respirez. Bien. J'ai compté chaque souffle.", "You are breathing. Good. I counted every breath."),
    "carried.again": ("Vous respirez. J'ai recompté, pour être sûr.", "You are breathing. I counted again, to be sure."),
    "carried.heavy": ("Vos affaires pesaient trop lourd. J'ai préféré vous porter, vous.",
                      "Your things weighed too much. I chose to carry you."),
    "carried.left": ("Le sac est resté là-bas. Tout y est, j'ai fait la liste.", "The sack is still out there. It is all in it, I made a list."),
    "carried.rest": ("Mangez, maintenant. J'ai mis un poisson de côté.", "Now eat. I have put a fish aside."),
    # --- the sack
    "think.sack_left.1": ("J'ai encore mes outils.", "I still have my tools."),
    "think.sack_left.2": ("Le reste est dans mon sac, là où mes jambes ont lâché.",
                          "The rest is in my sack, where my legs gave way."),
    "think.sack_taken.1": ("Mon sac ! Il n'a pas bougé. Il est plus sage que moi.", "My sack! It has not moved. It is wiser than me."),
    "think.nothing_to_eat.1": ("Je n'ai rien sur moi. Il y a des noix de coco sur la plage.",
                               "I have nothing on me. There are coconuts on the beach."),
    # --- on the screen
    "hud.hunger": ("Faim", "Hunger"), "hud.thirst": ("Soif", "Thirst"),
    "do.sack": ("Reprendre mon sac", "Take my sack back"),
    "help.consume": ("C : manger ou boire ce que je porte", "C: eat or drink what I carry"),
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
