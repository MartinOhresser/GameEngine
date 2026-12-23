"""What age 1 of games/ilot says, in French and in English: the second raft, a gesture shown for the first time, the
three wrecks of the north and who was on them, the hamlet, the circle of stones. It comes after words.py or
words_sea.py in the same game and adds to them: no key, no talk of theirs is here.

    python3 games/ilot/tools/words_age1.py      checks them

The steps, each with its begin_<step>: STEPS. What happens when it happens: HAPPENS. The meetings (Hud.talk) are the
talks of MEETINGS, each named after its step; the others of AGAIN are what someone says when one comes back to them.
Where the huts stand is not decided: no word says who chooses it."""

import sys

import words
from words import FACES, GLAD, ONCE, WORRIED, _asked, _thought  # noqa: F401 (what a game reads here as in words.py)

STEPS = ("basile", "show", "huts", "net", "smoke", "joss", "salome", "garden", "goats", "oven", "forest", "family",
         "tree", "season", "ore", "circle", "village")

# who: (the colour of their name, their model). Twelve in all: the player and Maelle, Basile, Joss and his two
# sailors, Salome and Pim, then Anouk, Tiago, the grandmother and the little sister.
CAST = {
    "basile": ((244, 160, 140), "habitant_a"), "joss": ((150, 190, 220), "joss"), "salome": ((190, 220, 130), "habitant_d"),
    "pim": ((255, 240, 170), "enfant_a"), "anouk": ((225, 215, 240), "habitant_e"),
    "tiago": ((250, 200, 110), "habitant_c"),
}
SPEAKERS = {**words.SPEAKERS, **{who: colour for who, (colour, _) in CAST.items()}}
# Those who say nothing.
SILENT = {"sailor_1": "habitant_b", "sailor_2": "matelot", "grandmother": "habitant_f", "sister": "enfant_b"}


def _asks(talk):
    return {"line": {"to": talk}}


