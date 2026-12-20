"""Every word of the game, in French and in English."""

SYSTEMS = [  # (name, what is new there)
    (("L'aube", "Dawn"), ("Chaque monde attire la comète.", "Every world pulls the comet.")),
    (("Les lunes", "The moons"),
     ("Les lunes tournent : choisissez le bon moment.", "Moons go round: pick your moment.")),
    (("Les gouffres", "The chasms"),
     ("Rien ne revient d'un trou noir.", "Nothing comes back from a black hole.")),
    (("La ceinture", "The belt"),
     ("La comète rebondit sur les rochers.", "The comet bounces off the rocks.")),
    (("Les vents", "The winds"),
     ("Le vent solaire pousse ce qui le traverse.", "The solar wind pushes what goes through it.")),
]
HOLES = [
    ("Premier envol", "First flight"), ("Le détour", "The detour"), ("Grand large", "Open sky"),
    ("La fronde", "The sling"), ("Escale", "Stopover"), ("Le col", "The pass"),
    ("Voisinage", "Neighbours"), ("La longue courbe", "The long bend"),
    ("Tour complet", "Full circle"),
    ("La ronde", "The round"), ("Marée haute", "High tide"), ("Croissant", "Crescent"),
    ("Chassé-croisé", "Crossing paths"), ("Clair de lune", "Moonlight"),
    ("L'horloge", "The clock"), ("Rendez-vous", "Rendezvous"), ("Éclipse", "Eclipse"),
    ("La grande valse", "The great waltz"),
    ("Au bord", "On the brink"), ("Le tourbillon", "The whirlpool"),
    ("L'œil noir", "The black eye"), ("Horizon", "Horizon"), ("La spirale", "The spiral"),
    ("Sans retour", "No return"), ("Le fil", "The thread"), ("Minuit", "Midnight"),
    ("Le cœur sombre", "The dark heart"),
    ("Gravier", "Gravel"), ("Billard", "Billiards"), ("La herse", "The portcullis"),
    ("Dérive", "Drift"), ("Le chas", "The needle's eye"), ("Éboulis", "Rockfall"),
    ("Par la bande", "Off the cushion"), ("Le tamis", "The sieve"),
    ("La carambole", "The long carom"),
    ("Vent arrière", "Tailwind"), ("L'ascendance", "The updraft"), ("Cerf-volant", "The kite"),
    ("Bourrasque", "The gust"), ("Les alizés", "Trade winds"), ("Vent debout", "Headwind"),
    ("La traversée", "The crossing"), ("Tempête", "The storm"), ("Retour au port", "Homecoming"),
]
SCORES = [  # strokes under or over the par, from two under to three over
    ("Eagle !", "Eagle!"), ("Birdie !", "Birdie!"), ("Dans le par", "Par"),
    ("Un de plus", "Bogey"), ("Deux de plus", "Double bogey"), ("Arrivé !", "Made it!"),
]
HINTS = {  # by hole: how to play, said while nothing has been thrown
    1: ("Glissez en arrière, visez, relâchez.", "Drag back, aim, let go."),
    2: ("Posée sur un monde, la comète repart de là.", "Landed on a world, the comet leaves from "
                                                       "there."),
    3: ("Tirez plus ou moins loin : la force change.", "Drag more or less: the power changes."),
}
ROMAN = ("I", "II", "III", "IV", "V")
OTHERS = {
    "game.name": ("Orbites", "Orbites"),
    "hud.strokes": ("Coups {value}", "Strokes {value}"),
    "hud.par": ("Par {value}", "Par {value}"),
    "levels.choose": ("Choisir un trou", "Choose a hole"),
    "levels.gold": ("En doré : réussi dans le par", "In gold: made within the par"),
    "kit.levels": ("Les trous", "Holes"),
    "kit.next": ("Trou suivant", "Next hole"),
    "kit.won": ("Arrivé !", "Made it!"),
    "options.aim_help": ("Tracé de visée", "Aiming path"),
    "options.aim_help.none": ("Aucun", "None"),
    "options.aim_help.short": ("Court", "Short"),
    "options.aim_help.usual": ("Normal", "Normal"),
    "options.aim_help.long": ("Long", "Long"),
    "end.title": ("La comète est rentrée", "The comet is home"),
    "end.journey": ("Cinq systèmes, quarante-cinq escales.", "Five systems, forty-five stops."),
    "end.more": ("Reste-t-il des étoiles derrière vous ?", "Any stars left behind?"),
    "end.thanks": ("Merci d'avoir joué.", "Thank you for playing."),
}


def french(words):
    """No line may start with ! ? or : — the space before them does not break."""
    for mark in "!?:":
        words = words.replace(f" {mark}", f"\u00a0{mark}")
    return words


def words():
    """{"fr": {key: words}, "en": {...}}; the scores come last and follow each other, as a number
    picks one (see make_assets.score)."""
    both = dict(OTHERS)
    for n, (name, new) in enumerate(SYSTEMS, 1):
        both[f"system.{n}"] = tuple(f"{ROMAN[n - 1]} · {one}" for one in name)
        both[f"system.{n}.new"] = new
    for n, name in enumerate(HOLES, 1):
        both[f"hole.{n:02}"] = tuple(f"{n}. {one}" for one in name)
    for n, hint in HINTS.items():
        both[f"hint.{n}"] = hint
    for n, score in enumerate(SCORES):
        both[f"score.{n}"] = score
    return {"fr": {key: french(pair[0]) for key, pair in both.items()},
            "en": {key: pair[1] for key, pair in both.items()}}
