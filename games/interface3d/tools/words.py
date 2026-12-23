"""What games/interface3d says, in French and in English, and its talks."""

AMOUNT, NUMBER = "reserve.Reserve.amount", "rules.Number.value"

# step: its lines, each its words alone or with what is counted, on what, and how many
STEPS = {
    "beach": {
        "wake": [("goal.wake.wood", "wood", AMOUNT, 3), ("goal.wake.stone", "stone", AMOUNT, 2)],
        "fire": [("goal.fire.logs", "logs", NUMBER, 2)],
        "shelter": [("goal.shelter.wood", "wood", AMOUNT, 4), "goal.shelter.book"],
        "talk": ["goal.talk.go"],
        "night": ["goal.night.sleep"],
    },
    "night": {"hold": ["goal.hold.feed"]},
}


def needs(field, source, low=1, high=1e9):
    return {"dialogue.Condition": {"source": source, "field": field, "min": low, "max": high}}


def trusts(more=1):
    return {"dialogue.Effect": {"source": "trust", "field": NUMBER, "value": more, "add": True}}


ONCE = {"choice": {"once": True}}

GLAD, WORRIED = {"line": {"face": "glad"}}, {"line": {"face": "worried"}}

# talk: its lines (speaker, or None for a thought; words), and its answers (words, talk it goes to)
TALKS = {
    "wakes": ([(None, "think.wakes_1"), (None, "think.wakes_2")], []),
    "first_wood": ([(None, "think.first_wood")], []),
    "first_nut": ([(None, "think.first_nut")], []),
    "warm": ([(None, "think.warm")], []),
    "dark": ([(None, "think.dark_1"), (None, "think.dark_2")], []),
    "meeting": ([("maelle", "maelle.hello", WORRIED), ("me", "me.hello"), ("maelle", "maelle.light")], [
        ("ask.who", "who", ONCE), ("ask.others", "others", ONCE),
        ("ask.coconut", "leaves", {"choice": {"action": "gives_coconut"}}, needs(AMOUNT, "coconut"), trusts(2)),
        ("ask.leave", "leaves")]),
    "who": ([("maelle", "maelle.who_1"), ("maelle", "maelle.who_2", {"line": {"to": "again"}})], []),
    "others": ([("maelle", "maelle.others_1", WORRIED), ("maelle", "maelle.others_2")], []),
    "leaves": ([("maelle", "maelle.thanks", GLAD, needs(NUMBER, "trust", 2)), ("maelle", "maelle.leaves")], []),
    "again": ([("maelle", "maelle.again")], [
        ("ask.who_b", "who", ONCE), ("ask.others_b", "others", ONCE), ("ask.leave_b", "leaves")]),
    "hungry": ([("maelle", "maelle.hungry", {"line": {"hold": 2.6}})], []),
    "by_the_fire": ([("maelle", "maelle.fire_1", GLAD), ("me", "me.fire")], [("ask.others", "others"), ("ask.leave", "leaves")]),
}

