# modelkit

Des modèles 3D low poly générés par script, écrits en glTF 2.0 binaire (`.glb`). Python 3 et numpy seulement. Les décisions et le contrat glTF sont dans [l'ADR 0020](../../docs/adr/0020-modeles-generes.md).

L'outil ne connaît aucun jeu : un jeu garde ses kits dans `games/<jeu>/tools/models/` et les écrit dans `games/<jeu>/models/`.

## Un modèle

```python
import sys; sys.path.insert(0, "tools")
from modelkit import Material, Model, T, noise, pieces

BOIS = Material("bois", 0x8A6444, roughness=0.8)
CHAUME = Material("chaume", 0xB89654, roughness=0.95)

gen = noise.rng(1)
hutte = Model("hutte")
hutte.add(pieces.cylinder(1.6, 1.8, 12).shaded(gen, 0.08), BOIS)
hutte.add(pieces.cone(2.1, 2.0, 12).shaded(gen, 0.15), CHAUME, T.translate(0, 1.6, 0))
hutte.socket("porte", T.translate(0, 0, 1.7))
hutte.save("hutte.glb")
```

## Un kit

Voir [examples/demo_kit.py](examples/demo_kit.py) : chaque modèle est une fonction qui reçoit sa variante et son niveau de détail.

```bash
python3 tools/modelkit/examples/demo_kit.py                 # écrit build/modelkit-demo/*.glb et models.json
python3 tools/modelkit/examples/demo_kit.py --check         # compare sans écrire
PYTHONPATH=tools python3 -m modelkit info build/modelkit-demo/hutte.glb
python3 -m unittest discover tools/modelkit/tests
```

Sous Windows, numpy n'est que dans WSL : lancer ces commandes dans WSL.