MEETINGS = ("basile", "joss", "salome", "family", "circle")
TALKS = {
    **{f"think_{name}": _thought(name, lines) for name, lines in (
        ("basile", 2), ("show", 2), ("huts", 2), ("net", 2), ("smoke", 2), ("joss", 2), ("salome", 2), ("garden", 2),
        ("goats", 2), ("oven", 2), ("forest", 2), ("family", 2), ("tree", 1), ("season", 2), ("ore", 2), ("circle", 2),
        ("village", 2), ("shown", 1), ("netted", 1), ("bowl", 1), ("top", 1), ("slope", 1), ("vein", 1), ("rain", 1),
        ("hungry", 1))},
    # --- Basile, off the second raft
    "basile": ([("basile", "basile.count"), ("me", "me.three"), ("basile", "basile.name"),
                ("basile", "basile.hands", _asks("basile_ask"))], []),
    "basile_ask": (_asked("basile", "basile"), [
        ("ask.basile_skill", "basile_skill", ONCE), ("ask.basile_sea", "basile_sea", ONCE),
        ("ask.basile_come", "basile_come")]),
    "basile_skill": ([("basile", "basile.skill_1"), ("basile", "basile.skill_2", _asks("basile_ask"))], []),
    "basile_sea": ([("basile", "basile.sea_1"), ("basile", "basile.sea_2", _asks("basile_ask"))], []),
    "basile_come": ([("basile", "basile.how_many"), ("me", "me.about"), ("basile", "basile.about")], []),
    # --- the first wreck: Joss, and two sailors who say nothing
    "joss": ([("joss", "joss.late"), ("me", "me.smoked"), ("joss", "joss.name", _asks("joss_ask"))], []),
    "joss_ask": (_asked("joss", "joss"), [
        ("ask.joss_wrecks", "joss_wrecks", ONCE), ("ask.joss_hull", "joss_hull", ONCE), ("ask.joss_come", "joss_come")]),
    "joss_wrecks": ([("joss", "joss.wrecks_1"), ("joss", "joss.wrecks_2", _asks("joss_ask"))], []),
    "joss_hull": ([("joss", "joss.hull_1"), ("joss", "joss.hull_2", _asks("joss_ask"))], []),
    "joss_come": ([("joss", "joss.crew_1"), ("joss", "joss.crew_2")], []),
    # --- the second one: Salome, and Pim
    "salome": ([("salome", "salome.hush"), ("pim", "pim.sleeps"), ("me", "me.not_asleep"),
                ("salome", "salome.name", _asks("salome_ask"))], []),
    "salome_ask": (_asked("salome", "salome"), [
        ("ask.salome_child", "salome_child", ONCE), ("ask.salome_cures", "salome_cures", ONCE),
        ("ask.salome_come", "salome_come")]),
    "salome_child": ([("salome", "salome.child_1"), ("salome", "salome.child_2", _asks("salome_ask"))], []),
    "salome_cures": ([("salome", "salome.cures_1"), ("salome", "salome.cures_2", _asks("salome_ask"))], []),
    "salome_come": ([("salome", "salome.earth"), ("me", "me.earth"), ("salome", "salome.plant"), ("pim", "pim.dog"),
                     ("me", "me.goats")], []),
    # --- the third one: those Pim was waiting for. There is nothing to choose.
    "family": ([("anouk", "anouk.who"), ("pim", "pim.mum"), ("anouk", "anouk.pim"), ("tiago", "tiago.grown"),
                ("me", "me.sea"), ("anouk", "anouk.thanks"), ("me", "me.cook"), ("tiago", "tiago.baker"),
                ("me", "me.bread")], []),
    # --- the evening of the circle of stones
    "circle": ([("maelle", "maelle.twelve", GLAD), ("basile", "basile.thirteen"), ("joss", "joss.vote"),
                ("maelle", "maelle.carried", GLAD), ("me", "me.nothing"), ("pim", "pim.chief")], []),
    # --- those one comes back to
    "maelle_huts": ([("maelle", "maelle.hut_1"), ("maelle", "maelle.hut_2")], []),
    "maelle_forest": ([("maelle", "maelle.forest")], []),
    "maelle_hamlet": ([("maelle", "maelle.hamlet")], []),
    "basile_works": ([("basile", "basile.works")], []),
    "basile_season": ([("basile", "basile.season")], []),
    "joss_again": ([("joss", "joss.again")], []),
    "joss_ore": ([("joss", "joss.ore_1"), ("joss", "joss.ore_2")], []),
    "salome_garden": ([("salome", "salome.garden")], []),
    "salome_again": ([("salome", "salome.again")], []),
    "pim_again": ([("pim", "pim.again")], []),
    "pim_goats": ([("pim", "pim.goats_1"), ("pim", "pim.goats_2")], []),
    "anouk_again": ([("anouk", "anouk.again")], []),
    "tiago_again": ([("tiago", "tiago.again")], []),
}
# who: their talks when one comes back, (talk, the step it goes with or None for always); the first that fits is said.
AGAIN = {
    "maelle": [("maelle_huts", "huts"), ("maelle_forest", "forest"), ("maelle_hamlet", None)],
    "basile": [("basile_season", "season"), ("basile_works", None)],
    "joss": [("joss_ore", "ore"), ("joss_again", None)],
    "salome": [("salome_garden", "garden"), ("salome_again", None)],
    "pim": [("pim_goats", "goats"), ("pim_again", None)],
    "anouk": [("anouk_again", None)], "tiago": [("tiago_again", None)],
}

# action the story raises: the thought it wakes, once
HAPPENS = {
    "gesture_learnt": "think_shown",        # someone does by themselves what they were shown
    "net_hauled": "think_netted", "bowl_baked": "think_bowl", "tree_climbed": "think_top",
    "slope_washed": "think_slope",          # trees were cut and none planted: the hill slides
    "ore_found": "think_vein", "first_rain": "think_rain", "first_hungry": "think_hungry",
}
THOUGHTS = {**{f"begin_{step}": f"think_{step}" for step in STEPS}, **HAPPENS}

