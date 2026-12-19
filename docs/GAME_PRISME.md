# Prisme : un puzzle de lumière, fait de données

`games/prisme` est un jeu complet **sans une ligne de C++ propre au jeu** : 60 niveaux en 5 mondes, pour téléphone (tenu droit) et PC.

```
geplay games/prisme/game.json
```

On touche un miroir : il tourne d'un huitième de tour. Quand tous les cristaux sont allumés, le niveau est gagné. Souris ou doigt ; au clavier, les flèches choisissent une case et Entrée la touche ; R recommence, H montre l'indice, Échap met en pause. Les mêmes actions ont leurs boutons de manette dans `input.json` ; **elles n'ont pas été essayées avec une vraie manette**.

## Les cinq mondes

| Monde | Ce qu'il apporte | Niveaux |
| --- | --- | --- |
| Aube | les miroirs : ils renvoient, ou laissent passer le rayon qui longe leur tranche | 1 à 12 |
| Braise | les cristaux relais : allumés, ils émettent à leur tour, dans le sens de leur pointe | 13 à 24 |
| Spectre | les couleurs : chaque cristal veut la sienne, exactement ; vitres teintées ; prismes qui séparent le blanc | 25 à 36 |
| Sceaux | les portes : fermées tant que le cristal qui porte le même signe est éteint | 37 à 48 |
| Dérive | les pièces qui bougent : miroirs sur rail, lampes qui tournent | 49 à 60 |

Aucun texte n'explique les règles : le premier niveau d'un monde ne montre que sa nouveauté, et un doigt désigne la pièce à toucher.

**Étoiles.** Trois si l'on ne dépasse pas le nombre minimal de coups (écrit en haut de l'écran), deux jusqu'à une moitié de plus, une sinon. L'indice montre où va chaque pièce ; le regarder une première fois coûte trois coups. Après le niveau 60, la fin : un cristal par niveau, aussi vif que ses étoiles.

## Ce qui réalise quoi

| Dans le jeu | Dans les fichiers |
| --- | --- |
| Le plateau, toujours en entier à l'écran | `grid2d.Grid`, `camera2d.CameraFit` avec des marges pour l'interface, `window.adapt` |
| Toucher une pièce | `grid2d.Press` (son action), `GridCursor.pressed_on` (laquelle) |
| Elle tourne d'un cran | `rules.OnAction` ajoute 45 à son `tween2d.Settle.toward`, qui mène `transform2d.Rotation.angle` |
| Le miroir renvoie la lumière | `collision2d.Shape` avec `local` : un segment qui tourne avec l'entité |
| Les rayons et leur couleur | `beam2d.Beam` (`kinds` : rouge, vert, bleu) ; une vitre est un `beam2d.Filter` |
| Un cristal s'allume | `beam2d.Heat` : `takes` (ses couleurs), `all` (toutes à la fois), `only` (et rien d'autre), `hot` |
| Un relais émet | `bind.Bind` de `Heat.hot` vers `Beam.on` de la même entité |
| Le prisme sépare | trois `Beam`, chacun allumé par un `Bind` avec `mask` sur `Heat.kinds` du prisme |
| Une porte s'ouvre | `Bind` de `Heat.hot` du cristal vers `collision2d.Collider.layer` de la porte (une couche qui n'arrête rien) |
| Un miroir glisse | un `rules.Number` qui avance d'un coup à chaque toucher, lu par un `tween2d.Track` (`clock`) qui donne la case ; `GridPos.glide` fait le mouvement |
| Le niveau est gagné | `grid2d.Zone` compte les cristaux allumés ; un `Settle` monte pendant qu'ils le sont tous : une lumière qui ne fait que passer ne gagne pas |
| Titre, options, pause, pages de niveaux, sauvegarde, sons | `tools/gamekit` ([GAMEKIT.md](GAMEKIT.md)) |

## Les niveaux

`tools/levels.txt` les écrit, une case par mot ; la légende est dans `tools/board.py` :

```
== 2-2
ov .  .  .  0
.  .  .  .  .
.  .  .  .  .
.  .  .  .  .
.  .  .  .  ^
2  .  .  .  o
```

`0` à `3` : un miroir et son état de départ ; `> v < ^` : une lampe ; `o` : un cristal (`ov` émet vers le bas, `or` veut du rouge, `o:a` ouvre la porte `D:a`) ; `fr` : une vitre rouge ; `P>` : un prisme ; `rail / 4,5 4,4` sous le plateau : un miroir sur rail et ses arrêts.

- **Le solveur** (`solve`) suit la lumière comme le moteur. Il choisit les pièces dans l'ordre où la lumière les rencontre, les moins chères d'abord : la première solution trouvée est la plus courte. Un niveau sans solution arrête la génération.
- **La difficulté** mêle le nombre de coups et le nombre de choix à examiner ; chaque monde va du plus facile au plus dur.
- **Trouver un plateau** : `python3 games/prisme/tools/find_levels.py [GRAINE] [ESSAIS] [MONDES]` part d'un plateau résolu, le dérange, et garde le meilleur pour chaque place.
- **Ajouter un niveau** : l'écrire dans `levels.txt`, puis `python3 games/prisme/tools/make_assets.py` (dans WSL ; `--art` et `--sounds` refont images et sons). La scène, les étoiles, l'indice et le scénario suivent. Le kit est réglé pour 60 niveaux (`Kit(levels=60)`) et la fin en annonce 60 : à changer aussi.

Tout le reste de `games/prisme` est généré par ce script : modifier `tools/`, jamais les JSON.

## Les tests

`gerun games/prisme/game.json --test` joue 81 scénarios :

- `solve_M_NN` : chaque niveau, gagné par la solution du solveur avec trois étoiles. Si le moteur et le solveur ne voyaient pas la lumière de la même façon, il échouerait.
- `on_a_...` : cinq niveaux sur l'écran de quatre téléphones et d'une tablette (`"screen"`), et le titre sur un long téléphone.
- Les menus et les règles : nouvelle partie, reprise, niveaux fermés, pages de mondes, pause, options, clavier, indice, étoiles perdues, fin.
