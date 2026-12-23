# ADR 0018 : les ombres du soleil et l'image finie

Statut : proposé (jeu « Îlot » validé par Martin le 21 décembre 2026 ; étape T2 de `docs/ilot/ROADMAP.md`).

## Contexte

Avec l'ADR 0017, le moteur dessine des modèles glTF par milliers, éclairés en métal-rugosité. L'image reste plate : pas d'ombre portée, des couleurs calculées puis écrêtées en sRGB 8 bits, rien qui brille au-delà du blanc. Les trois images de concept d'Îlot (`docs/ilot/img/`, faites avec three.js, réglages dans `docs/ilot/concept/common.js`) doivent leur allure à six choses que le moteur n'a pas :

1. des ombres du soleil douces et nettes de près comme de loin (une carte 4096², filtrage PCF doux) ;
2. un calcul en lumière linéaire et à grande dynamique (cible flottante 16 bits, MSAA ×4) ;
3. une exposition et la courbe ACES qui ramènent cette lumière à l'écran (exposition 0,6) ;
4. un halo (bloom) autour de ce qui dépasse le blanc : fenêtres, lanternes, soleil sur l'eau (0,35, rayon 0,55, seuil 0,9) ;
5. un étalonnage : gain et lift par canal, saturation, contraste (lift [0,02 0,03 0,05], gain [1,04 1 0,95], saturation 1,08, contraste 1,05), puis vignettage et grain ;
6. une lumière du ciel qui touche aussi les reflets (une carte d'environnement à 0,55).

Condition de Martin : le rendu final doit être au moins aussi beau que ces images. Il doit tenir sur téléphone (Vulkan sur Android, Metal sur iOS) et garder un repli sans GPU lisible.

## Décision

### 0. Deux choses qui se demandent

Un jeu 3D qui ne demande rien **garde exactement ses couleurs**, avec ou sans GPU : la lumière s'ajoute et se multiplie sur les couleurs telles qu'elles sont écrites, et se coupe au blanc, comme avant cet ADR. L'image finie et les ombres sont deux demandes, faites par les données :

- **`postfx.Effects.film`** (faux par défaut) : l'**image de film**, c'est-à-dire la lumière linéaire à grande dynamique, l'exposition puis la courbe ACES, et le halo né de cette lumière (§ 1 et 4) ;
- **`light3d.Sun.shadows`** (faux par défaut) : les ombres du soleil (§ 2).

L'exposition, la saturation, le contraste et le gain s'appliquent avec ou sans image de film (à 1, ils ne changent rien).

### 1. L'image de film : tout en linéaire, en flottant

- La 3D se dessine dans tous les cas dans une cible **`R16G16B16A16_FLOAT`**, multi-échantillonnée (×4 si le pilote le permet pour ce format, sinon ×1), résolue dans une texture flottante de même taille.
- Sans image de film, les couleurs restent celles de l'écran d'un bout à l'autre (chaque fragment est coupé au blanc, les textures de couleur sont ré-encodées par le shader, les facteurs glTF aussi).
- Avec elle, les couleurs **des surfaces et du ciel** (0 à 255, comme dans un logiciel de dessin, donc sRGB) sont converties en linéaire une fois, côté processeur, avant d'aller au GPU , **comme celles des lumières** (soleil, ambiantes, lampes) : toute couleur écrite dans les données est une couleur d'écran. Une lumière seule sur une surface donne le produit des deux couleurs, comme avant : les scènes existantes gardent leur palette ; les intensités restent des forces (1 = la couleur telle quelle). Les facteurs glTF sont déjà linéaires et passent tels quels (la conversion provisoire de l'ADR 0017 disparaît) ; les textures de couleur des modèles sont chargées en **`R8G8B8A8_UNORM_SRGB`** (le GPU les lit en linéaire), les textures métal-rugosité restent linéaires.
- Le ciel, le brouillard et les lampes sont calculés en linéaire.

### 2. Les ombres du soleil : des cascades dans un atlas

- Une **carte de profondeur unique** (atlas `D32_FLOAT`, à défaut `D16_UNORM`) découpée en 2 à 4 **cascades** côte à côte ; chaque cascade couvre une tranche de la vue (partage « pratique », λ = 0,75, jusqu'à `shadow_distance`, 150 m par défaut).
- Chaque cascade est **stabilisée** : sa boîte est une sphère englobant la tranche (la taille ne bouge pas quand la caméra tourne) et son origine est calée sur les texels (les bords des ombres ne scintillent pas quand la caméra avance).
- Les projeteurs : formes de `mesh3d` et modèles de `model3d`, **instanciés comme dans l'image** (un dessin par modèle, matériau et cascade). Les matériaux `MASK` testent leur texture ; les autres passent par un fragment vide. Ce qui est tenu en vue (`model3d.InView`) ne projette pas.
- La lecture : un échantillonneur de **comparaison** et un **PCF** sur 3 × 3 prises bilinéaires (16 texels pondérés, l'équivalent du `PCFSoftShadowMap` de three.js), un **biais selon la pente et la normale** (pas d'acné, pas de « peter-panning » visible), un **fondu** entre deux cascades et au bout de la dernière.
- L'ombre ne coupe que le soleil ; le ciel (lumière ambiante) et les lampes restent.

### 3. La lumière du ciel dans les reflets

Pas de carte d'environnement à précalculer : le ciel du moteur est un dégradé analytique (`light3d.Sky`). Le reflet spéculaire d'une surface prend la couleur de ce dégradé dans la direction réfléchie, adoucie selon la rugosité (vers la couleur moyenne du ciel), pondérée par Fresnel et par une approximation analytique du terme d'environnement (Karis, mobile) : le métal et l'eau reflètent le ciel, le mat ne fait presque rien. Le terme diffus reste l'hémisphère sol/ciel de `light3d.Sun`. Un vrai ciel diffusant (Preetham, comme `Sky` de three.js) et ses cartes viendront avec le ciel animé, hors de cet ADR.

### 4. L'image : bloom, exposition, ACES, étalonnage

Après la passe de la scène, sur la texture flottante :

1. **bloom** (image de film seulement ; sans elle, le `bloom` reste celui de toute l'image) : seuil doux (genou), réduction en 5 à 6 niveaux (filtre 13 prises, contre le scintillement), remontée en tente, mélange selon `bloom` et `bloom_radius` (la recette d'UnrealBloomPass ramenée à une chaîne de mips) ;
2. **composition** dans la texture 8 bits que le moteur pose sous la 2D : avec l'image de film, exposition, puis la courbe **ACES** de three.js (même ajustement « RRT + ODT », même facteur `exposure / 0.6`) pour que les réglages des images de concept se transposent tels quels ; encodage sRGB ; puis l'étalonnage dans l'espace de l'écran, dans l'ordre des concepts : `c·gain + lift·(1 − c)`, saturation, contraste.

Le vignettage, le grain, la teinte et les autres effets de `postfx` restent ceux de toute l'image (ADR 0015) : ils passent après, sur la 3D et la 2D. Avec l'image de film, le `bloom` de `postfx` est fait par la 3D en flottant quand le GPU dessine la 3D (le halo naît de ce qui dépasse le blanc, pas d'une image déjà écrêtée), et n'est plus refait sur l'image entière.

### 5. Les réglages : `postfx`, `light3d`, `settings`

- `postfx.Effects` gagne : `film` (faux), `exposure` (1), `saturation` (1), `contrast` (1), `gain_red`, `gain_green`, `gain_blue` (1), `bloom_threshold` (0,9), `bloom_radius` (0,55). Ils ne touchent que le monde en 3D. Les champs existants gardent leur sens : `lift`, `tint`, vignettage et grain restent ceux de toute l'image.
- `light3d.Sun` gagne `shadows` (faux par défaut), `shadow_distance` (150), `shadow_softness` (1) et `disc` (0 : le disque du soleil et son halo dans le ciel).
- Un réglage du joueur, **`graphics_quality`** (`app::setting`), que l'hôte applique (`Backend::set_graphics_quality`) : 0 sans ombre ni bloom ; 1 deux cascades 1024² ; 2 (par défaut sur ordinateur) trois cascades 2048² ; 3 quatre cascades 3072². Un téléphone part de 1. Un menu d'options le montre par `settings.Setting`. L'atlas des ombres est un carré de deux cartes sur deux (16, 64 ou 144 Mo) ; le MSAA reste ×4 à tous les niveaux (peu coûteux sur les GPU à tuiles des téléphones).

### 6. L'occlusion ambiante (SSAO)

Pas dans cette étape. Une SSAO demi-résolution coûte une passe de profondeur et de normales en plus, que le MSAA rend chère, et les concepts n'en ont pas ; les coins sombres viennent ici des ombres et de l'hémisphère. Elle reste une piste pour la qualité 3, notée dans « Pas encore ».

### 7. Le repli sans GPU

Le repli (`SDL_RenderGeometry`) n'a ni ombre ni bloom flottant : il applique l'étalonnage, et avec l'image de film l'exposition et la courbe ACES, aux couleurs de ses sommets, pour que la palette d'une scène reste la même qu'au GPU, et garde le bloom de toute l'image. Les captures sans fenêtre restent lisibles et proches en couleurs ; les ombres ne s'y voient pas.

### Les nuages

`light3d.Sky` gagne `clouds` (part du ciel couverte, 0 par défaut), `cloud_red/green/blue`, `cloud_scale` et `cloud_speed`. Le shader du ciel les dessine sans texture : un bruit en cinq couches, posé sur un plafond plat (donc étiré en bancs près de l'horizon), éclairé du côté du soleil, qu'ils voilent en passant devant. La dérive suit le temps simulé (les captures sont reproductibles). La fonction `clouded_sky` est dans `scene.hlsli`, pour que l'eau puisse les refléter. Le repli sans GPU ne les dessine pas.

### La passe transparente et l'eau

- `app::ModelCommand` gagne `opacity` (1), `glow` (0 : teinte × `glow` ajoutée à la lumière émise, en linéaire, au-delà de 1 le halo s'en empare) et `shadow` (vrai). `app::MeshCommand` gagne `shadow`, et l'alpha de sa couleur devient son opacité.
- L'ordre d'une image : le ciel, les formes et les modèles opaques, **l'eau**, ce qui est transparent (du plus loin au plus proche, mélangé, profondeur lue mais pas écrite), puis ce qui est tenu en vue (ses opaques, puis ses transparents). Les copies transparentes d'un modèle qui se suivent dans cet ordre restent dessinées en une fois.
- L'ombre ne suit que `shadow` : une particule le met à faux ; une opacité de 0 ne dessine rien et ne projette rien.
- **L'eau** : `app::WaterCommand` (`ge/app/water.hpp`), `Renderer::draw_water`. Le dessin (`render3d_water.cpp`, shaders `water.*`) et ses choix sont ceux du module d'eau. Le repli sans GPU peint des carrés plats, dont la couleur et l'opacité suivent la profondeur.

## Comparaison avec les images de concept

Faite le 22 décembre 2026 avec la scène de l'île (`games/ile3d`, côté « monde ») comparée à `ilot-1-naufrage.jpg`, captures GPU D3D12.

- **Avec les réglages de la scène tels qu'ils étaient** : palette conservée, mais peu de relief et la plage entière à l'ombre de la colline (soleil placé côté jungle).
- **Avec les réglages ci-dessous, par données seules**, l'ambiance du concept est là : sable rose chaud, soleil rasant, longues ombres douces, nuages, halo autour du feu, vignettage.

```json
"light3d.Sky": {"top_red": 70, "top_green": 112, "top_blue": 176, "horizon_red": 240, "horizon_green": 162, "horizon_blue": 160, "below": true, "clouds": 0.5},
"light3d.Sun": {"yaw": 262, "elevation": 11, "red": 255, "green": 168, "blue": 138, "intensity": 1.8, "shadows": true, "disc": 1, "ambient_red": 128, "ambient_green": 122, "ambient_blue": 170, "ground_red": 96, "ground_green": 72, "ground_blue": 72},
"postfx.Effects": {"bloom": 0.35, "vignette": 0.32, "grain": 0.025, "film": true, "saturation": 1.08, "contrast": 1.05, "gain_red": 1.04, "gain_blue": 0.95, "exposure": 0.72}
```

Écarts restants, par ordre d'importance :

1. **La mer** est un aplat : ni vagues ni reflets (eau, PR suivante).
2. **Le feu** n'éclate pas assez et il n'y a pas de fumée (`glow` et `opacity` des modèles, PR suivante).
3. **Le ciel** du concept est plus bleu au zénith et ses nuages sont plus fins (petits flocons) ; les nôtres sont en bancs.
4. Décor et HUD (outil en main, oiseaux, îlots à l'horizon) : des données de jeu, hors du rendu.
5. Pas d'occlusion ambiante : les coins restent un peu plats.

## Tests

- Le calcul des cascades (tranches, sphères, calage sur les texels) et les conversions de couleur sont des fonctions pures, testées sans GPU.
- Les composants nouveaux (`postfx`, `light3d`) dans les tests de leurs modules ; `graphics_quality` dans ceux des réglages.
- Le chemin GPU se vérifie en fenêtre (Direct3D 12 et Vulkan) sur la scène de l'île ; le repli par une capture sans fenêtre.

## Conséquences

- Une image de jeu récent, réglable par le joueur, à un coût connu : une passe de profondeur par cascade et trois à quatre passes plein écran.
- Les jeux 3D existants (`formes3d`, `roulis`) ne demandent ni image de film ni ombres : leurs couleurs ne changent pas. Ils les demanderont quand on voudra les refaire.
- Ce qui reste : l'eau (réflexion, réfraction, écume), le ciel diffusant, la SSAO, les ombres des lampes.
