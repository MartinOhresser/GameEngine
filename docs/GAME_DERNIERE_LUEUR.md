# Dernière lueur : tenir jusqu'à l'aube

`games/derniere_lueur` est un jeu de hordes complet, **sans une ligne de C++ propre au jeu**. On est la seule lumière dans la nuit. On ne fait que marcher : les armes frappent seules, ce qui tombe laisse de l'expérience, et chaque niveau propose trois cartes. Une nuit dure quinze minutes ; à l'aube, la lumière balaie tout ce qui reste.

```
geplay games/derniere_lueur/game.json
```

![Le dernier géant, à 14 minutes](img/derniere_lueur.png)

| | Clavier et souris | Manette | Doigt |
| --- | --- | --- | --- |
| Marcher | flèches, ou ZQSD (WASD) | stick gauche, croix | le pouce à gauche de l'écran |
| Choisir une carte | 1, 2, 3, un clic, ou flèches et Entrée | croix et A | toucher la carte |
| Relancer les cartes | R, ou le bouton | Y | le bouton |
| Pause | Échap, P | Start | le bouton du coin |

## Ce qu'il y a dedans

- **8 armes** à 5 niveaux, 4 portées au plus. Au niveau 5, avec la force qui lui correspond, chacune se **transforme**.

  | Arme | Ce qu'elle fait | Avec | Devient |
  | --- | --- | --- | --- |
  | Étincelle | vole vers le plus proche | Souffle | Étoile filante : des étoiles qui éclatent |
  | Halo | brûle et repousse ce qui approche | Cire épaisse | Soleil intérieur : deux fois plus large, ralentit |
  | Lucioles | tournent autour de soi | Regain | Constellation : huit d'un coup |
  | Phare | un rayon qui balaie | Longue mèche | Grand phare : deux rayons opposés |
  | Braises | des flaques de feu | Prisme | Brasier : quatre grandes flaques |
  | Éclair | frappe le plus robuste | Ardeur | Orage : six éclairs |
  | Éclats de miroir | une gerbe courte | Pas léger | Miroir brisé : une couronne entière |
  | Phalènes | cherchent leur proie | Aimant | Nuée de soie : six phalènes |

- **8 forces** à 5 niveaux, 4 au plus : cadence, vie, soin, durée, taille, dégâts, vitesse, ramassage.
- **10 créatures**, dont certaines reviennent plus fortes, les yeux ambre puis rouges ; des **porteuses de cadeau** ; **3 géants** à 5, 10 et 14 minutes.
- **4 lumières** (Mèche, Falot, Nuée, Vigie), chacune son arme de départ et ses dons ; **3 lieux** (la clairière, la chaussée étroite, les ruines). Elles s'ouvrent en tenant plus longtemps, puis en voyant l'aube.
- **L'atelier** : la cire ramassée achète huit améliorations qui restent d'une nuit à l'autre.
- Titre, options, pause, sauvegarde, sons, français et anglais : le [kit commun](GAMEKIT.md).

**La lumière est la vie** : le cercle éclairé rétrécit à mesure que les blessures s'accumulent, et le bord de l'écran rougit.

## Les règles, et ce qui les réalise

