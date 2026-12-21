# Rallumer la nuit : cent milliards d'étoiles

`games/rallumer_la_nuit` est un jeu incrémental **qui a une fin**, sans une ligne de C++ propre au jeu. Le ciel s'est éteint. Avec la flamme de sa lanterne, on réveille les étoiles une à une ; chacune réchauffe ses voisines, et la réaction court de plus en plus loin. La nuit ne s'arrête jamais : le ciel tourne et amène les étoiles à la flamme même quand on la laisse, et la carte du ciel s'ouvre par-dessus, à tout moment. Quand les cent milliards sont rallumées, le jeu est terminé.

```
geplay games/rallumer_la_nuit/game.json
```

![Une nuit vers la fin](img/rallumer_la_nuit.png)

| | Souris ou doigt | Clavier | Manette |
| --- | --- | --- | --- |
| Mener la flamme | la pointer | flèches, ZQSD (WASD) | l'un ou l'autre stick, croix |
| Ouvrir la carte du ciel | son bouton | Tab, M | Y |
| Choisir et acheter sur la carte | un clic | flèches et Entrée | croix et A |
| Fermer la carte | Retour au ciel | Échap | B |
| Pause | le bouton du coin | Échap, P | Start |

## Ce qu'il y a dedans

- **La nuit** ne finit pas. Une étoile chauffée s'allume, compte, laisse aussitôt sa poussière, et chauffe autour d'elle. Laissée seule, la flamme oscille autour du pointeur et le ciel qui tourne lui amène des étoiles.
- **Quatre sortes d'étoiles** : les petites, les dorées, les géantes rouges, les galaxies. Plus dures à allumer, elles valent plus et embrasent plus large.
- **La carte du ciel**, ouverte par-dessus la nuit qui continue (son bouton brille quand un achat est possible) : la poussière rallume **quatre constellations** de six étoiles. Chaque étoile est une amélioration à plusieurs niveaux, et ouvre la suivante. Une constellation entière donne son pouvoir.

  | Constellation | Ce qu'elle améliore | Entière |
  | --- | --- | --- |
  | Le Renard | la flamme : largeur, chaleur, étincelles qu'elle lance seule, feux follets | flamme plus large et plus vive |
  | Le Semeur | la chaîne : portée, souffle, densité, dorées, géantes, vitesse du ciel | le feu court plus loin |
  | La Lanterne | les aides : lanternes qui montent du lac, comètes, grand souffle toutes les vingt secondes | plus de lanternes, plus chaudes |
  | La Baleine | la valeur : x2, x3, x5, galaxies | tout compte triple |

- **Le ciel se souvient** : plus le total monte, plus il s'éclaire (étoiles lointaines, puis la Voie lactée et son reflet dans le lac).
- Titre, options, pause, sauvegarde, sons, français et anglais : le [kit commun](GAMEKIT.md).

## Comment c'est fait

| Ce qui se passe | Avec quoi |
| --- | --- |
| Les étoiles endormies, semées à mesure que le ciel tourne, et qui reviennent | `scatter2d.Scatter` (`again`), `scatter2d.Choice` (le poids de chaque sorte vient des achats) |
| La flamme qui chauffe, les lanternes, les comètes, les feux follets | `area2d.Area` sur `beam2d.Heat.amount` |
| La réaction en chaîne | `beam2d.Heat` fond → `waking_…` → `lighting_…` (`beam2d.Blast`) → `lit_…` ; l'attente de quelques pas (`spawner2d.Remains`) fait la vague |
| Compter une étoile une seule fois, en nombre exact | `rules.Once` sur deux `rules.Number` (64 bits : exact jusqu'à neuf millions de milliards) |
| Les améliorations | `reserve.Purchase` sur la carte, `stats.Level` et `stats.Modifier` la nuit (`times` pour ce qui double), lus par des `stats.Value` |
| Le ciel qui s'éclaire | un nombre de 0 à 1, une marche par dizaine, qu'un `bind.Bind` pose sur chaque plan |

Chaque sorte d'étoile est une suite de préfabs : `sleeping_`, `waking_`, `lighting_`, `lit_`. Aucun script : la chaîne vient de leurs effets les uns sur les autres.

## Régler le jeu

Tous les nombres sont en tête de `tools/make_assets.py` (puis `python3 games/rallumer_la_nuit/tools/make_assets.py --no-art --no-sounds`). Un prix ne s'écrit pas : on dit **quel jour** de la progression une amélioration doit arriver, et tous les combien ; la courbe (`FIRST`, `PACE`, `STEEPER`, `SHARE`) donne le reste.

`tools/balance.py` **joue la partie entière** dans le moteur, une minute à la fois, en achetant après chaque minute ce qui est le moins cher ; `sweep` balaie le ciel, `idle` laisse la souris au repos :

```
python3 games/rallumer_la_nuit/tools/balance.py build/play/runner/gerun.exe sweep
```

## Les images

`tools/art.py` calcule tout (numpy et Pillow) : ciel, Voie lactée en deux plans qui se répètent sans couture, montagnes, lac et reflet, promontoire, étoiles, figures. `tools/shapes.py` garde ce que les images et les scènes partagent : tailles, place de la lanterne, étoiles des constellations et leurs liens.
