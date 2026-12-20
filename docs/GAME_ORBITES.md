# Orbites : un golf des étoiles fait de données

`games/orbites` est un mini-golf spatial de quarante-cinq trous, **sans une ligne de C++ propre au jeu**. On tire une comète en glissant le doigt ou la souris en arrière, comme une fronde ; l'attraction des mondes courbe sa course jusqu'à l'anneau d'arrivée.

```
geplay games/orbites/game.json
```

**Jouer.** Appuyer n'importe où, glisser en arrière, relâcher. Plus on glisse loin, plus la comète part vite. Un tracé montre le début de la trajectoire. Le clic droit abandonne un tir en préparation, `R` ou la flèche ronde recommence le trou, Échap met en pause.

## Les règles, et ce qui les réalise

| Dans le jeu | Dans les fichiers |
| --- | --- |
| Glisser en arrière pour viser et doser | `aim2d.Pull` (l'entité `hand`) ; trois `bind.Bind` donnent sa direction et sa force à la comète |
| La comète part, vole, se pose, rebondit, se perd ou arrive | `launch2d.Thrown` : `lands_on` (mondes), `bounces_on` (rochers), `lost_on` (trous noirs), `caught_by` (l'anneau) |
| Tous les mondes l'attirent à la fois, moins fort de loin | `gravity2d.Gravity` (`wells`, `all`) et un `gravity2d.Well` par monde (`fade` 2 : le carré de la distance) |
| Le tracé de visée | `launch2d.Forecast` : il refait le vol avec le code même de la simulation, donc il ne ment jamais (lunes, vents et rebonds compris). Sa longueur est une option du joueur (`aim_help`) |
| La trace du dernier vol, pour corriger le suivant | `launch2d.Trace` |
| Posée sur un monde, la comète repart de là et tourne avec lui ; perdue, elle revient d'où elle venait | `launch2d.Thrown` ; chaque tir compte pour un coup, perdu ou non |
| Lunes, anneaux et rochers qui tournent ou dérivent | `gravity2d.Orbit` (`flat` 0 : un aller-retour en ligne droite) |
| Les vents solaires | `area2d.Area` (`push_x`, `push_y`), un voile, des particules et trois chevrons qui s'allument dans le sens du vent |
| Trois étoiles par trou | `pickup.Pickup`, comptées par le `pickup.Collector` de la comète |
| Le par : le titre de l'écran de fin (Birdie, Dans le par…), et le numéro doré dans la liste des trous | `bind.Bind` du nombre de coups vers le numéro du texte ; `rules.Number` et un `records.Record` par trou |
| Titre, options, pause, choix du trou, sauvegarde, français et anglais, sons | [le kit commun](../tools/gamekit) |

Il n'y a pas de défaite : on joue autant de coups qu'il faut. Le par et les étoiles sont là pour qui veut revenir.

## Les cinq systèmes

| Système | Ce qui est nouveau |
| --- | --- |
| I. L'aube | des mondes qui attirent, et sur lesquels on peut faire escale |
| II. Les lunes | des lunes et des anneaux qui tournent : le moment du tir compte |
| III. Les gouffres | des trous noirs, qui attirent trois fois plus et ne rendent rien |
| IV. La ceinture | des rochers qui renvoient la comète, certains à la dérive |
| V. Les vents | des courants qui poussent, mêlés à tout ce qui précède |

## Écrire les trous

`games/orbites/tools/` contient tout ce qui fabrique le jeu, en Python 3 sans paquet à installer :

| Fichier | Rôle |
| --- | --- |
| `holes.py` | les quarante-cinq trous, quelques lignes chacun : mondes, anneau, lunes, rochers, vents, étoiles, par, et les tirs qui réussissent |
| `flight.py` | le vol de la comète, refait pas à pas comme le moteur : environ une milliseconde par tir |
| `solve.py` | le chercheur de tirs : le moins de coups possible, en ne gardant que des tirs qui réussissent encore quand la main tremble (± 1,2° et ± 2,5 % de force). Lancé seul, il prouve les quarante-cinq trous |
| `find_holes.py` | tire des trous au hasard et garde ceux qui valent la peine : pas de tir tout droit, trois étoiles atteignables |
| `scenes.py`, `words.py`, `plays.py` | les entités d'un trou, tous les textes, les scénarios |
| `art.py` | peint les mondes, les ciels, le trou noir, les rochers (quelques minutes) |
| `make_assets.py` | écrit scènes, préfabs, textes, sons, scénarios et `game.json` |

```
python3 games/orbites/tools/solve.py                     # les trous sont-ils tous faisables dans leur par ?
python3 games/orbites/tools/make_assets.py --no-sounds   # après un changement dans holes.py ou words.py
python3 games/orbites/tools/art.py worlds                # une image à refaire
```

Le par est le nombre de coups de la meilleure solution sûre, plus un (plus deux quand un seul coup suffit mais qu'il est difficile) : finir sous le par est toujours possible.

Les nombres de la physique (`flight.py` : vitesse, attraction, rebond) servent à la fois au simulateur et aux scènes. Les changer demande de chercher de nouveaux tirs.

## Les scénarios

`gerun games/orbites/game.json --test` joue **chaque trou** dans le vrai moteur avec les tirs du chercheur, en glissant un pointeur comme un joueur : l'anneau doit attraper la comète, dans le par. C'est la preuve que le simulateur et le moteur disent la même chose, y compris pour les lunes, les rebonds et les vents. D'autres scénarios couvrent une règle chacun : comète perdue, escale, rebond, tracé, tir trop faible ou abandonné, nouvel essai, pause, option du tracé, trous verrouillés, par dépassé, fin du voyage. Cinq se jouent sur un écran de téléphone ou de tablette.

Quarante trous sont marqués `long` : une passe rapide (`--quick`, la CI) ne joue que le premier de chaque système et toutes les règles. Après un changement de `gravity2d`, `launch2d` ou `area2d`, tout rejouer.
