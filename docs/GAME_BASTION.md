# Bastion : un donjon à tenir, trois routes qui y mènent

`games/bastion` est un jeu de défense **sans une ligne de C++ propre au jeu**. Un donjon se dresse au milieu d'une vallée ; des pillards y viennent par trois routes, du nord, de l'ouest et de l'est, parfois par plusieurs à la fois. On bâtit à côté des routes avec l'or qu'ils laissent, on améliore, on revend, on renforce le donjon lui-même, et on tient quinze vagues.

```
geplay games/bastion/game.json
```

La logique est sur un plan ; elle est dessinée pour l'instant en 2D, vue de dessus. Elle sera dessinée en volume (caméra en plongée, lumière, brouillard) sans changer une règle : c'est la phase 2, qui attend le socle 3D.

On touche (ou on clique) une case libre pour y bâtir ce qui est choisi (des archers au départ), une construction pour la sélectionner (améliorer, vendre). Les boutons du bas choisissent la construction (les touches 1 à 5 aussi) et appellent la vague suivante (espace). Échap met en pause.

À la manette : le stick gauche promène un curseur de case en case (les flèches aussi), le bouton du bas bâtit ou sélectionne, la croix et L1 choisissent la construction, le bouton du haut améliore, celui de gauche vend, R1 appelle la vague, Start met en pause.

## Ce qui le distingue de `tower_defense`

| | `tower_defense` | `bastion` |
| --- | --- | --- |
| Ce qu'on défend | une base au bout d'une route | un donjon au centre, qui **tire lui-même** et qu'on **renforce** (deux améliorations, qui le réparent) |
| D'où viennent les ennemis | une seule route | **trois routes**, de longueurs différentes ; une vague peut venir de plusieurs portes à la fois |
| Ce qu'on bâtit | quatre tours | archers (rapides), baliste (son carreau **traverse une file**), catapulte (zone), **brasier** (pas de tir : il brûle et ralentit tout autour), **ferme** (pas de défense : de l'or à chaque vague tenue) |
| Les ennemis | quatre | cinq, dont des **blindés** (`health.armor`) que les flèches entament à peine |
| Le décor | rochers | falaises, un étang, la colline du donjon (relief dessiné, en volume en phase 2) |
| L'habillage | | titre, pause, écrans de fin, sons et musique (`tools/gamekit`) |

## Les règles, et ce qui les réalise

