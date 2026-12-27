# ADR 0027 : l'inventaire range un stock, il ne le compte pas

Statut : accepté (27 décembre 2026).

## Contexte

Le moteur a deux façons de dire « il y a douze bois » :

- **`reserve.Reserve`**, un nombre par sorte de ressource. Tout ce qui dépense ou donne le lit : les chantiers (`build3d.Bringer`), les achats (`reserve.Purchase`), les ateliers (`production`), les jauges, le ramassage.
- **`inventory.Item`**, des piles posées dans des cases. On les voit, on les déplace, mais personne ne sait y puiser.

Un jeu qui compte en réserves et veut montrer un sac à cases devrait tenir les deux d'accord avec des règles. Le premier oubli montre douze bois quand le chantier en trouve neuf.

## Décision

**La réserve est le seul compte. Les cases disent où il est rangé.**

Un composant, `inventory.Stock`, se pose sur l'entité d'une `Reserve` : son contenu occupe alors les cases d'un conteneur, en piles d'une sorte d'objet. À chaque tick, le module remet les piles d'accord avec la réserve :

- la réserve a monté : les piles de cette sorte se remplissent, puis une nouvelle prend la première case libre qui l'accepte ;
- elle a baissé : la dernière pile diminue, puis celle d'avant.

Déplacer, réunir ou échanger des piles ne change pas la réserve. Ce qui sort du sac par l'inventaire (utiliser, jeter, passer dans un coffre) est retiré de la réserve dans le même geste.

Ce qui en découle :

- **Rien ne change pour les modules qui dépensent** : ils ne savent pas que l'inventaire existe.
- **Rien ne se perd par manque de case.** Une unité qui n'a pas de case reste dans la réserve, `unplaced` la compte, et elle se range dès qu'une case se libère.
- **Un sac plein se dit par `Reserve.max`** : avec `follow_room`, le module y met ce que les cases peuvent encore prendre. Qui vérifie déjà la place d'une réserve sait donc refuser quand le sac est plein. En échange, une règle qui ajoute sans vérifier (`rules.OnAction` sur `Reserve.amount`) perd ce qui dépasse, comme au-delà de n'importe quel `max`. Un jeu dont les gains passent par de telles règles laisse `follow_room` éteint.
- **Une part d'unité ne se voit pas** : 3,5 litres montrent 3, et la moitié reste dans la réserve.
- **La reprise d'une partie ne demande rien** : réserves, piles et cases sont des composants, donc dans la copie du monde ([ADR 0026](0026-copie-du-monde.md)).
- Un objet sans `Stock` (la potion de `treasure_run`) garde sa propre quantité, comme avant.

### Utiliser, jeter, ramasser

L'objet dit lui-même ce qu'il sait faire (`Item.use_action`, `use_text`, `use_spends`, `drop_prefab`), et la main (`Hand`) a une action pour chacun. L'inventaire lève l'action ; ce que « manger » veut dire reste une règle du jeu.

Ce qui est jeté devient une chose du monde, faite de `drop_prefab`, qui porte la quantité. L'inventaire ne sait pas si ce monde est en 2D ou en 3D : `interact3d.PutDown` pose la chose devant celui qui la jette, et `Item.wanted` (qu'un `interact3d.Usable` allume) la fait ramasser.

## Alternatives écartées

- **Compter dans les piles, la réserve en serait la somme.** Tout ce qui écrit `Reserve.amount` devrait passer par l'inventaire : `reserve`, `rules.OnAction`, `build3d`, `production`, `pickup`. Beaucoup de modules changés, et un jeu sans inventaire paierait pour rien.
- **Un écran qui montre les réserves, sans piles.** Assez pour voir, pas pour déplacer, limiter la place ou séparer un sac d'un coffre.
- **Deux comptes et des règles `rules.OnAction` pour les suivre.** C'est ce que l'on veut éviter.
- **Un module à part pour le lien.** Déplacer une pile vers un coffre doit toucher la réserve dans le même geste ; ce code est au cœur d'`inventory`.
