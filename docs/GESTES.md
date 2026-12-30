# Les gestes à la première personne

Ce que le joueur fait de ses mains, en vue à la première personne ([docs/RENDERING_3D.md](RENDERING_3D.md#à-la-première-personne)) : lancer, attendre, ferrer, ramener ; frapper en rythme avec le bon outil ; choisir un plan, le poser, le bâtir. Chaque geste est un assemblage de petits modules sans mot de jeu : une attente avec une touche à saisir sert aussi bien à un tir de réflexe, une tension à tenir à une corde qu'on tire à deux.

Le jeu qui les montre et les teste : [`games/gestes3d`](../games/gestes3d/game.json), une plage et un ponton (scènes `jetty`, `beach` et `yard`), le flanc d'une colline (`hill`), et le chantier d'un tailleur de pierre (`quarry` : fabriquer par étapes, porter, ranger, un maçon à son poste), un fournil (`bakery` : cuire au four, sécher sur un fil), et un camp (`camp` : la faim, la soif, le jour et la nuit, la pluie ; voir [GAMEKIT.md](GAMEKIT.md)). Il s'écrit par script ([`tools/make_assets.py`](../games/gestes3d/tools/make_assets.py)) et se copie : c'est la référence des réglages ci-dessous.

```bash
./build/platform/platform/sdl/geplay games/gestes3d/game.json     # y jouer
./build/dev/runner/gerun games/gestes3d/game.json --test          # ses scénarios, réussis et ratés
```

Les commandes sont celles d'Îlot. Clic gauche ou la gâchette droite : le geste de l'outil (tenir, lâcher, appuyer), et poser un plan. E ou le bouton ouest : utiliser ce qu'on a devant soi (ici, agrandir une cabane finie). Clic droit, R ou le bouton est : ramener la ligne. 1, 2, 3, 4 (ou Tab, ou le bouton nord) : la hachette, la canne, la pioche, le marteau. B : les plans ; flèches gauche et droite, qui ne font donc pas marcher (ou Tab, ou la croix) : le plan d'avant ou d'après. Sur un téléphone, cinq boutons, un joystick, et le reste de l'écran pour regarder.

## La pêche

| Moment | Module | Ce que fait le jeu |
| --- | --- | --- |
| Charger le lancer | `gesture.Charge` | tant que `act` est tenue, `load` monte de 0 à 1 en `full` secondes ; lâchée, elle lève `cast` et garde sa force dans `power` |
| Lancer | `launch3d.Thrown` | le flotteur part de la main (`from`) vers où l'œil regarde (`aim`), entre `min_speed` et `max_speed` selon `power` ; il s'arrête sur l'eau (`surface`, lève `splash`) ou par terre (`dry`) |
| Ce qui mord | `lottery.Draw` | au `splash`, tire un des `Lot` du groupe : chacun a un poids, des conditions (`Need`), une taille au hasard |
| Attendre, sentir | `reaction.Cue` | une attente au hasard (`wait_min` à `wait_max`), de fausses touches (`feints`, action `nibble`), puis la vraie (`bite`) |
| Ferrer | `reaction.Cue` | appuyer pendant `window` secondes lève `hooked` ; trop tôt (`early_action`) ou trop tard (`late_action`), c'est raté, et avec `again` une autre touche viendra |
| Ramener | `tug.Tug` | tenir `act` tend le fil, lâcher le détend ; la tension doit rester dans une bande qui bouge |
| Le fil et la canne | `cord3d.Cord` | une corde qui pend entre deux entités, se tend et se pose sur l'eau (`floor`) ; la canne en est une aussi, qui plie |
| La prise | `lottery.Draw`, `lottery.Reveal` | `caught` compte la prise dans le panier et montre le poisson et son poids quelques secondes |

### Une espèce est une donnée

Une espèce est un préfab avec trois choses, sans une ligne de code :

```jsonc
"components": {
  "lottery.Lot": { "set": "sea", "weight": 5, "low": 2000, "high": 14000, "skew": 1.8,   // sa fréquence, son poids en grammes
                   "source": "basket", "field": "rules.Number.value", "give": 1 },
  "tug.Rival": { "strength": 0.75, "yield": 0.15, "surge_max": 1.8, "stamina": 14 }        // sa combativité
},
"parts": [
  { "components": { "lottery.Need": { "field": "collision3d.Sensor.inside", "source": "reef_water",
                                      "min": 1, "outside": 0 } } }                          // seulement au récif
]
```

- **Le lieu** : une zone est un `collision3d.Sensor` ; un `Need` lit s'il y a quelque chose dedans (le flotteur).
- **L'heure** : un `Need` lit l'horloge du jeu. `min` au-dessus de `max` fait le tour de minuit (le bar, de 18 h à 7 h). `outside` est ce qui reste des chances en dehors : 0 (jamais) à 1.
- **La distance** : un `Need` sur `launch3d.Thrown.distance` (le thon, au-delà de 13 m).
- **La taille** compte dans la lutte : `lottery.Draw.share` (0 : le plus petit, 1 : le plus gros) règle `tug.Tug.effort` par un `bind.Bind`.

### La tension

`tension` va de 0 (mou) à 1 (près de casser). Tenir l'action la monte de `tighten` par seconde, lâcher la descend de `slacken`. Une bande large de `width` glisse le long de la jauge :

- **dedans**, `progress` monte de `gain` par seconde, et l'autre se fatigue (`stamina`) ;
- **au-dessus**, `strain` monte, d'autant plus vite qu'on tire fort : à 1, ça casse (`broken_action`) ;
- **au-dessous**, `progress` redescend, et après `slack_time` secondes l'autre se décroche (`slipped_action`).

L'autre alterne calme et à-coups (`tug.Rival`) : pendant un à-coup, il tire de lui-même (`strength`) et on ne gagne presque rien (`yield`). Le bon geste est de lâcher quand il part, puis de reprendre.

### Le rendre lisible sans texte

Tout ce qui se voit est branché par `bind.Bind` et `tween2d.Track` sur les nombres des modules : la canne recule avec `Charge.load`, plie avec `Tug.tension`, le flotteur plonge à la touche (`Thrown.dip`) et revient avec `Tug.progress` (`Thrown.drawn`). Des sons ou des vibrations se branchent de même sur les actions (`bite`, `surge`, `snapped`).

**L'animation de la canne** tient dans un seul nombre, l'inclinaison de la main (`rod_hand`, `fps3d.Carried.pitch`), qu'un `tween2d.Settle` amène en douceur vers ce que chaque moment demande : en arrière pendant la charge, un fouet vers l'avant au lancer (le fil part six ticks après, quand la canne revient), un coup de nez à la touche, un relevé sec au ferrage, puis elle se baisse à mesure que le fil tire. Chaque moment est un `Bind` avec `rests` (il n'écrit que pendant son `phase.ActiveIn` ou son `toggle.ActiveBy`) ou un `Track`. La poignée et la main sont un modèle (`model3d.InView`) ; le reste de la canne est une `cord3d.Cord` accrochée à la même main, donc elle plie, et le fil part de son bout.

### Le déléguer

Rien ne dit que c'est le joueur qui appuie : les modules lisent des actions. Un habitant qui pêche peut lever les mêmes, ou n'utiliser que `lottery.Draw` à intervalles réguliers, avec sa chance (`luck`).

## Les petits gestes de la main

Sortir un poisson, puiser, boire, manger, fabriquer, ramasser, déposer : une main vient dans la vue avec une chose, suit quelques poses, fait son bruit et repart. Moins d'une seconde et demie, et le joueur continue de marcher et de regarder autour de lui. La scène `hands` de `gestes3d` les montre tous (touches 1 à 8).

Un geste est **une table de poses**, pas un cas particulier. `tools/gamekit/moves.py` en fait des entités avec les modules du moteur (`tween2d.Track` pour les poses, `model3d.Held` pour la chose tenue, `toggle` pour la montrer le temps du geste, `rules.Press` pour ce qui arrive en route) :

```python
from gamekit.moves import Move, lowered, moves, relays

PICKED_UP = Move("picked_up", "picks_up", "hand_open_a", [        # son nom, l'action qui le lance, la main
    (0, dict(x=.3, y=-.85, z=-.5, pitch=-20)),                    # (tick, pose) : 60 ticks par seconde
    (16, dict(x=.1, y=-.31, z=-.8, pitch=-34)),                   # ce qu'une pose ne dit pas ne change pas
    (34, dict(y=-.13, z=-.54, pitch=12)), (46, dict(y=-.14)), (66, dict(x=.3, y=-.85))],
    holds="shell", socket="palm", held=(17, 66),                  # la chose, là où elle tient, et quand
    cues={17: "takes"})                                           # ce qui arrive en route : un son, des gouttes
scene += moves([PICKED_UP]) + lowered([("lamp", "model3d.InView.y")], [PICKED_UP])
```

- **Trois mains** (`games/gestes3d/tools/make_models.py`) : `hand_open_a` (la droite, paume en l'air), `hand_open_b` (la gauche), `hand_grip` (la droite fermée). Îlot en a une quatrième, `main_porte_a` et `_b` (à plat, pouce écarté) : **pour tout ce qui est long, large ou gros, aucun doigt ne le traverse**. Leurs prises : `palm` (posé dans le creux ou sur la main à plat), `cup` (ce qui est rond et tient entre le pouce et les doigts), `across` (en travers), `handle` (un manche), `along` (un bâton tenu debout), `hang` (ce qui pend). Un modèle qui a déjà sa main (une gourde) s'en passe : pas de `holds`.
- **La chose change avec l'action** : `holds={"eats_fish": "fish", "eats_coconut": "coconut"}`, puis `relays(["eats_fish", "eats_coconut"], "eats")` pour que les deux lancent le même geste. Une chose de plus à manger est une ligne de plus. Ce qu'on fabrique se montre de même : l'action `crafted`, levée en route, met l'outil fini dans la main.
- **Deux mains** sont deux `Move` lancés par la même action.
- **La main qui tient la chose fait le geste** (manger, boire, jeter ce qu'on a en main) : le `Move` part de la pose de repos, et `gives_way(numbers, moves)` cache tout ce que cette main peut tenir dès la première image, puis le fait revenir quand le geste est fini, même si elle tient alors autre chose. `numbers` : `[(tag, champ, valeur au repos)]`.
- **L'autre main** (ramasser avec la gauche) ne touche à rien : la droite garde ce qu'elle tient, à sa place.
- **L'outil tenu s'efface** quand c'est voulu, le temps du geste, avec `lowered`. S'il est mené par un `bind.Bind`, donner les deux bouts de ce `Bind`, qui réécrirait le reste.
- **Rien ne bloque** : la main est posée dans la vue (`model3d.InView`), donc suit le regard. L'effet (rendre la faim, remplir la gourde) se branche sur l'action qui lance le geste, ou sur un `cue` pour qu'il tombe au bon moment.
- **Les limites de la vue** : à 0,5 m, une main est visible entre -0,23 et 0,23 de haut ; à 0,8 m, entre -0,37 et 0,37. Un avant-bras fait 46 cm : trop levé, on en voit le bout.

## Récolter

Tout ce qui se frappe tient dans le module `strike3d` : un arbre, un rocher, une épave, et aussi bien une porte à enfoncer ou un clou à planter.

| Pièce | Composant | Réglages |
| --- | --- | --- |
| Le bras | `Swing` | sur une entité posée à l'œil (`fps3d.Carried` à 0, 0, 0) : `action`, `delay` (le temps que le coup arrive), `rest` (d'un coup au suivant), `range`, `hold` (tenir répète les coups) |
| L'outil | `Edge` | ce que vaut l'outil tenu contre une matière (liste `material` du jeu) : la hache, 2 contre le bois et 0,5 contre le reste |
| La chose | `Sturdy` | `material`, `strength` (la somme des coups qu'elle encaisse), `tough` (un coup de cette force ou moins ne fait rien), `fall` (elle met ce temps à tomber), `regrow` (elle repousse) ou `vanish` |
| Ses états | `Stage` | une pièce visible, et dans le passage, entre deux restes : le tronc entier, le tronc entaillé, la souche |
| Sa chute | `Topple` | la pièce tremble à chaque coup, puis bascule à l'opposé de celui qui frappe (avec `transform3d.Attach`) |
| Ce qu'elle donne | `Yield` | un nombre au hasard, ajouté à n'importe quel compteur, à la fin ou à chaque coup |

**La hache tenue** (`HATCHET`, dans `make_assets.py`) va d'une pose levée à une pose d'impact, que `Swing.swing` parcourt de l'élan (-0,6) au coup (1). Un outil à tranchant se modélise tourné autour de son manche, dans la main, pour que le tranchant arrive en premier : tourner tout le modèle emmènerait l'avant-bras.

**Le rythme** rend le geste agréable à répéter : un nouvel appui au moment où le bras est prêt (à `beat` secondes près) monte `combo` d'un cran, et chaque cran ajoute `bonus` à la force. Cinq coups en rythme abattent un arbre qui en demande six en laissant le bouton enfoncé.

**Voir le coup** : `Swing.swing` est la position du bras (0 au repos, un peu en arrière, puis 1 au contact, tenu `stop` secondes). Des `bind.Bind` en tirent la hauteur, l'avancée et l'inclinaison de l'outil. `hit_x`, `hit_y`, `hit_z` disent où des éclats doivent partir ; `struck`, `glanced`, `missed`, `chop`, `chip`, `timber` sont les actions où brancher sons, secousse et arrêt sur image.

**Changer d'outil** : les phases du module `phase` (`rod`, `axe`, `pick`). Chaque outil est montré et agit dans la sienne (`ShowIn`, `ActiveIn`) ; ligne à l'eau, on ne peut pas en changer.

**Déléguer** : un habitant a son propre `Swing`, sans action ; il frappe quand une règle met `wanted` à vrai.

**Ce qui revient** : `strike3d.Sturdy.regrow` rend une chose entière là où elle est, sous les yeux de qui la regarde. Pour une chose qu'on emporte, le module `renew` garde l'endroit plutôt que la chose. Un `renew.Spot` fait la sienne d'un préfab, voit qu'elle n'est plus là, et en fait une autre :

- `after` (et `after_high`, pour un temps tiré au hasard) : le délai, en secondes ;
- `source` et `away` : elle ne revient pas tant que celui-là est à moins de `away` mètres ;
- `on_action` : elle attend en plus qu'une action soit pressée (la marée, un nouveau jour) ;
- `spent` et `spent_at` : elle est prise dès qu'un de ses nombres atteint cette valeur, et ce qui en reste (une souche) est ôté quand la suivante arrive.

Le lieu porte la position et le tour ; tout son état tient dans ses champs, donc se sauve. La première planche de l'épave de `gestes3d` (`tide_board`) en est un exemple. Ce que la chose laisse en se cassant doit lui appartenir (`transform2d.Owner`) pour partir avec elle.

## Monter et descendre

Le module `ride3d` assoit quelqu'un sur ce qui bouge, le porte et le fait descendre : une charrette, une barque, un cheval, un wagon. Il ne sait pas ce qui fait avancer le véhicule.

- **Une place** est un `ride3d.Seat` sur le véhicule. Pour plusieurs places, une pièce par place (`transform3d.Attach`, `transform2d.Owner`), chacune avec son `Seat` et sa `tag.Tag`.
- **Le joueur** porte un `ride3d.Rider`. `board` est l'action que lève l'`interact3d.Usable` de la coque (« E : Monter »), `leave` celle de la descente. Avec `turned` à `fps3d.Look.yaw`, il regarde librement et tourne avec le véhicule. `fps3d.Walk` s'arrête tout seul : assis, le corps n'a plus de `transform3d.Velocity`, qui lui est rendue à terre.
- **Un passager** porte le même `Rider`, sans `turned` : il se tourne et penche comme sa place. `starts_on` l'assoit dès le début (un naufragé sur son radeau) ; son `board` le fait passer d'une place à l'autre.
- **Un personnage repéré à ses pieds** ne porte pas de `Capsule` lui-même, car une forme est centrée sur la `Position` : la mettre, avec son `interact3d.Usable`, sur une pièce à hauteur de poitrine. Plus bas, la coque ou le radeau la cache à qui regarde.
- **Un personnage dont le modèle regarde vers +Z** (ceux de `tools/modelkit`) s'assoit dos à l'avant de la place, alors que l'avant d'une entité est vers -Z : ajouter 180 au `yaw` du `Seat` qui lui est destiné.
- **`sit`** est la hauteur de la `Position` au-dessus du siège : positive pour un corps repéré en son milieu, négative pour un personnage repéré à ses pieds.
- **Descendre** cherche un sol sûr, d'abord là où l'on regarde : pas trop pentu, assez haut (`drop`), avec la place du corps et sans mur entre les deux. En eau profonde le fond est trop bas : on reste, et `refused_action` est levée. `can_leave` sert à n'afficher l'invite que quand on peut descendre.

Dans `game.json`, `ride3d` se place avant `fps3d` : l'œil est alors là où est le corps dans le même tick.

## Naviguer

Le module `boat3d` conduit une coque sur l'eau de `water3d` : une barque, un canoë, un radeau. `ride3d` y monte et en descend ; aucun des deux ne connaît l'autre, un `bind.Bind` suffit (`ride3d.Seat.taken` vers `boat3d.Oars.manned`).

- **`Hull`**, la coque : l'inertie (`glide`), la quille qui empêche de déraper (`keel`), la gîte et l'assiette (`heel`, `squat`). `water3d.Floats` la fait monter et tanguer avec les vagues. Elle s'arrête où l'eau est trop peu profonde (`aground_action`), mais peut toujours repartir vers le large ; les solides (rochers, pontons, autres coques) l'arrêtent et la détournent (`bump_action`).
- **`Oars`**, les rames : tenir la direction suffit, la barque avance coup par coup. Appuyer sur `action` à `beat` seconde près du début d'un coup le renforce, et le suivant davantage, jusqu'à `combo_max` : le geste est facile à tenir et agréable à bien faire. `paddle` fait une pagaie, qui change de côté.
- **`Within`**, la zone permise : au-delà, un courant ramène, sans mur ; `limit_action` prévient.

**Montrer les rames** : `left` et `right` vont de -1 (pelles vers l'étrave) à 1 (en fin de coup), `left_dip` et `right_dip` de 0 (hors de l'eau) à 1. Quatre `bind.Bind` les donnent au `yaw` et au `roll` du `transform3d.Attach` de chaque rame, dont l'origine est au tolet. `games/gestes3d/prefabs/boat.json` est l'exemple à copier : modèle retourné (l'étrave des modèles est vers +z, l'avant d'une entité vers -Z), rames rangées cachées quand on rame, deux places.

**Pièges** :

- Un passager ne doit pas être `Solid` : il bloquerait la coque qui le porte.
- `boat3d` avance avant `transform3d.integrate` ; un module qui pousse la coque (vent, courant) ajoute à `push`, `push_x`, `push_z` ou `twist` avant `boat3d.sail`.
- C'est la profondeur sous l'eau calme qui arrête la coque, pas la hauteur des vagues.

## Bâtir

Le module `build3d` tient tout le chantier, du plan à la version suivante. Il ne connaît ni maison ni bois : un campement, une tourelle, un meuble dans une pièce se font de même.

| Moment | Composant | Ce qu'il fait |
| --- | --- | --- |
| Choisir | `Builder`, `Plan` | les `Plan` de la scène sont offerts dans leur `order` ; un plan pas encore appris porte `transform2d.Disabled` |
| Viser | `Builder` | le plan se pose sur le sol regardé, à `range` au plus ; librement ou, avec `on_grid`, à la case de `grid` et au pas de `turn_step` |
| Savoir si ça tient | `Builder.valid`, `Builder.why` | sous le plan : du sol partout (1), assez plat (`uneven`, 2), rien ni personne dans le volume ni sur le sol (3), pas trop près d'un autre chantier (`gap`, 4), près de ce qu'il lui faut (`near`, 5), et il en reste (`left`, 6) |
| Le voir | `Ghost` | une pièce montrée tant que le plan est visé : toujours, seulement quand il tient (la verte), seulement quand il ne tient pas (la rouge), ou pour une seule raison (un texte) |
| Apporter | `Bringer`, `Supply` | tenir l'action devant le chantier prend `load` unités d'une réserve (`reserve.Reserve`) toutes les `rest` secondes, tant qu'il en manque à l'étape |
| Frapper | `Site.effort` | ce qui bâtit ajoute à ce nombre ; ici un `strike3d.Yield` avec `each_hit` et `by_power` : le rythme compte aussi au marteau |
| Voir avancer | `InStage` | une pièce présente d'une étape à une autre : les piquets et la ficelle, le plancher, la charpente, les murs et le toit |
| Agrandir | `Site.into`, `Site.evolve` | un chantier fini laisse sa place à un autre préfab, au même endroit et tourné pareil |
| Démonter | `Bringer.demolish` | le chantier s'en va et rend `refund` de ce qu'on y a mis |

Un chantier est un préfab : sa racine porte `Site`, une boîte `collision3d.Sensor` autour de lui (on l'atteint, on la traverse), un `strike3d.Sturdy` de résistance 0 (il ne casse jamais) et son `Yield` ; ses parties portent les `Supply` et les `InStage`, posées par `transform3d.Attach`. La cabane de `gestes3d` a les trois étapes de `cabane_a`, `cabane_b` et `cabane_c` : une fois les modèles 3D lus par le moteur, chaque étape devient une seule partie avec son modèle.

**Bâtir sur un relief** (`terrain3d.Terrain` avec `collision3d.Solid` ; scène `hill`). Le terrain sous un plan est regardé partout, et pas seulement aux coins : une bosse au milieu compte. `Plan.uneven` dit la dénivelée acceptée, et `Plan.stand` à quelle hauteur on pose :

| `stand` | Où l'on pose | Ce qu'il faut au bâtiment |
| --- | --- | --- |
| 0 (défaut) | au point le plus bas | rien, si le sol peut dépasser un peu du plancher |
| 1 | au point le plus haut | des pieux ou une base qui descendent d'au moins `uneven` |
| 0,5 | à mi-hauteur | un sol aplani : ce qu'on ôte d'un côté comble l'autre |

Pour aplanir, une partie du chantier porte un `terrain3d.Shape` avec `mode` 3, `height` 0 et `from_self` (la hauteur est alors celle du chantier, tourné comme lui). Avec un `InStage`, le terrassement ne se fait qu'au début des travaux ; démonter le chantier rend son sol à la colline. Dans `gestes3d`, c'est `earthworks()`.

**Ne pas bâtir sur ce qui est là.** Un plan refuse (3) ce qui arrête un corps : un solide, un corps qui bouge, les arbres et les rochers qu'un `scatter3d.Scatter` solide a semés, un autre chantier. Ce qui n'arrête rien mais occupe son coin de sol (un feu, une marmite, un sac posé, une souche) le dit avec `build3d.Footprint` : une largeur et une profondeur autour de sa position, tournées avec lui. Caché ou désactivé (ramassé, pas encore là), il ne prend rien. Le menu fretin qu'on ramasse (cailloux, coquillages) n'en a pas besoin.

Le même bouton pose, apporte et frappe. Seul le marteau bâtit : la hache et la pioche ont un `Edge` de force 0 contre la matière `frame`.

**Déléguer** : un habitant porte un `Bringer` avec `wanted` et un `Swing` avec `wanted`, sans action ; ou, sans geste du tout, une règle ajoute à `Site.effort` et à `Supply.brought`.

## Écrire un scénario qui répond au jeu

L'instant de la touche et les à-coups dépendent de la graine : on ne les écrit pas à la main. [`tools/play.py`](../games/gestes3d/tools/play.py) joue avec `gerun`, lit la tension, décide, et écrit les entrées du scénario. À relancer après un changement de réglage :

```bash
python3 games/gestes3d/tools/play.py build/platform/runner/gerun    # un gerun en Release : 30 s
python3 games/gestes3d/tools/make_assets.py                         # liste les scénarios dans le manifeste
```
