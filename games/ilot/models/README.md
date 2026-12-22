# Les modèles d'Îlot

Des fichiers glTF 2.0 binaires (`.glb`) **générés** par `games/ilot/tools/models/make_models.py` avec `tools/modelkit` ([ADR 0020](../../../docs/adr/0020-modeles-generes.md)) : ne pas les modifier à la main.

- `models.json` : le manifeste (modèles, variantes, niveaux de détail, triangles, bornes, points d'accroche, étiquettes dont l'âge).
- `<nom>.glb`, `<nom>_a.glb`… (variantes), `<nom>.lod1.glb`… (niveaux de détail).
- `planches/` : les planches de contact, rendues par l'aperçu de `tools/modelkit/preview`.

Conventions : Y en haut, mètres, origine au centre de la base, l'avant vers +z (les bateaux et les poissons ont leur proue ou leur tête vers +z, les bâtiments leur porte).

## Nœuds que le jeu montre, cache ou bouge

| Nœud | Modèles | Usage |
| --- | --- | --- |
| `allume` (avec `flammes` dedans) / `eteint` | `feu_de_camp`, `grand_feu` | les deux états du feu : montrer l'un |
| `lumieres`, `lumiere` | maisons, phare, caravelle | à montrer la nuit |
| `braises` | `forge` | forge allumée |
| `outil`, `main` | `canne_peche_vue`, `hachette_pierre_vue` | l'outil et la main droite du joueur, en vue FPS ; les mêmes sans la main : `canne_peche`, `hachette_pierre` |
| `couvercle` | `coffre` | s'ouvre autour de son axe x (charnière à l'arrière) |
| `poissons` | `sechoir_poisson` | cacher quand le séchoir est vide |
| `aile_g`, `aile_d` | `mouette_vol` | battre autour de l'axe z, à l'épaule |
| `pince_g`, `pince_d`, `pattes_g`, `pattes_d` | `crabe` | marche |
| `ailes` | `moulin` | tourne autour de son axe z |

```bash
python3 games/ilot/tools/models/make_models.py            # dans WSL (numpy)
python3 games/ilot/tools/models/make_models.py --check
python3 -m unittest discover games/ilot/tools/models/tests
```
