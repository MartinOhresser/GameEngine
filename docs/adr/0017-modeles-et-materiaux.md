# ADR 0017 : des modèles glTF, leurs matériaux, et des milliers de copies

Statut : accepté (jeu « Îlot » validé par Martin le 21 décembre 2026 ; étape T2 de `docs/ilot/ROADMAP.md`).

## Contexte

Le socle 3D (ADR 0016) ne dessine que des formes de base faites par le code : boîte, sphère, cylindre, cône, rampe. Îlot, un city builder en vue à la première personne, a besoin de centaines de modèles (maisons, arbres, rochers, outils, bateaux, habitants) et d'en montrer des milliers à la fois : une forêt, un village, une foule. Ces modèles seront surtout **générés par des scripts Python** (ADR 0020 à venir, session « modèles ») ; d'autres pourront un jour être faits à la main ou achetés. Un format d'échange courant s'impose : **glTF 2.0**, que Blender, les outils Python et tous les moteurs connaissent.

Ce qu'il faut décider :

1. où vit le lecteur de glTF, sans code de plateforme dans les modules ;
2. comment un jeu déclare ses modèles et comment une entité en dessine un ;
3. comment dessiner des milliers de copies sans un appel au GPU par copie ;
4. ce que fait le repli `SDL_RenderGeometry` (WebAssembly, `--headless`, CI) ;
5. le contrat entre ceux qui produisent les modèles et le moteur.

## Décision

### 1. Le contrat glTF

Commun avec la session qui produit les modèles ; le changer demande d'abord l'accord de la session qui coordonne Îlot.

- **`.glb`** (glTF 2.0 binaire, un seul fichier), Y vers le haut, 1 unité = 1 mètre, l'origine au centre de la base de l'objet ;
- triangles indexés (`mode` 4), `POSITION` et `NORMAL` **obligatoires** (normales plates pour le low poly), `TEXCOORD_0` et `COLOR_0` facultatifs (`COLOR_0` multiplie la couleur de base) ;
- matériaux `pbrMetallicRoughness` (facteurs, textures `baseColorTexture` et `metallicRoughnessTexture` facultatives), `normalTexture` et `emissiveFactor` facultatifs, `KHR_materials_emissive_strength` permis, `alphaMode` `OPAQUE` ou `MASK` (feuillages ; `BLEND` est lu comme `MASK`), `doubleSided` permis ;
- `extras.tint` sur un matériau le marque **recolorable** : la teinte d'une copie ne touche que ces matériaux ; un fichier qui n'en marque aucun se teinte en entier ;
- une hiérarchie de nœuds permise : les maillages sont placés là où leurs nœuds les mettent, et la hiérarchie est gardée (noms, parents, transformations) pour ce qui se cache ou bouge ; un nœud nommé `socket_<nom>` est un **point d'accroche** (la main qui tient un outil), gardé avec sa matrice ;
- images PNG ou JPEG **dans** le `.glb` (une `bufferView`), jamais à côté ;
- squelettes, animations, morphes, caméras et lumières : plus tard (vague 2) ; le lecteur les ignore.

Le lecteur refuse, avec une raison, ce qui sort du contrat et qu'il ne saurait pas dessiner juste : un tampon externe, une image à côté du fichier, un accesseur creux (`sparse`), une primitive qui n'est pas en triangles, une extension requise inconnue (par exemple la compression Draco), une primitive sans `NORMAL`.

### 2. Le lecteur est dans le cœur, et il est à nous

