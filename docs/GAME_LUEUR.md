# Lueur : un plateformer d'ombres et de lumière, fait de données

`games/lueur` est le jeu de l'[ADR 0015](adr/0015-rendu-atmospherique.md) : une aventure de quatre chapitres au style « silhouettes de Limbo, lumière d'Ori ». Un enfant traverse une longue nuit, suivi d'une petite lueur bleue qui apprend, à chaque chapitre, une nouvelle façon de l'aider. Comme les autres jeux du dépôt, il n'a **pas une ligne de C++ qui lui soit propre** : tout est fait de modules génériques et de données.

```
geplay games/lueur/game.json
```

| Touche | Effet |
| --- | --- |
| Gauche et droite, ou A et D | marcher |
| Espace, Haut ou W | sauter, plus haut si on tient ; une seconde fois en l'air (chapitre II) ; tenu en retombant, planer (chapitre IV) |
| E ou Maj, tenu | la lueur brille (dès le sous-bois) |
| Bas, S ou F | la lueur se pose là où elle est, ou revient (chapitre III) |
| Échap ou P | la pause, avec les options |

Les touches se changent dans les options. `input.json` nomme aussi les boutons d'une manette (stick gauche ou croix, bouton du bas pour sauter, de gauche pour briller, du haut pour poser la lueur).

Chaque touche est montrée une fois, dessinée en lumière dans le décor, là où elle sert.

## L'histoire

Le jeu s'ouvre sur la forêt avec des bandes noires de cinéma : le héros ne bouge pas encore, et la lueur descend des arbres jusqu'à lui. Les bandes s'effacent, et la partie commence. Tout au bout, au sommet de la montagne, les bandes reviennent et la lueur remonte.

## L'aventure : quatre chapitres

Une lueur est tombée du ciel. Un enfant la recueille au crépuscule, et tous deux traversent une longue nuit pour la ramener là-haut. Derrière eux avance **la Nuit**, une masse noire aux yeux pâles que la lumière attire. Le jeu ne raconte rien avec des mots : un nom de chapitre qui s'efface, et des images.

La lueur **n'est pas une arme**. C'est une compagne qui apprend, un chapitre après l'autre, une nouvelle façon d'aider. Chaque pouvoir est donné au milieu d'un niveau calme, enseigné dans la minute qui suit, puis mêlé aux précédents.

| Chapitre | Palette et lumière | Ce qu'on y apprend | Moment marquant |
| --- | --- | --- | --- |
| **I. La forêt** | Bleu nuit, brume gris-vert, soleil bas orange | **L'éclat** : la lueur brille tant qu'on tient la touche. Les corolles s'ouvrent et portent l'enfant ; les ombres se dissipent. Il marche plus lentement tant qu'elle brille. | **La poursuite** : la Nuit se lève et avale la forêt derrière l'enfant. |
| **II. Le marais** | Vert profond et lune voilée, eau noire qui luit | **L'élan** : la lueur soulève l'enfant, un second saut en l'air. | **La crue** : l'eau monte dans une gorge où dort un vieux moulin ; il faut grimper plus vite qu'elle. |
| **III. Les ruines** | Violet froid, rais d'or tombés des voûtes | **La halte** : la lueur se pose et reste briller là où on la laisse. Les cristaux éclairés ouvrent les portes et lèvent les dalles. | **La traversée sans elle** : séparé de la lueur, l'enfant avance dans le noir, d'une luciole à l'autre. |
| **IV. La montagne** | Gris perle, neige, puis le rose de l'aube | **Le voile** : tenir le saut en retombant fait planer, la lueur déployée au-dessus de lui ; le vent porte. | **La tempête** : fuir de courant en courant, la Nuit sur les talons. |

### Les niveaux

