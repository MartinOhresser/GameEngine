# Lueur : un plateformer d'ombres et de lumière, fait de données

`games/lueur` est le jeu de l'[ADR 0015](adr/0015-rendu-atmospherique.md) : un petit plateformer au style « silhouettes de Limbo, lumière d'Ori ». Un enfant traverse une forêt au crépuscule, suivi d'un petit esprit de lumière bleue. Comme les autres jeux du dépôt, il n'a **pas une ligne de C++ qui lui soit propre** : tout est fait de modules génériques et de données.

```
geplay games/lueur/game.json
```

Gauche et droite (ou A et D) : marcher. Espace, Haut ou W : sauter, plus haut si on tient la touche.

## L'histoire

Le jeu s'ouvre sur la forêt avec des bandes noires de cinéma : le héros ne bouge pas encore, et l'esprit descend des arbres jusqu'à lui. Les bandes s'effacent, et la partie commence. À la sortie du sous-bois, la forêt s'ouvre sur le soleil bas : le héros marche seul vers la lumière, les bandes reviennent, l'image s'éteint, et le jeu recommence à l'ouverture.

## L'aventure : quatre chapitres

Une lueur est tombée du ciel. Un enfant la recueille au crépuscule, et tous deux traversent une longue nuit pour la ramener là-haut. Derrière eux avance **la Nuit**, une masse noire aux yeux pâles que la lumière attire. Le jeu ne raconte rien avec des mots : un nom de chapitre qui s'efface, et des images.

La lueur **n'est pas une arme**. C'est une compagne qui apprend, un chapitre après l'autre, une nouvelle façon d'aider. Chaque pouvoir est donné au milieu d'un niveau calme, enseigné dans la minute qui suit, puis mêlé aux précédents.

| Chapitre | Palette et lumière | Ce qu'on y apprend | Moment marquant |
| --- | --- | --- | --- |
| **I. La forêt** | Bleu nuit, brume gris-vert, soleil bas orange | **L'éclat** : la lueur brille tant qu'on tient la touche. Les corolles s'ouvrent et portent l'enfant ; les ombres se dissipent. Il marche plus lentement tant qu'elle brille. | **La poursuite** : la Nuit se lève et avale la forêt derrière l'enfant. |
| **II. Le marais** | Vert profond et lune voilée, eau noire qui luit | **L'élan** : la lueur soulève l'enfant, un second saut en l'air. | **La crue** : l'eau monte dans une gorge où dort un vieux moulin ; il faut grimper plus vite qu'elle. |
| **III. Les ruines** | Violet froid, rais d'or tombés des voûtes | **La halte** : la lueur se pose et reste briller là où on la laisse. Les cristaux éclairés ouvrent les portes et lèvent les dalles. | **La traversée sans elle** : séparé de la lueur, l'enfant avance dans le noir, d'une luciole à l'autre. |
| **IV. La montagne** | Gris perle, neige, puis le rose de l'aube | **Le voile** : tenir le saut en retombant fait planer, la lueur déployée au-dessus de lui ; le vent porte. | **La tempête** : monter de courant en courant, la Nuit sous les pieds. |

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
| IV.4 `storm` | La tempête | La Nuit monte. |
| IV.5 `summit` | Le sommet | Les derniers pas, puis l'adieu (`ending`) et le retour (`homeward`). |

### La fin répond à l'ouverture

Au début, la lueur **descend** des arbres jusqu'à l'enfant immobile, sous les bandes noires. À la fin, au sommet, les bandes reviennent, l'enfant s'arrête, et la lueur **remonte** au ciel ; l'aube se lève, et la Nuit se défait. Puis le premier plan du jeu revient, la même orée cette fois en plein jour : l'enfant rentre chez lui, seul, et un point de lumière lui répond entre les arbres.

### Les secrets

Chaque niveau cache des **éclats perdus**, de petites lumières hors du chemin. Les trouver ne donne aucun avantage. Chacun devient une étoile dans le ciel de l'adieu.

### Mourir, reprendre

Une seule touche des ronces, d'une ombre ou de l'eau suffit. L'écran s'assombrit, et l'enfant reprend à la dernière **fleur-lanterne** allumée, jamais à plus d'une minute de là. Tout ce qui bouge (caisses, ombres, eau, Nuit) reprend la place qu'il avait quand la fleur s'est allumée.

## Les deux premiers niveaux (état actuel)

