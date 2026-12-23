# Îlot — Feuille de route

Le plan de travail du jeu décrit par [GDD.md](GDD.md) et [AGES.md](AGES.md) (ébauche 1, 21 décembre 2026). Les arbitrages ouverts sont dans [DECISIONS.md](DECISIONS.md).

Il y a deux pistes, qui avancent ensemble :

- **le moteur (T1 à T10)** : des modules génériques, utiles à tout jeu 3D, et des ADR pour les gros choix ;
- **le jeu (J0 à J9)** : du JSON, des scènes et des modèles générés par script, sans C++ propre au jeu.

Le principe est celui de Complete Universe : chaque besoin du jeu devient un module générique ou l'extension d'un module existant. Aucun module ne parle d'île, de poisson ou d'âge.

## Ce qu'il faut au moteur

État de départ : le socle 3D de l'ADR 0016 (`transform3d`, `mesh3d`, `camera3d`, `light3d`, `rigid3d`, `collision3d`, avec la capsule mobile), et tout le catalogue 2D, dont la simulation (`economy`, `reserve`, `stats`, `progress`, `rules`, `inventory`, `ui`, `sound`, `settings`, `checkpoint`…). Les noms ci-dessous sont provisoires.

| Étape | Module ou ADR | Ce qu'il fait, en général | Ce qu'il sert dans Îlot |
| --- | --- | --- | --- |
| T1 | `fps3d` (nouveau) ou `rigid3d` étendu | contrôleur de personnage à la première personne : regard (souris, stick, toucher), marche, course, saut, marches d'escalier, nage, échelles ; capsule de `collision3d` | le corps du joueur |
| T1 | `interact3d` (nouveau) | ce que l'on regarde (rayon depuis la caméra), à portée, avec une invite et une action « utiliser » ; zones d'interaction | pêcher, parler, ramasser, ouvrir |
| T1 | `viewmodel` (nouveau, ou `mesh3d` étendu) | un objet tenu devant la caméra, dessiné par-dessus le monde, avec de petites animations (balancement, geste) | la canne, la hache, le marteau, la plume |
| T2 | ADR 0017 « modèles et matériaux » | chargement glTF 2.0 (maillages, matériaux, textures, squelettes), atlas de textures, matériaux simplifiés (couleur, normale, rugosité, métal, émission) | tous les bâtiments, objets et personnages |
| T2 | `model3d` (nouveau) | dessiner un modèle glTF sur une entité, avec variantes de couleur, et instancier des milliers de copies en un seul appel | maisons, arbres, rochers, foule |
| T3 | ADR 0018 « ombres et lumière » | carte d'ombres en cascades du soleil, ombres des lumières principales, occlusion ambiante d'écran (SSAO), cycle du jour et de la nuit (`light3d` étendu) | la lumière dorée, la nuit, les fenêtres allumées |
| T3 | `postfx` étendu à la 3D | halo (bloom), exposition, étalonnage par table de couleurs (LUT), vignettage, profondeur de champ légère | une palette par âge, la pollution qui ternit l'image |
| T4 | `terrain3d` (nouveau) | terrain en champ de hauteurs, en tuiles, peint par couches (sable, herbe, roche), modifiable (terrasser, remblayer, creuser), avec collision | l'île, son agrandissement, les carrières |
| T4 | `water3d` (nouveau) | surface d'eau animée (vagues, reflets, écume sur les rivages, profondeur qui change la couleur), avec flottaison simple | le lagon, le port, la nage, les bateaux |
| T4 | `scatter3d` (nouveau, frère de `scatter2d`) | végétation et décor semés sur un terrain selon des règles (pente, hauteur, couche), instanciés, qui repoussent | forêts, herbes, coquillages |
| T5 | `particles3d` (nouveau, frère de `particles2d`) | fumées, écume, étincelles, braises, poussière, pluie, oiseaux lointains, sur le GPU | feux, forges, cheminées, embruns |
| T5 | `sound` étendu | son spatialisé en 3D (distance, côté), ambiances par zone, musique en couches qui suit un nombre (âge, heure) | vagues, marteaux, villes, musique par âge |
| T5 | `juice` (nouveau, ou étendus) | image figée une fraction de seconde (hitstop), tremblement de caméra 3D, petites animations procédurales (balancement, rebond) | le ressenti des gestes |
| T6 | `build3d` (nouveau) | placer un plan : fantôme, accroche à une grille ou au terrain, rotation, coût, validité (pente, place libre), chantier en étapes visibles, démolition | construire en vue FPS |
| T7 | `nav3d` (nouveau) | chemins sur le terrain et les routes (grille de navigation ou maillage), évitement simple, trajets en foule | les habitants qui se déplacent |
| T7 | `jobs` (nouveau) | des tâches à faire (récolter ici, porter cela là-bas), réservées par des travailleurs selon leur métier, leur compétence et leur emploi du temps ; transport des biens entre stocks | la délégation (niveaux 2 à 4) |
| T7 | `animation3d` (nouveau) | squelettes glTF : lecture et mélange d'animations, choix selon l'état (comme `sprite2d.Animator`) | marcher, travailler, s'asseoir, saluer |
| T8 | `production` (nouveau, ou `economy` étendu) | chaînes de production : un bâtiment transforme des entrées en sorties à un rythme, selon ses travailleurs et ses machines | ateliers, usines, centrales |
| T8 | `market` (nouveau) | prix qui varient (offre, demande, événements), achats et ventes, revenus réguliers ; titres et cours en bourse | export, bourse, classement des fortunes |
| T8 | `population` (nouveau) | des habitants individuels (quelques centaines au plus), et au-delà des groupes simulés en bloc (un nombre, des besoins en pyramide, une production) ; arrivées et départs ; des passants dessinés autour de la caméra | 300 habitants avec un nom, puis des quartiers qui comptent des milliers d'habitants |
| T8 | `influence` (nouveau) | une carte de valeurs sur une grille, faite de sources qui rayonnent jusqu'à une portée (positives ou négatives) et de règles qui les combinent ; lisible par les autres modules et dessinable en couleur | la valeur foncière (accès, services, calme, beauté, vue), la pollution, le bruit |
| T8 | `ownership` (ou `economy` étendu) | qui possède quoi (parcelles, bâtiments, parts), et la valeur d'un patrimoine (trésorerie, plus la valeur de ce qu'on possède) | la fortune du joueur, les rivaux, les rachats |
| T9 | `dialogue` (nouveau, si `ui` ne suffit pas) | conversations à choix, conditions et effets sur des nombres, journal des quêtes | Maëlle, Joss, le conseil |
| T9 | `daycycle` (dans `light3d` ou nouveau) | heure du jour, saisons, météo (pluie, brume, vent) qui changent la lumière, le ciel, le son et les règles | la contemplation, les poissons selon l'heure |
| T10 | performance et sauvegarde | culling par tuiles, niveaux de détail des modèles, temps accéléré ×8 | une ville dense, fluide sur PC et téléphone |
| tôt | ADR 0019 « grands mondes » | découpage du monde en morceaux, distance de simulation et de dessin, sauvegarde volumineuse et incrémentale, chargement progressif | une île qui grandit sur 20 heures |
| tôt | ADR 0020 « modèles générés » | le format des kits (pièces paramétrées, variantes, points d'accroche), l'outil Python qui écrit le glTF, l'aperçu `geplay --model`, les captures de contrôle | des centaines de modèles sans artiste |
| T6 | `build3d` étendu | **évolution sur place** : une parcelle change de modèle quand un niveau monte (hutte → pierre → brique → immeuble), avec un chantier visible ; **sites d'agrandissement** prévus dans la scène, qui s'activent en ajoutant leur terrain et leurs parcelles | les bâtiments qui grandissent, les digues et les polders |

Ce qui existe déjà et servira tel quel ou presque :

- `reserve` et `economy` pour les stocks et la trésorerie ;
- `stats` et `progress` pour les compétences et les déblocages ;
- `rules` pour les lois, les conditions d'âge et les décrets ;
- `inventory` et `ui` pour le carnet, les registres et les écrans ;
- `checkpoint` et la sauvegarde ;
- `settings` pour les options ;
- `touch_controls` pour le téléphone ;
- `scene_switch` pour les cinématiques et les écrans ;
- `tag`, `tween2d`, `lifetime`, `waves` (pour les navires marchands qui passent selon un calendrier).

## Les modèles, sans artiste

C'est le vrai risque du projet : un jeu beau demande des centaines de modèles. La proposition :

1. **Des modèles générés par script.** Un outil Python (`games/ilot/tools/`, avec numpy) écrit des fichiers glTF à partir de kits modulaires paramétrés : murs, toits, poutres, fenêtres, colonnes, coques, voiles, arbres par règles. Une maison est un assemblage de pièces avec des variantes, comme les images de `lueur` sont dessinées par `make_assets.py`.
2. **Un style qui le permet** : low poly stylisé, couleurs unies et quelques textures de détail (bois, pierre, tuile) générées elles aussi par bruit, puis la lumière fait le reste. Les images de concept (`img/`) montrent ce style.
3. **Des personnages simples mais vivants** : un corps stylisé commun avec des variantes (taille, couleurs, coiffures, vêtements par âge), un squelette et une dizaine d'animations générées ou faites une fois, puis partagées.
4. **Un outil d'aperçu** : `geplay --model <fichier>` pour regarder un modèle sous la lumière du jeu, et une capture sans fenêtre pour les scénarios.

Si Martin veut un jour de vrais modèles faits à la main ou achetés, le chargement glTF de T2 les accepte tels quels.

## Les phases du jeu

### J0 — Cadrage (en cours)

- Ces documents, les images de concept, les décisions de Martin ([DECISIONS.md](DECISIONS.md)).
- Le nom du jeu, la branche et les règles de vérification (comme `complete-universe`, ou des PR normales vers `dev`).

### J0 bis — Le prototype gris de la délégation, en parallèle de T1 à T5

C'est le vrai risque du projet : est-ce que faire faire est amusant ? On le vérifie dès le début, sans attendre la beauté.

- Les âges 0 à 3 en formes simples (`mesh3d`, `debug_draw`), avec la vue FPS minimale de T1 dès qu'elle existe, et une vue de dessus en attendant.
- Les modules de simulation d'abord : `jobs`, `production`, `population`, `influence`, `ownership`, et une première version de `nav3d` sur grille.
- Les règles des âges en données (un fichier par âge), « le premier, c'est toi », l'œil du maître, les trois voies de la fortune.
- **Un robot joue la partie** dans le moteur, sans fenêtre, pour équilibrer les rythmes : durée de chaque âge, part de chaque voie, moment où la délégation libère le joueur.
- **Critère** : en jouant 2 heures au prototype gris, on a envie de continuer. Sinon, on corrige la boucle avant de faire un seul modèle.

### J1 — La tranche verticale : l'âge 0, magnifique (T1 à T5)

Le premier jalon jouable doit déjà être beau, puisque c'est le pari du projet.

- L'île de départ (terrain, eau, végétation), le cycle du jour, l'aube et l'heure dorée, les ombres, le halo.
- Le joueur en vue FPS : marcher, nager, ramasser, pêcher (un mini-jeu doux), allumer le feu, bâtir la cabane.
- L'épave à démonter, la barque à réparer, Maëlle, les deux cabanes, l'eau à faire bouillir, les premières tâches confiées, le grand feu et la maison en pierre ([AGES.md](AGES.md)).
- Sons, musique, particules (feu, embruns), le ressenti des gestes.
- Des scénarios sans fenêtre pour la pêche, la construction et la fin de l'âge.
- **Critère** : 45 minutes jouables du début à la fin de l'âge 0, et une capture qui tient la comparaison avec l'image de concept de l'âge 0.

### J2 — Le hameau : l'âge 1 et la délégation « montrer » (T6, T7)

- Construire avec le carnet (fantôme, chantier), trois épaves, de nouveaux habitants qui marchent, travaillent et dorment.
- La délégation « montrer », les compétences, le troc.
- **Critère** : 40 habitants qui vivent seuls pendant que le joueur pêche.

### J3 — Le village : l'âge 2 et les ateliers (T8)

- Les chaînes de production du fer, les bâtiments à métiers, les contremaîtres et la tour de guet (premier point de vue de planification).

### J4 — La monnaie : l'âge 3, et la sortie de l'acte I

- Le marché, les salaires, l'export par navires, le classement des fortunes et le premier rival, le conseil.
- **Sortie de l'acte I** (âges 0 à 3, environ 6 heures) : finitions, équilibrage par le robot, exports Windows, Linux et Android. Les actes II (J5, J6) et III (J7, J8) suivent sur la même base.

### J5 — La mer : l'âge 4

- Les digues, les ponts et les îlots voisins (premier gros agrandissement), les décrets, la carte des routes, le couronnement, le tourisme.

### J6 — La vapeur : l'âge 5

- Les machines, le rail, la pollution visible et le choix du régime.

### J7 — La ville : les âges 6 et 7

- L'électricité, les tours, la bourse, les entreprises, le numérique, la renaturation. Le passage à des milliers d'habitants (T10).

### J8 — Le sommet : l'âge 8 et l'épilogue

- Les trois paris, l'accéléré final et le jeu libre.

### J9 — Finition et sorties

- Équilibrage (un robot qui joue la partie entière dans le moteur, comme `rallumer_la_nuit/tools/balance.py`), réglages de qualité, exports Windows, Linux et Android, et iOS ensuite.

## Ordre conseillé pour démarrer

1. Martin tranche les décisions de [DECISIONS.md](DECISIONS.md) : le nom, le monde extérieur, le rival, les titres, la branche.
2. Le socle 3D (ADR 0016) et Roulis entrent dans `dev`.
3. Deux pistes en même temps, qui ne touchent pas les mêmes fichiers :
   - **la beauté** : T1 (contrôleur FPS, interaction, objet tenu), puis T2 et T3 (glTF, ombres, `postfx` en 3D, le plus gros saut de beauté), puis T4 et T5 (terrain, eau, végétation, particules, son 3D) ;
   - **la boucle** : J0 bis, le prototype gris de la délégation, avec les modules de simulation et le robot.
4. Les ADR 0019 (grands mondes) et 0020 (modèles générés), avant que J1 ne commence à produire des modèles.
5. J1, la tranche verticale, quand les deux pistes sont prêtes.
