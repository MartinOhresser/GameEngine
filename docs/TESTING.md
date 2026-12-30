# Tester un jeu sans fenêtre

Un jeu se teste en le **jouant sans écran** : des entrées scriptées font office de joueur, et des vérifications disent ce que le jeu doit avoir fait. Le résultat est le même sur toutes les machines, donc la CI peut lancer les jeux de référence à chaque modification.

```bash
./build/dev/runner/gerun games/pilot/game.json --test                      # tous les scénarios du jeu
./build/dev/runner/gerun games/pilot/game.json --scenario wraps            # un seul
```

```
PASS pilot/fly_right_then_stop (180 ticks)
FAIL pilot/wraps (200 ticks)
     tick 200: "ship.transform2d.Position.y > 500" is false (the value is 500)
2 passed, 1 failed
```

Le code de sortie est 1 si un scénario échoue ou si le jeu est invalide, 0 sinon.

## Les actions : le joueur vu par le jeu

La logique d'un jeu ne lit jamais un clavier : elle lit des **actions** nommées (`move_x`, `jump`), qui valent 0 ou 1 pour un bouton et une valeur quelconque pour un axe. Une fenêtre, une manette ou un script transforment l'entrée brute en actions ; le jeu ne sait pas lequel est branché. C'est ce qui permettra le clavier, la manette et le tactile sans toucher aux jeux (milestone M6).

Dans le code : la ressource `ge::app::Actions` (`value`, `down`, `pressed`, `released`). Le module `action_control` en est un exemple : le composant `Controlled { speed }` fait suivre à la vitesse d'une entité les actions `move_x` et `move_y`.

## Un scénario

Les scénarios sont des fichiers de `scenarios/`, listés dans le manifeste (`"scenarios": ["scenarios/idle.json"]`). Un scénario démarre la `start_scene` du jeu, ou la scène donnée par sa clé facultative `"scene"` (pour tester un autre niveau).

```jsonc
{
  "schema_version": 1,
  "name": "fly_right_then_stop",
  "ticks": 180,
  "inputs": [                                    // le « joueur »
    { "tick": 0,  "action": "move_x", "value": 1 },
    { "tick": 60, "action": "move_x", "value": 0 }
  ],
  "expect": [
    { "at": 30, "check": "ship.transform2d.Velocity.x == 120" },  // à un tick donné
    "ship.transform2d.Position.x == 220",                         // à la fin (tick 180)
    "rock gone"
  ]
}
```

