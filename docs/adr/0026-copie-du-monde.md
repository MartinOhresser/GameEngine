# ADR 0026 : une copie du monde, en octets

Statut : accepté (23 décembre 2026).

## Contexte

L'[ADR 0010](0010-monde-genere-et-sauvegarde.md) a donné aux jeux `SaveData` : des entiers sous un nom, gardés d'une partie à l'autre (un record, un niveau ouvert). Il dit bien que ce n'est pas l'état de la partie. Une partie qui dure des heures (une ville, une expédition) a besoin de plus : tout retrouver là où on l'a laissé.

Le même besoin vient d'ailleurs. Un joueur qui rejoint une partie en réseau doit recevoir le monde tel qu'il est ; un test veut partir du milieu. La copie est donc une fonction du **cœur**, qui ne sait rien d'une sauvegarde. Écrire un fichier, proposer « Continuer » : c'est le lecteur du jeu (`geplay`), dans une seconde étape.

`World::clone` existe déjà, mais il copie de la mémoire : il ne sort pas du programme.

## Décision

`app::take_snapshot(app)` donne des octets, `app::restore_snapshot(app, octets)` les remet dans un jeu dont les modules sont installés (`ge/app/snapshot.hpp`).

### Ce qui est dans la copie

- **Les entités**, avec le numéro de version de chaque place et les places libres dans leur ordre. Un lien (`Owner`, une cible) contient ce numéro : il reste juste sans qu'on ait à le connaître, et les entités suivantes prennent les mêmes places.
- **Les composants** des modules, dans l'ordre où `World::each` les parcourt : cet ordre décide parfois de qui passe en premier.
- **Les ressources qui tiennent de l'état**, chacune avec sa fonction d'écriture.

### Une ressource dit ce qu'elle devient

Une ressource n'est pas décrite dans `module.json` : le moteur ne peut pas deviner si elle compte. Elle le dit donc elle-même, et **une ressource qui ne le dit pas ne compile pas** :

| Déclaration | Ce qu'elle devient | Exemples |
| --- | --- | --- |
| `saved_as`, `save`, `load` | écrite dans la copie | `Time`, `Random`, `Actions`, les cellules de `terrain2d` et de `cellbody2d`, les chemins suivis de `nav2d` |
| `after_load = Remade` | oubliée : un système la refait à partir des composants | le relief levé, les masses, les particules |
| `after_load = Outside` | gardée telle quelle : elle est au programme ou aux fichiers du jeu | la fenêtre, le son, les réglages, `SaveData`, les textes, les `Params` |
| `after_load = Unwritable` | la copie échoue et le dit | `Events<T>`, qu'aucun module n'utilise encore |

Un module nomme ses ressources écrites dans la clé `state` de son `module.json`, et définit `keep_state(App&)`. S'il l'oublie, la copie le signale.

### Tout est écrit par son nom

Composants, champs et éléments de liste (`ref`, `ref_set`) portent leur nom, écrit une seule fois. Une mise à jour du jeu ne casse donc pas une vieille copie :

- un champ ajouté prend sa valeur par défaut, un champ disparu est ignoré ;
- une liste remise dans un autre ordre ne décale rien ;
- un champ qui nommait un élément disparu ne nomme plus rien (`4294967295`) ;
- un champ qui change de type garde sa valeur, ramenée dans les bornes du nouveau.

Ce qui a été perdu en route est rendu dans `notes`. La copie est refusée dans trois cas seulement : illisible, écrite par une version plus récente, ou trop ancienne. Le jeu garde alors son monde : la copie est lue et vérifiée en entier avant d'y toucher.

### Un fichier abîmé ne fait rien planter

L'en-tête donne la version, la taille et une somme de contrôle. Le lecteur (`StateReader`) vérifie en plus chaque borne : un nombre d'éléments qui ne tient pas dans ce qui reste est refusé avant toute allocation. Après une erreur, il ne rend que des zéros, et l'appelant regarde une fois, à la fin.

## La preuve

Chaque scénario était déjà joué deux fois pour vérifier le déterminisme. La seconde partie est maintenant **coupée au milieu** : le monde est copié, relu dans un jeu tout neuf, et la partie finit là. L'empreinte doit être la même. Tous les scénarios de tous les jeux prouvent donc la copie, sans rien ajouter à écrire ni à attendre. Un module dont l'état manque fait échouer le premier scénario qui l'utilise, avec un message qui le distingue d'une perte de déterminisme.

Les tests abîment aussi des copies de vrais jeux, somme de contrôle recalculée, pour que le lecteur les voie.

## Alternatives écartées

- **N'enregistrer que quelques nombres et refaire la scène** (une étape, un inventaire). Plus court, mais chaque jeu devrait dire ce qui compte, et chaque ajout au jeu serait un oubli possible.
- **Rejouer les entrées depuis le début.** Exact, mais trente heures de jeu ne se rejouent pas, et la moindre mise à jour change la fin.
- **Du JSON.** Lisible, mais bien plus gros et plus lent, et les nombres réels doivent y garder leurs bits exacts.
- **Signaler les ressources oubliées à l'exécution seulement.** Un module qu'aucun jeu du dépôt n'utilise passerait à travers.

## Conséquences

- Ce qu'une mise à jour **ajoute à une scène déjà commencée** (un rocher, un personnage) n'apparaît pas dans une vieille copie : la scène n'est pas relue. Un jeu qui en a besoin le fait par ses règles, ou à la scène suivante.
- **Renommer** un composant ou un champ perd sa valeur dans les vieilles copies. Une table des anciens noms pourra s'ajouter si le cas se présente.
- Les `Params` viennent du jeu, pas de la copie : un réglage corrigé vaut aussi pour les parties commencées. Un système qui en change un pendant la partie doit donc le tirer d'un composant et le reposer en `PreUpdate`, avant que le monde bouge : la roue de `ui.Wheel` ralentit ainsi dès le premier tick d'une partie reprise.
- Les touches tenues sont dans la copie (la preuve l'exige) ; reprendre une partie les relâche (`app::take_up`).

## La partie sauvegardée

Le jeu **demande**, le programme qui le joue **fait**. Le module `saved_game` traduit des actions du jeu en demandes (`app::SavedGame` : regarder, sauver, reprendre) et rend les réponses par d'autres actions. Entre deux images, le programme appelle `serve_saved_game` avec l'endroit où il garde les parties (`SavedGameStore`) : un fichier pour `geplay`, la mémoire pour un scénario. Le jeu ne connaît donc aucun fichier, et le même jeu marche partout.

- **Reprendre une partie commence un jeu neuf**, puis y pose la copie : ce que les modules gardent pour dessiner ou faire entendre repart de zéro. Les images et les modèles déjà chargés servent encore.
- **Le fichier** (`platform::SavedGameFile`) est écrit à côté, puis renommé ; le précédent est gardé et relu si le dernier est abîmé. L'écriture se fait sur un autre fil, sauf sur le web, où elle est immédiate.
- **Un jeu peut refuser ses anciennes parties** : `save_edition` de son manifeste est écrit devant la copie, et une partie d'une autre édition n'est pas reprise. La copie sait relire un vieux monde, mais ne sait pas si son histoire tient encore debout : cela, seul le jeu le sait.
- **Rien n'est effacé tout seul** : ni un fichier illisible, ni celui d'une version plus récente, ni celui d'avant quand on commence une nouvelle partie. La sauvegarde suivante le remplace.
