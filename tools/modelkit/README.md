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

## La marche

`gait.py` sert aux animations qui avancent : `foot_path` donne la place d'un pied (posé, puis ramené en avant), `reach` les angles d'une jambe à deux os qui l'atteint, et `slide` mesure sur un `.glb` de combien les pieds posés glissent quand le clip est joué à la `speed` qu'il annonce.

## L'aperçu

Une page three.js charge les modèles d'un manifeste sous la lumière des images de concept d'Îlot (ciel, soleil bas, ombres douces, halo, rendu filmique) et compose une planche de contact. three.js vient de jsDelivr : il faut le réseau.

```bash
python3 tools/modelkit/preview/serve.py 8766     # sert le dépôt ; dans WSL, Pillow écrit aussi le JPEG
```

Puis ouvrir dans un navigateur :

- `http://127.0.0.1:8766/tools/modelkit/preview/index.html?models=build/modelkit-demo/models.json` : la planche ;
- `&anim=marche,course&frames=8` : les modèles posés à des instants de ces animations (`&t=` pour un seul) ; `&attach=main_droite:outil.glb` : un autre modèle tenu par l'accroche, sur son `socket_grip` ;
- `&view=oeil&dist=2` : le modèle vu d'un promeneur à 2 m (yeux à 1,7 m, `eye=`), pour juger de près ; `&view=fps` : tenu devant l'œil par `socket_grip` (`hold=x,y,z`, `tilt=`) ; `&turn=` change le côté regardé, `&hide=nom,nom` retire des nœuds (un état, les lumières) ;
- `&light=aube` ou `&light=soir` : les lumières des concepts (`planche` par défaut) ;
- `&cols=6&cell=400x320`, `&lod=1`, `&only=rocher,arbre`, `&title=...` ;
- `&hero=hutte` : un seul modèle, en grand ;
- `&save=dossier/nom.png` : enregistre l'image (et `nom.jpg` si Pillow est là) dans le dépôt.
