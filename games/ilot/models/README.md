# Les modèles d'Îlot

Des fichiers glTF 2.0 binaires (`.glb`) **générés** par `games/ilot/tools/models/make_models.py` avec `tools/modelkit` ([ADR 0020](../../../docs/adr/0020-modeles-generes.md)) : ne pas les modifier à la main.

- `models.json` : le manifeste (modèles, variantes, niveaux de détail, triangles, bornes, points d'accroche, étiquettes dont l'âge).
- `<nom>.glb`, `<nom>_a.glb`… (variantes), `<nom>.lod1.glb`… (niveaux de détail).
- `planches/` : les planches de contact, rendues par l'aperçu de `tools/modelkit/preview`.

Conventions : Y en haut, mètres, origine au centre de la base, l'avant vers +z (les bateaux et les poissons ont leur proue ou leur tête vers +z, les bâtiments leur porte).

## Les personnages

`habitant` (6 allures), `enfant` (2), `maelle`, `basile` (redingote prune, lunettes, sacoche à comptes), `joss` et `matelot` partagent un squelette de membres rigides, sans peau (ADR 0020, « Les personnages ») :

```
habitant > hanches > torse > tete
                             bras_g > avant_bras_g > socket_main_gauche
                             bras_d > avant_bras_d > socket_main_droite
                             socket_charge
                     jambe_g > tibia_g > pied_g
                     jambe_d > tibia_d > pied_d
```

Ils regardent +z ; leur droite (`_d`) est vers -x. Une seule matière, colorée par sommet : une maille par os, soit 13 à 15 tracés par personnage (à grouper par instances quand il y en a beaucoup).

| Animation | Durée | | Notes |
| --- | --- | --- | --- |
| `repos` | 4 s | boucle | respire, regarde à droite et à gauche |
| `marche` | 1 s | boucle | `speed` 1,25 m/s (à la taille 1) |
| `course` | 0,64 s | boucle | `speed` 3,4 m/s |
| `porter` | 1,1 s | boucle | marche avec un colis sur `socket_charge` ; `speed` 0,95 m/s |
| `frapper` | 1,2 s | boucle | hachette en main droite ; `hit` à 0,72 s |
| `pecher` | 3,6 s | boucle | canne en main droite, à deux mains |
| `cueillir` | 2,8 s | boucle | main droite en l'air, tire, puis pose au creux du bras gauche |
| `saluer` | 1,6 s | boucle | bras droit |
| `asseoir` | 1,5 s | une fois | finit assis par terre ; à rejouer à l'envers pour se relever |
| `epuise` | 5,2 s | boucle | assis par terre, effondré, la tête qui dodeline |
| `redresser` | 3,0 s | une fois | part de `epuise` : lève la tête, une main en visière, puis se met debout, bras levés |
| `appeler` | 1,3 s | boucle | grands signes des deux bras, à voir de loin |
| `embarquer` | 2,8 s | une fois | debout, enjambe un bord, finit assis sur un banc |
| `assis` | 4,4 s | boucle | sur un banc dont le dessus est à 0,37 m des pieds, mains sur les genoux |

Dans `marche`, `course` et `porter`, le pied posé reste en place au sol : il recule sous le corps exactement à la vitesse annoncée (moins de 3 cm de glissement par pas, vérifié par les tests). L'allure doit suivre la distance parcourue (`animation3d.Clip.stride`, ce que fait le moteur par défaut).

Tenir un outil : poser son `socket_grip` sur `socket_main_droite`, axes compris.

## Nœuds que le jeu montre, cache ou bouge