| Niveau | Lieu | Ce qui s'y joue |
| --- | --- | --- |
| I.1 `forest` | L'orée | Marcher, sauter, pousser une caisse. Précédé de l'ouverture (`prologue`). |
| I.2 `hollow` | Le sous-bois | Les cosses qui montent et descendent ; la caisse qui comble une fosse ; la lueur apprend l'éclat. |
| I.3 `brambles` | Les ronces | Ponts de corolles qui ne restent ouverts qu'un moment ; premières ombres. |
| I.4 `nightfall` | La nuit qui marche | La poursuite. |
| II.1 `still_water` | Les eaux dormantes | L'eau noire ; nénuphars qui s'enfoncent sous le poids ; troncs à la dérive. |
| II.2 `reeds` | Les roseaux | La lueur apprend l'élan ; champignons qui renvoient en l'air. |
| II.3 `wisps` | Les feux follets | Éclat et élan ensemble : corolles au-dessus de l'eau, ombres sur les îlots. |
| II.4 `flood` | La crue | La montée des eaux, à la verticale. |
| III.1 `threshold` | Le seuil | Dalles à peser avec une caisse ; pierres qui tombent et remontent. |
| III.2 `watchers` | Les veilleurs | La lueur apprend la halte ; portes tenues ouvertes par un cristal éclairé. |
| III.3 `nave` | La nef | Les énigmes du chapitre : laisser la lueur au bon endroit, au bon moment. |
| III.4 `without_her` | Sans elle | Le noir, seul. |
| III.5 `well` | Le puits | Dalles qui montent, remontée vers le jour. |
| IV.1 `spur` | L'éperon | Corniches qui cèdent ; rafales. |
| IV.2 `drafts` | Les courants | La lueur apprend le voile ; colonnes de vent. |
| IV.3 `crest` | La crête | Les quatre pouvoirs ensemble. |
| IV.4 `storm` | La tempête | De courant en courant, la Nuit derrière. |
| IV.5 `summit` | Le sommet | Les derniers pas, puis l'adieu (`ending`) et le retour (`homeward`). |

### La fin répond à l'ouverture

Au début, la lueur **descend** des arbres jusqu'à l'enfant immobile, sous les bandes noires. À la fin, au sommet, les bandes reviennent, l'enfant s'arrête, et la lueur **remonte** au ciel ; l'aube se lève, et la Nuit se défait. Puis le premier plan du jeu revient, la même orée cette fois en plein jour : l'enfant rentre chez lui, seul, et un point de lumière lui répond entre les arbres.

### Les secrets

Chaque niveau cache des **éclats perdus**, de petites lumières hors du chemin. Les trouver ne donne aucun avantage. Chacun devient une étoile dans le ciel de l'adieu.

### Mourir, reprendre

Une seule touche des ronces, d'une ombre ou de l'eau suffit. L'écran s'assombrit, et l'enfant reprend à la dernière **fleur-lanterne** allumée, jamais à plus d'une minute de là. Tout ce qui bouge (caisses, ombres, eau, Nuit) reprend la place qu'il avait quand la fleur s'est allumée.

## Ce que l'enfant sait faire

| | Un saut | Avec l'élan (deux sauts) |
| --- | --- | --- |
| Plus haut | 144 unités | 288 unités |
| Plus loin, sol au même niveau | 204 unités | 399 unités |
| Plus loin, sol 100 unités plus haut | 156 unités | 364 unités |

Ces nombres ne sont pas mesurés, mais calculés par `tools/reach.py` à partir de sa vitesse, de son saut et de la gravité (`python3 games/lueur/tools/reach.py` les affiche). Aucun saut demandé n'en dépasse 90 % : le script qui écrit les niveaux vérifie chaque fosse et chaque corniche, et s'arrête sinon.

## Autour des niveaux

L'écran titre propose de continuer (au dernier niveau atteint), de recommencer (il demande avant d'effacer), de choisir un niveau parmi ceux déjà atteints, et les options : affichage, volumes, langue (français ou anglais), touches. Sous chaque niveau, une petite lumière dit si son éclat perdu a été trouvé. La pause permet de recommencer le niveau. Atteindre un niveau suffit pour y revenir.

Les sons sont calculés par `finish.py` : une nappe par chapitre, et par-dessus des cloches dont la boucle n'a pas la même durée, pour que l'ensemble ne se répète pas ; un battement sourd dans les trois niveaux de fuite ; la Nuit, les pierres et les rafales s'entendent de près.

## Ce qui le réalise

