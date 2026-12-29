# Îlot, l'âge 0

Un naufragé se réveille sur une plage. Il taille une hachette, allume un feu, pêche, abat des palmiers, bâtit une cabane, passe une première nuit, répare la barque de l'épave, rame jusqu'au radeau de Maëlle, la ramène et dresse un grand feu que quelqu'un, au large, finira par voir. C'est le premier âge du jeu décrit dans [`docs/ilot/`](ilot/GDD.md), et le jeu de référence d'une **histoire complète à la première personne**.

```
geplay games/ilot/game.json
gerun games/ilot/game.json --test
```

## Jouer

| Action | Clavier et souris | Manette |
| --- | --- | --- |
| Regarder | souris | stick droit |
| Marcher, courir, sauter | ZQSD ou WASD, Maj gauche, Espace | stick gauche, son bouton, bouton du bas |
| Se servir de ce qu'on regarde, ramasser, parler | E | bouton de gauche |
| Se servir de ce qu'on tient (frapper, lancer, poser) | clic gauche | gâchette droite |
| Ramer et virer, assis dans la barque | ZQSD ou WASD ; clic gauche au début du coup pour aller plus vite | stick gauche, gâchette droite |
| Rentrer la ligne, renoncer à poser, débarquer | clic droit ou R | bouton de droite |
| Changer d'outil | 1 (hachette), 2 (canne), Tab (le suivant) | bouton du haut |
| Le carnet des recettes | B, puis la souris ou les flèches et Entrée | Retour (Select), puis la croix et le bouton du bas |
| Le sac | I ; clic pour déplacer, E ou clic droit pour utiliser, G pour jeter | stick droit enfoncé, puis X et LB |
| Tourner un plan | molette ou T | boutons d'épaule |
| Pause | Échap | Start |

Ce qui se fabrique vient du carnet trouvé sur la plage ; la recette suivie est en haut à droite. Rien d'autre n'est demandé : le feu et la broche sont des recettes aussi, et ce qu'on peut faire d'une chose se lit en la regardant ([AGE0_LIBRE.md](ilot/AGE0_LIBRE.md)). Le temps passe tout seul. L'aide du bas de l'écran dit quoi faire de ce qu'on tient, jusqu'à ce qu'on l'ait fait une fois.

## Comment il est fait

Tout est en JSON, écrit par des scripts ; aucun C++ n'est propre au jeu.

| Script (`games/ilot/tools/`) | Ce qu'il écrit |
| --- | --- |
| `make_game.py` | le manifeste, les deux scènes (`title`, `age_0`), les modèles et les sons utilisés ; à lancer dans WSL (les polices viennent de `/usr/share/fonts`) |
| `story.py` | les étapes, les lieux, les plans de la cabane et du grand feu, la barque à réparer, la fin |
| `sea.py`, `maelle.py` | le sauvetage : le signe au large, la barque qui navigue, le radeau, les gestes de Maëlle |
| `tasks.py` | les tâches de Maëlle : où l'on marche autour du camp, les lieux de travail, ses allers et retours, sa nuit |
| `book.py` | le carnet des recettes : où on le trouve, ce qu'il fait, quand on peut l'ouvrir |
| `bag.py` | le sac : ce qu'on porte, ce qu'on mange, prend en main ou jette |
| `hands.py` | la hachette, le maillet, la canne et le choix d'un emplacement ; la pêche vient de `games/gestes3d` |
| `hud.py`, `words.py`, `words_sea.py` | l'écran, les menus, les pensées et les conversations, en français et en anglais |
| `atmosphere.py` | ce qu'on entend et ce qui bouge autour de l'histoire : l'orage, les pas selon le sol, les oiseaux, la source et la marmite, l'épave, les chantiers |
| `play.py` | les scénarios, écrits par un robot qui joue (voir plus bas) |
| `play_cases.py`, `play_needs.py` | les situations où deux règles se croisent, et la faim et la soif : le même robot, à partir d'une partie sauvée |

L'île est dans `games/ilot/tools/land.py` : l'anse de `games/ile3d`, au bout d'une île bien plus grande, avec trois îles voisines à portée de pont. Sa jungle et son ciel viennent de `games/ile3d` ; `make_game.py` les reprend au lieu de les copier.

L'anse est d'abord fermée par ce qu'on voit : deux falaises qui finissent dans la mer, les récifs, et derrière la colline une forêt trop dense. Cette forêt est en quatre zones, chacune avec son nom (`thicket_north`, `thicket_west`, `thicket_hill`, `thicket_south`). Un `scatter3d.Clearing` qui vise une zone y ouvre un passage ; retirer la zone l'ouvre en entier.

### Les faits et la liste

Ce qui arrive sur l'île suit des **faits** (`has_shelter`, `raft_there`, `has_met`, `she_is_home`…) : des bascules `toggle.Toggle`, ouvertes par l'action qui les rend vraies (`shelter_built`, `rested`, `met`, `home_told`…). Les heures passent seules (`days.py`).

La liste à l'écran est à part : `story.STEPS`, une ligne après l'autre. Chacune a sa bascule `step_<nom>`, de `begin_<nom>` à `done_<nom>` ; `story.FACTS` dit quel fait la coche, et une ligne déjà vraie est passée aussitôt. Seuls le premier feu et le premier repas attendent encore la leur.

`book.py` a les recettes du carnet : leur coût, ce qui les débloque, leur image. Un bâtiment y a aussi son plan (`story.plan`), actif quand c'est la recette choisie.