| Nœud | Modèles | Usage |
| --- | --- | --- |
| `allume` (avec `flammes` dedans) / `eteint` | `feu_de_camp`, `grand_feu` | les deux états du feu : montrer l'un |
| `lumieres`, `lumiere` | `mine_fer`, `forge`, `galerie_a`, bâtiments des âges 2 à 5, phare, bateaux, réverbère, pont, dirigeable | les vitres éclairées et les lampes : à montrer la nuit |
| `braises` | `forge`, `fonderie`, `acierie`, `conserverie` | foyer allumé |
| `soufflet` | `forge`, `fonderie` | tourne autour de son axe z, à la tuyère : quelques degrés, aller et retour |
| `drapeau` | mairie, comptoir, douane, palais, galion, arsenal, chalutier, exposition | à faire flotter |
| `fleche` | `grue_port` | pivote autour de son axe y (`socket_charge` au bout) |
| `roues` | `charrette` | tournent autour de leur axe x |
| `roue` | `moulin_eau` | la roue à aubes, autour de son axe x |
| `roue_a`, `roue_b` | `mine_charbon` | les molettes du chevalement, autour de leur axe x |
| `essieu_1` à `essieu_3` | `locomotive`, `wagon` | les essieux, autour de leur axe x |
| `ballon` | `ballon_captif` | monte et descend (`socket_nacelle` pour y tenir) |
| `cloche` | `usine_gaz` | la cloche du gazomètre, monte et descend |
| `eau` | `marmite`, `recuperateur_pluie` | l'eau : à cacher quand c'est vide |
| `bouillons` | `marmite` | les bulles et la vapeur : à montrer quand l'eau bout |
| `porte` | `maison_pierre_d`, `palissade_porte` | le battant, charnière à gauche : tourne autour de son axe y, ou se cache |
| `outil`, `main` | `gourde_vue` (main gauche), `canne_peche_vue`, `hachette_pierre_vue`, `pioche_vue`, `maillet_vue`, `scie_vue`, `percuteur_vue`, `percuteur_casse_vue`, `poisson_vue`, `rame_vue_g`, `rame_vue_d`, `filet_vue`, `epervier_vue`, `epervier_plein_vue` | l'outil et la main du joueur, en vue FPS ; les mêmes sans la main : `canne_peche`, `hachette_pierre`, `pioche`, `maillet`, `rame`, `filet`, `gourde` |
| `rames_rangees` | `barque`, `pirogue` (sa pagaie) | les rames posées sur les bancs, à cacher quand on rame |
| `porte` | `maison_pierre_d`, `palissade_porte` | le battant, charnière à gauche : tourne autour de son axe y, ou se cache |
| `outil`, `main` | `gourde_vue`, `canne_peche_vue`, `hachette_pierre_vue`, `maillet_vue`, `poisson_vue`, `rame_vue_g`, `rame_vue_d`, `filet_vue`, `epervier_vue`, `epervier_plein_vue` | l'outil et la main du joueur, en vue FPS ; les mêmes sans la main : `canne_peche`, `hachette_pierre`, `maillet`, `rame`, `filet`, `gourde` |
| `rames_rangees` | `barque`, `pirogue` (sa pagaie) | les rames posées sur les bancs, à cacher quand on rame |
| `degats` / `reparation` | `epave_nord_1` à `_3` | montrer `degats` tant que l'épave n'est pas réparée, puis `reparation` |
| `lumiere` | `fumoir`, `four_argile` | les braises et les flammes, quand le feu est pris |
| `couvercle` | `coffre` | s'ouvre autour de son axe x (charnière à l'arrière) |
| `poissons` | `sechoir_poisson` | cacher quand le séchoir est vide |
| `aile_g`, `aile_d` (avec `bout_g`, `bout_d` dedans) | `mouette_vol` | les ailes, à l'épaule et au coude : l'animation `voler` (6 s, en boucle) plane longtemps puis donne trois battements |
| `pince_g`, `pince_d`, `pattes_g`, `pattes_d` | `crabe` | marche |
| `ailes` | `moulin` | tourne autour de son axe z |
| `helice_g`, `helice_d` | `dirigeable` | les hélices, autour de leur axe z |

## Assembler

