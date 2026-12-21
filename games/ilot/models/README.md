# Les modèles d'Îlot

Des fichiers glTF 2.0 binaires (`.glb`) **générés** par `games/ilot/tools/models/make_models.py` avec `tools/modelkit` ([ADR 0020](../../../docs/adr/0020-modeles-generes.md)) : ne pas les modifier à la main.

- `models.json` : le manifeste (modèles, variantes, niveaux de détail, triangles, bornes, points d'accroche, étiquettes dont l'âge).
- `<nom>.glb`, `<nom>_a.glb`… (variantes), `<nom>.lod1.glb`… (niveaux de détail).
- `planches/` : les planches de contact, rendues par l'aperçu de `tools/modelkit/preview`.

Conventions : Y en haut, mètres, origine au centre de la base, l'avant vers +z (les bateaux et les poissons ont leur proue ou leur tête vers +z, les bâtiments leur porte).

```bash
python3 games/ilot/tools/models/make_models.py            # dans WSL (numpy)
python3 games/ilot/tools/models/make_models.py --check
python3 -m unittest discover games/ilot/tools/models/tests
```