### Ce qu'on voit, et ce qui le fait

| Ce qu'on voit | Ce qui le fait |
| --- | --- |
| Ce qu'on porte, et ce qu'une construction demande | `reserve.Reserve`, une par matière |
| Les mains : vides, hachette, canne, ligne à l'eau, plan, rames | une seule `phase.Phase`, et des `phase.Transition` désactivées tant qu'un outil n'est pas trouvé |
| Le palmier qu'on abat, ses rondins posés sur la pente | `strike3d` (étapes et résistance), `terrain3d.OnGround` sur des morceaux attachés |
| La cabane et le grand feu, vus en transparence puis bâtis | `build3d`, `model3d.Model.opacity` |
| La mer, les ombres, les heures du jour | `water3d`, `postfx.Effects.film`, `blend` |
| La barque, le radeau, Maëlle à bord | `boat3d`, `ride3d`, `water3d` ([GESTES.md](GESTES.md#naviguer)) |
| Maëlle et ses réponses, les pensées | `dialogue` |
| Maëlle au travail : le chemin et les tournées, puis elle qui suit à pied | `jobs`, `nav2d`, `production` sur une grille `grid2d` ; `fps3d.WalkTo`, `animation3d` |
| Le gain au ramassage, les menus | `tools/gamekit` ([HUD.md](HUD.md), [GAMEKIT.md](GAMEKIT.md)) |

### L'orage et les sons

Deux nombres de 0 à 1 mènent l'orage. `weather` est la pluie qui tombe. `front`, plus lent, est ce qui l'accompagne : nuages, brume, vent, houle, palmiers. Il monte avant la première goutte et redescend après la dernière. Tout le reste les suit par des `bind.Bind` : pour changer l'orage, changer une borne dans `atmosphere.front()`.

- **Un chantier sonne tout seul.** `pieces.site()` ajoute à la fin de chaque étape son bruit et sa poussière, choisis d'après ce que l'étape coûte (pierre, toile, palmes, bois). Chaque étape lève aussi l'action `<nom>_up_<numéro>`.
- **La fin de l'âge** : `great_fire()` et `house_hearth()` sont des morceaux du grand feu et de la maison ; `ending()` porte la conque qui répond du large, le radeau de Basile, les jours qui filent et le titre noté dans le carnet.
- **Une pièce fermée** donne à son air le tag `<nom>_air` et s'ajoute à `atmosphere.ROOMS` : on y marche sur des planches, et la pluie y tape sur le toit.
- Les sons viennent de `make_sounds.py`, qui les mesure et écrit leur page d'écoute ([soundkit](../tools/soundkit/)).

## La sauvegarde

La partie est gardée au début de chaque étape, et quand on revient au titre par la pause ([PLATFORM.md](PLATFORM.md)) ; « Continuer » la reprend au même endroit, au même moment du jour. Fermer la fenêtre rend la dernière étape commencée. « Nouvelle partie » demande confirmation, et n'efface rien tant que la première étape n'est pas finie.

Le retour au titre a son action à lui, `leave` : la pause demande la sauvegarde, et part quand elle est écrite. Ce qui attend au moment de sauver est sauvé aussi, donc rien ne doit être en train de partir vers une autre scène à ce moment-là.

## Les scénarios

`play.py` lance `gerun --play` ([TESTING.md](TESTING.md#écrire-un-scénario-en-jouant--gerun---play)) et joue pour de vrai : il lit la position des choses, marche, vise, pêche, bâtit, répond à Maëlle, puis écrit les entrées qu'il a données. Après un changement de placement ou de réglage, on le relance au lieu de corriger des ticks à la main :

```
python games/ilot/tools/play.py build/release/runner/gerun the_first_noon                    # jusqu'au premier repas
python games/ilot/tools/play.py build/release/runner/gerun the_whole_age --trips             # tout l'âge, voyage par voyage
python games/ilot/tools/play.py build/release/runner/gerun the_whole_age --from piles_up     # le même, depuis le grand feu
```

Il dit, étape par étape, la durée, les voyages, les palmiers abattus, l'attente, les outils cassés et la jauge la plus basse. Il n'enregistre un scénario qu'avec `--keep`. Chaque étape laisse sa partie sauvée dans `plays/`, à côté de `gerun` : `--from ÉTAPE` repart de là, tant que le jeu n'a pas changé depuis.

`the_first_morning`, `the_first_noon` et `the_first_days` s'arrêtent au feu, au repas et à la première nuit ; `the_whole_age` va du titre à la fin.

Les autres scénarios repartent d'une partie sauvée de `games/ilot/saves/`, prise juste avant une étape de `the_whole_age` (clé `saved_game`, [TESTING.md](TESTING.md)) :

```
python games/ilot/tools/play_cases.py build/release/runner/gerun the_rack      # l'orage sans feu, la hachette cassée, les réserves défaites, Maëlle au travail…
python games/ilot/tools/play_needs.py build/release/runner/gerun the_sack      # s'évanouir, le sac laissé sur place, l'eau de la source
```

Une partie sauvée garde la scène telle qu'elle était : après un changement de règle, rejouer d'abord `the_whole_age --keep`, puis ces deux-là avec `--keep`, qui y recopient les parties dont ils ont besoin.

## Limites connues

- Pas de commandes tactiles.
- La durée pour un joueur n'est pas mesurée ; le robot, qui sait tout et n'hésite jamais, met environ 40 minutes.
