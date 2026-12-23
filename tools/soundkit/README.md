# soundkit

Des sons générés par script : ambiances (mer, vent, pluie, feu, insectes, oiseaux) et gestes (pas, outils, objets pris et posés, pêche). Python 3 et numpy seulement. Chaque son est mesuré, mis à son niveau et écrit en `.wav` quatre fois plus léger que la normale.

L'outil ne connaît aucun jeu : un jeu garde la liste de ses sons et leurs niveaux dans son propre `tools/`. Exemple : [games/ilot/tools/make_sounds.py](../../games/ilot/tools/make_sounds.py).

Pour des menus ou des sons simples sans numpy, `tools/gamekit/sounds.py` suffit.

## Une banque

```python
from soundkit import Bank, boats, crafts, gestures, nature

bank = Bank("games/mon_jeu/sounds", seed=7)
bank.loop("surf", nature.surf, loud=-27, waves=4)             # une boucle, niveau moyen en LUFS
bank.loop("fire", nature.fire, loud=-30, flat=True)           # sur un canal : elle vient d'un point du monde
bank.takes("step_sand", gestures.step_sand, 5, loud=-32)      # step_sand_1 à step_sand_5
bank.takes("oar_pull", boats.oar_pull, 4, loud=-28)           # rames, coque, toile : boats
bank.takes("dig", crafts.dig, 4, loud=-25)                    # pierre, terre, argile, filet, chèvres : crafts
bank.write()
bank.report()
```

- **La même graine donne les mêmes fichiers.** Chaque son a son propre hasard, tiré de la graine et de son nom : en ajouter un ne change pas les autres.
- **Une boucle ne claque pas** : le bruit est fabriqué en rond, sa fin rejoint son début.
- **Le niveau** (`loud`) est une loudness BS.1770 : la moyenne pour une boucle, les 0,4 seconde les plus fortes pour un coup. Les niveaux de la banque sont le mélange du jeu : à volume 1, tout est à sa place.
- **`flat=True`** pour ce que `sound3d.Source` place en un point. Une ambiance qui entoure le joueur reste en stéréo.

## Le rapport

`bank.report()` écrit une ligne par son :

| Colonne | Sens | À viser |
| --- | --- | --- |
| `LUFS`, `peak` | niveau, plus haute crête (dB) | la crête reste sous `highest` (-5) |
| `Hz` | centre du spectre | au-dessus de 250 environ, sinon un ordinateur portable ne le fait pas entendre |
| `added` | bruit ajouté par la compression, en dB sous le son | 20 ou plus ; 12 suffit à un son qui est lui-même un souffle. 99 : écrit sans compression |
| `over` | de combien les crêtes ont été arrondies (dB) | moins de 6 |
| `seam` | saut au raccord de la boucle, comparé aux plus grands sauts du son | 1 ou moins |
| `moves` | écart entre les secondes calmes et fortes (dB) | de la vie pour des vagues, peu pour une pluie |

Ces mesures repèrent un son sourd, trop fort ou qui claque. Elles ne disent pas s'il est beau : il faut l'écouter.

## Écouter

`listen.write(...)` fait une page HTML autonome qui joue les fichiers mêmes du jeu, seuls ou en scènes, et écrit chaque scène mélangée en `.wav`. On y coche ce qui est à refaire.

```bash
python3 games/ilot/tools/make_sounds.py                            # tous les sons (environ une minute)
python3 games/ilot/tools/make_sounds.py axe step_                  # seulement ceux dont le nom commence ainsi
python3 games/ilot/tools/make_sounds.py --listen build/demos/sons  # la page d'écoute
python3 -m unittest discover -s tools/soundkit/tests
```

Sous Windows, numpy n'est que dans WSL : lancer ces commandes dans WSL.

## Le format

Les fichiers sont en IMA ADPCM (4 bits par échantillon, 32 kHz), que SDL décode au chargement : le moteur les lit comme tout `.wav`. Un navigateur ou un lecteur ancien peut les refuser ; la page d'écoute les décode elle-même.