- `ticks` : nombre de ticks à jouer (1 à 10 000 000). Les ticks se comptent à partir de 0 ; une entrée du tick N s'applique au début du tick N.
- `inputs` : changements d'action (`value` vaut 1 si omis).
- `screen` (facultatif) : `"screen": { "width": 320, "height": 640 }`, la taille en pixels de l'écran sur lequel on joue (un téléphone tenu droit, ici). Un jeu dont la fenêtre suit l'écran (`window.adapt`) prend alors sa forme, comme sur un appareil : la zone de dessin, l'interface ancrée aux bords et les entrées de pointeur (en pixels de cette zone) sont ceux d'un vrai téléphone. C'est ce qui permet de tester en local qu'un bouton reste dans l'écran et qu'un toucher atteint sa cible, sans émulateur. Sans `window.adapt`, la clé est sans effet.
- `long` (facultatif, `false` par défaut) : un scénario long, laissé de côté par une passe rapide (`gerun --test --quick`, et la CI). Pour un scénario qui joue longtemps un gros jeu (au-delà de quelques secondes de jeu) : il tourne en entier en local et aux jalons, pas sur chaque PR. Nommé par `--scenario`, il tourne quand même.
- `lists` (facultatif) : listes d'exécution remplies avant le premier tick, comme le ferait un hôte : `"lists": { "games": ["Alpha", "Beta"] }`. Les noms viennent de la liste `runtime_list` du jeu.
- `save` (facultatif) : ce que la sauvegarde contient avant le premier tick, comme l'aurait laissé une partie précédente : `"save": { "best_score": 120 }` (des nombres entiers).
- `saved_game` (facultatif) : une partie laissée là, dans un fichier du jeu : `"saved_game": "saves/two_cabins.save"`. Le jeu la trouve comme la sienne et la reprend par son « Continuer ». Elle s'écrit avec `gerun --play` et `keep` (plus bas). De quoi tester la fin d'un long jeu en quelques secondes, et vérifier qu'une partie commencée s'ouvre encore : si `save_edition` change, il faut la refaire. Attention : une partie sauvée contient ses règles (les entités de la scène, telles qu'elles étaient) ; après un changement de la scène, on la refait aussi pour que le scénario essaie les nouvelles.
- `expect` : une vérification est soit un texte (vérifiée à la fin), soit `{ "at": N, "check": "…" }` (vérifiée après N ticks).

Un jeu qui garde ses parties (module `saved_game`) les garde en mémoire pendant un scénario : il part sans aucune, sauve, puis peut la reprendre. Les entrées du scénario continuent à leurs ticks après la reprise ; ce qui était tenu au moment de sauver est relâché.

### Les vérifications

| Forme | Exemple |
| --- | --- |
| un champ d'une entité nommée | `hero.transform2d.Position.x > 100` |
| le nombre d'entités | `entities == 3` |
| une entité existe / n'existe plus | `hero alive`, `spark gone` |
| la scène courante | `scene is credits` |
| le jeu demande à quitter | `game quits` |
| le jeu a appelé une commande de l'hôte | `host calls play` (liste `host_command`) |
| l'élément sélectionné d'une liste d'exécution | `list games selected == 1` (aucun : 4294967295) |
| l'empreinte de l'état | `fingerprint == 5f4962bd950cf9b3` |

Comparaisons : `==`, `!=`, `<`, `<=`, `>`, `>=`. Un champ booléen se compare à `true` ou `false` avec `==` ou `!=`. Les nombres sont comparés à 0,01 % près (relatif) : les valeurs de jeu sont des flottants, `== 0.1` ne doit pas dépendre du dernier bit.

Les entités citées sont celles **nommées dans les scènes du jeu** ; la vérification les cherche dans la scène où le jeu se trouve alors (« n'existe plus » si elle n'y est pas), ce qui permet de suivre un changement de scène. `gectl validate` signale une entité, un composant ou un champ inconnu, avec « vouliez-vous dire … ? », avant même de lancer quoi que ce soit.

### Écrire un scénario en jouant : `gerun --play`

Un long parcours (marcher jusqu'à un arbre, le viser, le couper) est pénible à écrire tick par tick. `gerun JEU.json --play` laisse un autre programme jouer : il lit une commande par ligne sur l'entrée standard et répond une ligne, sans jamais relancer le jeu. `--scene NOM` le fait commencer dans une autre scène que la première, comme la clé `scene` d'un scénario.

| Commande | Effet |
| --- | --- |
| `set ACTION VALEUR` | donne cette valeur à l'action dès le prochain tick |
| `run N [CHAMP…]` | joue N ticks ; avec des champs (`entite.module.Composant.champ`), une ligne par tick |
| `see CHAMP…` | les valeurs de ces champs, maintenant (`none` si l'entité n'est plus là) |
| `keep FICHIER` | écrit dans ce fichier la partie que le jeu a sauvée |
| `take FICHIER` | la partie sauvée est désormais celle de ce fichier |

Une réponse commence par le nombre de ticks joués, celui qu'il faut écrire dans `inputs`. Une commande incomprise répond `error` et la raison. Une partie sauvée (module `saved_game`) reste en mémoire, le temps de ce `--play` ; `keep FICHIER` l'écrit et `take FICHIER` la donne à une autre partie, qui la reprend par le « Continuer » du jeu : de quoi essayer la fin d'un long jeu sans tout rejouer. **Ne pas réécrire ce programme** : `tools/gamekit/robot.py` est un joueur à la première personne qui regarde, marche, vise, attend et écrit le scénario de ce qu'il a fait ; `tools/gamekit/deeds.py` sait se servir des pièces de `gamekit` (ramasser, tenir, ouvrir le carnet, bâtir, parler, ramer, pêcher). Exemples : `games/gestes3d/tools/play_yards.py` (le plus court), `games/ilot/tools/play.py` (une partie de trois quarts d'heure).

### L'empreinte : à manier avec précaution

`fingerprint == …` fige l'état complet du monde : il détecte tout changement de comportement, mais aussi les changements voulus. À réserver aux jeux de référence stables. Elle est la même sous Windows et sous Linux, tant que les modules s'en tiennent à `ge::math` (`docs/MODULES.md`, « Ce qui fait échouer la CI ») et que le moteur compile sans multiplication-addition fusionnée. Pour comparer deux moteurs tick par tick, une copie du scénario avec un `fingerprint == 0` par tick suffit : chaque échec dit l'empreinte trouvée.

## Le déterminisme est vérifié à chaque fois

Chaque scénario est joué **deux fois**, et les deux parties doivent finir dans le même état. Sinon il échoue avec `not deterministic`. La seconde partie est coupée au milieu : le monde est copié en octets, relu dans un jeu neuf, et la partie finit là ([ADR 0026](adr/0026-copie-du-monde.md)). Un scénario qui échoue avec `stopped at tick … and taken up again` a trouvé un état que la copie ne contient pas : une ressource déclarée `Remade` qui ne se refait pas à l'identique, par exemple. C'est le garde-fou des futures parties en réseau : une simulation qui n'est pas rejouable à l'identique ne pourra pas être synchronisée.

## Rendu nul et enregistreur

Un jeu tourne sans écran parce que la logique ne dépend pas du rendu. `ge::app::RenderBackend` désigne le rendu de l'application : par défaut un `NullRenderer` qui ne dessine rien, ou un `RecordingRenderer` qui note chaque commande de dessin, pour vérifier « un vaisseau a été dessiné en 100, 300 » sans écran. L'état final est le même quel que soit le rendu attaché, et un test le vérifie. Le vrai rendu 2D (sprites, texte, caméra) arrive au milestone M7 et remplacera `DrawCommand`.

## Dans la CI

Les tests unitaires lancent `--test` sur tous les jeux de `games/` : un jeu de référence dont un scénario échoue fait échouer la CI de toute pull request qui touche ce jeu, un de ses modules ou le moteur (voir [CONTRIBUTING.md](../CONTRIBUTING.md)).

CTest lance un test par jeu (`scenarios_<jeu>_<part>`), côte à côte (8 à la fois, `jobs` dans `CMakePresets.json`), et coupe un gros jeu en parts d'une douzaine de scénarios avec `gerun --test --part I/N`. Le reste de la suite est réparti en parts `ge_tests_<n>`. Un seul jeu : `ctest --preset dev -R scenarios_lueur`. Un test de plus d'une seconde affiche sa durée. Chaque test a son dossier temporaire, dans le dossier de build : deux copies du dépôt peuvent lancer leurs tests en même temps.

La CI définit `GE_QUICK_SCENARIOS` : ces tests passent alors `--quick` et laissent de côté les scénarios marqués `long`. Sans cette variable, tout tourne. En local, `scripts/check.sh` joue en Release les scénarios courts des seuls jeux que la branche peut changer ; `SCENARIOS=all ./scripts/check.sh` y ajoute leurs parties longues, et `CHECK=all ./scripts/check.sh` joue tout, parties longues comprises. Les parties de bout en bout se jouent une fois, quand toutes les fonctionnalités d'un lot sont là, puis après un lot de corrections ; pas à chaque modification. Îlot ne garde en CI que ses scénarios de moins de 1 500 ticks (`tools/play.py` marque les autres) : tout y rejouer en Debug prenait plus d'une heure. Complete Universe ne garde ainsi en CI que six scénarios courts (marcher, sauter, écran titre, passer l'ouverture, mains, air des biomes) : les rejouer tous en Debug prend près d'une heure, et même ses scénarios courts coûtent une quinzaine de secondes chacun (une grosse scène chargée deux fois), en plus du chargement du jeu (environ deux minutes et demie en Debug).