# key: (French, English)
_WORDS = {
    # --- the castaway, who is no longer alone
    "think.basile.1": ("Un radeau. Quelqu'un en descend, et regarde partout.",
                       "A raft. Someone gets off, and looks at everything."),
    "think.basile.2": ("On dirait qu'il compte les palmiers.", "He seems to be counting the palm trees."),
    "think.show.1": ("Basile regarde mes mains. Faisons comme si je savais.",
                     "Basile is watching my hands. Let us pretend I know."),
    "think.show.2": ("Une fois, lentement. Et ensuite, je le laisse se tromper.",
                     "Once, slowly. Then I let him get it wrong."),
    "think.shown.1": ("Quelqu'un travaille, et ce n'est pas moi. Drôle d'impression.",
                      "Someone is working, and it is not me. How odd."),
    "think.huts.1": ("Trois personnes, une cabane. Et Basile ronfle avec méthode.",
                     "Three people, one cabin. And Basile snores with method."),
    "think.huts.2": ("Des huttes. Maëlle a déjà dessiné le toit.", "Huts, then. Maëlle has drawn the roof already."),
    "think.net.1": ("Un poisson à la fois, pour trois, c'est long.", "One fish at a time, for three, takes a while."),
    "think.net.2": ("Un filet, c'est surtout des trous. Ça, je sais faire.",
                    "A net is mostly holes. Holes, I can do."),
    "think.netted.1": ("Un filet plein. Que personne ne bouge, je savoure.",
                       "A full net. Nobody move, I am enjoying this."),
    "think.smoke.1": ("Le poisson frais ne le reste pas. J'ai vérifié.", "Fresh fish does not stay fresh. I checked."),
    "think.smoke.2": ("De la fumée, du temps, et il tiendra. Comme nous.",
                      "Some smoke, some time, and it will keep. Like us."),
    "think.joss.1": ("Trois épaves au nord. L'une d'elles fume.", "Three wrecks up north. One of them is smoking."),
    "think.joss.2": ("Une coque de plus à réparer. Ça devient un métier.",
                     "One more hull to mend. This is becoming a trade."),
    "think.salome.1": ("Des pots, des feuilles… Il y a un jardin sur ce pont.",
                       "Pots, leaves… There is a garden on that deck."),
    "think.salome.2": ("Et une petite main qui fait signe.", "And a small hand, waving."),
    "think.garden.1": ("Des graines grosses comme des miettes. Il faut y croire.",
                       "Seeds the size of crumbs. One has to believe."),
    "think.garden.2": ("Salomé parle aux plantes. J'attends de voir si elles répondent.",
                       "Salomé talks to the plants. I am waiting to see if they answer."),
    "think.goats.1": ("Les chèvres de la colline nous regardent travailler.",
                      "The goats on the hill are watching us work."),
    "think.goats.2": ("Une barrière. Il reste à convaincre les chèvres.", "A fence. Now to persuade the goats."),
    "think.oven.1": ("De l'argile, du feu, de la patience. J'ai les deux premiers.",
                     "Clay, fire, patience. I have the first two."),
    "think.oven.2": ("Nous mangeons à huit dans deux bols. Il est temps.",
                     "Eight of us eat out of two bowls. It is time."),
    "think.bowl.1": ("Mon premier bol. Il penche, comme ma cabane. C'est un style.",
                     "My first bowl. It leans, like my cabin. It is a style."),
    "think.forest.1": ("La forêt de l'est. De quoi bâtir pour tout le monde.",
                       "The eastern forest. Enough to build for everyone."),
    "think.forest.2": ("Un arbre coupé, un arbre planté. La colline y tient.",
                       "One tree cut, one tree planted. The hill insists."),
    "think.slope.1": ("La pluie emporte la colline. J'ai coupé sans replanter.",
                      "The rain is taking the hill away. I cut and did not plant."),
    "think.family.1": ("La dernière épave. Pim n'a rien dit de tout le chemin.",
                       "The last wreck. Pim said nothing all the way."),
    "think.family.2": ("Du linge sèche sur le mât. C'est bon signe, le linge.",
                       "Washing on the mast. Washing is a good sign."),
    "think.tree.1": ("Le grand arbre voit tout. J'aimerais avoir son avis.",
                     "The great tree sees everything. I would like its opinion."),
    "think.top.1": ("D'ici, on dirait un vrai village. Restons un peu.",
                    "From here, it looks like a real village. Let us stay a while."),
    "think.season.1": ("Douze bouches. Basile a recompté : toujours douze.",
                       "Twelve mouths. Basile counted again: still twelve."),
    "think.season.2": ("Il faut des vivres pour une saison entière.", "We need food for a whole season."),
    "think.ore.1": ("Joss dit que la falaise brille. Joss dit beaucoup de choses.",
                    "Joss says the cliff glitters. Joss says a lot of things."),
    "think.ore.2": ("Allons quand même voir.", "Let us go and look, all the same."),
    "think.vein.1": ("Rouge, lourd, froid. Ce n'est pas de la pierre.", "Red, heavy, cold. This is not stone."),
    "think.circle.1": ("Des pierres debout, pour savoir quand semer.", "Standing stones, to know when to sow."),
    "think.circle.2": ("Et parce que c'est beau. Surtout parce que c'est beau.",
                       "And because it is beautiful. Mostly because it is beautiful."),
    "think.village.1": ("Un village. Je cherchais juste du bois sec.", "A village. I was only looking for dry wood."),
    "think.village.2": ("Demain, on verra ce que la falaise a dans le ventre.",
                        "Tomorrow, we shall see what the cliff is made of."),
    "think.rain.1": ("Il pleut, et le toit tient. Je n'ose pas le féliciter.",
                     "It rains, and the roof holds. I dare not praise it."),
    "think.hungry.1": ("Quelqu'un a faim. On le voit à sa façon de regarder les chèvres.",
                       "Someone is hungry. It shows in the way they look at the goats."),
    # --- Basile
    "name.basile": ("Basile", "Basile"),
    "basile.count": ("Un feu, une cabane, deux personnes. Je compte juste ?",
                     "One fire, one cabin, two people. Do I count right?"),
    "me.three": ("Trois, avec vous.", "Three, with you."),
    "basile.name": ("Basile. Je tenais les comptes d'un navire. Ils sont au fond.",
                    "Basile. I kept a ship's accounts. They are at the bottom."),
    "basile.hands": ("Je sais tout compter, et rien faire de mes dix doigts.",
                     "I can count anything, and do nothing with my ten fingers."),
    "basile.ask": ("Vous avez une question. Peut-être deux.", "You have a question. Possibly two."),
    "basile.more": ("C'est noté. Ensuite ?", "Noted. Next?"),
    "ask.basile_skill": ("Rien du tout, vraiment ?", "Nothing at all, really?"),
    "ask.basile_sea": ("Qu'avez-vous vu, en mer ?", "What did you see, out at sea?"),
    "ask.basile_come": ("Venez, il y a du poisson.", "Come, there is fish."),
    "basile.skill_1": ("Additionner. Soustraire. Avoir froid.", "Adding. Subtracting. Being cold."),
    "basile.skill_2": ("Montrez-moi un geste. J'apprends vite et je me plains peu.",
                       "Show me how. I learn fast and complain little."),
    "basile.sea_1": ("Trois épaves, sur la côte nord. L'une d'elles fumait.",
                     "Three wrecks, on the north shore. One of them was smoking."),
    "basile.sea_2": ("De la fumée, donc des gens. Je les ai notés dans ma tête.",
                     "Smoke, therefore people. I made a note of them in my head."),
    "basile.how_many": ("Combien de poissons ?", "How many fish?"),
    "me.about": ("Assez pour trois. À peu près.", "Enough for three. More or less."),
    "basile.about": ("À peu près… Il va falloir que je m'asseye.", "More or less… I need to sit down."),
    "basile.works": ("Prendre, poser, recompter. C'est presque de la comptabilité.",
                     "Take, put down, count again. It is nearly accounting."),
    "basile.season": ("J'ai compté trois fois. Il manque des vivres, et un crayon.",
                      "I counted three times. We lack food, and a pencil."),
    "basile.thirteen": ("Treize, avec la noix de coco. Je tiens mes comptes.",
                        "Thirteen, with the coconut. I keep proper accounts."),
    # --- Joss
    "name.joss": ("Joss", "Joss"),
    "joss.late": ("Vous tombez bien. On allait manger les bottes.", "Good timing. We were about to eat the boots."),
    "me.smoked": ("J'ai du poisson fumé.", "I have smoked fish."),
    "joss.name": ("Alors gardez vos bottes. Joss, marin. Cinquante ans de mer.",
                  "Then keep your boots. Joss, sailor. Fifty years at sea."),
    "joss.ask": ("Allez-y. À mon âge, on aime qu'on demande.", "Go on. At my age, one likes to be asked."),
    "joss.more": ("Et avec ça ?", "What else?"),
    "ask.joss_wrecks": ("C'est votre premier naufrage ?", "Is this your first shipwreck?"),
    "ask.joss_hull": ("Vous savez réparer une coque ?", "Can you mend a hull?"),
    "ask.joss_come": ("Venez au chaud, tous les trois.", "Come and get warm, all three of you."),
    "joss.wrecks_1": ("Le troisième. Le premier, c'était le brouillard. Le deuxième, moi.",
                      "The third. The first was the fog. The second was me."),
    "joss.wrecks_2": ("Celui-ci, c'est votre île. Elle n'est sur aucune carte.",
                      "This one is your island. It is on no map."),
    "joss.hull_1": ("J'en ai recousu plus que de chaussettes.", "I have sewn up more of them than socks."),
    "joss.hull_2": ("Donnez-moi du bois et ne me parlez pas. Enfin, un peu.",
                    "Give me wood and do not talk to me. Well, a little."),
    "joss.crew_1": ("Vous entendez, les gars ? Au chaud.", "Hear that, lads? Warm."),
    "joss.crew_2": ("Ils ne disent rien, mais ils reniflent de joie.", "They say nothing, but those are happy sniffles."),
    "joss.again": ("La mer est calme. C'est louche.", "The sea is calm. I do not trust it."),
    "joss.ore_1": ("Là-haut, dans la falaise. Ça brille quand le soleil descend.",
                   "Up there, in the cliff. It glitters when the sun goes down."),
    "joss.ore_2": ("J'ai connu un homme qui en a fait une ancre. Belle ancre.",
                   "I knew a man who made an anchor of it. Fine anchor."),
    "joss.vote": ("Il faut quelqu'un pour décider. Je vote pour qui a fait le premier feu.",
                  "Someone has to decide. I vote for whoever made the first fire."),
    # --- Salome, and Pim
    "name.salome": ("Salomé", "Salomé"), "name.pim": ("Pim", "Pim"),
    "salome.hush": ("Chut. Pim dort.", "Hush. Pim is asleep."),
    "pim.sleeps": ("Oui. Je dors.", "Yes. I am asleep."),
    "me.not_asleep": ("Alors bonjour à qui ne dort pas.", "Then hello to whoever is not."),
    "salome.name": ("Salomé, herboriste. J'ai sauvé mes graines avant mes chaussures.",
                    "Salomé, herbalist. I saved my seeds before my shoes."),
    "salome.ask": ("Que voulez-vous savoir ? Tout bas.", "What would you like to know? Quietly."),
    "salome.more": ("Oui ? Toujours tout bas.", "Yes? Still quietly."),
    "ask.salome_child": ("C'est votre enfant ?", "Is this your child?"),
    "ask.salome_cures": ("Qu'est-ce que vous soignez ?", "What do you treat?"),
    "ask.salome_come": ("Il y a de la place chez nous.", "There is room at our place."),
    "salome.child_1": ("Non. Nous avons partagé une planche. Ça crée des liens.",
                       "No. We shared a plank. It brings people together."),
    "salome.child_2": ("Ses parents étaient sur l'autre bateau. Pim regarde la mer.",
                       "The parents were on the other ship. Pim watches the sea."),
    "salome.cures_1": ("Les fièvres, les coupures, et les gens qui disent que ça va.",
                       "Fevers, cuts, and people who say they are fine."),
    "salome.cures_2": ("Vous, par exemple. Montrez-moi cette main.", "You, for instance. Show me that hand."),
    "salome.earth": ("Et de la terre ? De la vraie ?", "And soil? Real soil?"),
    "me.earth": ("Plein. Surtout dans mes chaussures.", "Plenty. Mostly in my shoes."),
    "salome.plant": ("Parfait. Nous allons planter tout ça.", "Perfect. We shall plant it all."),
    "pim.dog": ("Je ne dors plus. Il y a un chien ?", "I am awake now. Is there a dog?"),
    "me.goats": ("Il y a des chèvres. C'est presque un chien.", "There are goats. That is nearly a dog."),
    "salome.garden": ("Un trou, une graine, de l'eau. Et n'allez pas regarder toutes les heures.",
                      "A hole, a seed, some water. And do not go and look every hour."),
    "salome.again": ("Respirez. Buvez. Asseyez-vous. C'est gratuit.", "Breathe. Drink. Sit down. It is free."),
    "pim.again": ("J'ai trouvé un crabe. Il m'a trouvé aussi.", "I found a crab. It found me, too."),
    "pim.goats_1": ("J'ai donné un nom à toutes les chèvres.", "I gave every goat a name."),
    "pim.goats_2": ("Elles s'appellent toutes Capitaine.", "They are all called Captain."),
    # --- Pim's family
    "name.anouk": ("Anouk", "Anouk"), "name.tiago": ("Tiago", "Tiago"),
    "anouk.who": ("Qui est là ? Nous avons une grand-mère, et elle mord !",
                  "Who is there? We have a grandmother, and she bites!"),
    "pim.mum": ("Maman ?", "Mum?"),
    "anouk.pim": ("Pim. Pim !", "Pim. Pim!"),
    "tiago.grown": ("Tu as grandi. Ce n'est pas raisonnable.", "You have grown. That is not reasonable."),
    "me.sea": ("Je vais regarder la mer un moment.", "I shall go and look at the sea for a while."),
    "anouk.thanks": ("Attendez. Comment vous remercier ?", "Wait. How can we thank you?"),
    "me.cook": ("Quelqu'un sait cuisiner autre chose que du poisson ?", "Can anyone cook something other than fish?"),
    "tiago.baker": ("Je suis boulanger.", "I am a baker."),
    "me.bread": ("Bon. Maintenant, moi aussi, je pleure.", "Right. Now I am crying, too."),
    "anouk.again": ("Pim dort. Pour de vrai, cette fois.", "Pim is asleep. For real, this time."),
    "tiago.again": ("Trouvez-moi du blé, un jour. Je m'occupe du reste.",
                    "Find me some wheat, one day. I shall see to the rest."),
    # --- Maelle, who has been here longest
    "maelle.hut_1": ("Une hutte, c'est une coque à l'envers. Je m'occupe du toit.",
                     "A hut is a hull upside down. I shall see to the roof."),
    "maelle.hut_2": ("Tenez le poteau, je fais le reste. Et dites-moi si c'est lourd.",
                     "Hold the post, I will do the rest. And tell me if it is heavy."),
    "maelle.forest": ("Il faut vingt ans pour faire un mât. Plantons-en deux ensemble.",
                      "It takes twenty years to make a mast. Let us plant two together."),
    "maelle.hamlet": ("Rien ne coule, rien ne brûle. Et vous, vous avez mangé ?",
                      "Nothing sinks, nothing burns. And you, have you eaten?"),
    "maelle.twelve": ("Douze. Au début, il n'y avait que vous, un feu et une noix de coco.",
                      "Twelve. At first, there was only you, a fire and a coconut."),
    "maelle.carried": ("Moi aussi. Des deux mains.", "So do I. With both hands."),
    "me.nothing": ("Je n'ai rien dit.", "I did not say anything."),
    "pim.chief": ("Oui, Chef.", "Yes, Chief."),
    # --- titles
    "title.age1": ("Âge 1 : la pierre", "Age 1: stone"),
    "title.age1.words": ("Un hameau autour d'un feu.", "A hamlet around a fire."),
    "title.age1.end": ("Chef de village", "Head of the village"),
    "title.age1.end.words": ("Douze personnes, un feu, et une falaise qui brille.",
                             "Twelve people, a fire, and a cliff that glitters."),
    # --- what there is to do
    "goal.basile": ("Un deuxième radeau", "A second raft"),
    "goal.basile.talk": ("Accueillir celui qui débarque", "Welcome whoever is landing"),
    "goal.show": ("Montrer un geste", "Show how it is done"),
    "goal.show.do": ("Couper des palmes devant Basile", "Cut palm leaves in front of Basile"),
    "goal.show.ask": ("Lui confier ce travail", "Leave that work to him"),
    "goal.huts": ("Un toit pour chacun", "A roof for everyone"),
    "goal.huts.hut": ("Huttes : {value} / 2", "Huts: {value} / 2"),
    "goal.net": ("Le premier filet", "The first net"),
    "goal.net.tie": ("Nouer le filet", "Tie the net"),
    "goal.net.haul": ("Le jeter dans le lagon, puis le remonter", "Cast it in the lagoon, then haul it in"),
    "goal.smoke": ("De quoi garder le poisson", "A way to keep fish"),
    "goal.smoke.build": ("Bâtir le fumoir", "Build the smokehouse"),
    "goal.smoke.fish": ("Poissons fumés : {value} / 6", "Smoked fish: {value} / 6"),
    "goal.joss": ("L'épave qui fume", "The smoking wreck"),
    "goal.joss.plank": ("Planches pour la coque : {value} / 6", "Planks for the hull: {value} / 6"),
    "goal.joss.talk": ("Parler au vieux marin", "Talk to the old sailor"),
    "goal.salome": ("L'épave fleurie", "The wreck in bloom"),
    "goal.salome.plank": ("Planches pour la coque : {value} / 6", "Planks for the hull: {value} / 6"),
    "goal.salome.talk": ("Parler tout bas", "Talk quietly"),
    "goal.garden": ("Un potager", "A vegetable garden"),
    "goal.garden.sow": ("Graines semées : {value} / 6", "Seeds sown: {value} / 6"),
    "goal.garden.water": ("Arroser", "Water them"),
    "goal.goats": ("Presque un chien", "Nearly a dog"),
    "goal.goats.fence": ("Bâtir l'enclos", "Build the pen"),
    "goal.goats.goat": ("Chèvres ramenées : {value} / 2", "Goats brought in: {value} / 2"),
    "goal.oven": ("Un four d'argile", "A clay oven"),
    "goal.oven.clay": ("Argile : {value} / 6", "Clay: {value} / 6"),
    "goal.oven.bake": ("Cuire un premier bol", "Bake a first bowl"),
    "goal.forest": ("La forêt de l'est", "The eastern forest"),
    "goal.forest.wood": ("Bois : {value} / 20", "Wood: {value} / 20"),
    "goal.forest.plant": ("Arbres plantés : {value} / 5", "Trees planted: {value} / 5"),
    "goal.family": ("La dernière épave", "The last wreck"),
    "goal.family.plank": ("Planches pour la coque : {value} / 8", "Planks for the hull: {value} / 8"),
    "goal.family.talk": ("Laisser Pim passer devant", "Let Pim go first"),
    "goal.tree": ("Vue d'en haut", "The view from above"),
    "goal.tree.build": ("Une plateforme dans le grand arbre", "A platform in the great tree"),
    "goal.tree.climb": ("Y monter", "Climb up to it"),
    "goal.season": ("Des vivres pour une saison", "Food for a season"),
    "goal.season.food": ("Vivres : {value} jours", "Food: {value} days"),
    "goal.ore": ("La falaise qui brille", "The cliff that glitters"),
    "goal.ore.find": ("Chercher l'éclat dans la falaise", "Look for the glitter in the cliff"),
    "goal.circle": ("Le cercle de pierres", "The circle of stones"),
    "goal.circle.stone": ("Pierres dressées : {value} / 12", "Stones raised: {value} / 12"),
    "goal.circle.gather": ("Rejoindre les autres au coucher du soleil", "Join the others at sunset"),
    # --- what the hands can do
    "do.meet": ("Aller à sa rencontre", "Go and meet them"),
    "do.show": ("Confier ce travail", "Leave this work to them"),
    "do.net": ("Nouer le filet", "Tie the net"), "do.cast_net": ("Jeter le filet", "Cast the net"),
    "do.haul": ("Remonter le filet", "Haul in the net"),
    "do.cut_stone": ("Tailler la pierre", "Cut the stone"),
    "do.smoke": ("Suspendre le poisson", "Hang up the fish"),
    "do.mend": ("Réparer la coque", "Mend the hull"), "do.clay": ("Ramasser de l'argile", "Gather clay"),
    "do.fruit": ("Cueillir des fruits", "Pick fruit"), "do.herb": ("Cueillir des herbes", "Pick herbs"),
    "do.sow": ("Semer", "Sow"), "do.water": ("Arroser", "Water"), "do.pull": ("Récolter", "Harvest"),
    "do.goat": ("Mener la chèvre", "Lead the goat"), "do.bake": ("Cuire", "Bake"),
    "do.plant_tree": ("Planter un arbre", "Plant a tree"), "do.climb": ("Monter", "Climb"),
    "do.ore": ("Gratter la roche", "Scrape the rock"), "do.raise": ("Dresser la pierre", "Raise the stone"),
    "do.store": ("Ranger à l'entrepôt", "Put into the store"),
    "do.talk_basile": ("Parler à Basile", "Talk to Basile"), "do.talk_joss": ("Parler à Joss", "Talk to Joss"),
    "do.talk_salome": ("Parler à Salomé", "Talk to Salomé"), "do.talk_pim": ("Parler à Pim", "Talk to Pim"),
    "do.talk_anouk": ("Parler à Anouk", "Talk to Anouk"), "do.talk_tiago": ("Parler à Tiago", "Talk to Tiago"),
    "gain.cut_stone": ("+{value}  Pierre taillée", "+{value}  Cut stone"), "gain.clay": ("+{value}  Argile", "+{value}  Clay"),
    "gain.fruit": ("+{value}  Fruits", "+{value}  Fruit"), "gain.vegetable": ("+{value}  Légumes", "+{value}  Vegetables"),
    "gain.herb": ("+{value}  Herbes", "+{value}  Herbs"), "gain.leather": ("+{value}  Cuir", "+{value}  Leather"),
    "gain.smoked_fish": ("+{value}  Poisson fumé", "+{value}  Smoked fish"), "gain.ore": ("+{value}  Minerai", "+{value}  Ore"),
    # --- what just happened, and what is wrong
    "say.learnt": ("Le geste est appris", "The gesture is learnt"),
    "say.nobody_free": ("Personne n'est libre.", "Nobody is free."),
    "say.hut_built": ("Une hutte de plus", "One more hut"), "say.net_made": ("Filet de pêche", "Fishing net"),
    "say.smoke_built": ("Le fumoir fume", "The smokehouse is smoking"), "say.hull_mended": ("La coque est réparée", "The hull is mended"),
    "say.sprouted": ("Ça pousse !", "It grows!"), "say.pen_built": ("L'enclos est fermé", "The pen is closed"),
    "say.oven_built": ("Le four tire bien", "The oven draws well"), "say.tree_built": ("La plateforme tient", "The platform holds"),
    "say.arrived": ("Habitants : {value}", "Inhabitants: {value}"),
    "say.no_roof": ("Quelqu'un dort dehors.", "Someone sleeps outside."),
    "say.hungry": ("On a faim au village.", "The village is hungry."),
    "say.store_full": ("L'entrepôt est plein.", "The store is full."),
    "say.spring": ("Le printemps", "Spring"), "say.summer": ("L'été", "Summer"),
    "say.autumn": ("L'automne", "Autumn"), "say.winter": ("L'hiver", "Winter"),
    # --- the notebook: what can be built, who does what, what it is all worth
    "plan.hut": ("Hutte", "Hut"), "plan.hut.words": ("Un toit pointu, une porte basse. Attention au front.",
                                                       "A pointed roof, a low door. Mind your head."),
    "plan.smoke": ("Fumoir", "Smokehouse"), "plan.smoke.words": ("Le poisson y entre frais et en sort sage.",
                                                                   "Fish go in fresh and come out wise."),
    "plan.garden": ("Potager", "Vegetable garden"), "plan.garden.words": ("Six rangs, de l'eau, de la patience.",
                                                                            "Six rows, water, patience."),
    "plan.pen": ("Enclos", "Pen"), "plan.pen.words": ("Pour que les chèvres restent. En principe.",
                                                        "So that the goats stay. In principle."),
    "plan.oven": ("Four d'argile", "Clay oven"), "plan.oven.words": ("Des bols aujourd'hui, du pain un jour.",
                                                                       "Bowls today, bread one day."),
    "plan.jetty": ("Ponton", "Jetty"), "plan.jetty.words": ("Pour débarquer les pieds secs.", "To land with dry feet."),
    "plan.path": ("Chemin", "Path"), "plan.path.words": ("Là où tout le monde passe déjà.", "Where everyone walks already."),
    "plan.platform": ("Plateforme", "Platform"), "plan.platform.words": ("Vingt marches, et toute l'île.",
                                                                           "Twenty steps, and the whole island."),
    "plan.circle": ("Cercle de pierres", "Circle of stones"), "plan.circle.words": ("Douze pierres, une par personne.",
                                                                                      "Twelve stones, one each."),
    "book.people": ("Les habitants", "The inhabitants"), "book.free": ("Sans travail", "Nothing to do"),
    "book.worth": ("Valeur des réserves : {value}", "Worth of the stores: {value}"),
    "book.food": ("Vivres : {value} jours", "Food: {value} days"),
    "work.palms": ("Coupe des palmes", "Cuts palm leaves"), "work.wood": ("Coupe du bois", "Cuts wood"),
    "work.stone": ("Taille la pierre", "Cuts stone"), "work.fish": ("Pêche au filet", "Fishes with a net"),
    "work.smoke": ("Fume le poisson", "Smokes fish"), "work.garden": ("Soigne le potager", "Tends the garden"),
    "work.goats": ("Garde les chèvres", "Minds the goats"), "work.clay": ("Tourne des bols", "Makes bowls"),
    "work.carry": ("Porte des charges", "Carries loads"),
}

