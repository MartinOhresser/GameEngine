"""What games/ilot says once Maelle is saved at sea, instead of coming to the beach: the sign out at sea, the boat of
the wreck that is mended, the way there, the raft, and the way back. The rest is that of words.py, and so is the
shape: a game that takes this one in place of the other has the same SPEAKERS, FACES, TALKS, THOUGHTS and WORDS.

    python3 games/ilot/tools/words_sea.py      checks them

The steps, between the first night and the great fire: sign, boat, sail, raft, home. Beside the begin_<step> of each,
the story raises the actions of ON_THE_WAY. The talk "raft" is the meeting (Hud.talk); those of CHATTER go by while one
rows home (on "thoughts" too, with busy 1: each waits its turn), and "landing" is said with both feet on the sand,
at maelle_lands (Hud.talk). The talk "raft" closed, the story raises maelle_comes; she raises
maelle_boards once she is seated, and maelle_lands with both feet on the sand."""

import sys

import words
from words import FACES, GLAD, ONCE, SPEAKERS, WORRIED, _asked, _thought, _until  # noqa: F401 (what a game reads here as in words.py)

LEFT = ("maelle", "maelle_", "think_maelle")    # the talks of the beach, that this story does without
ASK = {"line": {"to": "raft_ask"}}
# It goes on by itself, both hands being on the oars; what is left of it is dropped once landed (a flag) is on.
GOES = {"line": {"hold": 2.6}, **_until("landed")}

TALKS = {
    **{name: talk for name, talk in words.TALKS.items() if not name.startswith(LEFT)},
    **{f"think_{name}": _thought(name, lines) for name, lines in (
        ("sign", 2), ("boat", 2), ("sail", 2), ("raft", 2), ("beacon", 2), ("canvas", 1), ("rhythm", 1),
        ("current", 1), ("aground", 1), ("someone", 1))},
    # --- the meeting. Every way through it ends with her things: the story goes on when the talk closes.
    "raft": ([("maelle", "raft.row", GLAD), ("me", "me.half"), ("maelle", "raft.hull", GLAD), ("me", "me.bottom"),
              ("maelle", "raft.name", GLAD, ASK)], []),
    "raft_ask": (_asked("maelle", "raft"), [
        ("ask.since", "raft_since", ONCE), ("ask.others", "raft_others", ONCE), ("ask.come", "raft_leaves")]),
    "raft_since": ([("maelle", "raft.since_1"), ("maelle", "raft.since_2", ASK)], []),
    "raft_others": ([("maelle", "raft.others_1", WORRIED), ("maelle", "raft.others_2", ASK)], []),
    "raft_leaves": ([("maelle", "raft.bag", GLAD), ("maelle", "raft.tilts")], []),
    # --- on the way back
    "home_smoke": ([("maelle", "home.smoke", GOES), ("me", "me.cabin", GOES)], []),
    "home_fish": ([("maelle", "home.fish", GOES), ("me", "me.stories", GOES)], []),
    "home_sand": ([("maelle", "home.sand", WORRIED, GOES)], []),
    "landing": ([("maelle", "home.land", GLAD), ("maelle", "home.fire"), ("me", "me.fires")], []),
    # What she answers when one comes back to her while the great fire is being made.
    "maelle_beacon": words.TALKS["maelle_beacon"],
}

# action the story raises on the water: the thought it wakes, once
ON_THE_WAY = {
    "canvas_heard": "think_canvas",         # half way: the canvas of the raft claps in the wind
    "in_rhythm": "think_rhythm",            # three strokes in time
    "turned_back": "think_current",         # the current of the edge of the lagoon
    "touched_bottom": "think_aground",
    "maelle_sees": "think_someone",         # near enough to see who is on it (maelle.py raises it, as she rises)
}
THOUGHTS = {
    **{action: thought for action, thought in words.THOUGHTS.items() if thought != "think_maelle"},
    **{f"begin_{step}": f"think_{step}" for step in ("sign", "boat", "sail", "raft", "beacon")}, **ON_THE_WAY,
}
# action: what is said on the way back
CHATTER = {"begin_home": "home_smoke", "home_half": "home_fish", "home_near": "home_sand"}
# action that opens a talk held with her, the player still: the raft reached (E), then the sand under both feet
MEETINGS = {"talk": "raft", "maelle_speaks": "landing"}

