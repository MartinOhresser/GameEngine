# ADR 0020 : des modèles 3D générés par script

Statut : accepté (21 décembre 2026, demandé par la feuille de route d'Îlot, `docs/ilot/ROADMAP.md`, § « Les modèles, sans artiste »).

## Contexte

Un jeu 3D beau demande des centaines de modèles : arbres, rochers, maisons qui évoluent, bateaux, outils tenus en main, habitants. Le projet n'a pas d'artiste. Les images de `lueur` sont déjà dessinées par des scripts Python (`make_assets.py`, `tools/artkit`) ; Îlot fait le même pari pour la 3D, dans un **low poly stylisé et chaleureux** (GDD d'Îlot, § 11) : des formes simples, des facettes nettes, des matériaux riches, et une lumière soignée qui fait le reste. Les images de concept d'Îlot (`docs/ilot/img/`) fixent le niveau à atteindre au moins.

Le moteur chargera des fichiers glTF 2.0 (le module `model3d` et l'ADR des modèles et matériaux, écrits par la session de rendu). Il faut donc un outil qui **écrit du glTF**, reproductible, testé, sans dépendance lourde, et des règles pour que les kits de chaque jeu restent propres.

## Décision

### 1. Un outil générique en Python et numpy : `tools/modelkit/`

- Python 3 et numpy seulement (déjà dans WSL, comme pour les images des jeux). Pas de Blender ni de bibliothèque glTF : le format binaire est simple, et l'écrire soi-même garde des fichiers identiques d'une machine à l'autre.
- L'outil **ne connaît aucun jeu**. Les kits d'un jeu vivent dans `games/<jeu>/tools/models/` et écrivent dans `games/<jeu>/models/`. Les `.glb` produits sont versionnés, comme les images des autres jeux, et se régénèrent à l'identique.

| Fichier | Rôle |
| --- | --- |
| `geometry.py` | `Mesh` : sommets, faces polygonales tournées vers l'extérieur, un facteur de couleur par face ; transformations, peinture, facettes ombrées (`shaded`), soudure, volume, arêtes ouvertes |
| `pieces.py` | les pièces paramétrées (ci-dessous) |
| `transform.py`, `noise.py` | matrices 4 × 4 et quaternions ; hasard à graine, bruit de valeur 3D, variation de teinte |
| `model.py` | `Material`, `Node` (hiérarchie, pièces par matériau, points d'accroche), `Model` |
| `gltf.py` | l'écriture `.glb` (et sa relecture, `Glb`) |
| `validate.py` | le contrôle du contrat (`check`) |
| `kit.py` | `Kit` : modèles, variantes, niveaux de détail, manifeste, `--check` |
| `preview/` | l'aperçu three.js et sa planche de contact (§ 6) |
| `examples/demo_kit.py` | un petit kit d'exemple (caisse, tonneau, rocher, arbre, hutte) |

### 2. Les pièces

Toutes en mètres, Y en haut, posées sur y = 0 et centrées en x et z, sauf mention contraire. Les pièces fermées ont toutes leurs faces tournées vers l'extérieur et chaque arête partagée par deux faces (vérifié par les tests).

| Pièce | Ce qu'elle fait |
| --- | --- |
| `hull` | l'enveloppe convexe de quelques points : la base des formes taillées (faces coplanaires fusionnées) |
| `box(bevel=)` | boîte, biseautée (arêtes et coins chanfreinés) |
| `plank`, `beam` | planche irrégulière ; poutre ou poteau d'un point à un autre (carrée, ou ronde à facettes) |
| `cylinder`, `cone`, `lathe` | cylindre à facettes, tronc de cône, cône ; un profil tourné (tonneau, phare, pot, lanterne) |
| `loft`, `sweep`, `curve`, `torus` | anneaux reliés ; tube le long d'un chemin sans torsion, rayon variable jusqu'à une pointe (tronc, branche, corde, membrure) ; courbe lisse ; anneau ou arc |
| `extrude`, `section` | prisme d'un contour quelconque ; profil tiré le long de x (pignon, moulure) |
| `gable_roof`, `hip_roof`, `shed_roof` | toit à deux pans, à quatre pans (ou pyramide), à un pan |
| `rock` | rocher : enveloppe de points au hasard sur un ellipsoïde, base coupée à plat |
| `blob`, `icosphere` | boule bosselée par le bruit (feuillage, buisson) |
| `sheet`, `sail` | feuille ouverte déformable ; voile gonflée, déchirée si besoin |
| `frond`, `blade` | palme (folioles en V le long d'une nervure qui retombe) ; feuille étroite (herbe, roseau) |
| `strake`, `thatch`, `rope` | bordé d'une coque planche par planche (à clins, bouts éclatés) ; pan de toit en bottes de chaume ; cordage qui pend |
| `branches` | tronc et branches **par règles** (enfants, écart, rapport de longueur), avec les bouts où poser le feuillage |

Un modèle s'assemble en ajoutant des pièces, transformées, dans un matériau : `model.add(piece, material, T.translate(...), T.rotate_y(...))`. Les facettes ombrées (`shaded`) donnent à chaque face une teinte un peu différente, comme une sculpture taillée.

### 3. Le contrat glTF (commun avec le chargeur du moteur)

- `.glb`, glTF 2.0, **Y vers le haut, 1 unité = 1 mètre, l'origine au centre de la base de l'objet**.
- Triangles indexés (`mode` 4 ; indices `unsigned short`, ou `unsigned int` au-delà de 65 535 sommets).
- `POSITION` (avec `min` et `max`) et `NORMAL` obligatoires, en flottants. Normales **plates** par défaut : chaque face a ses propres sommets. Une pièce peut demander un lissage (`with_smooth`).
- `COLOR_0` facultatif, en flottants RVB, dans [0, 1] : il **multiplie** la couleur de base. `TEXCOORD_0` facultatif (projection plane par face, pour des textures de détail).
- Une maille glTF par nœud, une primitive par matériau.
- Matériaux `pbrMetallicRoughness` (facteurs ; textures facultatives), `emissiveFactor` facultatif, `KHR_materials_emissive_strength` et `KHR_materials_diffuse_transmission` permis (seules extensions utilisées, jamais requises ; la seconde laisse passer une part du soleil à travers une matière fine ou un feuillage), `alphaMode` `OPAQUE` ou `MASK`, `doubleSided` permis. Les couleurs sont données en sRGB dans les kits et écrites en linéaire, comme le veut glTF.
- `extras.tint` sur un matériau : le moteur peut le recolorer pour varier les copies (feuillages, vêtements, toits).
- Une hiérarchie de nœuds est permise (`translation`, `rotation`, `scale`) : une partie qui bouge seule a son nœud (les ailes d'un moulin, une porte).
- Un objet à plusieurs **états** porte un nœud par état (`allume` et `eteint` d'un feu) : le jeu en montre un. Une partie qu'on peut retirer a aussi son nœud (les poissons d'un séchoir, le couvercle d'un coffre, la main qui tient un outil vu en première personne).
- Un nœud vide nommé **`socket_<nom>`** est un point d'accroche (`socket_grip` pour la main qui tient un outil, `socket_lanterne`, `socket_drapeau`…). Un accroche a aussi une **orientation** : pour tenir un objet, son `socket_grip` se pose sur l'accroche de la main, axes compris (`monde(objet) = monde(main) · inverse(grip)`) ; `+y` suit le manche, `+z` regarde le côté qui travaille (le tranchant, la ligne).
- Des **animations** de nœuds sont permises (voir plus bas) ; pas de `skins` ni de caméras.
- Les positions sont arrondies au dixième de millimètre : les fichiers sont identiques sur toutes les machines.

#### Les personnages : des membres rigides, sans squelette à déformer

Un personnage est une **hiérarchie de nœuds, un par os**, chacun avec sa maille rigide ; les animations glTF (`animations`) tournent et déplacent ces nœuds. **Pas de `skins`, de `JOINTS_0` ni de `WEIGHTS_0`** : le style à facettes n'a pas besoin de déformation (les articulations se cachent sous des boules et des manches), et le moteur n'a rien de plus à savoir que des transformations qui changent avec le temps.

- Ce que le moteur doit lire : `animations[].channels` sur `translation` et `rotation` (quaternions unitaires), interpolation `LINEAR` (ou `STEP`), clés croissantes à partir de 0. Entre deux clés : interpolation linéaire des positions, `slerp` (ou `nlerp`) des rotations ; les clés successives d'une rotation sont dans le même hémisphère. Un nœud sans canal garde sa transformation du fichier.
- `animations[].extras` : `loop` (booléen ; faux : on reste sur la dernière pose) et, selon l'animation, `speed` (m/s au sol pour laquelle le pas est réglé : jouer à `vitesse / speed`) ou `hit` (seconde de l'impact). Le manifeste recopie `name`, `duration` et ces champs dans chaque variante (`animations`).
- Passer d'une animation à une autre : un fondu de 0,15 à 0,25 s entre les deux poses, nœud par nœud.
- La position au sol appartient au jeu : les animations ne déplacent que les hanches (hauteur), jamais la racine.

`validate.check` vérifie tout cela (et des normales de longueur 1, d'accord avec le sens des triangles, des indices dans les bornes, des vues alignées sur 4 octets), plus la base à y = 0 et l'origine dans l'emprise de l'objet. `python3 -m modelkit info fichier.glb` (avec `tools/` dans `PYTHONPATH`) l'affiche pour un fichier.

### 4. Kits, variantes et niveaux de détail

```python
kit = Kit("mon-jeu", "games/mon_jeu/models")

@kit.model("rocher", variants=3, lods=2, tags=("plage",))
def rocher(v):                      # v.gen (hasard à graine), v.letter, v.lod, v.sides(8), v.detail(2, 1, 0)
    return Model("rocher").add(pieces.rock((1.2, 0.7, 1.0), v.gen, points=v.detail(24, 12)), PIERRE)

kit.main()                          # --out, --only, --check
```

Une animation s'écrit avec `model.clip(nom, loop, **extras)`, puis `.rotate(nœud, temps, matrices)` et `.move(nœud, temps, positions)`.

- **Variantes** : la même fonction avec une autre graine (formes, teintes). Fichiers `<nom>.glb` pour une seule variante, `<nom>_a.glb`, `<nom>_b.glb`… sinon.
- **Niveaux de détail** : la fonction reçoit `v.lod` et réduit elle-même les facettes (`v.sides`, `v.detail`) avec **les mêmes tirages au hasard** : la silhouette reste la même. Fichiers `<nom>[_x].lod1.glb`, `.lod2.glb`.
- **Manifeste** `models.json`, écrit à côté : pour chaque modèle, sa description, ses étiquettes, et pour chaque variante ses fichiers, leurs triangles, ses bornes et ses points d'accroche. L'aperçu le lit ; le jeu et le moteur peuvent s'en servir (emprises, budgets).
- `--check` compare sans écrire : fichiers manquants, périmés ou en trop.

Budgets indicatifs (à ajuster quand le moteur mesurera ; chaque kit fixe les siens dans ses tests) : petit objet quelques centaines de triangles, outil vu de près avec la main quelques milliers, personnage animé < 6 000, arbre < 2 500, maison de village < 10 000, grand bâtiment de ville vu de près < 17 000, monument < 28 000, pièce maîtresse unique (une grande épave, un palais) < 45 000 ; un niveau de détail divise par deux environ.

### 5. Les contrôles

- `python3 -m unittest discover tools/modelkit/tests` : pièces fermées et tournées vers l'extérieur, transformations, aller-retour glTF conforme, fichiers identiques d'une fois à l'autre, kits et `--check`. Ces tests tournent dans `scripts/check.sh` quand numpy est là ; pas en CI (rien qui ne puisse se vérifier en local).
- Chaque kit valide chacun de ses fichiers en l'écrivant ; un kit de jeu ajoute ses propres tests (budgets, points d'accroche attendus).

### 6. L'aperçu

- **Sans attendre le moteur** : `tools/modelkit/preview/` est une page three.js qui charge les `.glb` d'un manifeste sous la lumière des images de concept (ciel, soleil bas, ombres douces, halo, rendu filmique) et compose une **planche de contact** ; `serve.py` l'enregistre en PNG puis en JPEG. Préréglages : `planche` (lisible), `aube` et `soir` (les lumières des concepts). Deux vues de près : `view=oeil` (un promeneur à `dist` mètres, les yeux à 1,7 m) et `view=fps` (l'objet tenu devant l'œil par `socket_grip`) ; on juge un modèle à la distance à laquelle le joueur le verra. `anim=marche,course&frames=8` pose un modèle à des instants de ses animations (une case par instant), `attach=main_droite:outil.glb` lui met un objet en main.
- **Par le moteur**, ensuite : quand le module `model3d` sera là, un aperçu sous la lumière du jeu (`geplay --model <fichier>`) et une capture sans fenêtre pour les scénarios.

## Conséquences

- Un jeu peut avoir des centaines de modèles sans artiste, régénérés en quelques secondes, avec un style cohérent parce qu'ils partagent les mêmes pièces.
- Le low poly à facettes est un choix assumé : des normales plates, des couleurs unies variées par face, des textures de détail plus tard. Des modèles faits main ou achetés restent possibles : le chargeur accepte tout glTF du contrat.
- Les `.glb` sont versionnés : un changement de pièce peut changer beaucoup de fichiers d'un coup ; le diff se relit sur la planche de contact plutôt que sur les octets.

## Alternatives écartées

- **Des squelettes avec peau (`skins`)** pour les personnages : du code de plus dans le chargeur et le renderer (matrices d'os par instance, attributs de sommets, shader à part) pour des déformations que ce style ne montre pas. À rouvrir si un jeu a besoin de chair qui se plie.
- **Blender en script** : lourd à installer partout, lent à lancer, et ses sorties changent d'une version à l'autre.
- **Une bibliothèque glTF Python** (`pygltflib`, `trimesh`) : une dépendance de plus pour un format qu'une centaine de lignes écrivent et relisent.
- **Exporter les scènes three.js des concepts** : leur géométrie est taillée pour une image, pas pour des objets séparés, posés à l'origine, avec variantes et niveaux de détail.
