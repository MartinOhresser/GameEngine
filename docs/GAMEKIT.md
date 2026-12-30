# Le kit commun aux jeux (`tools/gamekit`)

Écran titre, options, pause, fin de niveau, choix du niveau, sauvegarde, textes français et anglais, police accentuée et sons : tout jeu en a besoin, et ils se ressemblent. `tools/gamekit` est un paquet Python qui les fabrique, depuis le `tools/make_assets.py` du jeu. Il n'écrit que du JSON, des PNG et des WAV : le jeu reste sans C++, et rien du kit n'est nécessaire pour y jouer.

Ce qu'un jeu montre pendant qu'on joue (viseur, stocks, objectif, carnet, dialogue) est dans [HUD.md](HUD.md).

Il ne demande que Python 3 (ni numpy, ni Pillow). `games/kit_demo` est un jeu complet, le plus petit possible, qui l'utilise en entier : [`games/kit_demo/tools/make_assets.py`](../games/kit_demo/tools/make_assets.py) est le modèle à copier.

```python
import os, sys
GAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(GAME, "..", "..", "tools"))
from gamekit import Kit, Play, Theme, fonts, sounds

theme = Theme(style="pill", accent=(120, 220, 255), title_colour=(220, 245, 255))
kit = Kit(GAME, theme, levels=3)

fonts.save_font(os.path.join(GAME, "art"), "font", "DejaVuSans", 48)
bank = sounds.Bank(os.path.join(GAME, "sounds"), seed=7, key="E", scale="minor", timbre="soft")
bank.effects()
bank.ambience("calm", seconds=24)

niveaux = ["level_1", "level_2", "level_3"]
scenes = {"title": kit.title("level_1", resume=niveaux, name="game.name") + kit.music("calm"),
          "levels": kit.level_select(niveaux)}
for n, nom in enumerate(niveaux, 1):
    scenes[nom] = mon_niveau(n) + kit.pause(restart=nom, levels="levels") + kit.level_end(
        n, restart=nom, following=niveaux[n] if n < 3 else None, levels="levels",
        stars=("hero", "pickup.Collector.count"))

kit.save_game({"schema_version": 1, "name": "mon_jeu", "simulation": {"tick_rate": 60, "seed": 1}},
              scenes, {"fr": {"game.name": "Mon jeu"}, "en": {"game.name": "My game"}},
              bindings={"move_x": {"key:right": 1, "key:left": -1}},
              scenarios=[Play("starts", "title").press("accept", 30).expect("scene is level_1").lasts(90)])
```

`save_game` écrit tout : `game.json`, scènes, préfabs, textes, `input.json`, scénarios, images des menus. Il **complète** le manifeste d'après ce que les entités utilisent (modules et leurs dépendances, listes d'actions, de tags et de menus, atlas, réglages). Ce que le jeu y a déjà mis reste. Un jeu qui écrit ses fichiers lui-même appelle `kit.merge(manifeste, entités)`, `kit.bindings(...)`, `kit.texts(...)` et `kit.save_art()`.

## Les écrans

Chaque méthode rend une liste d'entités à ajouter à une scène. Le clavier, la souris, le doigt et la manette fonctionnent partout.

