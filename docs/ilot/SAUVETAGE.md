# Brancher les textes du sauvetage de Maëlle

Les textes sont prêts dans `games/ilot/tools/words_sea.py`. Il reste à les brancher dans `games/ilot`, une fois la barque (`ride3d`, `boat3d`) dans l'histoire. `sauvetage-hud.patch`, à côté de ce fichier, fait la partie écran. Il s'applique sur `games/ilot/tools/hud.py` de la PR 293 (`patch -p1 < docs/ilot/sauvetage-hud.patch`). Il a été essayé avec des actions simulées, jamais avec la vraie barque ; refait ensuite sur le nouveau HUD de la 293, sans être rejoué.

Il faut la PR 301 (objectifs de `words_sea.py` sans la bascule des coches).

## Reste à faire

- `story.py` : les étapes `sign`, `boat`, `sail`, `raft`, `home` à la place de `maelle` et `boat`, chacune avec sa bascule `step_<nom>`.
- `story.py` : les bascules `sign_seen`, `aboard`, `raft_reached`, `maelle_aboard` (allumée par `maelle_boards`) et `landed` (allumée par `maelle_lands`, elle fait taire les répliques restées en attente).
- `story.py` : lever `canvas_heard`, `in_rhythm`, `turned_back`, `touched_bottom`, `home_half` et `home_near`. À la fermeture de la conversation `raft`, lever `maelle_comes` ; Maëlle lève elle-même `maelle_boards` et `maelle_lands`.
- `hands.py` : une sixième phase des mains, la barque, pour l'aide `help.boat`.
- Rejouer et réenregistrer `the_whole_age`, puis relire les textes à l'écran avec la vraie barque.
- Facultatif : `maelle_boat` et `maelle_beacon`, ce que Maëlle répond quand on revient la voir, ne sont branchés nulle part (`do.talk_maelle`).

Supprimer ce fichier et le patch une fois le branchement fait.
