# ADR 0016 : un rendu 3D par SDL GPU, à côté du rendu 2D, et un premier jeu 3D

Statut : accepté (jeu « Roulis » et option « vraie 3D par SDL GPU » validés par Martin le 21 décembre 2026).

## Contexte

Le moteur ne dessine qu'en 2D : `SDL_Renderer` derrière l'interface `app::Renderer` (ADR 0008), enrichi de lumière, de parallaxe et d'effets d'écran par l'ADR 0015. La roadmap a posé dès le départ les garde-fous de la 3D : le rendu est derrière une interface, jamais appelé par la logique ; positions 2D et 3D sont des composants distincts ; un jeu tourne sans rendu.

Martin demande un premier jeu en vraie 3D, **Roulis** : une bille de lumière roule sur des plateformes flottantes au crépuscule, ramasse des éclats, évite les chutes (retour au dernier point de sauvegarde) et doit atteindre la sortie. La caméra suit la bille et peut pivoter. Entrées : clavier, manette, joystick tactile. Formes simples générées par le code. Ambiance de l'ADR 0015 : brouillard, lumière chaude et basse, silhouettes sombres.

Deux options ont été posées : (A) des triangles projetés par le processeur et dessinés par `SDL_RenderGeometry`, sans tampon de profondeur ; (B) une vraie 3D sur SDL GPU, l'API 3D de SDL 3. **Martin a choisi B.**

Une autre session prépare en parallèle **Bastion**, un jeu de défense en 2.5D : sa logique reste en 2D (`transform2d.Position`, `grid2d`, `path2d`, `waves`…) et il est dessiné en 3D avec une caméra en plongée. Le socle doit donc savoir dessiner en 3D une entité qui n'a qu'une position 2D.

## Ce que SDL 3.4.20 offre (vérifié le 21 décembre 2026)

Vérifié dans les sources de SDL `release-3.4.20` (celle de `platform/sdl/CMakeLists.txt`) et dans le SDK Windows de la machine de Martin.

