# ADR 0024 : les dialogues sont des données

Statut : accepté (22 décembre 2026).

## Contexte

Les jeux du dépôt n'ont aucun moyen de faire parler quelqu'un. Îlot en a besoin dès son premier âge (les pensées du naufragé, Maëlle), et le même besoin vient avec une enquête, un jeu de rôle, un tutoriel ou une radio pendant l'action.

`ui`, `rules`, `phase` et `tween2d` permettent presque de le faire : une phase par réplique, un texte par phase (`ShowIn`), une transition sur la touche, un `Tween` sur `Text.letters`, un `Menu` pour les choix. Mais une réplique demande alors quatre à six entités, une phase et une action à elle. Un échange de vingt répliques en demande cent. Il n'y a ni condition, ni « déjà dit », ni file d'attente, et la même chose serait à récrire dans chaque jeu.

## Décision

Un module générique **`dialogue`**, où **une réplique est une entité** :

- Un jeu nomme ses échanges (liste `talk`) et ses personnages (liste `speaker`). Un échange est une suite de `Line`, puis peut-être des `Choice` qui mènent à d'autres échanges.
- Une réplique, un choix ou un départ peut porter une `Condition` et (sauf le départ) un `Effect` sur **n'importe quel champ numérique**, comme `rules`. Pour plus, l'action de la réplique et un `rules.OnAction`.
- `Start` ouvre un échange sur une action. Plusieurs `Start` répondent à la même action : le plus prioritaire dont la condition tient l'emporte (la première rencontre, puis « le pont est fini ! », puis la phrase de tous les jours).
- `Conversation` est l'endroit où l'on parle. Un jeu peut en avoir deux : une boîte qui attend une touche et des pensées qui passent toutes seules (`Line.hold`) pendant qu'on joue.
- La boîte, ses mots et ses réponses sont les entités du jeu (`Said`, `SpeakerName`, `SpeakerFace`, `ChoiceRow`, `ShownWhile`). Les réponses sont des boutons de `ui.Menu` : clavier, manette, souris et doigt marchent sans rien de plus.

`text2d.Text` gagne `wrap`, la largeur à laquelle une ligne se coupe entre deux mots : sans elle, chaque langue et chaque écran demanderaient leurs retours à la ligne écrits à la main.

## Écarté

- **Un langage de script** (Ink, Yarn) : un second format à lire, à valider et à documenter, alors que le JSON du jeu a déjà ses schémas, ses listes et ses textes traduits. `gectl validate` signale aujourd'hui une réplique dont le texte ou l'échange n'existe pas.
- **Un graphe de nœuds avec un numéro par réplique** : les numéros se décalent dès qu'on insère une réplique. Ici, seuls les échanges ont un nom, et leurs répliques un ordre.
- **Plusieurs conditions par réplique** : une règle du jeu (`rules`) en fait un nombre ; on y reviendra si un jeu en souffre.

## Conséquences

- Une réplique coûte une entité et un texte par langue. Vingt répliques font une trentaine de lignes de JSON.
- La vitesse d'écriture dépend du nombre de lettres, donc de la langue : un scénario qui vérifie un dialogue passe les répliques avec `advance` plutôt que de compter les ticks.
- Ce qui a été dit (`times`) se garde avec `records.Record`, comme tout nombre.
