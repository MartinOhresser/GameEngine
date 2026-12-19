# Les arbres vivants : plan

Plan des nouveaux arbres de Complete Universe (demande de Martin du 8 décembre 2026, choix du 9 décembre 2026). Il remplace l'arbre en deux blocs (tronc et cime) de T62 et prolonge `plant2d` (T63).

## 1. Ce que veut Martin

| Sujet | Choix |
| --- | --- |
| Style | **Limbo au début** : silhouettes sombres mais fines (écorce, nœuds, feuilles), bords éclairés à contre-jour, brume selon la profondeur. **Puis Ori, couleur par couleur** : chaque couleur débloquée entre peu à peu dans les arbres (feuillage vert d'abord, puis écorce, fleurs, lumière…). |
| Feuillage | **Des masses de feuillage en volume, bordées de feuilles une à une.** |
| Vie | **Vent** (branches et feuilles se balancent, la cime plus que le pied), **feuilles qui tombent** (quelques-unes en temps normal, beaucoup quand on coupe), **réaction au héros** (le feuillage s'écarte quand il passe). |
| Espèces | Les quatre actuelles mieux dessinées, d'autres espèces terrestres, des espèces **extraterrestres**, et **un choix d'espèces par biome**. |
| Destruction | **Les arbres de son plan et du 2nd plan** se détruisent (Martin, 9 décembre 2026 ; avant : son plan seulement) ; le trou noir et la récolte coupent les deux plans à la fois. Les plans plus lointains restent du décor (mais aussi beaux et vivants). |
| Découpe | **Au pixel près** : la zone du trou noir ou de la récolte enlève exactement ce qu'elle recouvre, comme dans le sol. |
| Morceaux | Ce qui n'est plus relié au sol tombe aussitôt : un tronc coupé à la base chavire, une branche coupée à sa jonction tombe. Les morceaux **tombent, glissent, roulent ou se plantent dans le sol**, **restent au sol**, restent **récoltables, destructibles et solides**. |
| Héros | **Un arbre ne bloque pas** (sauf, plus tard, les arbres-mondes) : il passe **derrière** ceux de son plan et **devant** ceux du 2nd plan (Martin, 9 décembre 2026). Les morceaux **restent dans leur plan** : ils tombent et se posent sur le sol et entre eux, sans jamais le toucher. (Avant : le tronc debout le bloquait, il marchait sur le bois, un arbre le poussait.) |
| Taille | **Trois tailles** : des petits, des moyens et des gros arbres (Martin, 9 décembre 2026), les gros assez fréquents (jusqu'à 2 ou 3 fois la taille normale, plus hauts que l'écran). À part : les **arbres-mondes** (§7, plus tard). |
| Récolte | Du vert **au poids** du bois et des feuilles pris. Le trou noir ne donne rien. |
| Souche | **Seul ce qui est creusé part** : une souche non creusée reste, ancrée. |
| Repousse | Pas d'elle-même : **un pouvoir fera grandir la biomasse** (un arbre pousse ou repousse à vue). |
| Arbre-monde | Voir §7 : presque un biome à part entière, **pour plus tard**. |
| Ordre | **Un arbre complet d'abord** (beau et destructible) sur une espèce, puis on étend aux autres. |

## 2. Ce qui ne va pas aujourd'hui

- Les arbres de son plan sont encore les anciennes images en deux blocs : le tronc est rongé puis la cime bascule, quelle que soit la zone touchée.
- `plant2d` ne dessine que des traits gris : pas de volume dans le feuillage, ni d'écorce, ni de couleur, ni de mouvement.
- Rien ne relie une image d'arbre à de la matière : on ne peut pas en enlever un morceau précis.

## 3. Architecture (moteur, tout générique)

Un arbre de son plan est fait de **corps de cases** : une grille de cases d'environ une unité (un pixel de son image) attachée à une entité qui bouge et tourne. Le bois et chaque masse de feuillage forment chacun un corps. Le reste du jeu pourra s'en servir pour d'autres choses : rocher, statue, caisse, épave, glace.

### 3.1 `plant2d` : la forme et l'image (étendu)

- **Espèces en données** : une espèce est un ensemble de nombres. Elle peut combiner plusieurs formes :
  - des traits de bois (tronc, branches, racines) ;
  - des **masses** de feuillage (des nuages de disques bruités, au contour fait de feuilles une à une) ;
  - des **feuilles** seules ;
  - des **chapeaux** (champignons) ;
  - des **facettes** (cristaux) ;
  - des **bulbes** (fruits, lumières).
- **Matières** : chaque forme a sa matière (écorce, bois clair, feuillage, feuille, fleur, lueur). Chaque matière a une valeur de gris (Limbo) et une couleur (Ori), attachée à **un groupe de couleur** (vert, rose, violet…).
- **Peinture** :
  - le volume : côté éclairé et côté ombre selon la lumière du biome, et le contre-jour sur les bords ;
  - l'écorce : stries qui suivent chaque branche, nœuds, fissures ;
  - les feuilles au bord des masses, une à une, et la lumière qui traverse le feuillage ;
  - un fondu sous le pied.
- **Couleur par couleur** : quand une couleur est débloquée, l'arbre repeint la version où cette matière est colorée et la fait apparaître en fondu (quelques secondes). Ce sera branché au futur module `color_gate` (ROADMAP) ; d'ici là, un réglage permet de voir le rendu Ori dans le bac à sable.
- **Grandes images** : au-delà d'une taille, l'image est découpée en tuiles (comme le sol de `terrain2d`). Seules les tuiles touchées sont repeintes.

### 3.2 `cellbody2d` (nouveau) : la matière découpable

- Un **corps de cases** a :
  - une grille de cases (pleine, vide, et la matière de chaque case) ;
  - ses tuiles d'image ;
  - sa masse, son centre de gravité et son inertie, calculés à partir des cases.
- **Creusé par les mêmes outils que le sol** : `terrain2d.Digger` creuse aussi les corps de cases dont la couche le permet, exactement dans son cercle, dans le repère tourné du corps. Ce qui est enlevé est compté par matière (pour la récolte).
- **Ancrage** : les cases qui touchent le sol au départ (racines) tiennent le corps en place.
- **Détachement** : après chaque creusement, on cherche ce qui reste relié à l'ancrage, en ne regardant que la zone touchée et en s'arrêtant tôt. Chaque morceau qui ne l'est plus devient un nouveau corps : une nouvelle entité, avec ses cases et les pixels de l'image d'origine. L'aspect reste donc identique au moment de la coupe.
- **Liens** : une masse de feuillage est attachée à une case de bois. Si cette case disparaît, ou si la branche se détache, la masse suit la branche ou tombe seule.

### 3.3 `rigid2d` (nouveau) : la chute physique

- **Mouvement** : un corps libre a une vitesse, une vitesse de rotation et la gravité.
- **Contacts** :
  - contre le sol : les cases du bord du corps contre les cases de `terrain2d` ;
  - entre morceaux : les points du bord de l'un contre la grille de l'autre.
- **Ce qui en découle** :
  - **pivoter** autour du point de contact (un tronc coupé à la base chavire du côté de son centre de gravité) ;
  - **rouler** (un tronc rond sur une pente) ;
  - **glisser** (frottement) ;
  - **rebondir** un peu ;
  - **se planter** : une pointe qui arrive vite s'enfonce dans le sol et s'y fige ;
  - **s'arrêter**.
- **Le héros** ne touche ni les arbres ni leurs morceaux (9 décembre 2026, T68) : chaque plan a son bois, ses morceaux tombent sur le sol de leur plan.
- Déterministe, comme tout le moteur : les scénarios peuvent le tester.

### 3.4 `wind2d` (nouveau) : le vent et la vie

- **Le vent** : une ressource du monde (force, rafales, direction), réglée par biome.
- **Le balancement** : les masses de feuillage et les bouts de branche se balancent autour de leur point d'attache, en présentation seulement (la matière ne bouge pas). Les arbres du fond se balancent aussi.
- **Le passage du héros** : il écarte le feuillage qu'il traverse.
- **Les feuilles qui tombent** (`particles2d`) :
  - quelques-unes en temps normal ;
  - une pluie quand on coupe une masse ou qu'un arbre tombe ;
  - des éclats de bois à l'impact.

## 4. Les espèces

Validées par Martin, par biome :

| Biome | Arbres courants | Grand | Arbre-monde (plus tard, §7) |
| --- | --- | --- | --- |
| Forêt | feuillu, chêne noueux, bouleau, buissons | vieux chêne | arbre-monde |
| Plaine | arbre mort, acacia parasol, baobab | baobab géant | — |
| Hauts plateaux | sapin, pin tordu | grand sapin | séquoia |
| Lacs, rivage | palmier, saule pleureur, palétuvier (racines dans l'eau) | grand saule | — |
| Volcanique | arbre calciné, arbre de cendre | — | — |
| Cavernes | champignon géant lumineux, arbre à bulbes | grand champignon | champignon-monde |
| Mines | arbre mort, racines qui pendent | — | — |
| Filons | arbre-cristal, corail de terre | — | flèche de cristal |

Espèces extraterrestres possibles en plus : tronc spiralé, arbre-lanterne (fruits qui luisent), arbre à anneaux, éponge géante.

Les arbres courants des biomes terrestres (B1, T71) et des biomes étranges (B2, T72 : champignon, bulbes, lanterne, cristal, corail, tronc spiralé) sont faits, en trois tailles (B3, T73) : la colonne « Grand » est le gros de chaque espèce.

## 5. Les étapes (une PR chacune)

| Étape | Contenu | Ce que Martin voit |
| --- | --- | --- |
| **A1 : un feuillu complet, beau** | Formes et matières de `plant2d` ; masses bordées de feuilles, écorce, volume, contre-jour ; tuiles. Les feuillus du fond aussi. Planche d'aperçu à valider avant de brancher dans le jeu. | De beaux feuillus, variés, au fond et dans son plan. |
| **A2 : le feuillu découpable** | `cellbody2d` ; creusé au pixel près par le trou noir et la récolte ; ancrage, détachement ; récolte au poids ; les morceaux tombent tout droit (sans rotation pour l'instant). L'ancien arbre en deux blocs, l'entaille et les éclats sont retirés. | Le feuillu se découpe exactement où on vise, et ce qui est détaché tombe. |
| **A3 : la chute vraie** | `rigid2d` : pivot, chavirement, roulis, glissade, plantage, repos ; contacts entre morceaux ; tronc debout qui bloque ; on marche sur le bois ; poussée sans blessure. | Le tronc coupé à la base chavire ; la branche tombe, rebondit, roule ; on monte sur le tronc couché. |
| **A4 : le vent et la vie** | `wind2d` : balancement, feuillage écarté par le héros, feuilles qui tombent, pluie de feuilles et éclats à la coupe et à l'impact. | La forêt vit. |
| **B1 : les espèces terrestres** | Sapin, palmier, arbre mort, bouleau, chêne, saule, baobab, acacia, buissons ; tables par biome. | Chaque biome a ses arbres. |
| **B2 : les espèces extraterrestres** | Champignons, arbres à bulbes, cristaux, coraux, spirales, lanternes. | Les biomes étranges ont leur flore. |
| **B3 : trois tailles** | Petits, moyens et gros arbres ; tuiles pour les grandes images, performances (cases rangées par blocs, flood fill borné). | Des petits arbres, des moyens, des gros plus hauts que l'écran. |
| **M : les arbres-mondes** (plus tard) | Voir §7. | Un arbre grand comme un biome, qu'on escalade et qu'on entaille. |
| **C1 : la couleur** (fait, T91) | Matières colorées par groupe ; fondu à chaque couleur débloquée ; branché à `color_gate` dès qu'il existe (sinon par un réglage de test). | Les arbres passent de Limbo à Ori couleur par couleur. |

Chaque étape est vérifiée avant sa PR : planches d'aperçu, captures en jeu, scénarios (coupe à la base, coupe d'une branche, morceau qui roule, héros sur un tronc couché), et mesure du temps de peinture et de physique par image.

## 6. Questions encore ouvertes

1. Un son de bois qui craque et d'arbre qui tombe : Martin a-t-il des sons, ou faut-il en trouver ?
2. La lumière du feuillage (Ori) : des lueurs propres (fruits lumineux, champignons) qui éclairent le héros, avec `light2d` ?
3. Le pouvoir de croissance : à quel moment du jeu, et que fait-il exactement (une zone qui fait pousser, une graine qu'on plante) ? `plant2d` le prévoit : une plante peut grandir de la pousse à sa taille finale, et repartir d'une souche.

## 7. Les arbres-mondes (plus tard)

Décrits par Martin le 9 décembre 2026. Presque un biome à part entière : à faire après les étapes A à C.

- **Énormes** : presque la taille du biome entier, voire plus (le biome s'agrandit pour eux). On voit leurs racines dans le sol. Le tronc fait plusieurs largeurs d'écran.
- **On les escalade** : le héros monte par les racines puis de branche en branche. Ce sont les seuls arbres qui portent le héros (les autres ne bloquent pas).
- **Pas soumis à la gravité** comme le reste.
- **La coupe ne prend que la partie de son plan.** Derrière, on voit le fond de l'arbre, coupé lui aussi. La partie au-dessus de l'entaille ne tombe pas : elle reste « attachée » par le fond.
- **Ce qui tombe et ce qui tient** : une partie coupée tombe si sa branche est fine. Elle tient (retenue par le fond) si sa branche est plus de **1,5 fois plus grande que le rayon maximal de la récolte**.
