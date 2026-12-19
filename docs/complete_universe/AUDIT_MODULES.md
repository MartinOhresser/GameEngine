# Audit de généricité des modules de la branche `complete-universe` (29 novembre 2026)

Demandé par Martin avant le jalon J1 : « il faut bien vérifier la généricité de tous les modules, j'ai vu passer des `barrier2d`, ça ne me semble pas générique ».

Périmètre : les 11 modules créés sur la branche (`aim2d`, `attractor2d`, `barrier2d`, `bind`, `checkpoint`, `loadout`, `reserve`, `settings`, `sound`, `terrain2d`, `toggle`) et les 14 modules étendus (`follow2d`, `gravity2d`, `host`, `jump`, `particles2d`, `phase`, `postfx`, `rules`, `scene_switch`, `sprite2d`, `text2d`, `transform2d`, `tween2d`, `ui`).

## Ce qui va

- **Vocabulaire** : aucun code de module ne parle du jeu (recherche de « hero », « matter », « carbon », « fossil », « planet », « tutorial » dans `src/` et `include/` : rien). Les mots du jeu (« trou noir », « pierre ») n'apparaissent que comme exemples dans les descriptions, à côté d'autres genres, ce que la règle permet.
- **Bien découpés et génériques** : `aim2d`, `attractor2d`, `bind`, `checkpoint`, `settings`, `sound`, `terrain2d`, `toggle`, et les champs ajoutés aux modules existants. Chacun de ces champs a un défaut qui ne change rien aux autres jeux.

## Ce qui ne va pas

### 1. `barrier2d` : un module qui fait six choses

Il regroupe :

1. **des formes solides rondes ou droites** (un disque, un segment) contre lesquelles les corps butent ; `collision2d` ne connaît que des rectangles ;
2. **un outil qui dessine une forme avec le pointeur** (maintenir : un disque qui grossit ; glisser : un segment), le `Caster` ;
3. **un coût en réserve** proportionnel à la taille, alors que `reserve.Drain` (par unité d'un champ) et `loadout.Ability` (par usage) savent déjà faire payer ;
4. **une zone qui fige le temps** de ce qu'elle contient : c'est l'`area_effect` prévu à la phase 5 (« change un nombre des entités d'une zone ») ;
5. **un compteur de temps passé dedans** (`holds`, `held`) ;
6. **des effets de dessin** (apparition, éclats, respiration), qui doublent `tween2d` et `particles2d`.

Le nom n'est pas le problème : une barrière est un concept général (champ de force, bouclier, pont de lumière). Le problème est le paquet, taillé pour le Blanc.

**Proposition** :