WORDS = {language: {key: pair[number] for key, pair in _WORDS.items()} for number, language in enumerate(("fr", "en"))}


def clashes():
    """What is wrong with this age beside the one before it, in the same game: a name used twice, a step without words."""
    import words_sea
    found = []
    for before in (words, words_sea):
        found += [f"{before.__name__} has {name} already" for name in (*TALKS, *THOUGHTS) if name in before.TALKS or name in before.THOUGHTS]
        found += [f"{before.__name__} has {key} already" for key in _WORDS if key in before.WORDS["fr"]]
    found += [f"the step {step} has no goal" for step in STEPS[:-1] if f"goal.{step}" not in _WORDS]
    found += [f"{who} has no name" for who in CAST if f"name.{who}" not in _WORDS]
    begun = {*MEETINGS, *THOUGHTS.values(), *(talk for talks in AGAIN.values() for talk, _ in talks)}
    led = {to for lines, answers in TALKS.values() for to in (*(to for _, to, *_ in answers), *(
        one["line"]["to"] for _, _, *more in lines for one in more if "to" in one.get("line", {})))}
    found += [f"nothing begins {talk}" for talk in TALKS if talk not in begun | led]
    return found


if __name__ == "__main__":
    wrong = words.problems(TALKS, THOUGHTS, _WORDS, SPEAKERS) + clashes()
    print("\n".join(wrong) or f"ok: {len(_WORDS)} texts in 2 languages, {len(TALKS)} talks")
    sys.exit(bool(wrong))
