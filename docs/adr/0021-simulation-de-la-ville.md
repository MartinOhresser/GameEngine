# ADR 0021 : la simulation d'une ville en modules génériques

Statut : proposé (21 décembre 2026), pour l'étape J0 bis du jeu Îlot.

## Contexte

Martin a validé le 21 décembre 2026 **Îlot** (`docs/ilot/`) : un city builder en vue à la première personne sur une île fermée, du naufrage jusqu'à la première fortune du monde. Son pilier est « faire, puis faire faire » : chaque activité se fait d'abord à la main, puis se montre à un habitant, puis s'organise dans un atelier, puis s'automatise, puis se gouverne (GDD §5). Le vrai risque du projet est de savoir si cette boucle est amusante. On le vérifie par un **prototype gris** des âges 0 à 3 (feuille de route, J0 bis), joué par un robot, avant tout travail de beauté.

Il faut pour cela une simulation de ville : des habitants qui travaillent, des stocks, des chaînes de production, une valeur foncière, des possessions. Le moteur n'a aujourd'hui que des briques de jeux plus petits. Cette ADR dit comment la simulation se découpe en **modules génériques**, utiles à tout jeu de gestion (colonie, ferme, station spatiale, fourmilière, entreprise), et ce que le jeu met en données.

Règles qui s'appliquent (CLAUDE.md, §2) : aucun mot d'île, de poisson ou d'âge dans un module ; des composants à champs scalaires ; des systèmes déterministes en `FixedUpdate` ; un module plutôt étendu que doublé.

## Ce que le catalogue offre déjà

| Besoin | Module existant | Ce qu'il fait pour la ville |
| --- | --- | --- |
| Un stock d'une ressource | `reserve.Reserve` | une entité par sorte de ressource, qui appartient à son bâtiment (`transform2d.Owner`) ; `ge/mod/reserve/stock.hpp` prend et donne |
| Le stock vivant (poissons, forêt) | `reserve.Reserve.drain` négatif | une repousse linéaire ; une repousse qui dépend du stock restant est un ajout possible à `reserve` (§ Ce qui reste ouvert) |
| Une conversion à une entrée | `reserve.Transfer` | les ventes simples (biens contre pièces au passage d'un navire) |
| Les compétences du joueur, les niveaux | `stats`, `reserve.Ladder` | l'expérience de métier du joueur, les niveaux de délégation débloqués |
| Les conditions d'âge, les décrets | `rules` (`Watch`, `OnAction`, `Once`, `Number`) | « 12 habitants et une veine de minerai » déclenche l'œuvre de fin d'âge |
| L'âge courant | `phase` (`Phase`, `Transition`, `ActiveIn`, `ShowIn`) | les phases du jeu sont les âges ; ce qui n'existe qu'à un âge porte `ActiveIn` |
| Les navires marchands | `waves` | un calendrier de passages |
| Le plan du sol | `grid2d.Grid`, `GridPos`, `Blocked`, `GridCursor` | les parcelles, les bâtiments posés sur des cases, la case visée |
| Acheter et poser | `economy.Placer` | poser un bâtiment sur une case libre, contre une ressource |
| Le dessin en 3D d'une entité du plan | `transform3d.OnPlane` (ADR 0016) | chaque entité simulée est dessinée en volume à sa place |
| Les registres, le carnet | `ui`, `text2d`, `inventory` | les écrans de gestion |

Ce qui manque : des travailleurs qui choisissent une tâche et y vont, des recettes à plusieurs entrées et sorties qui avancent au rythme du travail, des habitants avec des besoins qui arrivent et partent, une carte de valeurs sur le sol, la valeur d'un patrimoine, un chemin sur une grille et un calendrier qui accélère.

## Décision

### 1. Deux étages : la simulation sur le plan du sol, le joueur et le dessin en 3D

**Toute la simulation vit sur le plan du sol, en 2D**, comme celle de Bastion : `transform2d.Position` (en mètres), une grille `grid2d.Grid` dont les cases sont les parcelles et les cases de navigation, et des chemins sur cette grille. Une ville est plate à l'échelle de ses règles : un habitant va d'une case à une autre, un bâtiment occupe des cases, une valeur foncière se lit par case. Ce choix garde les règles simples, rapides (300 habitants qui cherchent un chemin à ×8) et testables sans fenêtre.

**Le dessin et le joueur sont en 3D.** Chaque entité simulée porte `transform3d.OnPlane` : elle est dessinée en volume à sa place, posée à la hauteur que lui donne `OnPlane.height` (puis le relief, quand `terrain3d` saura donner la hauteur d'un point : un champ de `OnPlane` qui la lit, ajouté à ce moment-là). Le joueur, lui, est un corps 3D (le contrôleur FPS de la session `ilot-fps`) ; ce que la simulation doit savoir de lui (où il est, pour « l'œil du maître » et pour montrer un geste) est **sa projection sur le plan**, que donne le pont inverse d'`OnPlane` : une entité 3D qui reçoit chaque tick `transform2d.Position = (x, z) / scale`. Ce pont s'ajoute à `transform3d` quand la vue FPS est branchée ; d'ici là, le joueur du prototype est une entité du plan dessinée par `OnPlane`, vue d'une caméra en plongée (`camera3d.Orbit`).

| Sur le plan (2D, simulé) | En 3D (dessiné ou physique) |
| --- | --- |
| habitants, bâtiments, parcelles, stocks, chantiers | les mêmes, dessinés par `mesh3d` (puis `model3d`) au-dessus de leur place |
| chemins, routes, coût de passage d'une case | le relief, l'eau, la végétation (`terrain3d`, `water3d`, `scatter3d`) |
| cartes de valeurs (foncière, beauté, bruit, pollution) | leur vue en couleur depuis un point de vue en hauteur |
| la position du joueur, projetée | le corps du joueur, la caméra, les gestes, les collisions |

### 2. Les modules

Sept modules, chacun avec ses tests. Les noms des listes du jeu (`trade`, `recipe`, `layer`…) sont au jeu ; un module ne connaît aucune ressource.

#### `clock` : le calendrier et l'accélération du temps

- `Clock` : la durée d'une journée en secondes simulées (`day_seconds`, 1200 pour vingt minutes), l'heure (`hour`, de 0 à 24), le jour, la saison (`days_per_season`, `seasons`), l'année, et deux compteurs : `game_seconds` (le temps simulé) et `real_seconds` (le temps qu'a vécu le joueur, qui avance moins vite quand le temps est accéléré). Les modules qui suivent un horaire (le travail, le repos) lisent l'heure du `Clock`.
- **L'accélération** : `Clock.speed` (1, 2, 4, 8), changé par deux actions (`faster`, `slower`) et borné par `most` (que le jeu monte, par exemple, quand le premier habitant travaille pour le joueur). Voir § 4.