# step: its lines, in the shape of hud.py: (line, tag, field, how many), or a line that is
# only said. sign_seen, aboard, raft_reached, maelle_aboard and landed (on at maelle_lands) are flags (toggle.Toggle) of
# the story.
ON, AMOUNT = "toggle.Toggle.on", "reserve.Reserve.amount"
GOALS = {
    "sign": [("look", "sign_seen", ON, 1)],
    "boat": [("plank", "plank", AMOUNT, 6), ("rope", "rope", AMOUNT, 1), ("mend",)],
    "sail": [("board", "aboard", ON, 1)],
    "raft": [("row", "raft_reached", ON, 1), ("talk",)],
    "home": [("aboard", "maelle_aboard", ON, 1), ("row",)],
}

_WORDS = {
    # --- the castaway
    "think.sign.1": ("Un point jaune, au large. Trop jaune pour une vague.",
                     "A yellow dot, out at sea. Too yellow for a wave."),
    "think.sign.2": ("Les mouettes ne hissent pas de drapeau.", "Seagulls do not fly flags."),
    "think.boat.1": ("Quelqu'un attend, là-bas. Et je ne sais pas marcher sur l'eau.",
                     "Someone is waiting out there. And I cannot walk on water."),
    "think.boat.2": ("La barque de l'épave ! Il lui manque le fond. Elle a du caractère.",
                     "The wreck's boat! It has no bottom, but it has character."),
    "think.sail.1": ("Elle flotte. Personne ne respire.", "It floats. Nobody breathe."),
    "think.sail.2": ("J'ai déjà fait naufrage une fois. Je connais les erreurs.",
                     "I have been shipwrecked once already. I know the mistakes."),
    "think.raft.1": ("Tirer. Souffler. Tirer. Ne pas penser au fond.",
                     "Pull. Breathe. Pull. Do not think about the bottom."),
    "think.raft.2": ("Vue d'ici, mon île tiendrait dans une poche.", "From here, my island would fit in a pocket."),
    "think.canvas.1": ("Une toile claque, par là. Je suis sur la bonne route.",
                       "Canvas, clapping, over there. I am on the right track."),
    "think.rhythm.1": ("J'ai trouvé le rythme. Mes mains ont trouvé des ampoules.",
                       "I have found the rhythm. My hands have found blisters."),
    "think.current.1": ("Le courant me ramène. Il a raison, c'est assez loin.",
                        "The current brings me back. It is right, this is far enough."),
    "think.aground.1": ("Ça racle. Pardon, la coque.", "That scraped. Sorry, hull."),
    "think.someone.1": ("Quelqu'un. Un vrai quelqu'un.", "Someone. A real someone."),
    "think.beacon.1": ("Nous voilà deux. Il va falloir un deuxième bol.",
                       "There are two of us now. We need a second bowl."),
    "think.beacon.2": words._WORDS["think.beacon.2"],
    # --- the raft
    "raft.row": ("Vous m'avez vue… Merci. Merci d'être là.", "You saw me… Thank you. Thank you for being here."),
    "me.half": ("C'est ma première barque. Enfin, une moitié de barque.",
                "It is my first boat. Well, half a boat."),
    "raft.hull": ("Cette coque… C'est moi qui l'ai construite. Elle est venue me chercher !",
                  "That hull… I built it. It came to fetch me!"),
    "me.bottom": ("J'ai changé le fond. Et un peu les côtés.", "I changed the bottom. And some of the sides."),
    "raft.name": ("Vous nous sauvez toutes les deux. Maëlle, charpentière de marine.",
                  "You have saved us both. Maëlle, shipwright."),
    "raft.ask": ("Demandez-moi tout. Je ne parlais plus qu'aux mouettes.",
                 "Ask me anything. I only had seagulls to talk to."),
    "raft.more": ("Quoi d'autre ? Ça fait du bien, une voix.", "What else? It is good to hear a voice."),
    "ask.since": ("Vous êtes là depuis longtemps ?", "Have you been here long?"),
    "ask.others": words._WORDS["ask.others"],
    "ask.come": ("Montez. J'ai un feu, et presque un toit.", "Come aboard. I have a fire, and nearly a roof."),
    "raft.since_1": ("Depuis la tempête. J'ai perdu le compte des jours, et mes chaussures.",
                     "Since the storm. I lost count of the days, and both my shoes."),
    "raft.since_2": ("Et puis j'ai vu votre feu. Sans lui, j'aurais arrêté de ramer.",
                     "And then I saw your fire. Without it, I would have stopped rowing."),
    "raft.others_1": words._WORDS["maelle.others_1"],
    "raft.others_2": words._WORDS["maelle.others_2"],
    "raft.bag": ("Un instant. Je prends mon bol, mon courage et ma dignité.",
                 "One moment. My bowl, my courage and my dignity."),
    "raft.tilts": ("Vous me donnez la main ? J'ai les jambes en coton.",
                   "Will you give me your hand? My legs are like jelly."),
    # --- the way back
    "home.smoke": ("La fumée, là-bas. C'est chez vous ? Comme c'est beau.",
                   "That smoke over there. Is that your place? How lovely."),
    "me.cabin": ("C'est mon toit. En général, il tient debout.", "It is my roof. As a rule, it stays up."),
    "home.fish": ("Et vous, depuis l'épave ? Vous avez mangé, au moins ?",
                  "And you, since the wreck? Have you eaten, at least?"),
    "me.stories": ("J'ai surtout des histoires de poisson.", "Mostly, I have stories about fish."),
    "home.sand": ("On arrive ! Doucement, vous devez avoir les bras en compote.",
                  "Nearly there! Gently, your arms must be worn out."),
    "home.land": ("De la terre. Je vais l'embrasser, si ça ne vous gêne pas.",
                  "Land. I am going to kiss it, if you do not mind."),
    "home.fire": words._WORDS["maelle.plan_2"],
    "me.fires": words._WORDS["me.plan"],
    # --- what there is to do
    "goal.sign": ("Un signe au large", "A sign out at sea"),
    "goal.sign.look": ("Regarder le point jaune, depuis la plage", "Look at the yellow dot, from the beach"),
    "goal.boat": ("La barque de l'épave", "The wreck's boat"),
    "goal.sail": ("Prendre la mer", "Put to sea"),
    "goal.sail.board": ("Monter dans la barque", "Climb into the boat"),
    "goal.raft": ("Le fanion jaune", "The yellow pennant"),
    "goal.raft.row": ("Ramer jusqu'au radeau", "Row to the raft"),
    "goal.raft.talk": ("Parler à l'inconnue", "Talk to the stranger"),
    "goal.home": ("Ramener Maëlle", "Bring Maëlle home"),
    "goal.home.aboard": ("La faire monter dans la barque", "Help her into the boat"),
    "goal.home.row": ("Ramer jusqu'à la plage", "Row to the beach"),
    # --- what the hands can do, and what just happened
    "do.board": ("Monter dans la barque", "Climb into the boat"),
    "do.welcome": ("Faire monter Maëlle", "Help Maëlle aboard"),
    "do.ashore": ("Débarquer", "Go ashore"),
    "key.leave": ("{key:cancel}", "{key:cancel}"), "key.leave_pad": ("B", "B"),
    "say.deep": ("Trop profond pour descendre.", "Too deep to get out."),
    "say.rescued": ("Maëlle est sauvée", "Maëlle is safe"),
    "help.boat": ("{key:move_y-} : ramer     {key:move_x-} et {key:move_x} : tourner     {key:act}, au début du coup : en rythme",
                  "{key:move_y-}: row     {key:move_x-} and {key:move_x}: turn     {key:act} as a stroke starts: in rhythm"),
}

GONE = ("think.maelle.", "maelle.", "me.sand", "me.plan", "ask.trade", "ask.boat", "goal.maelle")
KEPT = {**{key: pair for key, pair in words._WORDS.items() if not key.startswith(GONE) or key == "maelle.beacon"},
        **_WORDS}
WORDS = {language: {key: pair[number] for key, pair in KEPT.items()} for number, language in enumerate(("fr", "en"))}


if __name__ == "__main__":
    wrong = words.problems(TALKS, {**THOUGHTS, **CHATTER, **MEETINGS}, KEPT)
    wrong += [f"goal.{step}{line} has no words" for step, lines in GOALS.items()
              for line in ("", *(f".{name}" for name, *_ in lines)) if f"goal.{step}{line}" not in KEPT]
    print("\n".join(wrong) or f"ok: {len(KEPT)} texts in 2 languages, {len(TALKS)} talks")
    sys.exit(bool(wrong))
