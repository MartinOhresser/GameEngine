# Dernière lueur : une nuit sans fin

`games/derniere_lueur` est un jeu de hordes complet, **sans une ligne de C++ propre au jeu**. On est la seule lumière dans la nuit. On ne fait que marcher : les armes frappent seules, ce qui tombe laisse de l'expérience, et chaque niveau propose trois cartes. La nuit n'a pas de fin : à quinze minutes, l'aube balaie tout ce qui reste, puis l'obscurité revient, plus noire, et la lumière se consume. On ne gagne pas, on tient le plus longtemps possible.

```
geplay games/derniere_lueur/game.json
```

![La Grande Phalène, à 5 minutes, et ses orbes](img/derniere_lueur.png)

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
  | Lucioles | tournent autour de soi | Regain | Constellation : dix d'un coup |
  | Phare | un rayon qui balaie | Longue mèche | Grand phare : deux rayons opposés |
  | Braises | des flaques de feu | Prisme | Brasier : quatre grandes flaques |
  | Éclair | frappe le plus robuste | Ardeur | Orage : six éclairs |
  | Éclats de miroir | une gerbe courte | Pas léger | Miroir brisé : une couronne entière |
  | Phalènes | cherchent leur proie | Aimant | Nuée de soie : six phalènes |

- **8 forces** à 5 niveaux, 4 au plus : cadence, vie, soin, durée, taille, dégâts, vitesse, ramassage.
- **Des cartes sans fin** : une arme ou une force à son dernier niveau continue de monter, carte après carte (« +3 » sous son icône).
- **10 créatures**, dont certaines reviennent plus fortes, les yeux ambre puis rouges ; des **porteuses de cadeau** ; **3 géants** à 5, 10 et 14 minutes, qui reviennent à tour de rôle après l'aube.
- **Des attaques à esquiver** :

  | Qui | Ce qu'il fait |
  | --- | --- |
  | Guetteur | une gerbe d'orbes, de plus en plus large |
  | Souche | des racines sous la lumière : un cercle rouge se remplit, puis frappe |
  | Éteigneur | une couronne d'orbes |
  | Couvée | trois orbes en éventail |
  | Spectre | des orbes qui suivent la lumière, lentement |
  | Loup, corbeau, rampant | s'arrêtent, puis bondissent |
  | Porteuse de cadeau | une couronne d'orbes, quelle que soit la créature |
  | Géants | une couronne, plus des racines, des orbes qui suivent, ou les deux |
- **4 lumières** (Mèche, Falot, Nuée, Vigie), chacune son arme de départ et ses dons ; **3 lieux** (la clairière, la chaussée étroite, les ruines). Elles s'ouvrent en tenant plus longtemps (5, 8, 9 et 12 minutes) ; la Vigie, en voyant une aube.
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
| Tout ce que la nuit envoie grandit avec l'heure : vie, coups, vitesse | `waves.Growth` (un champ, une part par minute, composée ou non, à partir d'une heure, plafonnée) |
| Les cartes sans fin | `stats.Level` sans plafond utile sur une partie de l'arme, et un `stats.Modifier` qui ne sert qu'elle (`own`) |
| Les orbes, les couronnes, les orbes qui suivent | `autofire.AutoFire` de la créature (`count`, `spread`, `aim`), `combat2d.Projectile.homing` |
| Les racines : un cercle qui prévient, puis le coup | `AutoFire.place` pose une marque ; son `ContactDamage` attend (`wait`) avant de frapper une fois |
| Du crépuscule à l'heure la plus noire, une aube qui passe | un `tween2d.Track` par couleur de `light2d.Ambient` |
| L'aube qui consume tout | `rules.Watch` sur l'heure, un `ContactDamage` rond dont un `Track` fait grandir puis rentrer la taille |
| Un sol et des plantes sans fin | `scatter2d.Scatter` (`stable` : on les retrouve en revenant) |
| L'atelier | `stats.Level` (prix) sur la même entité que `records.Record` (le niveau gardé) |

### Les modules ajoutés pour lui, tous génériques

