# `ilot_gris` : banc d'essai des règles de la ville

**Ce n'est pas une version du jeu.** Le seul jeu Îlot est `games/ilot` ; celui-ci essaie les règles de la ville (délégation, production, population, fortune), vues d'en haut en formes simples. Ses commandes, ses objectifs et son style ne sont pas ceux du jeu. Il servira quand `games/ilot` arrivera à l'âge 1.

`games/ilot_gris` est le jalon J0 bis de la [roadmap d'Îlot](ilot/ROADMAP.md) : les âges 0 à 3 en formes simples, vus de dessus, pour vérifier **si faire, puis faire faire, est amusant** avant de fabriquer le moindre modèle. Le jeu décrit dans [ilot/GDD.md](ilot/GDD.md) et [ilot/AGES.md](ilot/AGES.md) viendra ensuite.

## Jouer

```powershell
cmake --preset platform
```

```powershell
cmake --build --preset platform --target geplay
```

```powershell
./build/platform/platform/sdl/geplay.exe games/ilot_gris/game.json
```

`--scene age_1`, `age_2` ou `age_3` démarre directement à cet âge, avec ce qu'une partie y aurait bâti.

| Commande | Effet |
| --- | --- |
| ZQSD, WASD ou flèches | marcher (la marche ne sort pas de la terre ferme) |
| Clic gauche | aller à la case cliquée |
| E ou Espace, maintenu | travailler ce qui est à côté |
| F | montrer le métier du lieu à un habitant libre, après l'avoir travaillé soi-même |
| R / T, Page haut / Page bas | accélérer / ralentir le temps (à partir de l'âge 1) |
| J / L, I / K, molette | tourner, zoomer |

L'objectif de l'âge et sa progression sont affichés à droite. Chaque lieu porte son nom quand on s'en approche ; un chantier montre, de près, ce qu'il a en réserve sur ce qu'il demande. Une barre verte montre l'avancement de ce qui s'y fait.

## La boucle

- **« Le premier, c'est toi »** : un lieu doit être travaillé un certain temps par le joueur avant que quelqu'un d'autre puisse apprendre son métier.
- **« L'œil du maître »** : un habitant travaille mieux quand le joueur est près de lui.
- **La délégation** monte d'un cran par âge : personne (âge 0), on montre un métier (âge 1), les chefs d'équipe embauchent (âge 2), des salaires et des routes commerciales (âge 3).
- **Trois voies vers la fortune** (produire, le prestige, la finance) et une **valeur des terrains** qui monte avec la beauté des jardins.

| Âge | Pour en sortir | Monument |
| --- | --- | --- |
| 0, le naufrage | la cabane, la barque de Maëlle, 30 bois | le grand feu |
| 1, la pierre | 12 habitants, 168 poissons, du minerai | le cercle de pierres |
| 2, le fer | 40 habitants, 30 outils, de l'argent | le phare |
| 3, l'argent et l'or | 120 habitants, 3 routes, 10 000 pièces | la banque (fin de l'acte I) |

## Comment c'est fait

Aucun C++ propre au jeu. La simulation vient de modules génériques ([ADR 0021](adr/0021-simulation-de-la-ville.md)) : `clock`, `nav2d`, `jobs`, `production`, `population`, `influence`, `ownership` ; les noms au-dessus des lieux, de `pin3d`.

- `tools/make_ilot.py` écrit tout le reste (manifeste, scènes, préfabs, scénarios, textes, entrées) : **on modifie le script, jamais le JSON**.
- **Un âge est des données** : un préfab `age_N` porte ses lieux, ses chantiers, ses conditions et ses objectifs.
- Les **quotas** (`QUOTAS`) arrêtent un atelier dont le stock est plein, pour que ses bras aillent ailleurs.

## Le robot

`tools/robot.py` joue le jeu sans fenêtre, avec des buts (`goals`) comme ceux qu'un joueur se donnerait, et mesure la durée de chaque âge, la part du temps où le joueur a les mains prises et la part de chaque voie. Il lui faut un `gerun` compilé, de préférence en Release :

```powershell
python3 games/ilot_gris/tools/robot.py --gerun C:/chemin/absolu/vers/gerun.exe --ticks 1944000
```

`--from 2` commence à l'âge 2, `--report fichier.md` écrit le rapport.

## Limites du prototype

- Formes grises : les modèles de `games/ilot/models/` ne sont pas encore branchés.
- Aucun son.
- La vue à la première personne (`fps3d`) n'est pas branchée.
- Les durées des âges sont plus courtes que les cibles d'[AGES.md](ilot/AGES.md) (voir le rapport du robot dans la PR).