| Dans le jeu | Dans les fichiers |
| --- | --- |
| Marcher en prenant de l'élan, s'arrêter vite | `action_control.Controlled` (`acceleration`, `braking`) |
| Sauter, sauter encore en l'air, planer | `jump.Jumper` (`cut`, `coyote_time`, `air_jumps`, `glide_speed`), `gravity2d.Gravity` |
| Le sol, ses bosses, ses creux, son liseré de lumière | `terrain2d.Terrain` et `Look`, une `Shape` par morceau |
| **L'éclat** | un `toggle.Toggle` (`hold`) dont un `bind.Bind` fait le rayon d'une `area2d.Area` portée par la lueur ; la zone fait monter le `rules.Number` de ce qu'elle éclaire (couches `lit` et `shade`), et deux grandes zones le font redescendre |
| Une corolle porte l'enfant tant qu'elle est ouverte | son `rules.Number` règle, par des `Bind`, `Collider.solid`, l'image et la lumière |
| Une ombre se dissipe | son `Number` lui retire la couche `hazard` |
| **L'élan**, **le voile** | `rules.OnAction` sur `air_jumps` et `glide_speed` quand la lueur les apprend |
| **La halte** | un `Toggle` qui met `follow2d.Follow.stiffness` à 0, et une seconde `Area` qui éclaire autour d'elle |
| Un cristal ouvre une porte ou lève une dalle, une caisse pèse sur une plaque | `tag.Tag` sur le cristal ou la plaque, `Bind` (`from`) de son `Number` vers la position de la dalle |
| Dalles, troncs et corniches emportent l'enfant | `collision2d.Carries` |
| Un nénuphar s'enfonce sous son poids | `area2d.Area` (`holds`, `held`) et `tween2d.Settle` |
| Le vent qui monte ne porte que le voile ouvert | une `Area` (`push_y`) sur la couche `veil`, que l'enfant n'a qu'en planant |
| Les rafales | une `Area` qui déplace l'enfant, réglée par un `tween2d.Track` en boucle |
| La Nuit qui avance, l'eau qui monte | un `Track` sur leur position, lancé par une zone (`rules.Watch`) |
| Être pris : le noir, puis la dernière fleur-lanterne | un `Bind` avec masque sur `Contacts.layers`, un `Watch` qui lève `died` ; `checkpoint.Checkpoint` et `Saved` remettent à sa place tout ce qui bouge |
| L'ouverture, l'apprentissage d'un pouvoir, la fin | `phase.Phase`, `ActiveIn`, `Transition`, des `Track` sur les bandes noires, la caméra, la lumière |
| Les éclats perdus restent trouvés et deviennent des étoiles | `records.Record` |
| Les plans derrière, la brume, les lucioles, la neige | `sprite2d.Parallax`, `light2d`, `particles2d`, `postfx.Effects` |

## Tout est généré

```
python3 games/lueur/tools/make_assets.py            # images, scènes, préfabs, manifeste (numpy et Pillow)
python3 games/lueur/tools/make_assets.py --scenes   # sans les images ni les sons : rien d'autre que Python
python3 games/lueur/tools/make_assets.py --sounds   # de même, avec les polices et les sons (une minute)
python3 games/lueur/tools/routes.py [niveau…]       # joue les niveaux et écrit leurs scénarios (gerun)
```

| Fichier de `tools/` | Ce qu'on y trouve |
| --- | --- |
| `chapter_1.py` à `chapter_4.py`, `epilogue.py` | les niveaux, écrits de gauche à droite : `walk(500)`, `gap(160)`, `blooms(3)`, `stay_gate(1400)`… |
| `path.py` | ces mots : chacun pose un morceau du niveau **et** ce qu'un joueur y fait |
| `world.py`, `scenes.py` | ce que chaque chose devient en entités ; l'enfant, la lueur, ses pouvoirs, la caméra |
| `reach.py` | la portée de ses sauts |
| `finish.py` | le titre, le choix du niveau, la pause, les noms des chapitres, la sauvegarde, les sons, avec le [kit commun](GAMEKIT.md) |
| `routes.py`, `trials.py` | les parcours joués dans le moteur, et les essais des dangers |
| `art_places.py`, `art_things.py`, `art_life.py` | les images |
| `game_files.py` | l'écriture des fichiers |

Pour ajouter un passage, on ajoute une ligne à un chapitre, on écrit les scènes, puis `routes.py` rejoue le niveau : il trouve lui-même à quel instant appuyer, ou dit où l'enfant reste bloqué.

## Les scénarios

`gerun games/lueur/game.json --test` les joue tous ; avec `--quick`, seulement les courts. Ceux qui sont marqués `long` sont écrits par `routes.py` :
- `<niveau>_through` : chacun des dix-huit niveaux traversé de bout en bout, sans être pris une seule fois ;
- un essai par danger (épines, cosse, ombre, eau, nénuphar, crue, pierre, Nuit, vide, rafale), par reprise et par chose qui s'ouvre.

Les autres sont courts : les mouvements, l'animation, la caméra, l'ouverture, l'adieu, les étoiles, le retour, et les menus (commencer, continuer, effacer, choisir un niveau, mettre en pause).

## L'exporter

```
gectl export games/lueur/game.json --target windows     (ou linux, android)
```

donne une archive qu'on joue sans rien installer (voir `docs/EXPORT.md`).