- **Âge 0, les états à échanger** (même origine) : `barque_a` (éventrée), puis `barque_tiers_1` (deux planches neuves), `barque_tiers_2` (quatre, la membrure et le plancher refaits), `barque_b` (bordée de neuf, sans bancs ni rames), puis `barque` ; `palmier_a`, puis `palmier_entaille_a` et `_b` (encoche en V à 1,2 m, côté +z), puis `palmier_souche` avec `palmier_tronc_couche` (pied coupé vers -x) et des `buches`.
- **L'abri de bâtons** (le premier abri, même origine) : `abri_batons_a` (quatre poteaux à fourche et deux perches), puis `abri_batons_b` (les chevrons et les bâtons serrés derrière et sur les côtés), puis `abri_batons` (le toit de grandes feuilles). Ouvert devant (+z), aux cotes de `abri_palmes` : 2,8 m entre les poteaux de devant, 1,9 m devant et 0,52 m derrière ; à la même échelle que lui dans le jeu. Les poteaux s'enfoncent de 0,16 m.
- **Les ouvrages et les outils de l'âge 0** : `etabli` (on y scie les rondins ; à la mesure du `rondin` ramassé, 0,7 m le long de x, `socket_travail` du côté +z ; `etabli_nu` et `rondin_etabli` sont ses deux parties, même origine), `pioche` et `pioche_vue` (se tiennent et frappent comme la hachette), `gourde` (noix de coco et corde) et `gourde_vue` (main gauche, origine au milieu de la coque).
- **La taille d'un outil sous les yeux** (échelle 0,67, celle de l'outil en main ; couchés à plat) : `grosse_pierre` (`_a`, `_b` ; stock : `tas_grosses_pierres`), puis les têtes, de l'ébauche à la forme finie, identique à celle de l'outil : `tete_hachette_ebauche`, `_a_moitie`, `tete_hachette` ; `tete_pioche_ebauche`, `_a_moitie`, `tete_pioche` ; `lame_scie_ebauche`, `_a_moitie`, `lame_scie`. La petite pierre qui frappe : `percuteur_vue` (main droite comprise, mêmes valeurs `InView` que la hachette) puis `percuteur_casse_vue` ; sans la main, `percuteur` et `percuteur_casse`.
- **Les outils pas encore liés** (à la place exacte de l'outil fini, mêmes valeurs `InView`) : `hachette_pierre_vue_nue`, `pioche_vue_nue`, `scie_vue_nue`, `maillet_vue_nue`, `canne_peche_vue_nue`, et `rod_handle_nue` (à la place de `rod_handle`, la canne que tient le jeu).
- **Les manches seuls** (`hachette_pierre_vue_manche`, `pioche_vue_manche`, `scie_vue_manche`, `maillet_vue_manche`) : le même outil encore, sans sa tête, tenu dans la main droite en attendant que la gauche la pose.
- **La main qui porte** : `main_porte_a` (droite) et `_b` (gauche), presque à plat, pouce bas. Ce qu'on tient se pose par son origine sur `socket_palm` (`model3d.Held` sans `grip`) : rien de la main ne dépasse ce point, donc aucun doigt ne traverse l'objet.
- **Ce qu'on ramasse** : `rondin` (un seul, 0,68 m le long de x, écorce claire : celui qu'on tient en main, à la même échelle que `buches_b`), `baton` (0,72 m le long de x, pour qu'on le voie de long en main, `socket_grip` au milieu), `corde` (un rouleau posé à plat, `socket_grip` sur son bord). **Les tas d'un chantier**, en trois paliers `_a`, `_b`, `_c` : `tas_batons`, `tas_rondins`, `tas_feuilles`, et `tas_planches`, `tas_pierres`.
- **La maison en pierre** (fin de l'âge 0 ; à l'âge 1, tout le monde y vit) : `maison_pierre_a` (fondations, piquets et cordeaux), `_b` (murs et linteaux), `_c` (pignons, cheminée, charpente), `_d` (finie), même origine, à échanger sur place. Dehors 5 × 4 m, murs de 0,36 m et de 2,42 m de haut ; la porte (1 m, côté +z) a son milieu en x = -0,65 ; le sol est à 0,08 m. `socket_porte`, `socket_foyer` (le feu, contre le pignon de gauche), `socket_fumee`, `socket_lit`, `socket_lanterne`.
- **L'épave qu'on démonte** (même origine) : `epave`, puis `epave_sans_bordage`, puis `epave_sans_pont` (mât abattu), puis `epave_quille` (la quille, des souches de côtes, l'ancre). Seule la première a `socket_carnet`.
- **Le rocher à casser** (même origine) : `roc` (la faille claire le désigne), puis `roc_fendu`, puis `roc_eclats` (bas, on l'enjambe). `socket_frappe` : où tombe la hachette. 1,25 m de large, 0,9 m de haut.
- **Le jeune cocotier qu'on abat** (échelle 1, même origine) : `jeune_cocotier`, puis `_entaille_a` et `_b` (encoche à 1,1 m, côté +z), puis `jeune_cocotier_souche` et des `jeune_cocotier_rondin` (1,1 m le long de y, centré). 4,5 m : deux fois moins haut que les grands, tronc mince et clair, quatre palmes.
- **Les pierres** : on ramasse `caillou` (un poing, clair) ; `galets` n'est que du gravier de décor (moins de 4 cm), et les `rocher` sont gros. Rien entre les deux.
- **La broche** (même origine que `feu_de_camp`) : `broche`, avec `dorade_broche_crue`, `_doree` ou `_brulee` sur `socket_poisson_1` et `socket_poisson_2`. La marmite prend la même place : l'une ou l'autre.
- **Le sac** : `sac_affaires`, les matériaux laissés là où l'on s'est évanoui (0,6 m, rouge et bleu pour se voir de loin).
- **La marmite** se pose à la place du `feu_de_camp` (même origine) : son trépied enjambe les pierres. `marmite_echouee` est la même, sans trépied, couchée dans le sable (avant qu'on la ramasse). `socket_vapeur`. Les réserves : `tas_pierres_a`, `_b`, `_c` et `tas_planches_a`, `_b`, `_c` (petit, moyen, grand) ;
- **La source** (trois modèles, même origine : le niveau de l'herbe) : `source` (la paroi, les pierres mouillées, les fougères et la vasque, creusée sous l'origine), `source_eau` (la surface et le filet d'eau, à dessiner transparents) et `source_ecume` (les remous et les traits blancs du filet). Le terrain doit être creusé dessous d'un mètre environ, sinon l'herbe bouche la vasque.
- **Âge 1** : `potager_a` (semé), puis `potager_b`, puis `potager` ; `cercle_pierres_a` (cinq pierres levées), puis `cercle_pierres` (même origine). Les huttes sont `maison_1`. `chemin` (2 m le long de z) se met bout à bout par `socket_avant` et `socket_arriere`. Les chèvres (`chevre`, tête haute ; `chevre_broute`, tête basse, même bête au même indice) se posent sur les `socket_chevre_1` à `_3` de l'`enclos`. Autres places : `socket_porte`, `socket_fumee` (fumoir, four), `socket_travail` (potager, filon), `socket_chantier` (épaves du nord), `socket_echelle` et `socket_vue` (`grand_arbre`, plateforme à 6 m), `socket_saison_1` à `_4` (cercle).
- **Les deux filets** : l'épuisette (`filet`, `filet_vue`, `filets_sechage`) et l'épervier, qu'on jette et remonte : `epervier` (en tas sur le sable), `epervier_vue` (roulé dans les mains, avant le lancer), `epervier_ouvert` (en l'air, origine au centre à hauteur du bord), `epervier_pose` (à plat, origine à la surface de l'eau), `epervier_plein_vue` (relevé à deux mains), `epervier_plein` (ramené sur le sable). `socket_corde` : là où part la ligne.
- **La barque et ses rames** : `socket_dame_g` (bâbord, +x) et `socket_dame_d` (tribord, demi-tour compris) reçoivent l'origine de `rame`, ou de `rame_vue_g` / `rame_vue_d` avec la main du joueur. Places (on regarde vers leur +z) : `socket_rameur_avant` (face à l'étrave), `socket_rameur` (face à la poupe), `socket_passager` (à l'avant, face à la poupe), `socket_passager_arriere` (banc arrière, face à l'étrave). Sur `radeau`, `socket_naufrage` : là où Maëlle attend, assise.
- **Parcelle** : `maison_1`, `maison_2` et `maison_3` tiennent sur la même emprise (environ 6 × 5,5 m) : on remplace l'une par l'autre.
- **Rues et port** : `rue_pavee` (carré de 4 m, bordures le long de x), `quai` et `quai_escalier` (4 m, l'eau vers +z, `socket_pont` au niveau du sol à 2,67 m), `digue` (8 m à mettre bout à bout le long de x).
- **Ponts** : `pont_a` (une arche, 8 m le long de x, tablier à 2,67 m comme le chemin d'une `digue`) se met bout à bout ; `pont_b` descend au sol vers +x (le tourner d'un demi-tour à l'autre bout).
- **En l'air et sur l'eau** : l'origine de `dirigeable` est sous la nacelle ; celle des bateaux sous la quille (`socket_flottaison` donne la ligne d'eau).
- **Chemin de fer** : `rail` (droit de 4 m ou quart de cercle de 8 m de rayon) se raccorde par `socket_debut` et `socket_fin`, posés sur le dessus des rails. L'origine de `locomotive` et de `wagon` est au niveau du dessus des rails : on les pose sur ces points ; `socket_attelage` et `socket_tete` les attellent.
- **Télégraphe** : le jeu tend les fils entre les `socket_fil_1` à `_4` de deux poteaux.
- **Une flaque** : `flaque_a` à `_c` (le creux de rocher, 2,8 m de large) et `flaque_eau` au même endroit, 0,15 m plus haut, à dessiner avec une opacité d'environ 0,3.

## L'âge 1, de la pierre au fer

Rien qui ne soit fait par les villageois : ni panier, ni sac de toile, ni verre, ni lanterne, ni métal avant la forge, ni cuir (le soufflet de la fonderie est en toile de voile).

- **Les maisons** : la `maison_pierre` de l'âge 0 pour tous (même modèle, même recette). `maison_pierre_teinte` est la même, repère pour repère, en deux autres teintes (`_a` pierre grise et chaume vieux, `_b` pierre ocre et chaume frais). Aucune vitre : des ouvertures à deux volets, la lueur du foyer derrière. `devant_porte_a` à `_d` (bois et billot, jarres, banc et auge, poisson au fil) se pose devant la porte, à gauche, pour distinguer une maison de sa voisine.
- **Les chantiers** : `<nom>_chantier_a`, `_b` (et `_c` quand il y a une troisième étape), puis `<nom>`, même origine, à échanger sur place. `mine_fer`, `fonderie`, `forge` (trois étapes) ; `fumoir`, `four_argile`, `enclos`, `reserve_commune`, `carriere`, `abri_pecheur`, `poste_bati`, `pirogue` (deux) ; `poste_coupe` (une). Les maisons : `maison_pierre_a` à `_c`.
- **Les postes** : `poste_coupe`, `abri_pecheur`, `reserve_commune` (les porteurs), `poste_bati` (le bâtisseur), `carriere`, `potager`, `four_argile`, `enclos`, `grand_arbre` (le guetteur).
- **Les places** : chaque atelier a `socket_place_1`, `_2`… (une par personne), `socket_place_joueur` et, quand il entasse ce qu'il fait, `socket_tas` ; chaque place est tournée vers son ouvrage (+z du nœud). Coupe 2, pêcheurs 3 (la troisième côté mer), réserve 4, bâti 2, carrière 3, potager 2, four 2, enclos 1, mine 3, fonderie 2, forge 2. La façade (+z) est le côté à regarder.
- **Le mur d'un atelier** : le même partout (sauf la pierre de la forge), ouvert devant, on y entre. À gauche les dessins au charbon de ce qu'on y fait, un nœud par dessin (`dessin_1`…, à montrer un à un quand on apprend à le faire) ; à droite deux étagères et deux chevilles, les repères `socket_range_1` à `_6` (1 à 4 sur les étagères, 5 et 6 aux chevilles), vides : le jeu y pose les produits. Coupe : rondins, feuilles, planches ; pêcheurs : filet, poisson ; bâti : maison, étai, rail, wagonnet ; carrière : pierre, grosse pierre ; potager : bêche, plant ; four : jarre, brique, charbon ; enclos : lait, viande ; fumoir : poisson fumé, viande fumée ; mine : minerai, étai, rail ; fonderie : lingot ; forge : hache, bêche. Ces murs élargissent les emprises (voir `min` et `max` dans `models.json`) : les collisions sont à refaire d'après elles.
- **Les outils des ateliers** : posés au travail, appuyés à un poteau ou plantés dans le billot (nœud `outils` de l'atelier), sans panneau ni râtelier. Ceux que tiennent les villageois et le joueur sont les modèles d'outils (`hachette_pierre`, `scie`, `pioche`, `maillet`, `beche`, `canne_peche`, `hache_fer`), tenus par leur `socket_grip` sur `socket_main_droite` ; en vue subjective, leurs modèles `*_vue` (`beche_vue`, `jarre_vue`, `conque_vue`…). Le `grand_arbre` a `socket_outil_1` pour `pendu_conque`.
- **Les outils neufs** : `beche`, `beche_vue`, `beche_vue_nue` ; `conque`, `conque_vue` ; `hache_fer`, `hache_fer_vue`.
- **L'entrepôt** : `reserve_commune`, 9,2 × 4,6 m, ouvert devant. Une place par marchandise, un repère au nom de son tas (`socket_tas_planches`, `socket_tas_vivres`…) : sous le toit `tas_planches`, `_feuilles`, `_argile`, `_jarres`, `_briques`, `_lingots`, `_charbon`, `_vivres`, `_poisson`, `_toiles_voile`, `_cordes`, `_etais`, `_rails` ; dehors aux deux bouts `tas_rondins`, `_bois`, `_pierres`, `_grosses_pierres`, `_minerai`. Chacun en `_a`, `_b`, `_c` (petit, moyen, grand).
- **Porter** : `charge_rondin`, `_planches`, `_pierres`, `_poissons`, `_jarre`, `_briques`, `_feuilles`, `_charbon`, `_etais`, `_rails`, tenus sur `socket_charge` pendant l'animation `porter` (`model3d.Held`, sans `grip`) : les mains tombent dessus.
- **Ce qu'on range** : `etai`, `rail_bois`, `charbon`, `viande_a` (crue) et `_b` (fumée, `socket_grip` sur l'os), `lait`, pour les étagères.
- **La terre cuite et la toile** : `jarre`, `brique`, `toile_voile` (à porter), `tas_jarres`, `tas_briques`, `tas_toiles_voile` (`_a` à `_c`).
- **La source** : `fontaine_filtrante` (charbon, sable, puis l'eau claire dans un bassin de pierre ; `socket_arrivee`, `socket_porte`).
- **Le fer** : `falaise_filon` (9 m, la veine rouge sombre, `socket_travail`), puis `mine_fer` posée contre elle ; `tas_minerai` et `tas_lingots` (`_a` à `_c`). La `forge` finit l'âge : toit de pierres plates, une grande pierre pour première enclume ; `socket_enclume`, `socket_travail`, `socket_fumee`.
- **La galerie**, tout en bois à cet âge : `galerie_a`, 3 m de long vers -z (2,1 m de large et de haut à l'intérieur, rails à 0,76 m d'axe en axe, une torche dans `lumiere`), se met bout à bout par `socket_suite` ; `galerie_b` est le front de taille, sur le dernier `socket_suite`. `wagonnet_bois` roule sur les rails (roues à 0,12 m au-dessus de l'origine de la galerie ; `socket_charge`, `socket_grip`).
- **Les chemins** : `chemin` (droit), `chemin_coude` (`socket_avant`, `socket_cote` vers +x) et `chemin_croisee` (`avant`, `arriere`, `cote`).
- **Autour du village** : `palissade_a`, `_b` (3 m le long de x), `palissade_porte` (le battant `porte`, charnière à gauche), `pousse_a`, `_b` (l'arbre replanté).
- **La pirogue** : `socket_rameur`, `socket_passager`, `socket_flottaison` ; `pagaie` et `pagaie_vue` se tiennent par `socket_grip`.

`games/ilot/tools/models/make_views.py` écrit dans `build/vues-ilot` un petit jeu qui pose ces modèles sur l'île du jeu, avec sa mer, sa végétation et sa lumière ; `planches/age1/` en sont des captures. Elles se prennent dans une fenêtre (`geplay … --window 1600x900`) : `--headless` dessine sans la carte graphique, sans ombres.

## Voir les modèles dans le moteur

`games/ilot/tools/models/make_showcase.py` écrit dans `build/vitrine-ilot` un petit jeu qui pose les modèles avec `model3d` (une rue, une place, chaque âge, la maison en pierre et l'épave démontée, la broche, le jeune cocotier, les mains au manche, le hameau, le village, les chantiers, le fer et la forge de l'âge 1, cent et mille bâtiments). `planches/moteur-*.jpg` en sont des captures.

```bash
python3 games/ilot/tools/models/make_showcase.py
geplay build/vitrine-ilot/game.json --scenario rue
```

## Régénérer

```bash
python3 games/ilot/tools/models/make_models.py            # dans WSL (numpy)
python3 games/ilot/tools/models/make_models.py --check
python3 -m unittest discover games/ilot/tools/models/tests
```

## Portraits

`portraits/maelle_{neutre,contente,inquiete}.png` : le buste de Maëlle pour les boîtes de dialogue, 512 × 512, fond transparent, dessinés depuis son modèle (seul le visage change) :

```bash
python3 games/ilot/tools/models/make_portraits.py
```