| Méthode | Ce qu'elle fait |
| --- | --- |
| `title(start, resume, name, more)` | Continuer (grisé sans sauvegarde), Nouvelle partie (demande avant d'effacer), Options, Quitter. `resume` : une scène, ou la liste des niveaux (il reprend après le dernier gagné). Sans `resume` : un seul bouton « Jouer ». `saved=True`, à la place de `resume` : la partie entière est gardée (voir « La sauvegarde »). |
| `save_sign(at, dy)` | « Partie sauvegardée », quelques secondes en haut de l'écran, quand l'action `game_saved` est levée ; une phrase plus longue sur `save_failed`. |
| `pause(restart, levels, title)` | Pause sur Échap, P, Start ou le bouton du coin ; les options s'ouvrent par-dessus. |
| `level_end(level, restart, following, levels, stars)` | Le jeu déclenche l'action `win` ou `lose` ; l'écran vient `delay` ticks plus tard, et la progression est gardée. `stars` : le tag et le champ qui comptent les étoiles (0 à 3). |
| `level_select(scenes, columns, first)` | Une case par niveau, cadenas et étoiles. `first` : le numéro du premier, pour un jeu qui a une page par monde (voir `games/prisme`). |
| `interlude(words, line, to, seconds)` | Une scène entière : quelques mots sur le noir (le nom d'un chapitre), le temps que la suivante se prépare. Une touche, un clic ou un doigt passe tout de suite. |
| `chapter_end(action, words, line, tallies, buttons)` | La fin d'un chapitre, par-dessus le monde qui continue de vivre : un titre, une phrase, ce qu'on a fait, et où aller. Le jeu tient le joueur immobile pendant que `ended` est allumé. |
| `options(pauses)` | Déjà dans `title` et `pause` : affichage, taille, vsync, volumes, langue, et les touches si `Kit(controls=...)`. `Kit(options=...)` choisit les lignes ; `"interface_size"` y ajoute la taille de l'interface et `"mouse_speed"` la sensibilité de la souris (`Kit.drives("mouse_speed", tag, "fps3d.Look.sensitivity", 0.12)` la branche) ; `"camera_shake"` y ajoute les secousses de la caméra (`camera3d.Shake.setting`), pour le confort. |
| `music`, `fade_in`, `go`, `button`, `column`, `label`, `picture` | Les pièces, pour les écrans propres au jeu. |

À savoir :

- Le jeu dessine ce qu'il y a derrière les menus. Au-dessus du titre, une entité du jeu prend `kit.on_title()` si une page doit la cacher.
- Les actions `win`, `lose`, `pause`, `resume`, `back`, `restart`, `new_game`... appartiennent au kit. Le jeu les déclenche (`rules.Watch`, `rules.Press`) ou les écoute (`sound.Sound`, `rules.OnAction`).
- Le tag `ended` a un `toggle.Toggle` allumé dès `win` ou `lose` : une règle qui doit s'arrêter à ce moment prend `active("ended", inverse=True)`.
- `kit.places["title_open_options"]` donne le milieu d'un bouton, pour cliquer dessus dans un scénario.

## Le carnet de fabrication

`gamekit.recipes` met à l'écran le module `recipes` : les catégories, les recettes de celle qu'on regarde (une silhouette pour ce qu'on ne connaît pas encore), ce que demande celle qu'on a choisie et ce qu'on en a, puis Fabriquer, Suivre ou Ne plus suivre. La recette suivie reste dans un encadré en haut à droite, carnet fermé.

```python
prefabs["hatchet"] = recipes.recipe("hatchet", "tools", needs=[("wood", 2, 0), ("stone", 1, 1)],
                                    words="make.hatchet", line="make.hatchet.line", state=1,
                                    action="got_hatchet")
made += [{"name": "hatchet", "prefab": "hatchet"}]
made += recipes.screen(kit, [("tools", "book.tools")], "craft", atlas="made", things="things")
made += kit.pause()
```

- Les stocks sont des `reserve.Reserve` : ce qu'on y voit est ce que dépense la fabrication.
- `recipe(...)` : `state=1` pour une recette connue d'avance ; `after="hatchet"` pour celle que la hachette débloque ; `unlock="action"` pour celle que le jeu débloque ; `closes=True` ferme le carnet en la fabriquant (un bâtiment, dont on choisit ensuite la place) ; `action` est ce que la fabriquer fait, une fois le jeu reparti. Un ingrédient `(sorte, quantité, image, True)` est exigé sans être pris.
- Ce qu'une recette donne : `gives="hatchet"` met un (`amount`) de cette ressource dans sa réserve, et la recette est refusée s'il n'y a pas la place (`max`). Un bâtiment ne donne rien : ses ingrédients sont marqués gardés (ils s'apportent ensuite au chantier), `closes=True`, `action` ouvre le choix de l'endroit, et `done_by` est l'action levée une fois bâti — c'est alors qu'il compte comme fait et ouvre la suite.
- `Recipe.known` et `Recipe.followed` se lisent comme des drapeaux (`bind.Bind`, `rules.Watch`).
- `found="book_found"` : le carnet (et son bouton) n'existe qu'une fois ce `toggle.Toggle` allumé.
- `atlas` porte une image par recette, `things` une par sorte d'ingrédient. `places` et `lines` : combien de recettes une catégorie montre, et combien d'ingrédients une recette demande, au plus.
- B ou le bouton Retour (Select) de la manette ouvre (et le bouton du coin), Échap ou le bouton de droite ferme ; les flèches ou un stick choisissent, Entrée ou le bouton du bas presse ; Page haut et bas ou les gâchettes changent de catégorie.
- **En carnet ouvert** : `recipes.screen(..., paper=hud, sketches="hud_sketch")` remplace la page par deux pages de papier (celui d'un `hud.Hud`) : à gauche les recettes de la catégorie, une par ligne (six au plus) ; à droite la recette choisie, son croquis en grand et jusqu'à quatre matériaux ; les catégories sont des marque-pages. Il tient à la plus grande taille d'interface (120 %).
- **Fabriquer prend du temps, sous les yeux du joueur** : `recipes.recipe(..., ticks=…, started="axe_starts", stopped="making_stopped")` fait durer une fabrication. **Rien n'est pris avant la fin** ; l'action `stop` du `recipes.Book` l'abandonne sans rien perdre, et rien d'autre ne se fabrique pendant ce temps. `gamekit.crafting` montre les deux mains au travail à partir d'une liste d'étapes, et donne la durée (`ticks`) à la recette :

  ```python
  from gamekit.crafting import Crafting, Held, Hold, InHand, Join, Raise, Shape, Tie, pose
  AXE = Crafting("craft_axe", recipe="make_axe", hands=HANDS, steps=[
      Shape([Held("stone"), Held("rough_head"), Held("head")], InHand("striker", broken="striker_broken"), strikes=5),   # taillé par coups
      Join(InHand("axe_haft"), "axe_in_hand", untied="axe_untied", meets=pose(0, 0.05, -0.6, pitch=78, roll=-90)), Tie(Held("rope", 0.5)), Raise(REST)])
  prefabs["make_axe"] = recipes.recipe("make_axe", ..., ticks=AXE.ticks, started=AXE.started, stopped="making_stopped")
  made += AXE.entities()
  ```

  `Shape` : un objet passe d'un état au suivant sous les coups, et ce qui frappe peut se casser (`how_many` à la suite) ; `Hold` : un objet qu'on apporte sans le tailler ; `Join` : la main droite amène le manche (`InHand` : le modèle même de l'outil fini, sans sa tête) et la gauche y pose ce qu'elle tient, à `meets` ; rien ne saute au moment où ils ne font plus qu'un (`comes` : d'où vient ce qui est long) ; `Tie` : on l'attache ; `Raise` : l'outil va prendre sa place dans la main. Chaque étape lève ce qui s'entend et se voit : `<nom>_strikes`, `_breaks`, `_joins`, `_ties` (sons, éclats, secousses). Arrêté, tout disparaît d'un coup. Exemple complet : `games/ilot/tools/crafts.py`.
  - Les images de `sketches` sont numérotées comme celles des recettes (`picture`) ; elles servent aussi, en petit, à la liste. Une recette inconnue est à peine esquissée, avec « ? » ; une recette faite est cochée.
  - Une recette se choisit par un clic, Entrée ou Sud, **pas en la survolant** (la souris en changerait en allant vers Fabriquer). Au clavier : descendre la liste, passer en dessous jusqu'à Fabriquer ou Suivre. La croix est pour la souris et le doigt.
  - Le papier est dessiné par script (`gamekit.paper`) : `hud.sheet(nom, largeur, hauteur)` donne la même feuille, à sa taille, à tout autre panneau.
- Le jeu est en pause tant que le carnet est ouvert.
- Le carnet et le sac (`bag.Bag`) sont des **pages** : une seule est ouverte à la fois (ouvrir l'une ferme l'autre), et Échap ferme la page sans ouvrir la pause. Rien à régler : c'est le groupe `page` de `toggle.Toggle`.
- **Les autres menus du jeu qui écoutent les flèches et Entrée doivent disparaître** pendant que le carnet est ouvert (`shown("craft_book", True)` sur leurs boutons), sinon une touche presse les deux.
- Un compteur du jeu lié à un stock (`bind.Bind`) ne se redessine pas pendant la pause : le cacher de même, le carnet dit lui-même ce qu'on a.

Voir l'atelier de `games/kit_demo`.

## Tenir, porter, ranger, bâtir, faire travailler

Sept fichiers donnent les pièces d'un jeu à la première personne où l'on manipule la matière. Chacun rend des listes d'entités ou des préfabs, sans menu ni image. L'exemple le plus court de tous à la fois est la scène `quarry` de `games/gestes3d` ([`quarry.py`](../games/gestes3d/tools/quarry.py)) ; le plus complet est `games/ilot`.

| Fichier | Ce qu'il donne |
| --- | --- |
| `entities.py` | Les petits mots communs : `entity`, `tag`, `bind`, `on`, `press`, `watch`, `flag`, `told_by`, `total`, `on_ground`, `usable`, `track`... |
| `holding.py` | Une chose à la fois en main : `Holding.choosing` (la molette), `swung` et `edges` (un outil qui frappe), `wear` (l'usure), `Holding.dropped`, `leaves` et `drops` (jeter, une ou toutes), `pressed_or_held` (une touche, deux gestes) |
| `stocks.py` | `Stocks(poids)` : ce qu'on porte (`carried`), ce qu'on range (`stores`), prendre et reprendre (`taken`, `doors`) ; `keeping` et `depot` : où le stock se voit, en tas ; `comes_back` : ce qui revient tout seul |
| `sites.py` | `Sites(...).site` : un chantier en étapes où l'on apporte la matière, puis où l'on frappe ; `plan` : le fantôme qu'on pose |
| `racks.py` | Poser, attendre, reprendre : `Places` (un four, une broche : quelques places, chacune son temps, qui ne passe que quand c'est chaud) et `Rack` (un fil, un séchoir : tout d'une sorte, repris d'un coup). Exemple : la scène `bakery` de `gestes3d` |
| `copies.py` | `Family` : le même bâtiment en plusieurs exemplaires, chacun avec ses nombres et ses drapeaux |
| `workers.py` | `board` (où l'on marche), `post` (un poste de travail), `led_by`, `body` et `moves` (quelqu'un qu'on voit aller, travailler, rapporter) |

Cinq autres donnent **le monde et le corps** : le temps qui passe, la lumière, la pluie, la faim et la soif. L'exemple le plus court est la scène `camp` de `gestes3d` ([`camp.py`](../games/gestes3d/tools/camp.py)), où un jour dure une minute.

| Fichier | Ce qu'il donne |
| --- | --- |
| `skies.py` | `sky` : le ciel, le soleil, la lune et la brume de chaque heure ; `by_the_hour` : ce qui suit l'heure (une lampe, un son) ; `blaze` et `fire` : un feu de bois ; `fireflies`, `heard` |
| `days.py` | `Days` : l'heure, la nuit qui vient et s'en va, dormir jusqu'au matin (`turns`, `may_rest`, `sleeps`) |
| `weather.py` | `rules` : quand il pleut ; `front` : le ciel, le vent et la mer qui changent avant ; `seen` : les gouttes, le sol, les toits ; `thunder`, `lightning` |
| `needs.py` | `Needs` : des jauges qui se vident, manger et boire, la vue qui se trouble, l'évanouissement ; `wakes`, `wakes_in` : où l'on se réveille ; `sack` : ce qu'on laisse en tombant |
| `water.py` | `Flask` : une gourde, l'eau saine et l'eau sale ; `Basin` : un récupérateur de pluie |

Deux autres donnent **des gestes entiers**, avec leur image ([GESTES.md](GESTES.md)) :

| Fichier | Ce qu'il donne |
| --- | --- |
| `fishing.py` | `Fishing` : une canne en main, la ligne qu'on lance, la touche, la tension ; `catch` : le préfab d'une prise ; `gauge` : la jauge |
| `boat.py` | `rowboat` : une barque où l'on monte et qu'on fait avancer coup par coup, avec une place sur le banc ; `rider` : ce qu'il faut au joueur pour s'y asseoir |

Et trois **une terre** (ils demandent numpy, donc WSL sous Windows) :

| Fichier | Ce qu'il donne |
| --- | --- |
| `relief.py` | des hauteurs qu'on additionne (`fbm`, `mound`, `ss`, `smooth_max`), les tables (`grid`, `rows`, `read`), le sol et ses couleurs (`ground`, `layer`), ce qu'on y pose (`stand`, `footprints`) et ce qu'on y sème (`sow`, `sow_slopes`, `clearing`) |
| `bay.py` | une baie prête à jouer : plage, lagon, récif, collines et leur nature. `games/ile3d` la prend telle quelle, `games/ilot` au bout d'une île six fois plus large |
| `trees.py` | `fellable_palm` : un palmier qu'on entaille, qui bascule et se casse en rondins |

Pour **écrire les scénarios** d'un tel jeu, deux fichiers jouent à la place d'un joueur et notent ce qu'ils ont fait (voir [TESTING.md](TESTING.md)) :

| Fichier | Ce qu'il donne |
| --- | --- |
| `robot.py` | `Robot` : regarder, marcher en contournant, viser, presser, attendre qu'un nombre soit bon, vérifier, écrire le scénario ; `leaves` et `since` : reprendre une longue partie là où une autre l'a laissée ; `Relief` : la hauteur du sol |
| `deeds.py` | `Doer` et les gestes sur les pièces ci-dessus : `there`, `tool`, `in_hand`, `strikes`, `Notebook` et `crafts`, `places_it`, `brings`, `assembles`, `talks`, `meets`, `catches`, `boards`, `rows` |

```python
GOODS, HOLDING = Stocks({"stone": 4, "wood": 6}), Holding("eye", "player", "carried")
prefabs = [GOODS.carried(20, tools=["axe"]), GOODS.stores(wears=lambda kind: (workers.wanted((0, 0)),)), workers.body("mason", "mason_model")]
scene += HOLDING.choosing({"axe": "has_axe", "stone": "carries_stone"}, uses="act") + HOLDING.drops(["stone", "wood"])
scene += workers.post("cutting", "mason", "stone", many=2, seconds=4, at=(6, -2.5)) + workers.led_by("mason", "yard", at=(4, 1), trade="mason")
```

- Chaque chose tenue est une phase des mains (`phase.Phase`, tag `hands`) ; `holds_<nom>` dit qu'elle est en main, `uses_<nom>` est levée quand on s'en sert.
- Rien n'est pris avec un `interact3d.Usable` seul : passer par `GOODS.taken(kind)`, qui refuse ce qui est trop lourd.
- `Kit(dossier).uses(entités, modules)` donne les modules et les listes d'un jeu qui écrit son manifeste lui-même.

## L'apparence

`Theme` (voir [`theme.py`](../tools/gamekit/theme.py)) regroupe couleurs, polices, tailles et places. Pour que deux jeux ne se ressemblent pas, changer d'abord :

- `style` : `round`, `pill`, `sharp`, `cut` (coins coupés), `line` (un filet sous les mots), `mark` (une barre à côté du choix) ; `row_style` et `level_style` pour les options et les niveaux ;
- `badge` : `star`, `disc`, `diamond`, `hexagon`, `spark` ;
- `title_at`, `menu_at`, `align`, `button`, `panel`, `font` et `title_font`.

## Les textes et la police

Les mots des menus existent en français et en anglais ([`texts.py`](../tools/gamekit/texts.py)). Le jeu donne les siens ; une même clé remplace celle du kit. `fonts.save_font(dossier, nom, police, taille)` dessine une police TrueType (libre : DejaVu, Ubuntu, OFL) en atlas, accents français compris, avec la largeur de chaque lettre (`advances`, voir [MANIFEST.md](MANIFEST.md)).

## La sauvegarde

Tout passe par `records.Record`. `level_end` garde `progress` (le plus haut niveau gagné) et `stars_1`, `stars_2`... Pour un autre nombre :

```python
kit = Kit(GAME, theme, levels=3, kept=["coins", "speed"])   # « Nouvelle partie » les oublie aussi

pieces = kit.kept("coins", stock=True)        # stock : monte et descend ; sinon, garde le plus haut
pieces[0]["components"]["rules.OnAction"] = {  # gagner ajoute les pièces ramassées
    "action": "win", "own": True, "field": "rules.Number.value", "add": True,
    "from": "hero", "from_field": "pickup.Collector.count"}
```

L'entité répond au tag `kept_coins`, et son nombre est `rules.Number.value` : un `bind.Bind` le montre ou s'en sert (vitesse, dégâts), un `rules.OnAction` le change. La même ligne dans deux scènes donne le même nombre. La boutique de `kit_demo` (fonction `shop`) achète ainsi une amélioration. Une partie en cours (position, monstres) se garde avec `phase.Keep`, pas avec le kit : voir [MODULES.md](MODULES.md).

### Une partie entière

`kit.title(scène, saved=True)` et `kit.save_sign()` font les écrans d'une partie gardée d'un bloc. Le kit ne sait pas qui l'écrit : ils se parlent par des actions.

| Action | Qui la lève | Effet |
| --- | --- | --- |
| `save_found` | ce qui garde la partie, à l'ouverture du titre | « Continuer » apparaît, déjà choisi ; sans elle, il n'y est pas |
| `save_unreadable`, `save_older`, `save_newer` | le même, à l'ouverture ou si la lecture échoue | une phrase sous les boutons ; « Continuer » s'en va et l'écran se rallume |
| `load_game` | « Continuer », une fois l'écran noir | la partie est relue, sa scène avec : le kit n'en change pas |
| `new_game` | « Nouvelle partie » | la scène du départ ; une confirmation la précède dès qu'il y a un fichier, même illisible |
| `game_saved`, `save_failed` | ce qui garde la partie, en jeu | les mots de `save_sign` |

Pour sauver en quittant depuis la pause : `kit.pause(leaves=("leave", "left"))`. Le bouton « Écran titre » lève `leave`, le jeu écrit la partie, puis lève `left`, qui change de scène. Ne pas y mettre `to_title` si le jeu a un `chapter_end` : la partie relue garderait ce départ en attente et retournerait au titre.

## Les sons

```python
bank = sounds.Bank(dossier, seed=7, key="E", scale="minor", timbre="soft")
bank.interface()      # ui_move, ui_click, ui_accept, ui_back, ui_deny (demandés par les menus)
bank.effects()        # les mêmes, et pickup, hit, explosion, success, failure, whoosh
bank.ambience("cave", seconds=24, chords=((0, 2, 4), (3, 5, 7)), air=0.4, bells=0.3)
```

Pour un lieu, des sons sans notes : `bank.surf()` (la mer sur une plage), `fire()`, `leaves()` (le vent dans les feuilles) et `crickets()` bouclent sans clic ; `chop()`, `step(ground=…)` et `splash()` sont des gestes, à faire en deux ou trois variantes (`step_1`, `step_2`…). Placés dans un monde 3D par `sound3d.Source`, ils viennent de quelque part : voir [SOUND.md](SOUND.md#le-son-dans-lespace) et `games/ilot`.

Tout est calculé : mêmes paramètres et même graine, mêmes fichiers à l'octet près. Une nappe boucle sans clic. Elle demande environ une seconde de calcul par seconde de son : garder une option `--no-sounds` dans le script.