| Dans le jeu | Dans les fichiers |
| --- | --- |
| Une vallée de 15 × 11 cases, toujours entière à l'écran, entre la barre du haut et celle de la boutique | `grid2d.Grid`, `camera2d.CameraFit` (marges), `transform2d.Anchor` |
| Trois routes, les falaises et l'étang, où l'on ne bâtit pas | une entité par case avec `grid2d.Blocked` ; chaque route est une suite de `path2d.Waypoint` (listes `path` : `north`, `west`, `east`) |
| Chaque groupe d'une vague part de sa porte | `waves.WaveGroup.from` : l'étiquette (`gate_north`…) de l'entité où il est créé |
| Un pillard suit sa route ; au donjon, il le blesse et disparaît | `path2d.PathFollower` (`end_target` : l'entité de `tag.Tag` « base », `end_damage`) ; un préfab par genre de pillard et par route (`raider_north`, `shield_east`…) |
| Cinq pillards : pillard, éclaireur (rapide), porte-bouclier (blindé 2), bélier (blindé 3, blesse cinq fois), seigneur de guerre (600 points de vie, blesse vingt fois) | `health.Health` (`armor`), `economy.Bounty`, `path2d.PathFollower`, `collision2d.Collider` |
| Le donjon tire, a les vies de la partie, se renforce (et se répare) mais ne se vend pas | préfabs `keep_1` à `keep_3` : `autofire.AutoFire`, `health.Health` (`on_zero` : `lose`), `economy.Upgradable` sans `Sellable` ; le bouton « Vendre » s'éteint quand il n'y a rien à rendre (`bind.Bind` sur `ui.Button.enabled`) |
| Archers, baliste, catapulte à trois niveaux | `autofire.AutoFire`, un tir par niveau (`combat2d.Projectile` : `pierce`, `splash_radius`, `homing`) |
| Le brasier brûle et ralentit ce qui passe près de lui | `combat2d.ContactDamage` (`round`, `cooldown`, `speed_factor`) sur un `Collider` de la taille de son rayon ; des braises (`particles2d.Emitter`) |
| La ferme rapporte à chaque vague tenue | `rules.OnAction` sur `wave_cleared`, qui ajoute son revenu à la `reserve.Reserve` du portefeuille |
| L'or : primes, prix, remboursement (six dixièmes de ce qui a été payé) | `reserve.Reserve` de `gold`, `economy.Bounty`, `Upgradable`, `Sellable` |
| Bâtir, sélectionner, améliorer, vendre | `economy.Placer` et `grid2d.GridCursor` sur la même entité (la « main ») |
| Le choix de la construction, et la marque sous son bouton | cinq boutons, chacun faisant trois `rules.OnAction` (`Placer.prefab`, `Placer.price`, la place de la marque) |
| Construction choisie, construction de dernier niveau | `phase` : `build`, `chosen`, `chosen_last` ; `phase.ShowIn` sur les boutons |
| Quinze vagues, la suivante à la demande ; la dernière tenue gagne, le donjon tombé perd | `waves.WaveController` (`all_cleared_action` : `win`), écrans de fin du kit (`level_end`) |
| Titre, pause, options, nouvelle partie | `tools/gamekit` (`title`, `pause`, `level_end`) |

## Les images, les scènes et les sons sont générés

```
python3 games/bastion/tools/make_assets.py              # tout (dans WSL : les polices viennent de /usr/share/fonts)
python3 games/bastion/tools/make_assets.py --no-sounds  # sans recalculer la musique
python3 games/bastion/tools/make_assets.py --no-art     # sans redessiner les images
```

Le script dessine les pièces (constructions, donjon, pillards, portes, rochers, tirs) et le terrain entier de la vallée (herbe, routes, colline, étang), puis écrit les préfabs, les scènes, les scénarios, les textes, les sons et `game.json`. Les nombres du jeu (prix, portées, cadences, pillards, vagues, routes, relief) sont au début du script : on équilibre en changeant une ligne et en relançant.

## Les scénarios

`gerun games/bastion/game.json --test` joue trente scénarios : l'état de départ, le titre, l'achat (le prix, la manette, le refus faute d'or, rien sur les routes, les falaises, l'étang ni le donjon), le choix par touche et par bouton, un écran de téléphone tenu droit, la sélection, l'amélioration et la vente (avec leurs refus et leurs boutons), le donjon renforcé et réparé qui ne se vend pas, chaque arme (la zone de la catapulte, le carreau qui traverse, le blindage qui émousse les flèches, le brasier qui brûle et ralentit, la ferme qui paie), une vague par porte, la vague tenue, la dernière qui fait gagner, le seigneur de guerre, le donjon qui tombe, rien de bâti après la défaite, « Réessayer » et la pause. Des scènes d'essai (`scenes/test_*.json`) sont le vrai jeu avec peu de pillards ; trois scénarios longs sont marqués `long`.

## Ce que le jeu a demandé au moteur

`waves.WaveGroup.from` : un groupe peut partir de l'entité qui porte une étiquette (une porte, une grotte, un bord de carte) au lieu de l'endroit du contrôleur ; les groupes d'une même vague peuvent ainsi venir de lieux différents. Tests : `modules/waves/tests/test_waves_ring.cpp`.

## Limites connues

- Le dessin est provisoire, vu de dessus ; la phase 2 le remplace par des volumes en plongée.
- L'équilibre des quinze vagues est une première passe, sans simulateur de parties (comme `tools/balance.py` de `derniere_lueur`) ; il se règle dans `make_assets.py`.
- Pas de barre de vie par pillard, ni d'anneau de portée à la sélection.
- Rien n'annonce d'avance de quelle porte viendra la vague suivante.
