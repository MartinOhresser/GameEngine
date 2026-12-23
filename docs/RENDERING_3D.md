# Dessiner un jeu en 3D

Un jeu 3D s'écrit en JSON comme un jeu 2D : il ajoute à son manifeste `transform3d`, `mesh3d`, `camera3d` et `light3d` (et `rigid3d`, `collision3d` pour la physique, `fps3d` pour une vue à la première personne, `interact3d` pour viser et utiliser). Les choix et leurs raisons : [ADR 0016](adr/0016-rendu-3d-sdl-gpu.md). Le jeu de démonstration est `games/formes3d`.

## Le repère

Main droite, **Y vers le haut**, l'unité est le mètre. Les angles des composants sont en degrés :

- `yaw` tourne autour de Y (+90 tourne +X vers -Z), `pitch` autour de X (positif lève le nez), `roll` autour de Z ;
- une entité sans rotation regarde vers -Z.

Le plan des jeux 2D (x, y) devient le sol (x, z) : voir « La 2.5D ».

## Les formes

Une entité qui a une `transform3d.Position` et une forme de `mesh3d` est dessinée :

| Forme | Champs | Origine |
| --- | --- | --- |
| `Box` | `width`, `height`, `depth` | au centre |
| `Sphere` | `radius` | au centre |
| `Cylinder`, `Cone` | `radius`, `height` | au centre (le cône pointe vers +Y) |
| `Ramp` | `width`, `height`, `depth` | au centre ; la pente monte vers -Z |

`mesh3d.Material` donne la couleur (`red`, `green`, `blue`), une lueur propre (`glow`, de 0 à 1 : elle brille même dans le noir) et `lit` (faux : la couleur telle quelle, sans lumière). `transform3d.Rotation` (degrés) ou `Orientation` (quaternion, pour ce qui roule) la tourne, `transform3d.Scale` l'étire, `transform2d.Hidden` la cache.

## Les modèles

Un objet modélisé ailleurs (un arbre, une maison, un outil) est un fichier glTF binaire (`.glb`) que le manifeste liste :

```json
"models": ["models/fir.glb", "models/house.glb"]
```

Son nom est celui du fichier (`fir`). `model3d.Model` en dessine une copie sur l'entité, placée, tournée et cachée comme une forme : `model` (le nom), `scale` (fois `transform3d.Scale`), `red`, `green`, `blue` (une teinte, blanc par défaut) et `vary` (de 0 à 1 : chaque copie un peu plus claire ou sombre, chaude ou froide, toujours la même pour la même entité). Des milliers de copies d'un même modèle ne coûtent au GPU qu'un dessin par matériau.

Le contrat des fichiers (Y en haut, le mètre, l'origine au centre de la base, triangles avec `POSITION` et `NORMAL`, matériaux métal-rugosité, nœuds `socket_<nom>` pour les points d'accroche) est dans l'[ADR 0017](adr/0017-modeles-et-materiaux.md). `gectl validate` refuse un fichier qui en sort, en disant pourquoi. Sans GPU, un modèle est peint à la couleur moyenne de ses textures.

### De plus légers au loin

Un modèle peut avoir deux versions allégées, listées avec lui : `fir.lod1.glb` et `fir.lod2.glb` (les kits de `tools/modelkit` les écrivent). Elles s'appellent `fir.lod1` et `fir.lod2` ; `scatter3d` les prend seul à la bonne distance, `model3d.Model.lod` (une distance, 0 : jamais) fait de même pour une entité, et un module qui dessine des modèles par `ge/mod/model3d/lod.hpp`.

### Un objet tenu en vue

En vue à la première personne, l'outil, la lanterne ou la main que le joueur tient s'ajoutent à `model3d.Model` par `model3d.InView` : l'entité n'a pas besoin de `transform3d.Position`, son modèle est posé dans le repère de l'œil (`x` à droite, `y` en haut, `z` vers l'arrière : devant l'œil, `z` est négatif ; par défaut `0.3, -0.3, -0.6`, en bas à droite), tourné par `yaw`, `pitch`, `roll`.

```json
{ "name": "tool", "components": {
    "model3d.Model": { "model": "hammer" },
    "model3d.InView": { "x": 0.35, "y": -0.32, "z": -0.7, "yaw": -12, "fov": 50 } } }
```

Il suit la caméra où qu'elle regarde, il est dessiné par-dessus le monde (il ne s'enfonce jamais dans un mur contre lequel le joueur se colle) et se voit par son propre angle `fov` (0 : celui de la caméra), pour qu'une caméra très large ne l'étire pas. Pour l'animer (balancement de la marche, coup d'outil), un jeu fait varier ses champs comme ceux de n'importe quel composant ; pour le changer, il change `Model.model` ; pour le ranger, `transform2d.Hidden`.

### Les parties qui s'allument

Un modèle peut porter des pièces qu'un jeu montre ou cache : des fenêtres allumées, les flammes d'un feu, un couvercle. Ce sont des nœuds nommés du fichier ; le jeu liste ces noms dans son manifeste, et `model3d.Switch` les commande, entité par entité :

