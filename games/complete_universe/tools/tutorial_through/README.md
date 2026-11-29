# Le scénario `tutorial_through`

Le scénario qui joue tout le tutoriel est généré : ses entrées sont celles de chaque épreuve,
comptées depuis le début de son étape (`generate.py`, `SEGMENTS`), plus « continuer » dès que chaque
démonstration peut être passée (`DEMOS`, lu dans `demo_ready.json` qu'écrit `make_assets.py`, D33). Les débuts des étapes sont mesurés en jouant (`all_starts.json` pour
toutes les étapes, `starts.json` pour les épreuves).

Après un changement du tutoriel (une étape, une durée), depuis WSL, à la racine du dépôt :

```bash
python3 -u games/complete_universe/tools/tutorial_through/calibrate.py
```

`calibrate.py` rejoue le scénario en mode mesure (la phase tous les 5 ticks). À chaque passe, il
trouve la première étape qui ne commence pas où prévu et la décale, avec toutes les suivantes, puis
recommence jusqu'à ce que tout tombe juste ; il écrit ensuite le scénario et le joue. Avec `gerun`
compilé en Release (`build/launcher`, cible `gerun`), une minute suffit ; sinon il prend celui de
`build/dev`, bien plus lent.

Si une épreuve n'aboutit plus (« stuck before »), ses entrées sont à revoir dans `SEGMENTS` :
`build/tutorial_through_probe.log` garde la dernière passe.