WORDS = {
    "fr": {
        "game.name": "Interface", "dawn.title": "Le premier matin", "dawn.words": "Du sable, des vagues, et moi.",
        "end.title": "La nuit est passée", "end.words": "Le feu a tenu. Moi aussi.",
        "end.wood": "Bois en réserve : {value}", "end.trust": "Confiance de Maëlle : {value}",
        "key.build": "Clic", "pad.build": "RT", "key.book": "B", "pad.book": "Haut",
        "book.build": "Bâtir", "book.close": "Fermer",
        "do.wood": "Ramasser du bois flotté", "do.stone": "Ramasser des galets", "do.coconut": "Prendre la noix de coco",
        "do.feed": "Mettre du bois au feu", "do.talk": "Parler à l'inconnue", "do.talk_maelle": "Parler à Maëlle",
        "do.sleep": "Dormir sous l'abri",
        "gain.wood": "+{value}  Bois flotté", "gain.stone": "+{value}  Galets", "gain.coconut": "+{value}  Noix de coco",
        "goal.wake": "Reprendre pied", "goal.wake.wood": "Bois flotté  {value} / 3",
        "goal.wake.stone": "Galets  {value} / 2",
        "goal.fire": "Du feu", "goal.fire.logs": "Bois dans le foyer  {value} / 2",
        "goal.shelter": "Un toit pour ce soir", "goal.shelter.wood": "Bois flotté  {value} / 4",
        "goal.shelter.book": "Le dessiner dans le carnet",
        "goal.talk": "Quelqu'un sur la plage", "goal.talk.go": "Aller lui parler",
        "goal.night": "La nuit vient", "goal.night.sleep": "Dormir sous l'abri",
        "goal.hold": "La première nuit", "goal.hold.feed": "Garder le feu en vie",
        "gauge.fire": "Le feu baisse", "news.fire": "Le feu a pris", "news.shelter": "Un toit à soi",
        "plan.shelter": "Abri de palmes", "plan.shelter.words": "Il penche. Moi aussi, depuis hier.",
        "plan.beacon": "Grand feu", "plan.beacon.words": "Assez haut pour qu'on le voie du large.",
        "name.maelle": "Maëlle", "name.me": "Moi",
        "think.wakes_1": "Aïe. Bon. Je suis vivant.", "think.wakes_2": "Le bateau, lui, a eu moins de chance.",
        "think.first_wood": "Trempé. Comme moi. On séchera ensemble.",
        "think.first_nut": "Mon premier voisin. Il a la tête dure.",
        "think.warm": "Un feu. J'ai fait un feu. Il faut que je le dise à quelqu'un.",
        "think.dark_1": "Il fait très noir, une île.", "think.dark_2": "Si le feu tient, je tiens aussi.",
        "maelle.hello": "Vous êtes réel ? Dites quelque chose de réel.", "me.hello": "J'ai du sable dans les deux oreilles.",
        "maelle.light": "Ça ira. J'ai ramé toute la nuit vers votre fumée.",
        "ask.who": "Qui êtes-vous ?", "ask.others": "Il y en a d'autres ?", "ask.coconut": "Une noix de coco ?",
        "ask.leave": "Reposez-vous.",
        "ask.who_b": "Qui êtes-vous ?", "ask.others_b": "Il y en a d'autres ?", "ask.leave_b": "Reposez-vous.",
        "maelle.who_1": "Maëlle. Charpentière de marine.", "maelle.who_2": "Le bateau était de moi. On n'en parle pas.",
        "maelle.others_1": "J'ai entendu des voix, au large.",
        "maelle.others_2": "Avec un feu assez grand, elles nous trouveront.",
        "maelle.thanks": "Vous partagez votre voisin ? Merci.", "maelle.leaves": "Je garde le feu. Dormez, vous penchez.",
        "maelle.again": "Oui ? Je suis toujours là. C'est une île.",
        "maelle.hungry": "Encore une. Il a faim, lui aussi.",
        "maelle.fire_1": "Vous ronflez comme une corne de brume.", "me.fire": "C'est pour les secours.",
    },
    "en": {
        "game.name": "Interface", "dawn.title": "The first morning", "dawn.words": "Sand, waves, and me.",
        "end.title": "The night is over", "end.words": "The fire held. So did I.",
        "end.wood": "Wood in store: {value}", "end.trust": "Maëlle's trust: {value}",
        "key.build": "Click", "pad.build": "RT", "key.book": "B", "pad.book": "Up",
        "book.build": "Build", "book.close": "Close",
        "do.wood": "Pick up driftwood", "do.stone": "Pick up pebbles", "do.coconut": "Take the coconut",
        "do.feed": "Put wood on the fire", "do.talk": "Talk to the stranger", "do.talk_maelle": "Talk to Maëlle",
        "do.sleep": "Sleep in the shelter",
        "gain.wood": "+{value}  Driftwood", "gain.stone": "+{value}  Pebbles", "gain.coconut": "+{value}  Coconut",
        "goal.wake": "Back on your feet", "goal.wake.wood": "Driftwood  {value} / 3",
        "goal.wake.stone": "Pebbles  {value} / 2",
        "goal.fire": "Fire", "goal.fire.logs": "Wood on the hearth  {value} / 2",
        "goal.shelter": "A roof for tonight", "goal.shelter.wood": "Driftwood  {value} / 4",
        "goal.shelter.book": "Draw it in the notebook",
        "goal.talk": "Someone on the beach", "goal.talk.go": "Go and talk to them",
        "goal.night": "Night is coming", "goal.night.sleep": "Sleep in the shelter",
        "goal.hold": "The first night", "goal.hold.feed": "Keep the fire alive",
        "gauge.fire": "The fire is dying", "news.fire": "The fire has caught", "news.shelter": "A roof of one's own",
        "plan.shelter": "Palm shelter", "plan.shelter.words": "It leans. So do I, since yesterday.",
        "plan.beacon": "Great fire", "plan.beacon.words": "Tall enough to be seen from the open sea.",
        "name.maelle": "Maëlle", "name.me": "Me",
        "think.wakes_1": "Ow. Right. I am alive.", "think.wakes_2": "The ship was less lucky.",
        "think.first_wood": "Soaked. Like me. We shall dry together.",
        "think.first_nut": "My first neighbour. A hard-headed one.",
        "think.warm": "A fire. I made a fire. I have to tell someone.",
        "think.dark_1": "An island gets very dark.", "think.dark_2": "If the fire holds, so do I.",
        "maelle.hello": "Are you real? Say something real.", "me.hello": "I have sand in both ears.",
        "maelle.light": "That will do. I rowed all night towards your smoke.",
        "ask.who": "Who are you?", "ask.others": "Are there others?", "ask.coconut": "A coconut?",
        "ask.leave": "Get some rest.",
        "ask.who_b": "Who are you?", "ask.others_b": "Are there others?", "ask.leave_b": "Get some rest.",
        "maelle.who_1": "Maëlle. Shipwright.", "maelle.who_2": "The ship was mine. We do not talk about it.",
        "maelle.others_1": "I heard voices, out at sea.", "maelle.others_2": "With a fire tall enough, they will find us.",
        "maelle.thanks": "You share your neighbour? Thank you.",
        "maelle.leaves": "I will watch the fire. Sleep, you are leaning.",
        "maelle.again": "Yes? Still here. It is an island.",
        "maelle.hungry": "One more. It is hungry, too.",
        "maelle.fire_1": "You snore like a foghorn.", "me.fire": "It is for the rescuers.",
    },
}
