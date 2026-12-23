# L'interface pendant le jeu (`gamekit.hud`)

Ce qu'un jeu montre par-dessus son monde : ce qu'on vise, ce qu'on porte, ce qu'on vient de gagner, ce qu'il y a à faire, l'heure, un carnet, ce que les gens disent. Discret : une chose n'est là que lorsqu'elle sert, et sa boîte a la largeur de ses mots, dans toutes les langues. Pensé pour une vue à la première personne ; presque tout sert ailleurs.

Comme le reste de [`tools/gamekit`](GAMEKIT.md), c'est un script Python qui écrit des entités en JSON et des images. [`games/interface3d`](../games/interface3d) est le modèle à copier : un matin clair et une nuit sur une plage. C'est un banc d'essai : l'histoire, les missions et les textes du jeu sont ceux de `games/ilot`.

```python
from gamekit import Kit, Theme
from gamekit.hud import Hud

kit = Kit(GAME, Theme(font="font"), options=())
hud = Hud(kit, ["wood", "stone"])                 # les images de ce qu'on porte (gamekit/icons.py)
scene += hud.device() + hud.aim()
scene += hud.stores({"wood": "wood", "stone": "stone"})
scene += hud.gains({"wood": ("wood", "gain.wood")})
scene += hud.goals({"step_fire": ("goal.fire", [("goal.fire.logs", "logs", "rules.Number.value", 2)])})
hud.save_art()
kit.save_game(manifeste, {"plage": scene}, {"fr": {**Hud.WORDS["fr"], **mots}},
              bindings={**touches, **Hud.BINDINGS, **Hud.FINGERS})
```

## Les pièces

| Appel | Ce qu'on voit | Ce qu'il lit |
| --- | --- | --- |
| `device()` | rien : sait si le joueur tient un clavier, une manette ou un écran tactile | les actions de `Hud.BINDINGS` |
| `aim(hidden)` | un point, un anneau quand il y a quelque chose à utiliser, et la touche avec ce qu'elle fait | l'`interact3d.Aim` de l'œil |
| `stores({étiquette: image})` | ce qu'on porte, et seulement ce qu'on a | `reserve.Reserve.amount` |
| `gains({étiquette: (image, mots)})` | « +2 Bois », un moment ; deux gains rapprochés s'additionnent | le même nombre, par `ui.Gain` |
| `goals({bascule: (titre, lignes)})` | l'étape en cours, ses lignes, leurs coches | `toggle.Toggle.on` et le champ de chaque ligne |
| `time(étiquette, champ)` | le jour et l'heure, un soleil ou une lune | des heures depuis le premier minuit |
| `gauge(mots, étiquette, champ, …)` | une barre, montrée par `when` tant qu'elle sert | n'importe quel champ |
| `news(mots, action)` | une grande nouvelle, un moment | une action |
| `thoughts()`, `talk(…)` | une pensée qui passe, ou ce que quelqu'un dit pendant qu'on joue (son nom d'abord, si la réplique a un orateur et un `hold`) ; un dialogue et ses réponses | le module [`dialogue`](DIALOGUES.md) |
| `Hud(faces={nom: PNG})` | le portrait de qui parle, à gauche de la boîte ; celui qui porte le nom de l'orateur est son visage habituel, une réplique en demande un autre avec `{"line": {"face": "nom"}}` | `dialogue.SpeakerFace` ; un orateur sans portrait n'en montre pas |
| `leans_in(large, serré, ouverture, fermeture)` | la vue se rapproche de qui parle, puis revient | l'angle de la caméra (`camera3d.Camera.fov`) |
| `notebook(pages, …)` | une page de carnet : un dessin, des mots, ce qu'il faut ; au doigt, ses flèches tournent les pages (`turns`) | une bascule, un nombre, les réserves |
| `touch(boutons)` | un manche, des boutons ronds, le regard au doigt ; seulement sur un écran tactile | `touch_controls` |

Un menu ne doit pas s'ouvrir par-dessus des boîtes vides : `hud.away()` puis `hud.put_away(entités)` rangent l'interface pendant la pause du kit et à la fin d'un chapitre. `hud.lines(dialogues)` et `hud.speakers(couleurs)` font les répliques à partir de tables (`games/ilot/tools/words.py`).

`Hud.when(étiquette, champ, bas, haut)` donne les composants de ce qui n'est montré que pendant qu'un nombre est entre deux autres. Les couleurs et les tailles sont dans `Look`, à remplacer d'un bloc : `Hud(kit, look=MonLook())`.

## La mise en page et la simulation

`ui.stack` range tout à chaque tick. Au moment de dessiner, `ui.frame` range une seconde fois, pour que des mots écrits depuis aient tout de suite leur place et leur boîte ; puis `ui.put_back` rend aux entités leurs positions du tick. L'état simulé ne dépend donc pas du nombre d'images affichées : deux machines qui n'affichent pas au même rythme gardent le même.

## Trois pièges

- **L'ordre des modules** : `sprite2d` avant `text2d`, sinon les images passent sur les textes ; puis `ui`, qui range les piles une fois les textes à jour ; `dialogue` après `ui`.
- **Un seul maître pour `transform2d.Hidden`** sur une entité : `toggle.ShownBy`, `phase.ShowIn`, `bind.ShownWhen` ou `dialogue.ShownWhile`, jamais deux.
- **Une pile cachée ne cache pas ce qu'elle range** : chaque chose rangée porte ses propres composants d'affichage.
