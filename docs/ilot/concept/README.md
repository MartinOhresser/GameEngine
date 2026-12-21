# Images de concept d'Îlot

Des maquettes visuelles, pas du code du moteur. Elles montrent à quoi le jeu pourrait ressembler une fois fini, avec ombres, matériaux, particules, halo et étalonnage des couleurs. La scène est rendue par three.js (importé depuis jsDelivr) dans un navigateur.

- `index.html`, `main.js` : la page, et le rendu image par image.
- `common.js` : le monde commun (ciel, eau, ombres, post-traitement, décor, interface).
- `scene1.js`, `scene2.js`, `scene3.js` : le naufrage, le village, l'empire.
- `serve.py` : un petit serveur qui sert `docs/ilot` et enregistre les captures en PNG dans `docs/ilot/img/`.

Refaire une capture :

```
python docs/ilot/concept/serve.py 8765
# puis ouvrir http://127.0.0.1:8765/concept/index.html?scene=2&save=1   (&hud=0 : sans interface)
```

Les PNG sont ensuite convertis en JPEG (qualité 88) avant d'être versionnés, par exemple avec Pillow :

```
python3 -c "from PIL import Image; import glob; [Image.open(p).convert('RGB').save(p[:-4] + '.jpg', quality=88, optimize=True, progressive=True) for p in glob.glob('docs/ilot/img/*.png')]"
```
