# Profondeurs : un jeu d'expéditions minières, fait de données

`games/profondeurs` est un jeu complet, pour PC : une foreuse descend dans une mine qui n'est jamais deux fois la même, creuse, remonte vendre son minerai avant la panne, et achète des améliorations qui restent. Cinq couches, cinq dangers, dix reliques et une fin. Comme les autres jeux du dépôt, il n'a **pas une ligne de C++ qui lui soit propre**.

```
geplay games/profondeurs/game.json
```

| Commande | Clavier et souris | Manette |
| --- | --- | --- |
| Piloter, viser avec le foret | flèches, ZQSD ou WASD | stick gauche, croix |
| Monter | haut, Z ou W | stick vers le haut, A |
| Forer | Espace ou clic gauche, tenu | gâchette droite, X |
| Phare | F ou clic droit | Y |
| Pause, options | Échap ou P | Start |

## Une expédition

On part de la plateforme du camp. Quatre jauges : le **carburant** (monter et forer le vident), la **coque**, la **chaleur** du foret (au rouge, elle ronge la coque), la **soute**. Revenir se poser sur la plateforme vend la cargaison. Tomber en panne ou perdre la coque coûte la cargaison, jamais les améliorations ni les crédits. La nuit, la mine se referme : l'expédition suivante en ouvre une autre.

| Couche | Minerais | Danger |
| --- | --- | --- |
| Les Racines (0 à 216 m) | charbon, cuivre | l'eau : elle freine, use la coque et suit le tunnel |
| Les Galeries (216 à 456 m) | fer, argent | les éboulements : un rocher tombe dès qu'on creuse dessous |
| La Forge (456 à 696 m) | or, rubis | la lave coule dans les tunnels, la roche chauffe |
| Les Poumons (696 à 936 m) | améthyste, platine | une poche de gaz ouverte siffle, puis explose |
| Le Silence (936 à 1 176 m) | luminite, diamant | des créatures viennent au phare : l'éteindre les laisse où elles sont |

Chaque couche cache un **sceau** et une **page** du journal d'Ada Vern, descendue quatre-vingts ans plus tôt. Une aiguille les montre de près, et le carnet du camp les garde. Les cinq sceaux ouvrent la porte, tout au fond sous le camp : c'est la fin.

## Les nombres, et leur simulateur

Tous les nombres sont dans [`tools/balance.py`](../games/profondeurs/tools/balance.py) : dureté des roches, valeur des minerais, effet et prix de chaque niveau d'amélioration, dégâts. Le même fichier joue toute la partie sur le papier :

```
python3 games/profondeurs/tools/balance.py
```

Il compte aujourd'hui 35 expéditions et 3,1 heures pour tout acheter, avec la dernière couche à partir de la 19e. `make_assets.py` **refuse d'écrire le jeu** si ce calcul trouve un mur (plus de deux expéditions sans achat), un raccourci (la dernière couche rentable avant la moitié de la partie, la troisième avec l'engin de départ), une expédition de plus de 11 minutes ou une couche qui ne sert pas. C'est un modèle d'un joueur moyen, pas une partie jouée : il dit que les pentes sont bonnes, pas que le jeu est amusant.

`tools/scan.py` joue pour de vrai, sans fenêtre, des dizaines de mines différentes : aucune ne doit être bloquée au départ. Il finit par la descente complète, du camp à la porte et à la fin.

```
python3 games/profondeurs/tools/scan.py build/dev/runner/gerun 1 40
```

## Ce qui le réalise

| Dans le jeu | Dans les fichiers |
| --- | --- |
| La mine de 3 000 × 12 000 unités, cinq roches l'une sur l'autre | cinq `terrain2d.Terrain` `stacked` de 300 × 240 cases, `toughness` ; `Look.blend` fond une roche dans la suivante |
| Une mine nouvelle à chaque expédition | le nombre d'expéditions, sauvegardé, donne par `bind.Bind` la graine des terrains et des `scatter2d.Scatter` |
| Forer use la roche, chauffe et consomme | `terrain2d.Digger` (`rate`), dont `effort` nourrit un `reserve.Gain` (chaleur) et un `reserve.Drain` (carburant) |
| Les minerais pris dans la roche | `terrain2d.Embedded` : on ne ramasse que ce qui est dégagé ; `pickup.Pickup` `needs_room` : soute pleine, il reste là |
| Le poids en crédits de la cargaison, la vente | `reserve.Yield`, deux `reserve.Reserve` `Persistent`, `reserve.Transfer` |
| Les améliorations | `reserve.Purchase` (prix qui monte, plafond), leur niveau gardé par `records.Record` et traduit par un `bind.Bind` (`power` donne la courbe) |
| Eau et lave | `terrain2d.Liquid` (`harm`), `Immersed` sur l'engin |
| Rocher, gaz, créatures | `gravity2d` et `area2d.Area` dont la force suit la vitesse ; `Embedded.opened`, `spawner2d.Remains`, `Digger` ; `attractor2d.Attractor` éteint avec le phare |
| L'obscurité propre à chaque couche | `tween2d.Track` dont l'horloge est la hauteur de la caméra, sur `light2d.Ambient` |
| Les reliques, la porte | `scatter2d` d'une seule rangée, dont la chance tombe à 0 une fois la relique trouvée ; `area2d.Area` allumée par le nombre de sceaux |
| Titre, options, pause, sauvegarde, sons | le kit commun, [GAMEKIT.md](GAMEKIT.md) (`tools/front.py`, `tools/noises.py`) |

## Les fichiers sont générés

```
python3 games/profondeurs/tools/make_assets.py            tout (une minute)
python3 games/profondeurs/tools/make_assets.py --data     sans refaire images ni sons
```

Python 3 seul. `balance.py` les nombres, `texts.py` les textes (français, anglais), `paint.py` les images, `noises.py` les sons, `mine.py` la mine et l'engin, `camp.py` et `front.py` les écrans, `trials.py` les scénarios.

## Les scénarios

`gerun games/profondeurs/game.json --test` joue un scénario par règle : forer (droit, et dans les quatre diagonales, là où la coque passe le plus juste), chauffer et refroidir, remonter, tomber en panne, remplir la soute, vendre, perdre sa cargaison, acheter, garder ses améliorations ; l'eau, les rochers, la lave, le gaz, les créatures avec et sans phare ; les reliques et le carnet ; la porte fermée puis ouverte, jusqu'au bout de la fin ; nouvelle partie, continuer, effacer, pause, abandon. La plupart se jouent dans de petites scènes d'essai (`test_*`, un bloc de roche et une seule chose dessous). La grande descente, du camp à la porte dans la vraie mine puis jusqu'à la fin, est trop longue pour un scénario (chaque contrôle du dépôt les rejoue tous) : c'est `scan.py` qui la joue.

## Le temps de calcul

Mesuré le 20 décembre 2026 sur un Ryzen 7 3700X (compilation optimisée, sans fenêtre, pendant que d'autres compilations tournaient) : la vraie mine, 360 000 cases, se charge en 0,2 s environ, puis coûte **environ 3 ms par tick** en forant sans arrêt du camp au fond, pour un budget de 16,7 ms. Seules les formes proches de ce qu'on creuse sont refaites, et les liquides sautent les rangées sèches.

## L'exporter

```
scripts\export.cmd games\profondeurs\game.json
```
