# Îlot — Ce qui peut resservir ailleurs

Audit du 29 décembre 2026, avant la fusion de l'âge 0 dans `dev`. Pour chaque partie du jeu : où elle vit, si un autre jeu peut la prendre telle quelle, et sinon ce qui l'en empêche.

**La preuve** : la scène `quarry` de [`games/gestes3d`](../../games/gestes3d/tools/quarry.py), le chantier d'un tailleur de pierre. On y taille une hache par étapes, on porte selon le poids, on jette, on range dans un abri où les tas se voient, et un maçon travaille à son poste. Elle n'importe rien de `games/ilot`, et quatre scénarios la jouent. Depuis le 30 décembre, la scène [`bakery`](../../games/gestes3d/tools/bakery.py) y ajoute un four et un fil à linge, et un robot la joue seul ([`play_yards.py`](../../games/gestes3d/tools/play_yards.py)).

## Les modules du moteur

Les modules touchés depuis `origin/dev` (`build3d`, `checkpoint`, `dialogue`, `fps3d`, `interact3d`, `phase`, `recipes`, `reserve`, `rules`, `strike3d`, `text2d`, `ui`, `collision3d`) ont été relus : **aucun mot d'Îlot ni d'un genre** dans leur code, leurs noms ou leurs descriptions. Tous peuvent servir tels quels.

## Les parties du jeu

« Oui » : un autre jeu l'emploie sans la modifier. Les pièces marquées ★ ont été sorties d'Îlot pendant cet audit, sans changer un seul octet du jeu généré (hors deux angles écrits autrement : 360° devient 0°).

| Partie | Où | Telle quelle ? | Ce qui manque |
| --- | --- | --- | --- |
| Ce qu'on tient, la molette, l'usure des outils | ★ `gamekit/holding.py`, modules `phase`, `strike3d`, `reserve.Wear` | Oui | |
| Jeter et ramasser | ★ `gamekit/holding.py`, modules `reserve.Drop`, `interact3d.PutDown` | Oui | |
| Le poids porté | ★ `gamekit/stocks.py`, module `reserve.Load` | Oui | |
| Le stock commun, dans le meilleur logis | ★ `gamekit/stocks.py`, modules `reserve.Stash`, `checkpoint.Spot` | Oui | |
| Ce qui revient avec le temps | ★ `gamekit/stocks.py`, module `renew` | Oui | |
| Les chantiers nourris à la main | ★ `gamekit/sites.py`, module `build3d` | Oui | l'affichage de ce qui manque est encore dans `hud.works` |
| Démonter | module `build3d`, ★ `gamekit/sites.py` | Oui | |
| Plusieurs copies d'un bâtiment | ★ `gamekit/copies.py` | Oui | |
| Fabriquer par étapes sous les yeux | `gamekit/crafting.py` (★ sons, éclats et secousses compris) | Oui | |
| Le carnet de recettes | `gamekit/recipes.py`, module `recipes` | Oui | |
| Les habitants à leur poste | ★ `gamekit/workers.py`, modules `jobs`, `nav2d`, `production` | Oui | ce que Maëlle dit et ressent reste au jeu, et c'est normal |
| Les dialogues | module `dialogue`, `gamekit/hud.py` | Oui | |
| Le HUD | `gamekit/hud.py`, ★ icônes dans `gamekit/icons.py` | Presque | le panneau du chantier (`hud.works`) |
| Faim, soif, évanouissement | `ilot/tools/needs.py` | Non | les modules suffisent, mais l'assemblage nomme la gourde, la noix de coco et Maëlle |
| Jour, nuit, orage | `ilot/tools/days.py`, `atmosphere.py` | Non | l'horloge est mêlée au grand feu, à l'abri et à la première tempête |
| Récupérateur de pluie | `ilot/tools/water.py` | Non | court ; un stock qui se remplit par une action, mêlé à la gourde |
| Séchoir | ★ `gamekit/racks.py` (`Rack`) | Oui | |
| Cuisson | ★ `gamekit/racks.py` (`Places`) | Oui | |
| La barque et le sauvetage | modules `ride3d`, `boat3d`, `water3d` ; `ilot/tools/sea.py` | Ramer : oui | la barque est décrite dans `gestes3d`, qu'Îlot importe |
| L'île et sa lumière | `ile3d/tools`, `ilot/tools/land.py` | Non | c'est le décor du jeu ; `land.py` importe le script d'un autre jeu |
| Le robot qui joue | ★ `gamekit/robot.py` et `gamekit/deeds.py` | Oui | quoi ramasser et dans quel ordre reste dans `ilot/tools/play.py`, et c'est normal |
| L'herbe d'un modèle sur la pente | `ilot/tools/flush.py` | Non | général à un nom près ; un seul modèle s'en sert |

## Les gros chantiers

Martin, 30 décembre 2026 : **tous, avant l'âge 1**. C'est le but de l'étape entre deux âges. Ils se font sur la branche `ilot-generique`, un chantier par commit. Un simple déplacement laisse le jeu généré identique à l'octet près : c'est sa preuve.

| N° | Chantier | Coût | État |
| --- | --- | --- | --- |
| 1 | **Une machine à places visibles** (`gamekit/racks.py`) : poser, attendre, reprendre. Séchoir et cuisson en sont deux réglages | 3 fichiers | **Fait** : jeu généré identique ; scène `bakery` de `gestes3d` |
| 2 | **Les besoins** (`gamekit/needs.py`) : une jauge qui baisse, ce qui la remonte, ce qui arrive à zéro, où l'on se réveille | 1 fichier à couper en deux, une cinquantaine de noms d'actions | À faire |
| 3 | **Les jours** (`gamekit/days.py`) : horloge, nuit, pluie, sans le grand feu ni la tempête de l'histoire | 2 fichiers, plus la lumière d'`ile3d` | À faire |
| 4 | **Les gestes et la barque hors de `gestes3d`** (`gamekit/fishing.py`, `gamekit/boat.py`) : Îlot charge aujourd'hui le script d'un autre jeu | 2 jeux, 5 fichiers, une quarantaine de scénarios à revérifier | À faire |
| 5 | **Le robot** (`gamekit/robot.py`, `gamekit/deeds.py`) : la marche et les gestes, à part des recettes d'Îlot | 1 fichier de 1 300 lignes coupé en trois | **Fait** : sept parties rejouées donnent le même scénario, touche pour touche ; le robot joue aussi `bakery` |
| 6 | **Le panneau du chantier** dans `gamekit/hud.py` | 1 fonction, une dizaine de textes | À faire |
| 7 | **Les pièces de modèles** : les modèles de `gestes3d` se construisent avec ceux d'Îlot (`ilot/tools/models`) | `tools/modelkit`, 2 jeux, les images de contrôle | À faire |
