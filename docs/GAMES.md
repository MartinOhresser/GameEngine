# Les jeux du dépôt, et ce qu'ils montrent

Avant d'écrire un jeu, cherche ici celui qui fait déjà ce dont tu as besoin : il montre comment les modules se combinent, et sa doc dit ce qui réalise chaque chose. Ce qu'offrent les modules eux-mêmes se lit dans le catalogue (`gectl catalog`), jamais dans une liste figée.

Certains de ces dossiers ne sont pas des jeux mais des exemples ou des essais (`sparks`, `pilot`, `move_sprite`, `kit_demo`, `gestes3d`, `ile3d`) : leur manifeste dit `"listed": false`, et le lanceur ne les montre pas ([MANIFEST.md](MANIFEST.md)).

## Par besoin

| Besoin | Jeu de référence | À lire |
| --- | --- | --- |
| Un jeu minimal fait de données seules | `games/sparks` | [MANIFEST.md](MANIFEST.md) |
| Bouger au clavier, voir des carrés | `games/move_sprite`, `games/pilot` | [PLATFORM.md](PLATFORM.md) |
| Ramasser des objets, un score | `games/coin_dash` | [AUTHORING.md](AUTHORING.md) |
| Sprites, caméra qui suit, murs, HUD, menus, inventaire, texte par langue | `games/treasure_run` | [RENDERING.md](RENDERING.md), [UI.md](UI.md) |
| Carnet de fabrication : recettes par catégories, silhouettes, recette suivie | `games/kit_demo` (l'atelier) | [GAMEKIT.md](GAMEKIT.md#le-carnet-de-fabrication) |
| Gravité, rebonds, monde généré sans fin, mort, meilleur score sauvegardé | `games/doodle_jump` | [DOODLE_JUMP.md](DOODLE_JUMP.md) |
| Le même, de côté (défilement horizontal) | `games/sideways_jump` | [SIDEWAYS_JUMP.md](SIDEWAYS_JUMP.md) |
| Une grille, des tuiles qui glissent, des gestes au doigt | `games/game_2048` | [GAME_2048.md](GAME_2048.md) |
| **Un puzzle de lumière** : rayons qui rebondissent et ont une couleur, pièces qu'on touche pour les tourner, portes, 60 niveaux écrits en texte et prouvés par un solveur, une page de niveaux par monde | `games/prisme` | [GAME_PRISME.md](GAME_PRISME.md) |
| Un jeu de plateau à tours : pièces, coups légaux, échec, promotion | `games/chess` | [GAME_CHESS.md](GAME_CHESS.md) |
| Stratégie : chemins, tourelles, vagues, économie | `games/tower_defense` | [GAME_TOWER_DEFENSE.md](GAME_TOWER_DEFENSE.md) |
| Défendre un lieu attaqué de plusieurs côtés : trois routes, une vague qui part de plusieurs portes, un donjon qui tire et se renforce, des armes qui traversent, brûlent ou rapportent, des ennemis blindés | `games/bastion` | [GAME_BASTION.md](GAME_BASTION.md) |
| Des hordes, des armes qui tirent seules, des cartes à chaque niveau, des améliorations gardées entre les parties | `games/derniere_lueur` | [GAME_DERNIERE_LUEUR.md](GAME_DERNIERE_LUEUR.md) |
| Un jeu incrémental à fin : un très grand nombre à atteindre, des réactions en chaîne, un arbre d'améliorations dont les prix montent | `games/rallumer_la_nuit` | [GAME_RALLUMER_LA_NUIT.md](GAME_RALLUMER_LA_NUIT.md) |
| Lancer, viser : une fronde au doigt, le tracé du tir, la gravité de plusieurs mondes, des niveaux prouvés faisables par un script | `games/orbites` | [GAME_ORBITES.md](GAME_ORBITES.md) |
| **Les écrans communs** : titre, options, pause, fin et choix de niveau, sauvegarde, sons, français et anglais | `games/kit_demo` | [GAMEKIT.md](GAMEKIT.md) |
| **Un jeu beau** : plans en parallaxe, lumière, particules, effets d'écran, animation selon l'état | `games/lueur` | [GAME_LUEUR.md](GAME_LUEUR.md), [RENDERING.md](RENDERING.md) |
| Un plateformer : saut réglable, caisse à pousser, pièges, niveaux qui recommencent | `games/lueur` | [GAME_LUEUR.md](GAME_LUEUR.md) |
| **Une aventure complète** : 18 niveaux décrits par un script, pouvoirs qui s'ajoutent, points de reprise, secrets, menus et sauvegarde, niveaux traversés par des scénarios | `games/lueur` | [GAME_LUEUR.md](GAME_LUEUR.md) |
| Une cinématique : bandes noires, personnage figé, phases, enchaînement de scènes | `games/lueur` (scènes `prologue`, `ending`) | [GAME_LUEUR.md](GAME_LUEUR.md) |
| Jouer au doigt sur un téléphone : boutons et joystick à l'écran, ou un geste de glisser | `games/doodle_jump`, `games/treasure_run` (boutons, joystick), `games/game_2048` (glisser) | [UI.md](UI.md), [TESTING.md](TESTING.md) (`"screen"`) |
| Creuser un grand terrain : roches dures, liquides, minerais enfouis, expéditions, améliorations à acheter, simulateur d'économie | `games/profondeurs` | [GAME_PROFONDEURS.md](GAME_PROFONDEURS.md) |
| **Un monde en 3D vivant** (feu, vent, éclats, sons placés, jour et nuit) : une île dont un script calcule le relief, colorée par hauteur et par pente, où un corps marche ; sa jungle, ses palmiers, ses rochers et ses coquillages semés par des règles, une épave et un camp, la mer autour, de l'aube à la nuit (feu, lucioles, vent, sons placés) | `games/ile3d` | [RENDERING_3D.md](RENDERING_3D.md#le-relief) |
| **La 3D, simplement** : formes, lumière du soir, brouillard ; une bille qui roule (physique, pentes, rebonds), caméra qui suit et tourne, objets à ramasser, points de sauvegarde, chute, sortie, trois niveaux gagnés par des scénarios | `games/roulis` | [GAME_ROULIS.md](GAME_ROULIS.md), [RENDERING_3D.md](RENDERING_3D.md) |
| **Une interface discrète en vue à la première personne** : viseur et invite, stocks, gain au ramassage, objectif à coches, heure, carnet, pensées, dialogue avec réponses, tactile | `games/ilot` | [HUD.md](HUD.md) |
| **Confier une tâche à quelqu’un** : montrer un travail à un habitant qui récolte, rapporte à la réserve en contournant un mur, recommence, s’arrête quand elle est pleine ou change de travail | module `jobs` | [MODULES.md](MODULES.md), module `jobs` |
| **Laisser ses affaires et se réveiller ailleurs** : évanouissement, sac qui garde ce qu’on portait et se reprend, retour au meilleur abri bâti | modules `reserve` et `checkpoint` | [MODULES.md](MODULES.md), modules `reserve` (Stash) et `checkpoint` (Spot, Return) |
| Faire parler quelqu'un : répliques, choix, conditions, pensées | module `dialogue` | [DIALOGUES.md](DIALOGUES.md) |
| **Les gestes à la première personne** : lancer, attendre une touche, répondre à temps, tenir une tension ; frapper en rythme avec le bon outil, abattre, casser, récolter ; choisir un plan, le poser et le bâtir par étapes ; les petits gestes de la main (boire, manger, ramasser, fabriquer), en tables de poses ; fabriquer un outil par étapes, porter selon le poids, ranger en tas dans un abri, un travailleur à son poste (scène `quarry`) ; cuire dans un four, sécher sur un fil (scène `bakery`) ; avoir faim et soif, dormir, s'évanouir, recueillir la pluie (scène `camp`) ; monter dans une barque, ramer coup par coup, prendre un passager et débarquer ; un tirage pondéré par le lieu et l'heure ; des scénarios qui répondent au jeu | `games/gestes3d` | [GESTES.md](GESTES.md) |
| **Une histoire complète à la première personne** : marcher, sauter, viser une chose et l'utiliser ; des étapes qui s'enchaînent, un objectif toujours visible, des outils gagnés un à un, une cabane à bâtir, un personnage à qui parler, un titre et une fin ; des scénarios écrits par un robot qui joue | `games/ilot` | [GAME_ILOT.md](GAME_ILOT.md) |
| **Des personnages 3D vivants** : ils marchent sans que leurs pieds glissent, travaillent avec un outil en main, s'assoient, saluent quand on approche | `games/ilot` | [RENDERING_3D.md](RENDERING_3D.md#donner-vie-à-un-modèle) |
| Exporter un jeu (Windows, Android) | n'importe lequel | [EXPORT.md](EXPORT.md), [EXPORT_ANDROID.md](EXPORT_ANDROID.md) |

## Les images

Un jeu n'embarque pas d'image qu'on ne puisse refaire : ceux qui en ont les dessinent par un script (`games/<jeu>/tools/make_assets.py`, en Python). `games/lueur/tools/make_assets.py` écrit aussi les scènes à partir d'une courte description des niveaux. C'est le modèle à suivre pour un jeu qui a beaucoup d'éléments.

## Le lanceur

`tools/launcher` est lui-même un jeu JSON : il liste les jeux du dépôt et les lance ([LAUNCHER.md](LAUNCHER.md)).