#### `nav2d` : se rendre d'une case à une autre

`path2d` suit des chemins tracés d'avance et `crowd2d.Weave` évite à vue : aucun des deux ne trouve un chemin à travers une ville qui change. `nav2d` cherche un chemin sur les cases d'une `grid2d.Grid` (A* sur huit directions, déterministe) :

- `Region` : un rectangle de cases et son coût de passage (0 : infranchissable). La forme de la terre se décrit par quelques rectangles (l'eau, la falaise sont infranchissables), écrits par le script qui fait la carte.
- `Cost` : une entité posée sur une case (`grid2d.GridPos`) en change le coût : une route (0,5), un champ (2). Une entité `grid2d.Blocked` (un bâtiment) est infranchissable ; on la rejoint par la case libre la plus proche.
- `Walker` : une case à rejoindre (`goal_col`, `goal_row`, `go`), une vitesse, un état (au repos, en route, arrivé, sans chemin). Le chemin trouvé est gardé par le module (il se retrouve à l'identique de la case où l'on est, donc il n'entre pas dans l'empreinte du monde) ; la carte des coûts se refait quand une entité qui la change apparaît, bouge ou disparaît.

Quand le joueur sera en 3D et que l'île aura du relief, un `nav3d` (feuille de route, T7) pourra prendre le relais ; les modules de la ville ne parlent qu'au `Walker`, ce qui rend l'échange possible.

#### `jobs` : le travail et le transport

- `Worker` : un travailleur. Son métier (`trade`, un nom de la liste `trade` du jeu), sa compétence (de 0 à `skill_max`, qui monte en travaillant : `learn` par heure travaillée), son horaire (`start_hour`, `end_hour`, lus du `clock.Clock`), ce qu'il porte (`carry_kind`, `carry`, `capacity`) et son état (libre, en route, au travail, en transport, en repos). Il marche par un `nav2d.Walker`.
- `Workplace` : un lieu de travail. Le métier qu'il demande (aucun : tout le monde), ses places (`slots`), sa priorité, et **ce qu'il rend** : `effort`, la somme du travail fourni à ce tick (compétence × présence du maître × chef d'équipe). Le lieu de travail ne produit rien lui-même : il fournit un nombre que lit un autre module (une recette, un chantier, une recherche). Il est **fermé tant qu'on ne l'a pas fait soi-même** : `taught` doit atteindre `teach` (le travail à la main qu'il faut, voir « le premier, c'est toi » au § 3).
- `Hand` : le travail à la main, porté par le joueur. Tant que son action est tenue, le lieu de travail le plus proche à portée reçoit `power` d'effort et le compte dans son `taught`.
- `Teacher` : montrer un geste (délégation 2). Quand son action est pressée, le travailleur libre le plus proche à portée prend le métier du lieu de travail le plus proche et une de ses places.
- `Overseer` : l'œil du maître. Les lieux de travail à portée rendent `bonus` d'effort en plus (+25 %).
- `Lead` : sur un travailleur, un chef d'équipe (délégation 3) : son lieu de travail rend `bonus` de plus pour tous.
- `Supply` et `Demand`, sur des entités qui portent une `reserve.Reserve` : ce qu'un stock offre au-dessus de `keep`, ce qu'un autre veut jusqu'à `want`. Les travailleurs dont le métier est le transport (`Worker.hauls`) portent de l'un à l'autre, le plus proche d'abord ; ce qui est en route est réservé pour ne pas être promis deux fois.
- **Les salaires** (âge 3) : `Workplace.wage`, payé par heure travaillée sur la `Reserve` de `wage_kind` qui sert le lieu de travail ; un lieu qui ne peut plus payer perd ses travailleurs.

#### `production` : transformer au rythme du travail

- `Recipe` : une recette du jeu (liste `recipe`) et le travail qu'il faut pour une fournée (`work`, en effort × secondes).
- `Ingredient` : une entrée ou une sortie d'une recette (`makes`), une sorte de ressource et une quantité. Une recette a autant d'ingrédients qu'elle veut, entités à part rangées par son nom (comme `grid_moves.Pattern`) ; une recette sans entrée est une récolte (prendre dans un stock vivant est une entrée comme une autre).
- `Producer` : sur un bâtiment, une recette en cours. Sa vitesse vient d'un nombre nommé par le jeu (`drive`, `"jobs.Workplace.effort"` par défaut, ou l'énergie d'une machine à l'âge 5) : `base + per_unit × drive`. Il prend ses entrées et range ses sorties dans les `Reserve` qui le servent (`reserve/stock.hpp`), s'arrête quand une sortie atteint `limit` (le quota de la délégation 3) ou quand une entrée manque, et dit pourquoi (`blocked`). `made` compte les fournées.

#### `population` : les habitants, leurs besoins, ceux qui viennent et ceux qui partent

- `Person` : un habitant suivi un par un. Son bonheur (de 0 à 1), la part de chacun de ses besoins satisfaite, son logement (`home`), le nombre de jours où il a été malheureux.
- `Home` : un logement, ses places et ses occupants. Un habitant sans logement en cherche un libre.
- `Need` : un besoin du jeu, rangé par étage (`tier`) de la pyramide (manger et s'abriter, puis le confort, la sécurité, la culture, le luxe). Il consomme `per_day` d'une ressource par habitant et par jour (ou demande un logement). Un étage ne compte que si celui du dessous est satisfait à moitié au moins : le bonheur monte par étages.
- `Arrivals` : ce qui fait venir des habitants. Un rythme de base, plus le bonheur moyen et un nombre du jeu (la valeur foncière moyenne, la beauté), tant qu'il y a des logements libres ; les arrivants sont créés d'un préfab à un point d'arrivée. Les arrivées racontées (un rescapé par épave réparée) sont des préfabs créés par les règles du jeu.
- **Les départs** : un habitant malheureux plus de `patience` jours part.
- `Block` : un **groupe simulé en bloc** (un quartier) : un nombre d'habitants, une capacité, un bonheur, la même pyramide de besoins multipliée par le nombre, une main-d'œuvre (`workforce`) que lit le reste du jeu. Il grandit vers sa capacité comme les arrivées.
- `Census` : les totaux que lisent les règles et l'interface : habitants (individus et blocs), sans logis, bonheur moyen.

#### `influence` : des valeurs qui rayonnent sur le sol

- `Layer` : une carte (liste `layer` du jeu) posée sur une `grid2d.Grid`, refaite tous les `every` ticks.
- `Source` : une entité qui ajoute `value` aux cases à moins de `radius`, en décroissant avec la distance (`falloff`), positive ou négative : un puits (services), un chemin (accès), un arbre (beauté), une forge (bruit), le rivage (la vue sur la mer).
- `Mix` : une carte faite d'autres cartes : `weight × from` s'ajoute à `layer`, après elles. La **valeur foncière** est un `Mix` de l'accès, des services, du calme, de la beauté et de la vue.
- `Sample` : écrit la valeur d'une carte sous l'entité dans un de ses nombres (`field`) : la valeur d'une parcelle, l'attrait d'un quartier.
- Les cartes sont gardées par le module et refaites depuis les sources : rien de plus n'entre dans l'empreinte du monde que ce que `Sample` écrit. L'en-tête `ge/mod/influence/map.hpp` les lit pour un autre module (et pour leur dessin en couleur, plus tard).

#### `ownership` : qui possède quoi, et ce que vaut un patrimoine

- `Asset` : un bien (une parcelle, un bâtiment, une part) : son propriétaire (une étiquette, `tag.Tag`), sa catégorie (liste `asset_category` : pour Îlot, les trois voies de la fortune), une valeur de base et un facteur (`factor`, que remplit par exemple un `influence.Sample` de la valeur foncière). `value = base × factor`.
- `Price` : ce que vaut une unité d'une ressource (en troc avant la monnaie, au prix du marché après).
- `Stockpile` : sur une entité qui porte une `reserve.Reserve`, ce stock compte dans le patrimoine d'un propriétaire, à son `Price`.
- `Estate` : un patrimoine (le joueur, un rival) : la trésorerie (la `Reserve` de `cash_kind`), la valeur des biens et des stocks, le total, et `place`, son rang parmi les patrimoines (le classement des fortunes).
- `Tally` : le total d'une catégorie pour un propriétaire : la part de chaque voie de la fortune, que lisent l'épilogue et le robot.

#### `goals` : des personnages qui décident seuls (ajouté avec le robot)

- `Seeker` suit des `Goal` : chacun est voulu tant qu'un nombre du jeu le dit (un stock bas, un chantier pas fini), et le plus pressant l'emporte. Le personnage y va (`nav2d.Walker`), puis tient ou presse une action. Utile à tout villageois, garde ou animal ; dans Îlot, c'est la tête du robot.

### 3. Ce que le jeu met en données

Les règles d'Îlot sont des entités, pas du code :

- **Les cinq niveaux de délégation** :
  - 1, faire : le joueur porte un `jobs.Hand` ;
  - 2, montrer : un `jobs.Teacher` ;
  - 3, organiser : des bâtiments à places, des `jobs.Lead`, des quotas (`production.Producer.limit`) et des priorités (`Workplace.priority`) ;
  - 4, automatiser : un `Producer` dont `drive` est l'énergie d'une machine ;
  - 5, gouverner : des `rules` valables pour toute l'île.

  Un niveau se débloque par l'âge (`phase.ActiveIn` sur le `Teacher`, sur les plans des ateliers).
- **Le premier, c'est toi** : chaque `Workplace` nouveau a un `teach` au-dessus de 0. Aucun habitant ne peut y travailler tant que le joueur n'y a pas fourni ce travail de ses mains.
- **L'œil du maître** : un `jobs.Overseer` sur le joueur.
- **Les trois voies de la fortune** : la catégorie de chaque `ownership.Asset` (produire : ateliers, stocks ; prestige : parcelles embellies, monuments ; finance : comptoirs, prêts), et un `Tally` par voie.
- **La valeur foncière** : un `influence.Mix`, échantillonné par chaque parcelle dans le facteur de son `Asset`.

**Un âge est un fichier** : `games/ilot/ages/age_N.json`, un préfab dont les `parts` sont les règles de l'âge : ses recettes et ingrédients, ses besoins, ses prix, ses conditions de passage (`rules.Watch`), ce qu'il débloque, ses textes (clés des fichiers de langue). Le préfab de l'âge N est créé au passage à l'âge N (par la règle qui le termine) et reste jusqu'à la fin de la partie : ses règles s'ajoutent à celles des âges d'avant, et ajouter un âge ne touche pas aux autres. Ce qui ne vaut que pendant un âge porte `phase.ActiveIn`. **La scène de départ de l'âge N** pose l'île déjà bâtie jusqu'à cet âge et crée les préfabs des âges 0 à N ; un script (`games/ilot/tools/`) l'écrit, comme les scènes de `lueur`.

### 4. Le temps accéléré

**Le moteur fait tourner plus de ticks par image ; la simulation ne change pas.** `app::Time` gagne `speed` (1 par défaut), que met le `clock.Clock` : `App::advance` compte le temps réel multiplié par `speed`, et le plafond de rattrapage (`max_catch_up_ticks`) aussi. À ×8, une image de 1/60 s fait huit ticks de simulation. Conséquences :

- **le déterminisme et les scénarios ne bougent pas** : un tick reste un tick, une partie jouée à ×8 donne le même état qu'à ×1 avec les mêmes entrées. Les scénarios, qui avancent tick par tick, ne voient pas la vitesse ;
- `real_seconds` (le temps vécu par le joueur) avance de `fixed_delta / speed` par tick : c'est lui que mesure le robot pour comparer la durée d'un âge aux cibles d'`AGES.md` ;
- **le budget** : à ×8, la simulation doit tenir 480 ticks par seconde. Les modules travaillent donc par événements et à intervalles, pas à chaque tick sur toutes les paires : une affectation de travail ou une recherche de chemin se fait quand un travailleur change d'état ; une carte d'influence se refait tous les `every` ticks ; la consommation des besoins est un calcul par habitant, sans recherche. Pas de boucle sur toutes les paires (travailleur, lieu) à chaque tick ;
- le joueur va lui aussi huit fois plus vite : l'accélération est un outil du mode gestion (GDD §3), que le jeu n'offre que lorsque des habitants travaillent pour lui (`Clock.most`).

### 5. Le niveau de détail : 300 individus, puis des quartiers en bloc

- **Jusqu'à environ 300 habitants**, chacun est une entité (`population.Person`, `jobs.Worker`, `nav2d.Walker`) : un nom, un visage, un trajet visible, un travail. C'est tout l'acte I (120 habitants à la fin de l'âge 3).
- **Au-delà**, les arrivants rejoignent des `population.Block` (un quartier) : un nombre, des besoins multipliés par ce nombre, une main-d'œuvre et une valeur foncière, sans entité par habitant. `Arrivals.most_people` dit où passe la limite. La main-d'œuvre d'un bloc s'additionne à l'effort des lieux de travail qui la reçoivent (un `Producer` dont `drive` est la main-d'œuvre d'un quartier).
- **Les passants** dessinés autour du joueur dans les rues d'un quartier en bloc sont de la présentation (`Update`), sans état simulé : un module de foule les fera quand l'acte III arrivera (feuille de route, T10).
- Le compteur de l'interface lit `population.Census` : il peut afficher 20 000 habitants sans 20 000 entités.

### 6. Le robot

`games/ilot/tools/robot.py` joue les âges 0 à 3 dans le moteur, sans fenêtre, comme `rallumer_la_nuit/tools/balance.py` : il copie le jeu dans `build/`, donne au joueur une tête (`goals.Seeker` et des `Goal` : ramasser ce qui manque, bâtir dès que les matériaux sont là, faire le premier geste, montrer ; accélérer quand il n'a rien à faire) qui joue à sa place, lance un long scénario avec `gerun --test`, et lit dans ses vérifications le `real_seconds` de chaque passage d'âge, le moment où le joueur cesse d'être nécessaire à la nourriture de l'île, et le `Tally` de chaque voie.

## Conséquences

- Huit modules génériques s'ajoutent (`clock`, `nav2d`, `jobs`, `production`, `population`, `influence`, `ownership`, `goals`) et un champ du cœur (`Time::speed`). Aucun ne dépend d'un autre plus que nécessaire : `production` lit l'effort par un champ nommé, pas par un appel à `jobs` ; `ownership` lit la valeur foncière par ce qu'un `Sample` a écrit.
- Un autre jeu de gestion (une colonie sur Mars, une ferme, une base sous-marine) s'assemble avec les mêmes modules et ses propres listes.
- La simulation reste testable sans fenêtre, tick pour tick, à toute vitesse.
- Ce que cette ADR ne fait pas : le marché à prix changeants et la bourse (`market`, feuille de route T8), les dialogues (T9), la construction en vue FPS (`build3d`, T6), le relief (`terrain3d`). Le prototype s'en passe : prix fixes, pose sur une case par `economy.Placer`, plan plat.

## Ce qui reste ouvert

- Une compétence par métier et par habitant (des entités `Skill` qui lui appartiennent) plutôt qu'une seule compétence pour son métier du moment : à décider si le prototype montre qu'on change souvent de métier.
- La repousse d'un stock vivant selon ce qui reste (logistique) dans `reserve`, si la repousse linéaire ne suffit pas à rendre la surpêche lisible.
- Le pont inverse d'`OnPlane` (3D → plan) dans `transform3d`, au branchement de la vue FPS.

## Étapes

1. Cette ADR.
2. Les modules, avec leurs tests, et `Time::speed`.
3. Le prototype gris `games/ilot`, âges 0 à 3, une scène de départ par âge.
4. Le robot et son rapport (durée des âges, moment où la délégation libère le joueur, part de chaque voie), puis le réglage.