| Niveau | Ce qu'il faut faire |
| --- | --- |
| **La forêt** (`forest`) | Sauter une fosse d'épines, puis une pierre. Pousser la caisse contre le rocher, trop haut pour un saut ; monter sur la caisse, puis sur le rocher. Sauter une seconde fosse. La lumière au bout mène au sous-bois. |
| **Le sous-bois** (`hollow`), plus sombre | Attendre qu'une cosse épineuse remonte sur son fil pour passer dessous. Pousser la caisse dans une fosse trop large pour un saut : elle la comble à ras du sol, et il reste un saut court. Attendre une autre cosse, sauter une dernière fosse. La sortie ramène à la forêt. |

Une seule touche d'épines ou d'une cosse suffit : l'écran s'assombrit, et le niveau recommence (sans l'ouverture). Un saut monte d'environ 144 unités et porte d'environ 200 unités à pleine vitesse : une fosse plus large ou un rocher plus haut demande la caisse.

## Ce qui le réalise

| Dans le jeu | Dans les fichiers |
| --- | --- |
| Marcher en prenant de l'élan, s'arrêter vite | `action_control.Controlled` (`acceleration`, `braking`) |
| Sauter plus haut en tenant la touche, avec un peu de tolérance au bord | `jump.Jumper` (`cut`, `coyote_time`, `buffer_time`), `gravity2d.Gravity` |
| Le sol, les fosses, les rochers | `collision2d.Collider` `solid`, `Body`, `Blocked` |
| La caisse qu'on pousse, plus lentement qu'on ne court ; elle tombe dans une fosse | `collision2d.Pushable` (`speed`), avec `Body` et `gravity2d.Gravity` |
| Les épines et les cosses tuent | `combat2d.ContactDamage` sur le héros, qui a `health.Health` (1) ; `on_zero` lève `died` |
| Mourir assombrit l'écran, puis fait recommencer le niveau | `spawner2d.Shooter` sur la caméra (action `died`) fait apparaître le préfab `fade_<niveau>` : une image noire en écran (`sprite2d.Sprite` `screen`) dont un `tween2d.Tween` monte l'opacité, et un `scene_switch.GoToScene` (`after_ticks`) qui recharge le niveau |
| L'ouverture : bandes noires, héros immobile, esprit qui descend | scène `prologue` : `phase.Phase` (`opening`, puis `play`), `phase.ActiveIn` sur le héros (désactivé, il n'écoute plus les touches : `action_control` et `jump` ignorent une entité `Disabled`), `tween2d.Tween` sur `postfx.Effects.letterbox` qui lève l'action `opening_done` à la fin, `phase.Transition` |
| La fin : il marche seul, l'image s'éteint, le jeu recommence | scène `ending` : un héros sans commandes avec une vitesse, un `Tween` qui fait entrer les bandes, une image noire qui s'opacifie, `GoToScene` (`after_ticks`) vers `prologue` |
| Les cosses montent et descendent | `patrol2d.Patrol` sur l'axe y |
| La sortie mène au niveau suivant | `scene_switch.GoToScene` (`touch_layers` `exit`) sur le héros, qui a `collision2d.Contacts` |
| Le héros reste debout, marche, court, monte, retombe, se retourne | `sprite2d.Animator`, cinq `AnimationClip`, `Facing` |
| L'esprit le suit en flottant, et éclaire | `follow2d.Follow` (`turn`, `wave_*`), `light2d.Light`, `particles2d.Emitter` |
| La caméra le suit sans à-coups et ne sort pas du niveau | `camera2d.CameraFollow` (zone morte, anticipation, limites) |
| Le crépuscule, la brume, les lucioles, les feuilles | `sprite2d.Parallax`, `light2d.Ambient`, `particles2d`, `postfx.Effects` |

## Les images et les scènes sont générées

```
python3 games/lueur/tools/make_assets.py      (numpy et Pillow)
```

dessine toutes les images (ciel, plans de forêt, brume, sol, rochers, caisse, épines, cosses, héros, esprit, feuilles) et écrit les quatre scènes (`prologue`, `forest`, `hollow`, `ending`) et les préfabs du voile noir. Les niveaux sont décrits en haut du script (`LEVELS`) : segments de sol, fosses et leur profondeur, rochers, caisses, cosses. Changer un niveau, c'est changer ces lignes et relancer le script.

## Les scénarios

`gerun games/lueur/game.json --test` joue onze scénarios :
- les mouvements : marcher, sauter, la caméra qui reste dans le niveau ;
- l'animation et l'esprit ;
- les deux niveaux traversés de bout en bout, avec les entrées d'un joueur ;
- une chute dans les épines et une cosse qui tue, suivies du niveau qui recommence ;
- l'ouverture (les touches ne font rien, puis le héros part) et la fin (qui ramène à l'ouverture).

## L'exporter

```
gectl export games/lueur/game.json --target windows     (ou linux, android)
```

donne une archive qu'on joue sans rien installer (voir `docs/EXPORT.md`).