`include/ge/game/gltf.hpp` (`game::read_glb`) lit un `.glb` en `app::ModelData` (`include/ge/app/model.hpp`) : sommets (position, normale, coordonnées de texture, couleur), indices, **parties** (les triangles d'un même matériau, contigus), matériaux, images encore codées (PNG, JPEG), points d'accroche, boîte englobante. Ces données ne savent rien d'un écran : `gectl validate` et `gerun` les lisent sans fenêtre, et un jeu qui nomme un modèle illisible est refusé dès la validation, comme une image d'atlas manquante.

**Pourquoi pas cgltf.** cgltf (MIT, un en-tête) a été envisagé. Le contrat est étroit (un `.glb`, des triangles, quatre attributs, un matériau), le moteur a déjà son lecteur JSON (`ge::json`), et le lecteur fait environ 500 lignes testées qui suivent les règles du dépôt (pas d'exception, clang-tidy, portabilité) ; cgltf en fait 7 000, couvre bien plus que ce que le moteur dessine, et aurait demandé un téléchargement et une exception aux contrôles. Si un jour il faut lire des glTF quelconques (squelettes, Draco), la question se reposera.

Le décodage des images reste du côté de la plateforme, avec le `stb_image` qui lit déjà les atlas (le JPEG y est ajouté) : le cœur ne décode aucune image.

### 3. Le manifeste : `models`, un nom par fichier

```json
"models": ["models/fir.glb", "models/house_stone.glb"]
```

Le nom d'un modèle est celui de son fichier sans `.glb` (`fir`), en `lower_snake_case` ; il remplit la liste intégrée `model` du jeu, que vise un champ `"ref": "model"`, comme `atlas` pour les atlas. Pas de fichier de description à côté (contrairement aux atlas, qui doivent dire la taille de leurs cases) : tout est dans le `.glb`. Les modèles partent dans l'export avec le reste du jeu.

`game::load_models` les donne au renderer (`Renderer::load_model`) juste après les atlas ; chaque modèle est lu une fois et partagé (`std::shared_ptr<const ModelData>`) entre le jeu, ses copies et le renderer.

### 4. Le module `model3d`

Un seul composant, `model3d.Model` :

| Champ | Rôle |
| --- | --- |
| `model` | le modèle (un nom de la liste `model`) |
| `scale` | une échelle uniforme, multipliée par `transform3d.Scale` |
| `red`, `green`, `blue` | une teinte qui multiplie tout le modèle (blanc par défaut : le modèle tel quel) |
| `vary` | de 0 à 1 : chaque entité reçoit une variante de teinte un peu plus claire ou sombre, plus chaude ou plus froide, toujours la même pour la même entité ; une forêt d'un seul modèle d'arbre n'a plus l'air clonée |

Il est placé, tourné et caché comme les formes de `mesh3d` (`transform3d.Position`, `Rotation` ou `Orientation`, `Scale`, `transform2d.Hidden`), fluide entre deux ticks. Un jeu qui liste `model3d` (comme `mesh3d`) demande le rendu 3D.

Une variante plus riche (remplacer un matériau par un autre, une palette par âge) viendra avec un besoin réel ; le contrat le permet déjà (un matériau par partie).

### 5. L'interface `Renderer`

Deux appels de plus, ignorés par les renderers sans 3D :

- `load_model(index, model, error)` : le modèle numéro `index` du jeu ;
- `draw_model(ModelCommand)` : une copie, avec sa matrice et sa teinte.

`RecordingRenderer` les garde (`models()`, `model_draws()`) pour les tests sans écran.

### 6. Des milliers de copies en un appel : l'instanciation

Sur SDL GPU, le renderer trie les copies de l'image par modèle et envoie, à chaque image, **un tampon d'instances** : pour chaque copie sa matrice, la matrice de ses normales et sa teinte (128 octets). Puis il dessine chaque partie (chaque matériau) d'un modèle **une seule fois pour toutes ses copies** (`SDL_DrawGPUIndexedPrimitives` avec un nombre d'instances). Deux mille sapins de deux matériaux coûtent deux appels.

Chaque modèle part sur le GPU la première fois qu'il est dessiné : un tampon de sommets, un d'indices, ses textures (avec leurs mipmaps). Les matériaux suivent glTF : couleur de base (facteur × texture × `COLOR_0` × teinte), métal et rugosité (facteurs × texture), émission ; un `MASK` jette les pixels sous le seuil ; un matériau `doubleSided` est dessiné sans élimination des faces arrière, sa normale retournée au dos. L'éclairage du modèle est celui de glTF (GGX, Smith, Schlick) sous le soleil, le ciel, le sol et les lumières ponctuelles de `light3d`, dans les mêmes unités que les formes de base. La `normalTexture` est lue mais pas encore appliquée (avec l'ADR 0018).

**Couleurs.** glTF donne ses couleurs en linéaire ; l'image du moteur est encore en sRGB, comme les couleurs des formes de base (0 à 255). Jusqu'au rendu HDR de l'ADR 0018, le renderer convertit donc les facteurs et l'émission de glTF en sRGB, et lit les textures telles quelles.

### 7. Le repli `SDL_RenderGeometry`

