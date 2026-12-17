# Complete Universe — Les structures, salle par salle

Retours de Martin (17 décembre 2026) :

- l'Observatoire est trop simple, avec trop peu d'étapes et de réflexion ;
- ses plateformes bleues sortent de nulle part ;
- la Graine-monde fait pousser des barres au lieu de végétal.

Ses consignes :

- chaque structure présente les **combinaisons** de son pouvoir et les rend **nécessaires** ;
- elle reprend parfois des pouvoirs obtenus avant, sans devenir incompréhensible.

Une structure ne peut exiger que des pouvoirs obtenus à coup sûr (fiches, « Règles des structures »).

| Structure | Pouvoirs exigibles |
| --- | --- |
| Observatoire | Noir, Blanc (le tutoriel), Bleu prêté |
| Graine-monde (palier 2) | Noir, Blanc, Bleu, Vert prêté |

Une salle sert une idée. Le joueur la comprend par ce qu'il voit, et un texte court ne fait que nommer le geste la première fois.

## L'Observatoire (Bleu)

Un immense cristal bleu qui garde l'écho du Big Bang. Il est plongé dans le noir : seule la perception y montre quelque chose. Pouvoirs prêtés : le Bleu (main gauche) et ses deux fusions. On garde aussi le Noir et le Blanc du tutoriel. Il faut trois éclats pour ouvrir le cœur, un par épreuve de combinaison.

| Salle | Ce qu'il faut faire | Pouvoir | Ce qu'on y gagne |
| --- | --- | --- | --- |
| 1. Le puits et la salle d'entrée | Tomber, percevoir : les particules du Bleu éclairent les cristaux et montrent la direction | Bleu seul | Le geste de la perception |
| 2. Le couloir aveugle | Avancer dans le noir en suivant les particules : elles vont vers des lueurs posées sur le chemin, qu'on ramasse en passant | Bleu seul | |
| 3. Les éclats flottants | Un gouffre où flottent des éclats de cristal, invisibles dans le noir. La perception les éclaire et les rend solides quelques secondes : on les voit, facettes et lueur, et on saute de l'un à l'autre. Ils remplacent les rectangles bleus. | Bleu seul, rythme | |
| 4. La carte du ciel | Cinq puits descendent du sol. Quatre sont des impasses (une chute ramène à l'entrée de la salle), un seul mène plus loin. Au plafond, hors de vue, des étoiles gravées forment une flèche vers le bon puits. Elles ne s'allument qu'en vue panoramique. | **Noir + Bleu** (vue panoramique) | Éclat 1, au pied du bon puits |
| 5. Les gardiens invisibles | Un couloir bas que barrent trois gardiens invisibles : ils repoussent le joueur sans qu'on les voie. La zone d'analyse les révèle, et ils restent visibles. Seul un gardien vu peut être avalé par le trou noir. | **Blanc + Bleu** (analyse : le Blanc dans la main gauche, le Bleu dans la droite), puis le Noir | Éclat 2, au bout du couloir |
| 6. Les échos | Quatre cristaux suspendus dans des voûtes chantent chacun une note, dans un ordre, quand on entre. Il faut sauter dans leurs voûtes dans le même ordre. Une erreur fait une note grave, et ils rechantent. | Mémoire, saut | Éclat 3, derrière le cristal qui ferme la salle |
| 7. La galerie des voiles | Des murs de cristal qu'on ne traverse que pendant une perception | Bleu seul | |
| 8. Le puits des reflets, le cœur | Les trois éclats réveillent l'Observatoire : les reflets du puits restent solides. On monte jusqu'au cœur. | | Le fragment |

Le Bleu prêté ne cherche plus les éclats : il trahirait la réponse des épreuves. Il va vers les lueurs du chemin, puis vers le cœur.

**Moteur** : `rules.Sequence` et `rules.Step`, génériques (une suite d'actions dans un ordre donné : un code, une mélodie, des leviers ; une erreur la fait recommencer), pour les échos. Le reste se fait avec les modules existants :

- les étoiles de la carte suivent le zoom de la caméra (`bind`) ;
- les gardiens sentent la zone d'analyse par la couche de collision `scan`, que la zone ne porte que pendant son usage.

## La Graine-monde (Vert)

L'intérieur d'une graine géante : du bois, des racines, de la sève qui luit. Pouvoirs prêtés :

- le Vert, dans la main droite ;
- l'anti-biomasse (Noir + Vert) ;
- la bulle-source (Blanc + Vert).

Le Bleu, déjà à lui, sert aussi. Tout ce qui pousse est du végétal **dessiné** : lianes, branches, racines et ronces, en images de croissance générées, dont la forme solide suit la pousse. Il n'y a plus de barres.

| Salle | Ce qu'il faut faire | Pouvoir | Ce qu'on y gagne |
| --- | --- | --- | --- |
| 1. La chute dans la graine | Tomber entre les racines ; un bourgeon au bord d'un gouffre | Vert seul | Le geste de faire pousser |
| 2. La branche-pont | Faire pousser une branche par-dessus le gouffre : elle s'étire, se ramifie, puis porte le joueur | Vert seul | |
| 3. La liane du mur | Un mur trop haut : une liane qui pousse le long du mur sort des feuilles en marches | Vert seul | |
| 4. Les ronces | Des ronces vivantes barrent le passage et couvrent un pont de cristal fragile. Le trou noir arracherait le pont avec elles. Seule l'anti-biomasse les fait sécher sans rien abîmer dessous. | **Noir + Vert** | |
| 5. La graine hors d'atteinte | Une graine de l'autre côté d'une paroi de verre, trop loin pour la zone du Vert. On porte la bulle-source jusqu'à elle à travers une fente ; elle pousse en racine qui ouvre la paroi. | **Blanc + Vert** | |
| 6. Le labyrinthe de racines | Un dédale sombre de racines. Le Bleu, avec le Vert dans l'autre main, montre où est la sève (la graine qui ouvre la sortie) ; la vue panoramique aide à voir le dédale. | **Bleu + Vert** (pouvoir d'avant) | |
| 7. Le cœur | Faire pousser l'arbre-monde lui-même : il soulève le joueur jusqu'au fragment | Vert | Le fragment |

**Moteur** : les images de croissance sont générées par `make_assets.py` (une plante par étape de pousse), et la forme solide suit la pousse (`bind`). Il n'y a pas de nouveau module, sauf si les images ne suffisent pas.

## Ordre de travail

1. L'Observatoire : fait (`rules.Sequence`, le nouveau plan, les salles 3 à 6, les scénarios).
2. La Graine-monde : les images de croissance, les salles, les scénarios, puis une PR.