```json
"lists": { "model_part": ["lit_windows", "lit_fire", "cold_fire"] }
```

```json
"model3d.Switch": { "on": false, "part": "lit_fire", "off": "cold_fire" }
```

Allumé (`on`), `part` et `part2` se voient et `off` non ; éteint, c'est l'inverse. Un nœud emporte ce qui est sous lui. Un matériau marqué `extras.tint` dans le fichier est le seul que la teinte d'une copie colore (les feuilles d'un arbre, pas son tronc).

### Donner vie à un modèle

Un fichier peut porter des **animations** de ses nœuds (marcher, frapper, s'ouvrir, tourner), sans squelette à peau : une maille rigide par nœud ([ADR 0023](adr/0023-animations-des-modeles.md)). Le module **`animation3d`** les joue. Un jeu décrit des **jeux d'animations** (sa liste `animation_set`), une entité `Clip` par règle : quelle animation, quand, et dans quel ordre de priorité.

```json
{ "name": "walk", "components": { "animation3d.Clip": {
    "set": "villager", "animation": "walk", "priority": 2,
    "field": "animation3d.Animator.moving", "min": 0.25 } } },
{ "name": "chop", "components": { "animation3d.Clip": {
    "set": "villager", "animation": "strike", "priority": 4,
    "field": "path2d.PathFollower.mark", "min": 2, "max": 2,
    "hold": "axe", "socket": "right_hand", "grip": "grip" } } },
{ "name": "someone", "components": {
    "transform3d.Position": {}, "model3d.Model": { "model": "villager", "lod": 25 },
    "animation3d.Animator": { "set": "villager" },
    "animation3d.Heading": { "toward": "player", "within": 3 } } }
```

- Les noms d'animations viennent des fichiers (`gectl validate` les vérifie), et `field` est n'importe quel champ de l'entité : sa vitesse au sol (`Animator.moving`, mesurée quel que soit ce qui la déplace), son travail, sa vie, une porte ouverte.
- Le passage d'une animation à l'autre est un fondu (`fade`). Une animation qui avance (le fichier dit sa vitesse, ou `stride`) suit la distance parcourue : les pieds ne glissent pas, même quand on ralentit.
- `hold` met un modèle à un point d'accroche `socket_<nom>` le temps de l'animation. `action` lève une action au moment du coup. `undo` joue l'animation à l'envers avant de la quitter (se relever). `scatter` décale les copies d'une foule.
- `Heading` tourne l'entité vers là où elle va, ou vers qui s'approche (`toward`), et dit s'il est proche (`near`).
- Sur ce qui le transporte (une barque, une charrette), un personnage ne marche pas : `ride3d` lui donne `transform3d.Riding`, `Animator.moving` reste à 0, pour ses pièces aussi, et `Heading` ne le tourne plus vers la route. Il garde l'orientation de sa place, ou se tourne vers `toward` si le jeu le demande (il faut alors `ride3d.Rider.turned`).
- Un jeu peut aussi se passer d'`animation3d` et écrire lui-même `model3d.Pose` (une animation, un moment) et `model3d.Held` (une chose tenue).

Les personnes qui vont d'un endroit à l'autre et y font quelque chose suivent un chemin de `path2d` : `Waypoint.wait` les y arrête, `Waypoint.mark` dit ce qu'elles y font. `games/personnages3d` montre le tout : une place où vingt personnes marchent, travaillent, pêchent, s'assoient et saluent, et les mêmes à cent et à trois cents.

## Le relief

Le sol d'un monde (une île, des dunes, une montagne, un parcours de golf) est une entité `terrain3d.Terrain` avec une `transform3d.Position` : `width` × `depth` mètres de facettes plates, en cases de `cell` mètres. Ses hauteurs viennent, dans l'ordre :

1. de `grid`, une [table de nombres](MANIFEST.md#les-tables-de-nombres) calculée par un script du jeu, fois `height` (sans table, un sol plat) ;
2. d'un bruit tiré de `seed` : `noise` mètres de bosses larges de `noise_scale`, `detail` mètres de petites bosses, qui peuvent ne naître qu'à partir d'une hauteur (`noise_from`, `noise_full` : la plage reste lisse) ;
3. des `terrain3d.Shape` du monde, des entités qui ajoutent, relèvent, creusent ou aplanissent le sol autour d'elles : une butte, un fossé, une terrasse, l'assiette d'un bâtiment. Avec `from_self`, leur hauteur se compte depuis l'entité elle-même et non depuis le terrain : [ce qu'on pose sur une pente](GESTES.md#bâtir) y fait sa place. Elles peuvent apparaître, bouger et disparaître en cours de partie : seuls les morceaux touchés sont refaits.

Sa couleur vient de `terrain3d.Layer`, une entité par matière, choisie par hauteur et par pente ; la dernière par `order` l'emporte :

```json
{ "components": { "terrain3d.Layer": { "order": 1, "from": 0.4, "to": 3.5, "ragged": 0.5, "red": 228, "green": 200, "blue": 146 } } },
{ "components": { "terrain3d.Layer": { "order": 5, "slope_from": 38, "red": 120, "green": 112, "blue": 104 } } }
```

`ragged` rend la limite irrégulière, `red2`… et `share` font des taches d'une seconde couleur, `vary` éclaircit ou assombrit chaque facette, `roughness` fait briller le sable mouillé. `smooth` (0 à 1) efface les facettes : à 1, la lumière et les couleurs passent de l'une à l'autre sans arête, et se fondent dans les autres matières lisses (sable, neige, gazon).

Sur le relief :

- avec un `collision3d.Solid` sur la même entité, les corps (`Sphere`, `Capsule`) y marchent et y roulent, comme sur une boîte ;
- `terrain3d.OnGround` garde une entité posée dessus (`offset`, et `lean` pour suivre la pente) : un arbre, un rocher, une caisse ;
- `transform3d.OnPlane` avec `ground` compte sa hauteur depuis le relief : un jeu à la logique 2D se dessine sur un sol vallonné ;
- un module lit le sol par `ge/mod/transform3d/ground.hpp` (`ground_height`, `ground_normal`), sans dépendre de `terrain3d`.

`games/ile3d` en est l'exemple : `tools/make_island.py` y calcule les hauteurs d'une île et sa baie.

## Semer la nature

`scatter3d.Scatter` sème sur le relief des milliers de copies de modèles, par des règles : une forêt, des herbes, des galets, des ruines. Une entité, une `tag.Tag`, une règle ; une autre entité par chose à semer (`scatter3d.Choice`), avec son poids :

```json
{ "components": {
    "transform3d.Position": {}, "tag.Tag": { "tag": "woods" },
    "scatter3d.Scatter": { "width": 480, "depth": 480, "spacing": 5, "density": 0.8, "from": 3, "to": 40, "slope_to": 35,
                           "clump": 25, "clump_share": 0.6, "scale_low": 0.8, "scale_high": 1.4, "vary": 0.5, "lod": 40, "seed": 7 } } },
{ "components": { "scatter3d.Choice": { "scatter": "woods", "model": "fir", "weight": 3 } } },
{ "components": { "scatter3d.Choice": { "scatter": "woods", "model": "birch" } } }
```

- **Où** : une chose au plus par case de `spacing` mètres, si la hauteur (`from`, `to`), la pente (`slope_from`, `slope_to`), la `density`, une table du jeu (`grid` : de 0 à 1) et les bosquets (`clump`) le veulent. La même `seed` donne toujours le même monde, et changer une règle ne déplace pas ce qui ne la concerne pas.
- **Comment** : taille, sens (`yaw`, `turn` : 360 pour n'importe lequel), penchant avec la pente (`lean`), enfoncement (`offset`), teinte variée (`vary`).
- **Au loin** : `lod` passe aux versions allégées, `reach` arrête de dessiner (les petites herbes).
- **Un vide** : `scatter3d.Clearing` empêche de pousser dans un disque ou un rectangle : un camp, un chemin, la parcelle d'un bâtiment, même posé en cours de partie.

Ces copies ne sont pas des entités. On les traverse, sauf si leur `Choice` a un `radius` et une `height` (le tronc, le corps d'un rocher, à la taille 1) et que le `Scatter` porte aussi `collision3d.Solid` : elles arrêtent alors les corps et les lancers de rayon, qui rendent l'entité du `Scatter`. Seules celles qui sont proches sont regardées : une forêt de milliers de troncs ne coûte presque rien. Pour ce qui se ramasse ou se coupe, `Choice.prefab` crée de vraies entités, une fois, au départ de la scène.

## L'eau

`water3d.Water` met de l'eau autour d'une entité : une mer jusqu'à l'horizon (`width` et `depth` à 0), un lac, un bassin. Sa hauteur au repos est le `y` de sa `transform3d.Position`. La houle est la même pour ce qu'on voit et pour ce qui flotte ([ADR 0022](adr/0022-eau.md)).

```json
{ "components": { "transform3d.Position": {}, "water3d.Water": { "swell": 0.5, "length": 18, "yaw": 90, "clarity": 6 } } },
{ "components": { "transform3d.Position": { "x": 40 }, "model3d.Model": { "model": "boat" },
    "water3d.Floats": { "offset": -0.2, "draft": 0.3, "span": 4, "lean": 0.7 }, "water3d.Foam": { "width": 2, "depth": 5 } } }
```

- **Les vagues** : hauteur (`swell`), longueur, direction, crêtes (`chop`), vitesse. Elles meurent là où le fond du relief affleure, et s'arrêtent avec la pause.
- **Flotter** : `water3d.Floats` pose l'entité sur la surface et la penche ; les vagues plus courtes que `span` passent dessous. Sous `draft` d'eau, elle repose sur le fond.
- **L'écume** : le long du rivage (`foam`), et autour des entités `water3d.Foam` (un rocher, un ponton, une coque), que le relief ne connaît pas.
- **Un bateau** : `Foam.front` et `Foam.back` resserrent le contour (0 : la pointe d'une étrave), et `Foam.dry` en retire l'eau, sans quoi la mer remplit une coque ouverte. `water3d.Wake` laisse derrière un point de l'entité (la poupe, une pelle de rame, les jambes de qui patauge) une écume qui s'étale et s'efface ; `Foam.life` et `Foam.grow` font la même chose pour une éclaboussure posée à la main.
- **Pour un module** : `ge/mod/water3d/surface.hpp` donne la hauteur, la profondeur et la normale de l'eau en un point, maintenant ou quelques secondes plus tard (nager, pêcher, ramer).
- **L'aspect** : `clarity` dit jusqu'à quelle épaisseur d'eau on voit le fond, `red`… et `red2`… sont les couleurs de l'eau peu profonde et profonde, `ripple` la force des rides, `roughness` la largeur de la traînée du soleil. Les ombres du soleil et l'image de film s'y appliquent quand la scène les demande.
- **Sans GPU**, elle est peinte en carrés plats, sans vagues ni reflets. Le relief ne s'y reflète qu'à partir de la qualité 2 (`graphics_quality`).

## La caméra

Une entité `camera3d.Camera` (avec une `transform3d.Position`) est la vue : `fov` (degrés), `near_clip`, `far_clip`, `ortho_height` (plus que 0 : vue orthographique de cette hauteur). Elle regarde :

- `camera3d.Orbit` : tourne autour de son centre (l'entité `camera3d.Target`, sinon `LookAt`, sinon l'origine) à `distance`, `yaw` et `pitch` ; trois actions facultatives la font tourner, pencher et s'approcher (une souris, un stick droit, des touches) ; `follow` règle la vitesse à laquelle elle rattrape une cible qui bouge ;
- sinon, elle regarde `camera3d.LookAt` depuis sa position.

Une vue en plongée fixe (2.5D) : un `Orbit` de `pitch` 60 à 80, sans action.

## La lumière

Sur une entité quelconque (souvent celle qui porte le monde) :

- `light3d.Sky` : le haut du ciel et l'horizon, en dégradé (sans `Sky`, un ciel de jour clair ; sans `Sun`, un soleil blanc d'en haut : l'ambiance d'un jeu, crépuscule ou nuit, est à lui de la poser) ; avec `below`, le bas aussi (`bottom_*` : le vide sous un sol qui flotte) ;
- `light3d.Sun` : direction (`yaw`, `elevation`), couleur, intensité, lumière ambiante du ciel et du sol, et `rim` (un liseré de lumière sur les bords, à contre-jour) ; `disc` (de 0 à 1) montre le soleil et son halo dans le ciel ; sur un `Sky`, `clouds` (0 à 1) y met des nuages qui dérivent (`cloud_red/green/blue`, `cloud_scale`, `cloud_speed`) ; `shadows: true` lui fait projeter des ombres, réglées par `shadow_distance` et `shadow_softness` ;
- `light3d.Fog` : le brouillard, de `start` à `end` mètres, vers sa couleur ; avec `sky`, vers la couleur du ciel derrière ce qu'il couvre (les choses lointaines se fondent dans le ciel, qu'on les voie de haut, de bas ou à l'horizon).

`light3d.PointLight` fait de son entité une source (rayon, couleur, `flicker`). Les huit plus proches de la caméra éclairent la scène.

## Les particules et le vent

`particles3d.Emitter`, sur une entité qui a une `transform3d.Position`, lâche de petites formes qui vivent un instant : `rate` par seconde, ou `burst` d'un coup, à chaque fois que l'action `action` est pressée (un coup de hache, un pas, une chute dans l'eau). Tout est en données : direction (`yaw`, `pitch`, `spread`), vitesse, `gravity`, `drag`, taille et couleur de la naissance à la fin, lueur (`glow`), rotation, étirement le long du trajet (`stretch`), pose au sol (`lands`, `floor`).

| Effet | Réglages qui comptent |
| --- | --- |
| Fumée | `shape` 4 (une volute : celles qui se recouvrent se fondent en une masse), `size` petit vers `end_size` grand, `opacity` 0,13 vers `opacity_end` 0, une vingtaine par seconde, `wind` 0,4 |
| Flammes | `shape` 5 (une goutte qui pointe là où elle va et ne montre que sa lueur, plus rouge et plus transparente vers sa pointe), `glow` 1,7, `opacity` 0,8 vers 0,15, `gather` 0,75 (elles se penchent les unes vers les autres), de l'orange au rouge ; un second émetteur plus petit et plus clair en fait le cœur |
| Étincelles | `glow` 1, `size` 0,03, `stretch` 0,02, `wander` 4 : un trait de lumière qui voltige |
| Éclaboussure | `rate` 0, `burst` 70, `action`, `gravity` 9,8, `stretch` |
| Copeaux, miettes | `shape` 2 (un éclat), `spin` 900, `gravity` 9,8, `lands` |
| Poussière d'un pas | `burst` 9, `action`, `spread` 170, `drag` 3, `shape` 4 |
| Lucioles | `glow` 1, `blink` 0,35, `wander` 0,6, une grande `area_*` |

`shape` choisit une forme faite par le code (bille, cube, éclat, paillette, volute, flamme) ; `model` prend à la place un modèle du jeu (une feuille, une plume). Les particules ne sont pas des entités : rien dans le jeu ne peut les lire, et elles ne changent pas la simulation. `max`, `particles3d.Budget` (un plafond pour un groupe d'émetteurs ou pour tous) et `reach` (rien au-delà de cette distance de l'œil) gardent leur nombre raisonnable. Une particule paraît et disparaît par sa taille (`appear`, `vanish`) et, si on le demande, par son opacité ; au-delà de 1, sa lueur dépasse le blanc et fait un halo dans l'image de film. Elle ne projette d'ombre que si `shadow` le demande. `ambiance.blaze(largeur, hauteur)`, dans `games/ile3d/tools/`, donne un feu de bois entier (flammes, cœur, étincelles, fumée), du foyer au bûcher.

`wind3d.Wind` donne un vent au monde (`yaw`, `speed`) et des rafales (`gust`) qui le traversent à `gust_travel` mètres par seconde. Les particules le suivent selon leur champ `wind`. Un module le lit en un point par `ge/mod/wind3d/breeze.hpp`.

Le jeu de référence est `games/ambiance3d`.

## Le ressenti

Un coup ne se sent que si l'image y répond. Chaque effet est un composant, déclenché par une action (`action`) comme les règles : le même coup de hache peut en lancer quatre, sur quatre entités, sans qu'elles se connaissent.

| Effet | Composant | Réglages qui comptent |
| --- | --- | --- |
| La vue tremble | `camera3d.Shake` | `amount` (0,2 : un pas lourd ; 0,5 : un coup ; 1 : une explosion), `decay`, `reach` (moins fort de loin) |
| Le monde s'arrête un instant | `transform2d.Hitstop` | `ticks` 3 à 6, `factor` 0 (ou 0,2 : un ralenti) |
| Un objet grossit, s'écrase, frémit | `flex3d.Pop` | `tall`, `wide`, `lean`, `swings` ; `go` pour qu'une règle le lance sur un seul objet |
| Une plante se balance au vent | `flex3d.Sway` | `give` (0,3 : un tronc ; 4 : une touffe d'herbe), `flutter`, `speed` |
| Un nombre sursaute et revient | `tween2d.Punch` | `field` : l'angle d'un outil en main (`model3d.InView.roll`), l'angle de vue (`camera3d.Camera.fov`), une lumière |

À savoir :

- **Les secousses se coupent.** `camera3d.Shake.setting` nomme une option du joueur (liste `setting`), de 0 à 100 : à 0, rien ne tremble. Tout jeu qui secoue la vue doit l'offrir ; `tools/gamekit` a la ligne toute faite (`Kit(options=(..., "camera_shake"))`).
- `Hitstop` passe par `transform2d::world_speed` : tout ce qui bouge le suit (déplacements 2D et 3D, gravité, collisions, particules, animations). Un module qui fait avancer quelque chose multiplie son pas par lui.
- `flex3d` écrit `transform3d.Flex`, une déformation qui n'existe qu'à l'écran : la position, la taille et les collisions du jeu ne changent pas. `mesh3d` et `model3d` la dessinent, et une `tween2d.Track` peut la jouer.

## Le jour et la nuit

Le module `blend` fait passer une entité d'un état à un autre quand un nombre change : ici, le ciel, le soleil, le brouillard et la lumière ambiante selon l'heure. Chaque heure qui compte s'écrit une fois, comme une entité qui porte les mêmes composants et un `blend.Key` :

```json
{ "name": "day", "components": {
    "tag.Tag": { "tag": "day" },
    "blend.Blend": { "source": "calendar", "field": "clock.Clock.hour", "length": 24 },
    "light3d.Sky": {}, "light3d.Sun": {}, "light3d.Fog": { "sky": true } } },
{ "name": "dawn", "components": {
    "blend.Key": { "of": "day", "at": 6.2 },
    "light3d.Sky": { "top_red": 92, "top_green": 112, "top_blue": 178, "horizon_red": 255, "horizon_green": 178, "horizon_blue": 158 },
    "light3d.Sun": { "yaw": -42, "elevation": 5, "red": 255, "green": 172, "blue": 132, "intensity": 0.8 } } }
```

- Entre deux `Key`, chaque nombre glisse de l'un à l'autre ; un nombre que toutes les `Key` ont pareil est laissé tranquille. `length` 24 : après la dernière heure vient la première.
- L'entité peinte vient **avant** ses `Key` dans la scène : seuls le plus ancien ciel et le plus ancien soleil comptent.
- Deux `Key` à la même heure font un saut : le soleil laisse sa place à la lune quand les deux sont à 0 d'`intensity`.
- D'autres entités suivent la même heure avec leur propre `Blend` : des lucioles (`particles3d.Emitter.rate`), des grillons (`sound.Loop.volume`), un feu qui éclaire plus loin la nuit. Leurs `Key` portent `transform2d.Disabled` et `transform2d.Hidden`, pour ne pas agir elles-mêmes.
- Rien là-dedans n'est propre à la lumière : le vent, un `postfx.Effects`, une saison, un danger qui monte se mélangent pareil.

`games/ambiance3d` fait défiler un jour en deux minutes et demie (`HOURS` dans son script : 11 `Key`). `games/ile3d` fait de même sur toute une île, en quatre minutes : `tools/ambiance.py` y tient les heures, le feu, les lucioles et les sons, à part du relief et de la nature. Ses heures sont réglées pour l'image de film avec les ombres du soleil : à midi, une intensité de 0,85 garde au sable sa couleur ; la nuit, c'est la lumière du ciel (`ambient_*`), plus que la lune, qui laisse voir où l'on pose les pieds. La lune reste basse sur la mer, pour s'y refléter, et son disque (`disc`) est bien plus faible que celui du soleil : à force égale, il ferait une tache blanche. Une pièce fermée, elle, est presque noire en plein jour, car les ombres n'y laissent que la lumière du ciel : `ambiance.indoors()` y met une `light3d.PointLight` douce qui suit l'heure. Les nuages ne prennent pas la teinte du ciel : chaque heure donne aussi leur couleur (`cloud_*`).

Un ciel vu de haut (`light3d.Sky.below`) demande que chaque heure donne aussi son `bottom_*`, proche du haut du ciel : sans cela, une bande nette apparaît sous l'horizon.

## Le rendu

`geplay` ouvre un jeu 3D sur le GPU (SDL GPU : Direct3D 12, Vulkan ou Metal), avec lissage des bords et une lumière calculée par pixel. Sans GPU, en `--headless` ou avec un pilote logiciel, le même jeu est dessiné par le processeur : lumière par sommet, tri des faces du fond vers l'avant. Les captures sans fenêtre (`--headless --screenshot`) passent par ce chemin. Les deux donnent la même scène, à la finesse près.

La 3D se dessine sous la 2D : les `postfx` s'appliquent à l'image, et un HUD en `sprite2d`, `text2d` ou `ui` reste par-dessus.

### Les ombres et l'image finie

Par défaut, les couleurs sont celles des données, multipliées et ajoutées telles quelles, coupées au blanc. Deux choses se demandent (l'[ADR 0018](adr/0018-ombres-et-image.md)). `postfx.Effects.film: true` donne l'**image de film** : la lumière se calcule en linéaire, au-delà du blanc, puis passe par l'exposition et la courbe ACES. `light3d.Sun.shadows: true` fait projeter au soleil des **ombres** douces, sur GPU (des cascades : nettes près de l'œil, jusqu'à `shadow_distance`) ; une surface non éclairée (`lit: false`) n'en projette pas. Le même `postfx.Effects` règle l'image de la 3D : `exposure`, `saturation`, `contrast`, `gain_red/green/blue`, et, avec l'image de film, `bloom` avec `bloom_threshold` et `bloom_radius` (le halo naît de ce qui dépasse le seuil : fenêtres, flammes, soleil). Les couleurs, lumières comprises, sont celles d'un logiciel de dessin ; les intensités sont des forces.

Le joueur choisit la finesse par le réglage `graphics_quality` (0 à 3 : sans ombre ni halo, jusqu'à quatre cascades), qu'un menu montre par `settings.Setting` ; un téléphone part de 1. Sans GPU, les couleurs, la courbe et l'étalonnage sont les mêmes, sans ombres ni nuages.

Les shaders sont écrits une fois en HLSL (`platform/sdl/shaders/`), et `build_shaders.sh` (dans WSL) en tire SPIR-V, MSL et DXBC dans `gen/`, versionnés : la compilation du moteur n'a besoin d'aucun outil de shader.

### Ce qui est transparent

Une forme dont la couleur a un alpha sous 255, ou une copie de modèle dont `opacity` est sous 1 (`app::ModelCommand`, pour un module qui dessine des particules ou un fantôme), est mélangée après tout ce qui est opaque, du plus loin au plus proche, sans cacher ce qui est derrière. `ModelCommand::glow` lui fait émettre sa teinte, `shadow = false` lui ôte son ombre.

## La physique

- `rigid3d.Body` : gravité (`gravity`, en m/s²) et freinage (`drag`), pour tout corps ;
- `rigid3d.Push` : deux actions poussent l'entité dans le repère d'une entité nommée (`frame`, une `tag.Tag` : souvent la caméra), le long du sol, moins en l'air (`air`), sans dépasser `max_speed` ;
- `rigid3d.Roll` : ce qui roule (une bille, une roue, un rocher) tourne sans glisser ;
- un corps qui bouge (avec une `transform3d.Velocity`) est une `collision3d.Sphere` (une bille, un rocher) ou une `collision3d.Capsule` debout (`radius`, `height` : un personnage, que sa forme arrondie fait glisser le long des murs et des arêtes). Il est arrêté par une `collision3d.Box`, `Sphere` ou `Capsule` qui porte un `collision3d.Solid` (`bounce`, `friction`). Une boîte tournée est une pente ; au-delà de `ground_slope` degrés (réglage), c'est un mur. `collision3d.Contacts` dit ce que le corps touche, s'il est au sol, et la force du dernier choc ;
- `collision3d.Sensor` : une zone qui remarque les corps qui y entrent, lève une action, ajoute une valeur à un champ et peut disparaître : un objet à ramasser, un point de sauvegarde (`checkpoint`), une arrivée (`phase.Transition`), un piège qui retire de la vie à qui y marche (sans `source`, la valeur va au corps qui entre).

Tout se passe en `FixedUpdate`, de façon déterministe : les scénarios rejouent une partie à l'identique.

## À la première personne

Le module `fps3d` fait marcher un corps vu de ses propres yeux :

- **`fps3d.Look`** sur le corps : où il regarde (`yaw`, `pitch`). Deux sortes d'actions le tournent : un **mouvement** (`look_x`, `look_y` : la souris, `mouse:dx` et `mouse:dy`, ou un doigt qui glisse, `touch_controls.TouchDrag`), à `sensitivity` degrés par pixel ; une **valeur tenue** (`turn_x`, `turn_y` : un stick, des touches), à `turn_speed` degrés par seconde, après une courbe (`curve`) qui donne de la finesse près du centre. `invert` inverse le haut et le bas, `min_pitch` et `max_pitch` bornent le tangage. Avec `capture` (par défaut), l'hôte capture le pointeur tant que le corps est là et n'est pas `transform2d.Disabled` ;
- **`fps3d.Walk`** sur le même corps (avec `transform3d.Velocity`, `collision3d.Capsule` et `collision3d.Contacts`, sans `rigid3d.Body`) : `move_x`, `move_y` le font marcher selon son regard (`speed`), `run` courir (`run_speed`), `jump` sauter (`jump_height`), avec une accélération et un freinage, peu de contrôle en l'air (`air`), une tolérance au bord (`coyote`) et une mémoire de l'appui (`buffer`). Il monte ce qui ne dépasse pas `step_height` (une marche, un trottoir), reste au sol en descendant pentes et escaliers, tient sur les pentes jusqu'à `ground_slope` (réglage de `collision3d`) et glisse sur les plus raides sans pouvoir les gravir. `min_ground` est le sol le plus bas sur lequel il marche : il s'arrête là et longe la limite (une eau pas plus haute que la taille, le bord d'un gouffre). `grounded`, `jumps`, `stride` (la distance marchée) se lisent comme d'autres champs (`rules`, `bind`) ;
- **`fps3d.WalkTo`** sur le même corps : il marche vers l'entité qui porte l'étiquette `target` au lieu d'écouter les touches (`on`, `run`), s'arrête à `stop` unités, lève `arrived_action`, et repart quand elle s'éloigne de plus de `slack`. Il va tout droit et longe ce qui l'arrête : un chemin dégagé, ou plusieurs buts l'un après l'autre. Pour un personnage dont la `Position` est aux pieds, le corps (capsule, `Walk`) est une entité et son modèle une pièce (`transform3d.Attach`, `y` à moins la moitié de la taille) ;
- **`fps3d.Eye`** sur l'entité `camera3d.Camera` : elle se place aux yeux du corps (`height` au-dessus de sa `Position`), tournée comme son regard. La tête se balance en marchant (`bob`, à mettre à 0 pour le confort) et prend en douceur la hauteur d'une marche (`settle`). `step_side` (-1 à 1) et `step_dip` (0 à 1) suivent le pas, même avec `bob` à 0 : un `bind.Bind` les recopie dans la place d'un objet tenu en vue (`model3d.InView`) pour qu'il se balance en marchant ;
- **`fps3d.Carried`** : une entité portée devant l'œil, dans son repère (`x` à droite, `y` en haut, `z` devant) : l'outil tenu en main, une lampe.

Le champ de vision est le `fov` de `camera3d.Camera` : une option du joueur (`settings.Setting`) le règle par un `bind.Bind`, comme le balancement (`Eye.bob`) ou la sensibilité (`Look.sensitivity`).

`games/ile3d` se parcourt ainsi : sur le relief, entre les troncs et les rochers semés, la hachette tenue en vue, la mer jusqu'à la taille.

On y abat le palmier du camp : un préfab dont le `strike3d.Sturdy` porte le tronc, l'entaille, la souche et les bûches (`parts`, `transform3d.Attach`, `strike3d.Stage` et `Topple`). La racine n'est pas tournée, seul le modèle l'est : `Topple` écrit la direction de chute en repère du monde, qu'`Attach` lit dans celui du possesseur.

Au clavier et à la souris : `move_x`, `move_y` sur ZQSD ou WASD, `look_x`, `look_y` sur `mouse:dx`, `mouse:dy`, `jump` sur Espace, `run` sur Maj. À la manette : le stick gauche pour marcher, le droit pour `turn_x`, `turn_y`. Sur téléphone : un `TouchStick` pour marcher et un `TouchDrag` sur le reste de l'écran pour regarder.

**Une pièce d'un objet** : `transform3d.Attach` tient une entité à sa place (`x`, `y`, `z`, `yaw`, `pitch`, `roll`) dans le repère de son propriétaire (`transform2d.Owner`, posé d'office sur les `parts` d'un préfab), tourné et penché avec lui : le toit d'une maison, le tronc d'un arbre qui tombe (`lean`), une roue.

## Viser et utiliser

Le module `interact3d` fait viser et utiliser les choses du monde, vues des yeux d'un joueur :

- **`interact3d.Aim`** sur l'œil (la caméra, avec `fps3d.Eye` ou non) : un rayon part de l'œil, droit devant (son -Z), jusqu'à `range` (2,5 par défaut). La première forme de `collision3d` qu'il rencontre parmi les `Solid` et les `Usable` est visée si c'est un `Usable` à sa portée : un mur ou une porte fermée cache ce qui est derrière. Le corps de qui regarde (une forme dont le rayon part de l'intérieur) n'est pas vu. Quand l'action `use` (`use` par défaut) est pressée, ce qui est visé est utilisé ; `has_target` et `distance` disent ce qui est visé ;
- **`interact3d.Usable`** sur la chose (une `transform3d.Position` et une forme de `collision3d`, `Solid` ou non) : utilisée, elle lève son `action`, ajoute `value` au champ `field` de l'entité étiquetée `source` (ou au sien), compte ses `uses` et, avec `vanish`, disparaît. Une porte qui s'ouvre (son action allume un `toggle.Toggle` que suit le `toggle.ShownBy` inverse de la porte), un objet ramassé (`vanish`, et `field` sur l'inventaire ou la réserve du joueur), un levier, quelqu'un à qui parler. `range` (0 : celle de l'`Aim`) raccourcit sa portée ; `aimed` dit qu'elle est visée ;
- **`interact3d.Prompt`** sur un `text2d.Text` de l'écran : il montre le `prompt` de ce qui est visé (« Ouvrir », « Prendre ») et devient invisible sinon ; avec `own_text`, il garde son propre texte (la touche à presser, à côté).

Sur un écran tactile, l'action `use` vient d'un toucher bref (`tap` d'un `touch_controls.TouchDrag`) ; `assist` (en degrés) vise ce qui est près du milieu de la vue quand le rayon ne vise rien, et `dwell` utilise une chose regardée assez longtemps, sans bouton. À la manette, `use` est un bouton. Lister `interact3d` après `fps3d` dans le manifeste : l'œil vise d'où il est à ce tick.

`games/promenade3d` montre les deux modules ensemble : une cour à parcourir, un escalier, un muret à sauter, une porte à ouvrir et un objet à prendre, au clavier et à la souris, à la manette ou au doigt.

## La 2.5D

Un jeu dont la logique reste en 2D (`transform2d.Position`, `grid2d`, `path2d`, `waves`…) se dessine en 3D en ajoutant `transform3d.OnPlane` à ses entités : elles reçoivent chaque image une `transform3d.Position` au sol, (x, y) en 2D devenant (x · `scale`, `height`, y · `scale`) en 3D, et un `yaw` tiré de leur angle 2D (`turn`). Tout ce qui lit une position 3D marche alors sur elles : `mesh3d` les dessine, `camera3d` les suit, `light3d` y pose une lumière.

Pour viser ce sol à la souris ou au doigt, `camera3d.Pointer` prolonge le pointeur (`pointer_x`, `pointer_y` par défaut) à travers la caméra jusqu'au plan de hauteur `height`. Il écrit le point touché dans `x`, `y`, en unités du plan 2D (`scale`, le même que `OnPlane`), et `hit` dit si le sol est touché. Avec `ground_x` et `ground_y`, il le donne aussi à deux actions du jeu, que lit par exemple un `grid2d.GridCursor` (`pointer_x`, `pointer_y`) à la place du pointeur de l'écran.

Dans l'autre sens, `transform3d.ToPlane` met sur le plan 2D une entité qui vit en 3D (le joueur à la première personne, un objet porté par la physique) : à chaque tick, les `x` et `z` de sa `transform3d.Position`, divisés par `scale` (le même que `OnPlane`), deviennent sa `transform2d.Position`. Les modules qui travaillent sur le plan voient alors où elle est : qui est près de qui, ce qu'un regard surveille, une carte. La position 3D commande : un `OnPlane` posé sur la même entité est ignoré.

## Pas encore

Ombres des lampes, occlusion ambiante, eau, ciel diffusant, squelettes à peau (`skins`), textures sur les formes de base, rendu GPU dans le navigateur (WebAssembly reste sur le chemin processeur) : voir les ADR 0016 et 0018.