| Dans le jeu | Dans les fichiers |
| --- | --- |
| Des hordes qui poursuivent à vitesse constante, sans s'empiler | `follow2d.Chase` (élan, détours, charge des loups, distance des guetteurs), `crowd2d.Apart` |
| Elles viennent de hors de l'écran, en arc, en paquet ou en cercle fermé | `waves.WaveGroup` (`batch`, `arc`, `scatter`) et `waves.WaveController` (`around`, `ring_min`, `ring_max` ; `most` borne leur nombre, `recall` ramène celles qu'on a semées) |
| Toute la nuit est **une seule vague** : chaque groupe arrive à son heure | `waves.WaveGroup.delay_ticks` |
| Les armes tirent seules : vers le plus proche, en balayant, au hasard, sur place | `autofire.AutoFire` (`aim`, `turn`, `count`, `spread`, `place`) |
| Halo et flaques de feu ; repousser, ralentir | `combat2d.ContactDamage` (`round`, `scaled`, `knock`, `speed_factor`) |
| Des lucioles en orbite, plus nombreuses à chaque niveau | `follow2d.Orbit` (`rank`, `count`) |
| Un nombre qui dépend d'un niveau et des forces portées | `stats.Value` (base, par niveau, `stat`) et `stats.Modifier` ; `autofire.Give` le donne à ce que l'arme fabrique |
| Les niveaux d'arme, et leur plafond | `stats.Level` (`action` : la carte la déclenche ; `gate` : au niveau 0, l'arme dort) |
| Trois cartes toutes différentes, selon ce qu'on porte | `offer.Offer` et un `offer.Item` par niveau d'arme, avec ses deux conditions (le niveau d'avant ; une place libre, ou la force qui transforme) |
| L'expérience, de plus en plus longue | `reserve.Ladder` |
| Ce que laissent les créatures | `combat2d.Drop` (la table) et `combat2d.DropItem` (quoi, quelle chance) |
| L'attirance des éclats, l'aimant, le soin, le cadeau | `pickup.Collector` (`pull_radius`, `pull_all`), `pickup.Pickup.action` |
| Un court répit après une blessure, le manteau de laine | `health.Health` (`grace`, `armor`), `health.Mend` |
| La lumière qui rétrécit, les barres, les compteurs | `bind.Bind` |
| Du crépuscule à l'heure la plus noire, puis l'aube | un `tween2d.Track` par couleur de `light2d.Ambient` |
| L'aube qui consume tout | `rules.Watch` sur l'heure, un `ContactDamage` rond dont un `Track` fait grandir la taille |
| Un sol et des plantes sans fin | `scatter2d.Scatter` (`stable` : on les retrouve en revenant) |
| L'atelier | `stats.Level` (prix) sur la même entité que `records.Record` (le niveau gardé) |

### Les modules ajoutés pour lui, tous génériques

- Nouveaux : **`crowd2d`** (des foules qui s'écartent ; un marcheur qui évite et qui rejoint), **`stats`** (niveaux, bonus, nombres calculés), **`offer`** (un tirage parmi des choix conditionnels).
- Étendus : `follow2d` (`Chase`, `Orbit`), `waves`, `autofire`, `combat2d`, `health`, `pickup`, `reserve` (`Ladder`), `text2d` (`{clock}`).

## Refaire les fichiers

```
python3 games/derniere_lueur/tools/make_assets.py [--no-art] [--no-sounds]
```

Python seul suffit (ni numpy, ni Pillow). **Tous les nombres d'équilibrage sont en tête de [`make_assets.py`](../games/derniere_lueur/tools/make_assets.py)** : armes, forces, créatures, heure de chaque groupe, prix de l'atelier. Les textes des cartes (« Dégâts 10 > 12 ») sont écrits à partir de ces nombres. [`art.py`](../games/derniere_lueur/tools/art.py) dessine, [`plays.py`](../games/derniere_lueur/tools/plays.py) écrit les scénarios.

## L'équilibrage, mesuré

```
python3 games/derniere_lueur/tools/balance.py --gerun build/release/runner/gerun --seeds 1 2 3 4
```

[`balance.py`](../games/derniere_lueur/tools/balance.py) joue des nuits entières sans fenêtre. Le joueur est simple (`crowd2d.Weave`) : il fuit ce qui est à moins de 150 pixels, va vers l'expérience et prend toujours la première carte. Une nuit se joue en une vingtaine de secondes.

@@MESURES@@

Ce joueur esquive mieux qu'un débutant et choisit moins bien qu'un habitué : ces chiffres comparent des réglages, ils ne prédisent pas la réussite d'une personne.

## Les performances

En Release sur un PC portable (Core Ultra 7 255U), image de 1280 × 720, lumières et halo compris. Le budget est de 16 ms par image.

@@PERF@@

La recherche des voisins (`crowd2d`) trie puis balaie : elle n'est pas quadratique, et son résultat ne dépend pas de la machine. Le jeu se limite à 330 créatures à la fois (`CROWD`) pour rester lisible, pas pour tenir le budget. **Rien n'a été mesuré sur un téléphone.**

## Les scénarios

`gerun games/derniere_lueur/game.json --test` joue vingt-huit scénarios : les menus, les déblocages et l'atelier ; marcher au clavier et au doigt ; la lumière qui suit la vie ; les cartes au clavier, au pointeur et au doigt ; la relance ; chaque arme, chaque transformation, les quatre places ; chaque lumière ; la défaite, et une nuit entière jusqu'à l'aube avec ses trois géants (marqués `long`).
