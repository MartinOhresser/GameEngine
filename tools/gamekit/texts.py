"""The words the menus of every game need, in French and in English. A game changes one by giving
its own under the same key (Kit.texts)."""

# key: (French, English). A space that does not break goes before ! ? : in French.
COMMON = {
    "kit.title": ("Titre du jeu", "Name of the game"),
    "kit.continue": ("Continuer", "Continue"),
    "kit.play": ("Jouer", "Play"),
    "kit.new_game": ("Nouvelle partie", "New game"),
    "kit.options": ("Options", "Options"),
    "kit.quit": ("Quitter", "Quit"),
    "kit.back": ("Retour", "Back"),
    "kit.yes": ("Oui", "Yes"),
    "kit.no": ("Non", "No"),
    "kit.erase": ("Effacer la progression\u00a0?", "Erase your progress?"),
    "kit.pause": ("Pause", "Paused"),
    "kit.resume": ("Reprendre", "Resume"),
    "kit.restart": ("Recommencer", "Restart"),
    "kit.levels": ("Niveaux", "Levels"),
    "kit.to_title": ("Écran titre", "Title screen"),
    "kit.next": ("Niveau suivant", "Next level"),
    "kit.won": ("Réussi\u00a0!", "Well done!"),
    "kit.lost": ("Perdu", "You lost"),
    "kit.retry": ("Réessayer", "Try again"),
    "kit.number": ("{value}", "{value}"),
    "kit.none": ("", ""),
    "options.display": ("Affichage", "Display"),
    "options.display.full": ("Plein écran", "Full screen"),
    "options.display.window": ("Fenêtré", "Window"),
    "options.display.borderless": ("Sans bordure", "Borderless"),
    "options.size": ("Taille", "Size"),
    "options.vsync": ("Synchronisation verticale", "Vertical sync"),
    "options.frame_rate": ("Images par seconde", "Frames a second"),
    "options.unlimited": ("Sans limite", "Unlimited"),
    "options.volume_master": ("Volume général", "Master volume"),
    "options.volume_music": ("Musique", "Music"),
    "options.volume_effects": ("Effets", "Effects"),
    "options.language": ("Langue", "Language"),
    "options.language.fr": ("Français", "Français"),
    "options.language.en": ("English", "English"),
    "options.on": ("Oui", "On"),
    "options.off": ("Non", "Off"),
    "options.half": ("Un peu", "A little"),
    "options.interface_size": ("Taille de l'interface", "Interface size"),
    "options.mouse_speed": ("Sensibilité de la souris", "Mouse sensitivity"),
    "options.camera_shake": ("Secousses de l'image", "Screen shake"),
    "options.percent": ("{value}\u00a0%", "{value}%"),
    "options.controls": ("Commandes", "Controls"),
    "options.reset_keys": ("Touches par défaut", "Default keys"),
    "input.waiting": ("Appuyez sur une touche…", "Press a key…"),
    "input.key.space": ("Espace", "Space"),
    "input.key.return": ("Entrée", "Enter"),
    "input.key.left": ("Gauche", "Left"),
    "input.key.right": ("Droite", "Right"),
    "input.key.up": ("Haut", "Up"),
    "input.key.down": ("Bas", "Down"),
    "input.key.left_shift": ("Maj gauche", "Left shift"),
    "input.key.right_shift": ("Maj droite", "Right shift"),
    "input.key.left_ctrl": ("Ctrl gauche", "Left ctrl"),
    "input.key.right_ctrl": ("Ctrl droite", "Right ctrl"),
    "input.key.tab": ("Tab", "Tab"),
    "input.key.escape": ("Échap", "Escape"),
    "input.mouse.left": ("Clic gauche", "Left click"),
    "input.mouse.right": ("Clic droit", "Right click"),
    "input.mouse.middle": ("Clic du milieu", "Middle click"),
}
LANGUAGES = ("fr", "en")


def word(key, language):
    """A common word in a language; English for one the kit does not speak."""
    if key not in COMMON:
        return None
    return COMMON[key][LANGUAGES.index(language) if language in LANGUAGES else 1]