- Nouveaux : **`crowd2d`** (des foules qui s'écartent ; un marcheur qui évite et qui rejoint), **`stats`** (niveaux, bonus, nombres calculés), **`offer`** (un tirage parmi des choix conditionnels).
- Étendus : `follow2d` (`Chase`, `Orbit`), `waves` (dont `Growth`), `autofire`, `combat2d`, `health`, `pickup`, `reserve` (`Ladder`), `text2d` (`{clock}`).

## Refaire les fichiers

```
python3 games/derniere_lueur/tools/make_assets.py [--no-art] [--no-sounds]
```

Python seul suffit (ni numpy, ni Pillow). **Tous les nombres d'équilibrage sont en tête de [`make_assets.py`](../games/derniere_lueur/tools/make_assets.py)** : armes, forces, créatures, heure de chaque groupe, prix de l'atelier. Les textes des cartes (« Dégâts 10 > 12 ») sont écrits à partir de ces nombres. [`art.py`](../games/derniere_lueur/tools/art.py) dessine, [`plays.py`](../games/derniere_lueur/tools/plays.py) écrit les scénarios.

## L'équilibrage, mesuré

```
python3 games/derniere_lueur/tools/balance.py --gerun build/release/runner/gerun --seeds 1 2 3 4
```

[`balance.py`](../games/derniere_lueur/tools/balance.py) joue des nuits entières sans fenêtre. Le joueur est simple (`crowd2d.Weave`) : il fuit ce qui est à moins de 150 pixels, va vers l'expérience et prend toujours la première carte. Une nuit se joue en quelques secondes.

**Le but** : une partie ordinaire dure de 5 à 12 minutes, une très bonne dépasse l'aube, et aucune ne dure des heures. Trois règles y veillent, en tête de `make_assets.py` :

- `GROWTH` : la vie de ce qui arrive gagne 7,5 % par minute, composés, et 22 % de plus par minute après l'aube ; ses coups et sa vitesse montent aussi ;
- `MORE` : les cartes sans fin ajoutent une part fixe, et chaque niveau demande plus d'expérience que le précédent ;
- `BURNS_DOWN` : une minute après l'aube, la lumière se consume d'elle-même, de plus en plus vite. C'est la garantie : sans elle, un Halo transformé repoussait tout pendant plus de 30 minutes.

Durée des nuits, huit graines par ligne :

| Nuit | La plus courte | La moitié dépasse | La plus longue |
| --- | --- | --- | --- |
| Mèche, clairière, rien à l'atelier | 3:30 | 7:17 | 10:07 |
| Mèche, clairière, atelier à 5 | 5:34 | 11:04 | 14:41 |
| Mèche, chaussée, atelier à 5 | 3:18 | 5:42 | 14:17 |
| Mèche, ruines, atelier à 5 | 7:22 | 11:40 | 14:15 |
| Falot, clairière, atelier à 5 | 4:02 | 11:12 | 14:21 |
| Nuée, clairière, atelier à 5 | 4:46 | 10:24 | 12:15 |
| Vigie, clairière, atelier à 5 | 4:38 | 11:09 | 13:18 |

La chaussée est dure pour ce joueur, qui ne sait que fuir et s'y retrouve coincé contre l'eau. Niveau 12 à deux minutes, 21 à quatre, 29 à six.

**Une arme à la fois** (`--weapon`, atelier à 3) : elle seule, à côté de l'Étincelle de départ au niveau 1. Ses niveaux arrivent aux mêmes heures pour toutes, sa transformation à 5 minutes ; les cartes n'offrent que des forces. La moitié des huit nuits dépasse :

| Phalènes | Étincelle | Braises | Éclair | Phare | Éclats | Halo | Lucioles |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10:54 | 9:50 | 9:35 | 8:48 | 8:02 | 8:00 | 7:00 | 5:17 |

Le Halo et les lucioles demandent d'aller au contact, alors que ce joueur garde ses distances.

**La plus longue nuit possible** : sur 24 nuits au Halo seul, atelier à 5, la plus longue s'arrête à 24:46. Un héros qui reçoit dès la première seconde toutes les armes transformées, toutes les forces et 120 cartes sans fin tombe entre 22 et 24 minutes.

Ce joueur esquive mieux qu'un débutant et choisit moins bien qu'un habitué : ces chiffres comparent des réglages, ils ne prédisent pas la réussite d'une personne.

## Les performances

En Release sur un PC portable (Core Ultra 7 255U), image de 1280 × 720, lumières et halo compris. Le budget est de 16 ms par image. Mesuré avant la nuit sans fin, quand le jeu admettait 330 créatures à la fois au lieu de 260.

| Dans le jeu (fenêtre, sans attendre l'écran) | Simulation | Dessin |
| --- | --- | --- |
| À 7 minutes | 0,15 à 0,2 ms | 0,3 à 0,4 ms |
| Horde de la quatorzième minute, dernier géant, quatre armes transformées | 0,25 à 0,3 ms | 0,4 à 0,5 ms |

À 144 images par seconde (écran suivi), la simulation prend 0,6 ms par image dans la horde finale.

Avant le contenu, un monde d'essai a servi à fixer les limites (huit armes à trois tirs chacune) :

| Ennemis | Simulation | Dessin | Images par seconde |
| --- | --- | --- | --- |
| 300 | 0,46 ms | 1,1 ms | 670 |
| 600 | 0,67 ms | 1,05 ms | 570 |
| 1 000 | 1,5 ms | 1,9 ms | 300 |

La recherche des voisins (`crowd2d`) trie puis balaie : elle n'est pas quadratique, et son résultat ne dépend pas de la machine. Le jeu se limite à 260 créatures à la fois (`CROWD`) pour rester lisible, pas pour tenir le budget. **Rien n'a été mesuré sur un téléphone.**

## Les scénarios

`gerun games/derniere_lueur/game.json --test` joue trente scénarios : les menus, les déblocages et l'atelier ; marcher au clavier et au doigt ; la lumière qui suit la vie ; les cartes au clavier, au pointeur et au doigt ; la relance ; chaque arme, chaque transformation, les quatre places ; les cartes sans fin ; chaque lumière ; la défaite, et une nuit entière avec ses trois géants, son aube, et la nuit qui reprend (marqués `long`).