Sur le chemin du processeur (WebAssembly, `--headless`, `--software`, CI, Android sans Vulkan), un modèle est dessiné **comme les formes de base** : ses triangles éclairés aux sommets, triés du plus lointain au plus proche, avec la couleur de chaque matériau (facteur × **couleur moyenne de sa texture** × `COLOR_0` × teinte), sans texture, sans `MASK` (tout le triangle est dessiné), les deux faces des matériaux `doubleSided`. Ce n'est pas instancié : le coût croît avec le nombre de triangles à l'écran. Le repli reste lisible, pas identique : il sert aux captures sans fenêtre, aux tests et au navigateur ; un jeu qui vise le web garde des scènes légères.

### 8. Un modèle tenu en vue : `model3d.InView`

La vue à la première personne montre ce que le joueur tient. `model3d.InView` (`x`, `y`, `z`, `yaw`, `pitch`, `roll`, `fov`) pose le `Model` de l'entité **dans le repère de l'œil** plutôt que dans le monde, et le moteur le dessine à part :

- **la pose suit la vue dessinée** : `model3d.draw` (`PostUpdate`) compose la ressource `app::View3D`, que `camera3d.view` tient à jour en `Update` (y compris entre deux pas de simulation), avec la pose locale ; la commande garde une matrice dans le monde, si bien que l'éclairage, les lampes et le soleil le touchent comme le reste ;
- **sa propre profondeur** : la `ModelCommand` porte `in_view` ; sur le GPU, le monde est dessiné dans la plage de profondeur `[0.005, 1]` de la fenêtre d'affichage et ce qui est tenu dans `[0, 0.005]`, après lui : un outil collé contre un mur ne s'y enfonce jamais, sans effacer la profondeur ni ouvrir une seconde passe ;
- **son propre angle** : `fov` (0 : celui de la caméra) et un plan proche à 1 cm (`View3D::in_view_projection`), pour qu'une caméra large ne l'étire pas et qu'il puisse frôler l'œil ;
- **le repli** peint ses triangles après tous ceux du monde, triés entre eux.

Un seul composant, sans système d'animation : un jeu balance l'outil ou le change en écrivant ses champs (règles, `tween`) ou `Model.model`. Il ne projette pas d'ombre (ADR 0018).

### 9. Les parties qui se montrent et se cachent : `model3d.Switch`

Un modèle porte souvent ce qui ne se voit pas toujours : les fenêtres allumées d'une maison, les flammes d'un feu, un couvercle. Plutôt que deux fichiers, le jeu nomme ces nœuds dans sa liste `model_part` (une liste du manifeste comme les autres) et `model3d.Switch` (`on`, `part`, `part2`, `off`) les montre ou les cache par entité : allumé, `part` et `part2` se voient et `off` non ; éteint, l'inverse.

- à la lecture, chaque morceau d'un modèle (un nœud, un matériau) reçoit un masque des noms de la liste portés par son nœud ou par un de ses parents (64 noms au plus) ; aucune chaîne n'est comparée en jeu ;
- la `ModelCommand` porte le masque caché ; le renderer regroupe les copies par modèle **et** par masque, et dessine d'un seul appel les morceaux visibles d'un même matériau qui se suivent : rien ne change quand rien n'est caché.

## Tests

- `tests/game/test_gltf.cpp` : de petits `.glb` faits par le test (`tests/support/glb_maker.hpp`) : un triangle et son matériau ; une hiérarchie de nœuds (translation, quart de tour), un point d'accroche, des couleurs de sommets, des coordonnées de texture, un matériau `MASK` à deux faces et à émission renforcée ; ce qui est refusé, avec sa raison ; la liste `models` du manifeste et `load_models`.
- `modules/model3d/tests` : placement, rotation, échelle, teinte, entité cachée, variantes stables d'une image à l'autre ; un modèle tenu en vue qui suit l'œil quand il bouge et tourne, une seule fois même avec une `Position`.
- Le chemin GPU se vérifie en local, en fenêtre (Direct3D 12 et Vulkan sur le PC de Martin) ; le repli par une capture sans tête.

## Conséquences

- Un jeu peut montrer n'importe quel objet modélisé ailleurs, et des milliers de copies d'un même objet.
- Le moteur garde un lecteur glTF à lui : à étendre s'il faut un jour plus que le contrat.
- `stb_image` lit aussi le JPEG (textures photographiques).
- Reste pour plus tard : squelettes et animations (`animation3d`), niveaux de détail, élimination hors du champ par tuiles (performance, T10), ombres et image HDR (ADR 0018).
