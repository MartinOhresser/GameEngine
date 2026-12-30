# Îlot : la référence unique

Décidée le 23 décembre 2026. Ce qui suit vaut pour le jeu et pour tous ses bancs d'essai.

1. **Un seul jeu : `games/ilot`** ([GAME_ILOT.md](../GAME_ILOT.md)). C'est le seul qui se montre comme « le jeu ».
2. `ile3d` et `gestes3d` sont des **bancs d'essai** de modules, que le lanceur ne montre pas. Ils n'inventent ni mission, ni commande, ni style : ils reprennent ce qui suit.
3. Une nouveauté n'est finie que **branchée dans `games/ilot`**, pas quand son banc d'essai marche.

## Commandes

| Action | Clavier et souris | Manette |
| --- | --- | --- |
| Marcher, regarder | ZQSD ou WASD (sans les flèches, qui tournent les pages du carnet), souris | sticks |
| Courir, sauter | Maj gauche, Espace | stick gauche enfoncé, A |
| Utiliser, ramasser, parler | E | X |
| Geste de l'outil (frapper, pêcher), poser un plan | clic gauche | gâchette droite |
| Ramer, virer (assis dans la barque) | ZQSD ou WASD ; clic gauche au début du coup, en rythme | stick gauche ; gâchette droite |
| Ramener, annuler, débarquer | clic droit ou R | B |
| Outils | 1 hachette, 2 canne, 3 pioche, 4 marteau, Tab le suivant | Y |
| Carnet des plans | B ; pages aux flèches gauche et droite | croix haut ; croix gauche et droite |
| Tourner un plan | molette ou T | boutons d'épaule |
| Pause | Échap | Start |

`F` ne sert à rien. La pioche et le marteau n'existent pas encore.

## Missions de l'âge 0

**On sauve Maëlle en mer** (décision de Martin), comme dans [AGES.md](AGES.md). L'ordre : bois et pierres, hachette, feu, canne, pêche, bois et palmes, cabane, première nuit, réparer la barque de l'épave (planches et corde), prendre la mer, trouver Maëlle sur son radeau et la ramener, grand feu.

- Avant le départ, un signe au large donne envie d'y aller.
- La barque est celle de l'épave, pas celle de Maëlle.
- Plonger vient plus tard : les planches et la corde se prennent à pied ou dans l'eau peu profonde.
- On ne peut ni mourir ni se perdre : l'île reste visible et la barque ne quitte pas le lagon.

## D'où vient chaque chose

Une seule source ; le jeu la reprend sans en faire une variante.

| Quoi | Source |
| --- | --- |
| Affichage, menus, dialogues | `tools/gamekit` |
| Textes | `games/ilot/tools/words.py`, et `words_sea.py` pour le sauvetage |
| La barque, le radeau et la traversée | `games/ilot/tools/sea.py` ; la barque vient de `tools/gamekit/boat.py` |
| Lumière et couleurs de chaque heure | `skies.sky()`, dans `tools/gamekit/skies.py` |
| Île, îles voisines, ce qui ferme l'anse | `games/ilot/tools/land.py` |
| Anse, lagon, nature | `tools/gamekit/bay.py` |
| Pêche, construction | `tools/gamekit/fishing.py`, `sites.py` (essais : `games/gestes3d`) |
| Maëlle | `games/ilot/tools/maelle.py` |
| Modèles, sons | `tools/modelkit`, `tools/soundkit` |