- les disques et segments solides passent dans `collision2d` (`Collider.shape` : rectangle, disque, segment ; `outside_only` pour ne bloquer que de l'extérieur) ;
- le dessin d'une forme au pointeur devient un composant d'`aim2d` (`Sketch` : un disque qui grossit tant qu'on maintient, ou un segment qu'on tire) ;
- le temps figé et le compteur de présence vont dans un nouveau module `area2d` (une zone qui change un nombre de ce qu'elle contient : `transform2d.SpeedScale` à 0 pour figer, et le temps passé dedans) ; il servira aussi au Vert, à l'Orange, au Jaune et au Rose ;
- le coût passe par `reserve.Drain` ou `loadout.Ability` ;
- l'apparition et la respiration passent par `tween2d`, les éclats par `particles2d` ;
- ce qui reste de `barrier2d` (le groupe de barrières dont la plus ancienne cède la place) se réduit à presque rien : il disparaît, ou devient un réglage du `Caster`.

### 2. Des stocks en quatre exemplaires

`reserve.Reserve` (quantité, maximum, consommation, plancher, sortes), `economy.Wallet` (l'argent), `pickup.Collector.score` (le score) et en partie `health.Health` gardent chacun un nombre qui monte et descend, chacun à sa façon. C'est la décision 3 en attente de l'audit du 21 novembre (« ramassage »).

**Proposition** : `reserve` devient le stock commun.

- `economy` paie et encaisse dans une réserve (`money`) au lieu de `Wallet`.
- `pickup.Pickup` donne sa valeur à une réserve (comme `reserve.Yield`) au lieu de `Collector.score`.
- `health` reste à part : la mort, les dégâts par requête et les sources qui ne connaissent pas leur cible en font plus qu'un stock.

Cassant pour `tower_defense`, `coin_dash`, `treasure_run` et `doodle_jump`.

### 3. Deux `Bind`

`ui.Bind` (copier un champ dans le texte ou la barre de son entité) est un cas particulier de `bind.Bind` (n'importe quel champ vers n'importe quel champ, avec une plage).

**Proposition** : retirer `ui.Bind` et passer `doodle_jump`, `game_2048`, `tower_defense` et `treasure_run` à `bind.Bind`.

### 4. `loadout` : des noms à revoir, une roue à sortir

- `loadout.Hand` porte le même nom que `inventory.Hand`, qui est un curseur sur des cases : **renommer `loadout.Hand` en `Slot`** (« un emplacement : une main, une arme, un sort »).
- La liste du jeu s'appelle `power`, ce qui est déjà un parti pris : la renommer `ability`, comme le composant `Ability`.
- **La roue** de choix (ouverture au maintien, ralenti, direction du pointeur) est un menu circulaire qui servirait ailleurs (armes, émotes, ordres) : la sortir dans `ui` (`ui.Wheel`), que `loadout` lit.

### 5. Recouvrements acceptés

- `toggle` (`ShownBy`, `ActiveBy`) et `phase` (`ShowIn`, `ActiveIn`) : deux modèles différents, des interrupteurs indépendants et une machine à états. On les garde.
- `checkpoint` (photo en mémoire), `phase.Keep` (phase enregistrée) et `records` (meilleur score) : trois usages distincts de la sauvegarde. On les garde.
- `attractor2d` attire ce qui l'entoure ; la gravité vers un point, prévue pour les astres ronds, ira dans `gravity2d`. Les deux devront partager le calcul, sans se dupliquer.

## Fait

- **2. `ui.Bind` retiré** (PR #117) : `bind.Bind` gagne `copy`, et 4 jeux sont migrés.
- **1. `barrier2d` éclaté** :
  - `collision2d.Shape` : disque ou segment solide de l'extérieur, et réglage `climb` ;
  - `area2d.Area` : temps ralenti ou figé dedans, temps passé dedans ;
  - `sketch2d` : `Sketch` (la forme dessinée au pointeur, et son coût), `Placed` (les entités qui la reçoivent), `Look` (le dessin d'une forme : apparition, respiration, éclats).
  - Écart avec la proposition : le coût reste dans `Sketch`. Il dépend de la taille au moment où l'on lâche, et ni `reserve.Drain` (par seconde) ni `loadout.Ability` (par usage) ne savent le faire. L'apparition, la respiration et les éclats restent dans `Look` : ils suivent la forme (un segment qui s'ouvre depuis son milieu, des éclats le long du bord), ce que `tween2d` et `particles2d` ne savent pas faire.

- **3. `loadout` renommé, roue sortie** :
  - `loadout.Hand` devient `loadout.Slot`, et son champ `slot` devient `order` ;
  - la liste du jeu `power` devient `ability`, et le champ `Ability.power` devient `Ability.item` ;
  - la roue devient `ui.Wheel` : un anneau de choix qui s'ouvre au maintien d'une action, ralentit le jeu et lit la direction du pointeur ; `loadout` la lit sur l'entité du `Kit`, lui donne le nombre de choix et la garde fermée quand une gâchette a changé de capacité pendant le maintien.

- **4. `reserve` comme stock commun** :
  - `economy.Wallet` est retiré : l'argent est la `reserve.Reserve` d'une ressource du jeu. `Bounty` et `Placer` gagnent `kind` (la ressource) ; sans réserve de cette sorte, tout est gratuit ;
  - `pickup.Pickup` gagne `kind` et donne sa valeur (`value`, devenu `f32`) à la réserve de cette sorte ; `Collector.score` devient `Collector.count` (combien il a ramassé) ;
  - `coin_dash`, `treasure_run` (ressource `score`, sur le joueur) et `tower_defense` (ressource `gold`, sur l'entité `wallet`) sont migrés ;
  - limite : une réserve est commune à tout le monde (la plus ancienne de sa sorte), comme le reste de `reserve`. Un score par joueur, pour le multijoueur, demandera des réserves par propriétaire ;
  - `health` reste à part.

## Ordre proposé

1. `barrier2d` éclaté (le plus gros, et le seul que Martin a relevé).
2. `ui.Bind` retiré.
3. `loadout` renommé, roue sortie.
4. `reserve` comme stock commun.

Chaque point est une PR vers `complete-universe`, ses scénarios rejoués. Les scénarios de Complete Universe protègent le comportement du jeu (barrières, mains, roue, réserves).

## Relecture du 13 décembre 2026 (avant la fusion dans `dev`)

63 modules, dont 21 créés sur la branche. `check_modules.py` passe. Aucun mot du jeu dans le code ni dans les noms ; ceux des descriptions (« trou noir », « récolte ») sont des exemples à côté d'autres.

- **Boucliers** : un seul concept, dans `collision2d` (`shields.hpp`), que lisent `attractor2d`, `terrain2d`, `cellbody2d`, `area_effect` et `tether2d` par un ensemble de couches `shields` (vide par défaut : rien ne change pour les autres jeux). Il n'y a pas de module « barrière » : une barrière est une forme de `collision2d` placée par `sketch2d`.
- **`area2d` et `area_effect`** : pas un doublon. `area2d` règle la vitesse, la poussée et le temps passé dans un disque (une forme de `collision2d`), et `area_effect` fait varier n'importe quel champ dans une boîte. On pourra un jour faire de la vitesse et de la poussée d'`area2d` deux `area_effect`, si `area_effect` apprend les disques et les valeurs remises à chaque tick. **Revu le 18 décembre 2026 (T124)** : fusionnés, `area_effect` est devenu une partie d'`area2d.Area` ; de même, `cellbody2d.Carver` est fondu dans `terrain2d.Digger`.
- **Couplages** : `beam2d`, `cellbody2d` et `rigid2d` dépendent de `terrain2d`, parce qu'ils creusent ou posent sur le sol. C'est ce que fait leur code livré. Un jeu sans terrain les utilise quand même, puisque le sol absent ne coûte rien. `attractor2d`, `loadout` et `sketch2d` dépendent de `reserve` pour payer et rendre, et `reserve` reste le stock commun (décision 3 de l'audit du 21 novembre, toujours en attente pour `pickup` et `economy`).
- **`loadout.Ability.toggle`** : la bascule (un appui allume, le suivant éteint) est un réglage de l'effet, pas de la main. Une lampe, un sens ou une aura s'en servent sans code.