| Question | Réponse | Source |
| --- | --- | --- |
| Quelles API sous SDL GPU ? | **Direct3D 12, Vulkan, Metal**, et rien d'autre : pas de WebGPU, pas d'OpenGL ni d'OpenGL ES. | `src/gpu/` ne contient que `d3d12`, `vulkan`, `metal` ; `CMakeLists.txt` n'active `SDL_GPU` que pour ces trois-là. |
| Windows | Direct3D 12 (ou Vulkan si le pilote l'offre). | idem |
| Linux | Vulkan. | idem |
| macOS, iOS | Metal. | idem |
| Android | Vulkan, si l'appareil a les fonctions que SDL exige (`independentBlend`, `imageCubeArray`, `sampleRateShading`) ; sinon pas de GPU. | `src/gpu/vulkan/SDL_gpu_vulkan.c`, vérification des fonctions demandées |
| WebAssembly | **Pas de SDL GPU.** | aucune API compilée pour Emscripten |
| Mêler 2D et 3D | **Oui, sans second renderer** : `SDL_CreateGPURenderer(device, window)` crée le `SDL_Renderer` sur un `SDL_GPUDevice` qu'on garde, et une `SDL_Texture` peut envelopper une `SDL_GPUTexture` à soi (`SDL_PROP_TEXTURE_CREATE_GPU_TEXTURE_POINTER`). La 3D se peint donc dans une texture que le rendu 2D pose ensuite comme n'importe quelle image. | `include/SDL3/SDL_render.h` (« available since SDL 3.4.0 ») ; `src/render/gpu/SDL_render_gpu.c` |
| Formats de shaders | SPIR-V (Vulkan), DXBC SM 5.1 ou DXIL SM 6.0 (Direct3D 12), MSL ou metallib (Metal). Un appareil Direct3D 12 **accepte toujours le DXBC** ; le DXIL dépend du pilote. | `SDL_gpu.h` (`SDL_GPU_SHADERFORMAT_*`) ; `SDL_gpu_d3d12.c` (`shaderFormats = SDL_GPU_SHADERFORMAT_DXBC`, puis DXIL si possible) |
| Comment SDL fait les siens | Source HLSL, compilée d'avance par `shadercross` en SPIR-V, DXIL et MSL, **versionnée sous forme d'en-têtes C**. | `src/render/gpu/shaders/build-shaders.sh` |
| Outils à disposition | `dxc.exe` et `fxc.exe` du SDK Windows 10.0.26100 ; le `dxc` du SDK n'a **pas** de sortie SPIR-V ni le `dxil.dll` qui signe le DXIL. `glslc` (shaderc) est livré avec le NDK Android de WSL (`~/Android/Sdk/ndk/27.2.12479018/shader-tools/`) et compile le HLSL en SPIR-V. `spirv-cross` (paquet Ubuntu, déballé sans `sudo` par `apt-get download` + `dpkg -x`) traduit le SPIR-V en MSL. | essais du 21 décembre 2026 |
| Sans fenêtre, sans GPU | SDL GPU demande un vrai pilote graphique. La CI (machines virtuelles sans GPU) et le pilote vidéo `dummy` de `--headless` n'en ont pas de fiable. | — |

## Décision

### 1. La 3D passe par la même interface `Renderer`

`app::Renderer` gagne trois appels, sans défaut gênant pour les renderers existants (ils les ignorent) :

- `draw_mesh(const MeshCommand&)` : une forme de base (boîte, sphère, cylindre, cône, rampe), sa matrice de placement dans le monde, sa couleur, sa lueur propre (une couleur émise, qui ne dépend d'aucune lumière) et si elle est éclairée ;
- `set_view3d(const View3D&)` : l'œil, le point visé, le champ de vision, les plans proche et lointain (ou une vue orthographique) ;
- `set_scene3d(const Scene3D&)` : le ciel (un dégradé du zénith à l'horizon), le soleil (direction, couleur), l'ambiance (une couleur venue du ciel, une autre du sol), le brouillard (couleur, distance de début et de fin) et jusqu'à 8 lumières ponctuelles.

`NullRenderer` les ignore ; `RecordingRenderer` les garde, pour que les tests vérifient ce que le jeu demande sans écran (comme pour la 2D). La logique de jeu n'appelle jamais le renderer : seuls les modules de dessin le font.

**Ordre de composition** : à la fin d'une image, la 3D est peinte d'abord, dans une texture de la taille de la vue. Cette texture devient le fond du monde 2D : les dessins 2D du monde passent par-dessus, puis les effets d'écran de `postfx` (halo, vignettage, grain, étalonnage s'appliquent donc aussi à la 3D), puis l'interface. **Un HUD, un menu, un inventaire d'un jeu 3D sont les modules 2D existants**, sans rien changer.

### 2. Deux façons de peindre la 3D : SDL GPU, et un repli partout

- **SDL GPU** (Direct3D 12, Vulkan, Metal) : vrai tampon de profondeur, anticrénelage multiéchantillon (4×) quand le GPU l'offre, éclairage et brouillard par pixel.
- **Le repli** : les mêmes formes projetées par le processeur et dessinées par `SDL_RenderGeometry` (l'option A), triées de la plus lointaine à la plus proche, éclairées et embrumées par sommet. Moins beau (pas de tampon de profondeur : deux formes qui s'interpénètrent peuvent se chevaucher mal), mais **il marche partout** où `SDL_Renderer` marche : WebAssembly, rendu logiciel, Android sans Vulkan, CI, `--headless`.

Le choix se fait à l'ouverture d'un jeu :

- **un jeu 2D ne change pas** : le backend garde le pilote de `SDL_Renderer` qu'il a aujourd'hui (Direct3D 11 sous Windows, voir l'ADR 0015) ;
- un jeu qui liste un module de dessin 3D (`mesh3d`) demande la 3D (`Backend::use_3d`). Le backend recrée alors son `SDL_Renderer` sur un `SDL_GPUDevice` (`SDL_CreateGPURenderer`). S'il n'y arrive pas, il revient au pilote habituel et peint la 3D par le repli. Le lanceur repasse en 2D en revenant ;
- `--headless` et `--software` prennent **toujours le repli** : les captures sans tête sont les mêmes sur toutes les machines, CI comprise ;
- les captures (`--screenshot`) marchent avec les deux, puisque la 3D finit dans l'image du renderer 2D.

### 3. Les shaders : une source HLSL, compilée d'avance et versionnée

Comme SDL pour ses propres shaders :

- la source est en HLSL, dans `platform/sdl/shaders/*.hlsl` ;
- `platform/sdl/shaders/build_shaders.sh` (à lancer dans WSL) la compile en **SPIR-V** (`glslc` du NDK), en **MSL** (`spirv-cross`, depuis le SPIR-V) et en **DXBC SM 5.1** (`fxc.exe` du SDK Windows, appelé depuis WSL) ;
- le résultat est **versionné** sous forme d'en-têtes C (`platform/sdl/shaders/gen/*.h`) : compiler le moteur ne demande aucun outil de shader, sur aucune plateforme (CI, export, NDK, Emscripten).

Le DXBC plutôt que le DXIL : tout appareil Direct3D 12 l'accepte, et `fxc` le produit sans signature. Le MSL n'a pas pu être essayé (pas de Mac) : la CI iOS le compile seulement dans le binaire ; un défaut sur Metal ferait revenir au repli, sans planter.

### 4. Les maths, dans le cœur

`include/ge/core/math3d.hpp`, en-tête seul, sans dépendance, testé : `Vec3`, `Quat` (quaternion unitaire), `Mat4` (colonnes, `std::array<float, 16>`), avec ce qu'il faut pour placer, tourner, regarder (`look_at`) et projeter (`perspective`, `orthographic`, profondeur de 0 à 1 comme les trois API de SDL GPU).

Conventions, fixées une fois pour toutes :

- repère **direct, Y vers le haut** ; une unité vaut ce que le jeu veut (Roulis : un mètre) ;
- les angles des composants sont en **degrés** ; `yaw` tourne autour de Y (de X vers −Z, sens direct vu d'en haut), `pitch` autour de X, `roll` autour de Z, appliqués dans l'ordre roll, pitch, yaw ;
- le plan d'un jeu 2D est le **sol** : (x, y) en 2D donne (x, hauteur, y) en 3D. Le y de la 2D descend à l'écran ; vu d'une caméra placée côté +Z qui regarde vers −Z, la carte apparaît dans le même sens qu'en 2D. Une rotation 2D de `angle` degrés (sens horaire à l'écran) est un `yaw` de −`angle`.

### 5. Des composants 3D distincts des composants 2D, dans des modules génériques

| Module | Composants | Rôle |
| --- | --- | --- |
| `transform3d` | `Position`, `Velocity`, `Rotation` (yaw, pitch, roll), `Orientation` (quaternion, pour ce qui tourne librement : une bille qui roule), `Scale` (par axe), `OnPlane` (un objet caché garde `transform2d.Hidden`) | où est une entité en 3D ; dessin fluide entre deux ticks (comme `transform2d`) ; **le pont 2.5D** (§6) |
| `mesh3d` | `Box`, `Sphere`, `Cylinder`, `Cone`, `Ramp`, `Material` | les formes de base, générées par le code, avec leur matière (couleur, lueur, éclairée ou non) |
| `camera3d` | `Camera`, `Orbit`, `Target`, `LookAt`, `Pointer` | la vue : suivre une cible, tourner autour par des actions (souris, stick, touches), une vue en plongée fixe ; la caméra est une entité qui a une `transform3d.Position` |
| `light3d` | `Sky`, `Sun`, `Fog`, `PointLight` | le ciel, le soleil et l'ambiance, le brouillard, des lumières ponctuelles (la bille de lumière éclaire ce qui l'entoure) |
| `rigid3d` (étape D4) | `Body` (gravité, freinage), `Push`, `Roll` | gravité et freinage de tout corps ; poussée par deux actions dans le repère d'une entité nommée (la caméra), le long du sol, moindre en l'air, vitesse bornée ; `Roll`, à part, fait tourner ce qui roule sans glisser |
| `collision3d` (étape D4) | `Sphere`, `Capsule` (debout), `Box` (orientée), `Solid` (rebond, frottement), `Contacts`, `Sensor` | un corps qui bouge (une sphère : une bille, un rocher ; une capsule debout : un personnage) contre des solides immobiles ou mobiles (un sol incliné est une boîte tournée), rebond et frottement, sol au-delà d'une pente réglable, déterministe, en `FixedUpdate` ; des zones qui comptent les entrées, ajoutent à un champ, lèvent une action et peuvent disparaître (ramasser, une arrivée, un point de sauvegarde) |

`collision3d.Sensor` n'est pas un doublon de `pickup` : `pickup` vit en 2D et verse sa valeur dans une `reserve.Reserve` (une ressource du jeu), alors qu'un `Sensor` peut ajouter sa valeur à un champ **de l'entité qui entre** (la vie de qui marche dans la lave, le score de qui touche une pièce), ce que `rules.OnAction` ne sait pas faire : il vise une entité nommée d'avance. Il porte ses effets comme `bounds2d` et `bounce2d` en 2D.

Les noms de module disent la dimension, comme `transform2d`, `camera2d`, `light2d` : un jeu 2D ne voit rien de neuf, un système déclare dans `module.json` les composants qu'il lit, 2D ou 3D. Les formes sont des composants séparés (comme `debug_draw.Square`, `Rect`, `Circle`) : le JSON se lit seul, sans numéro de forme à retenir.

Les champs restent scalaires (§2 de `CLAUDE.md`) : un quaternion est quatre `f32`, une couleur trois entiers de 0 à 255.

### 6. La 2.5D : dessiner en 3D une entité qui n'a qu'une position 2D

**`transform3d.OnPlane`** : une entité qui a une `transform2d.Position` et ce composant reçoit chaque image une `transform3d.Position` (ajoutée si elle n'en a pas) :

- x et y de la 2D (multipliés par `scale`) deviennent x et z de la 3D, `height` devient y ;
- la `transform2d.Rotation`, si elle existe et que `turn` est vrai, devient le `yaw` de sa `transform3d.Rotation` (plus `yaw`, un décalage fixe : un modèle qui regarde ailleurs que vers +X) ;
- la position lue est **celle que la 2D dessine** (entre deux ticks, `transform2d/drawn.hpp`) : la 2.5D est aussi fluide que la 2D ;
- c'est de la présentation : la simulation reste celle du jeu 2D, son empreinte ne change pas.

Tout ce qui lit une position 3D marche alors sur cette entité : `mesh3d` la dessine, `camera3d` peut la suivre, `light3d` y pose une lumière. Un jeu 2.5D garde ses modules 2D (`grid2d`, `path2d`, `waves`, `autofire`…) et ajoute `transform3d`, `mesh3d`, `camera3d` (en plongée : `Orbit` de pitch fixe, sans action) et `light3d`. Son HUD reste en `sprite2d`/`text2d`/`ui`.

Le pont est dans `transform3d` plutôt que dans `mesh3d` pour que la caméra et les lumières en profitent aussi ; `transform3d` dépend donc de `transform2d`.

### 7. Ce qui n'est pas dans cet ADR

- **Les ombres portées** (carte d'ombres) : plus tard, sous SDL GPU seulement. Roulis s'en passe : la bille est elle-même la lumière, et le brouillard et la lumière rasante donnent les silhouettes.
- **Les modèles importés** (glTF) et les textures sur les formes : un autre ADR, quand un jeu en aura besoin.
- **Les sons 3D**, la physique de corps quelconques (boîte contre boîte, empilements) : quand un jeu le demandera.

## Plateformes

| Plateforme | 3D | Comment |
| --- | --- | --- |
| Windows | SDL GPU (Direct3D 12, sinon Vulkan) | DXBC (ou SPIR-V) versionnés |
| Linux | SDL GPU (Vulkan) | SPIR-V |
| macOS, iOS | SDL GPU (Metal) | MSL (non essayé, faute de Mac) |
| Android | SDL GPU (Vulkan) si l'appareil a les fonctions requises, sinon le repli | SPIR-V |
| WebAssembly | **le repli** (`SDL_RenderGeometry`) | rien à compiler |
| `--headless`, `--software`, CI | **le repli**, toujours | captures identiques partout |

## Tests

- Les scénarios des jeux 3D tournent sans fenêtre, comme tous les autres : la simulation ne dépend pas du dessin.
- `RecordingRenderer` vérifie ce qui est demandé (formes, matrices, vue, ciel, lumières).
- Les maths, chaque module, et la physique ont leurs tests unitaires ; la physique a aussi des scénarios (rouler, tomber, revenir au point de sauvegarde).
- Le repli se vérifie par des captures de pixels sans tête (un cube éclairé est bien là, de la bonne couleur), partout, CI comprise.
- Le chemin SDL GPU se vérifie en local, avec une fenêtre et une capture (`geplay --screenshot`), sur le PC de Martin.

## Étapes

Une PR vers `dev` par étape, chacune vérifiée en local (`check.sh` avant chaque push de C++).

| Étape | Contenu | Sortie vérifiable |
| --- | --- | --- |
| D0 | cet ADR | — |
| D1 | `math3d.hpp` ; `transform3d`, `mesh3d`, `camera3d`, `light3d` ; l'interface `Renderer` | tests unitaires ; `RecordingRenderer` |
| D2 | le backend : repli `SDL_RenderGeometry`, puis SDL GPU et ses shaders | un cube éclairé, capturé sans tête (repli) et en fenêtre (GPU) |
| D3 | **PR du socle** (D0 à D2) | la session Bastion repart de sa branche |
| D4 | `rigid3d` et `collision3d` | tests et scénarios : rouler, une pente, tomber |
| D5 | `games/roulis` : trois niveaux, scénarios, `docs/GAME_ROULIS.md`, `docs/GAMES.md`, le lanceur | `gerun --test` vert ; capture d'écran |

## Conséquences et risques

- **Un jeu 2D ne change pas** : ni son pilote, ni ses images, ni ses modules. La seule nouveauté qu'il voit est un appel de plus, ignoré, dans l'interface `Renderer`.
- **Recréer le `SDL_Renderer`** quand un jeu 3D s'ouvre détruit ses textures : c'est fait juste après `reset_assets`, avant le chargement des atlas du jeu, et un renderer déjà détruit ne libère plus les siennes.
- **Deux chemins de dessin à tenir** : le repli est volontairement simple (pas de profondeur, éclairage par sommet) ; il doit rester lisible, pas identique.
- **Metal non essayé** : risque accepté, le repli couvre un échec.
- **Le pilote « gpu » de `SDL_Renderer` sur Direct3D 12 reste calé sur l'écran** (mesure de l'ADR 0015) : sans effet sur un jeu à 60 images/s.
