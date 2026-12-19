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
| Forge (palier 2) | Noir, Blanc, Bleu, Rouge prêté |
| Temple éteint (palier 2) | Noir, Blanc, Bleu, Jaune prêté |
| Cité figée (palier 3) | Noir, Blanc, Bleu, Vert, Rouge, Jaune, Orange prêté |
| Objet impossible (palier 3) | Noir, Blanc, Bleu, Vert, Rouge, Jaune, Violet prêté (l'Orange n'est pas garanti) |
| Toile (palier 4) | Tous, Rose prêté |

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

L'intérieur d'une graine géante : du bois, des racines, de la sève qui luit. Pouvoirs prêtés, sans coût :

- le Vert, dans la main droite ;
- l'anti-biomasse (Noir + Vert) ;
- la bulle-source (Blanc + Vert).

Le Bleu, déjà à lui, sert aussi ; la vue panoramique y est offerte. Tout ce qui pousse est du végétal **dessiné** : branches, liane, ronces, racines, arbre, en feuilles de croissance générées (12 images, de la pousse à la plante faite). La forme solide de chaque plante suit sa pousse. Il n'y a plus de barres.

| Salle | Ce qu'il faut faire | Pouvoir | Ce qu'on y gagne |
| --- | --- | --- | --- |
| 1. La chute dans la graine | Tomber entre les racines ; un bourgeon au bord d'un gouffre | Vert seul | Le geste de faire pousser |
| 2. La branche-pont | Tenir le Vert sur le bourgeon : une branche s'étire par-dessus le gouffre, se ramifie, se couvre de feuilles ; on marche dessus | Vert seul | |
| 3. La pente de la liane | Un mur de 500 unités : une liane grimpe la pente en ouvrant six larges feuilles, chacune une marche (un saut chargé) | Vert seul | |
| 4. La racine de sève | Une racine pendue au plafond nourrit une branche, au-delà des ronces, par-dessus le second gouffre. Le Vert la fait gonfler, mais la sève se retire dès qu'on la lâche. Une bulle-source posée dessus la garde pleine. | **Blanc + Vert** | |
| 5. Les ronces | Des ronces barrent le couloir. Le Vert les ferait pousser ; le trou noir ne les touche pas (c'est du vivant, pas de la matière) ; seule l'anti-biomasse les fane. On passe, puis on franchit le gouffre sur la branche que la source tient. | **Noir + Vert** | |
| 6. Le noir des racines | Une galerie sombre, quatre graines pareilles, trois sèches. Le Bleu (main gauche) montre celle qui vit. Grandie, sa racine descend dans la roche et fend le mur de la galerie du bas, où l'on se laisse tomber par un puits. | **Bleu**, pouvoir d'avant, puis Vert | |
| 7. Le cœur | Faire pousser l'arbre-monde sous ses pieds : sa couronne le soulève jusqu'au fragment | Vert | Le fragment |

**Moteur** : rien de nouveau. Les images de croissance sont générées par `make_assets.py` (`plant_branch`, `plant_vine`, `plant_briar`, `plant_root`, `plant_split`, `plant_tree`). Chaque plante porte sa pousse (`rules.Number`, 0 à 11) sur la couche de collision `plant`. Le Vert, la bulle et l'anti-biomasse la changent (`area2d.Area`). L'image suit la pousse (`sprite2d.FrameBind`), le solide aussi (`bind`).

## La Forge (Rouge)

Un réacteur scellé, taillé dans une roche rouge, où il faut détruire avec précision. Pouvoirs prêtés :

- le Rouge, dans la main droite ;
- le trou instable (Noir + Rouge) ;
- la coupe froide (Blanc + Rouge).

Le Blanc du tutoriel sert d'une façon neuve : le laser rebondit sur une barrière (règle transverse).

| Salle | Ce qu'il faut faire | Pouvoir |
| --- | --- | --- |
| 1. Les sceaux | Vaporiser deux murs de roche | Rouge seul |
| 2. La porte | Le rayon la traverse sans dommage. Seule la réaction en chaîne de la matière instable entassée à son pied la fait fondre. | Rouge seul |
| 3. La découpe | Un bloc trop haut pour être sauté : y tailler un passage | Rouge seul |
| 4. Le gardien | Une construction au bout d'un couloir. Son tir repousse le joueur, et le laser du joueur ne le chauffe pas (il refroidit plus vite). Un mur de Blanc dressé devant son canon lui renvoie son propre tir : il surchauffe et saute. Une bulle posée derrière soi remplace le mur (une seule barrière). | **Rouge + barrière du Blanc** |
| 5. Le lingot | Un bloc de métal forgé, deux fois plus haut que lui. Le rayon ne fait que chauffer sa face ; le trou noir est trop petit (rayon 90, il faut 200). Le trou instable l'avale. | **Noir + Rouge** |
| 6. La trémie | Des pierres instables sur une plaque, haut au-dessus du sol. Le rayon chauffe la plaque sans l'entamer, et sa chaleur fait sauter les pierres sur place, loin de la porte basse ; la Forge recharge sa trémie. La coupe froide tranche la plaque : les pierres tombent au pied de la porte, et le rayon les y fait sauter. | **Blanc + Rouge**, puis Rouge |
| 7. Le réacteur | Le cœur s'éteint, le fragment entre dans la main | |

**Moteur** : rien de nouveau. Le rayon chauffe ce qui entoure sa coupe (`area2d.Area` sur `beam2d.Heat`), d'après la fiche (« découpe sans faire exploser la matière instable autour »). La plaque est un terrain de la couche `seam`, sur lequel les deux rayons s'arrêtent mais que seule la coupe froide creuse. Le gardien a une nouvelle couche de collision, `guardian`.

## Le Temple éteint (Jaune)

Un temple solaire noir, dont les mécanismes n'ont plus d'énergie. Pouvoirs prêtés :

- le Jaune, dans la main droite : une lumière autour de la main ;
- la lampe (Blanc + Jaune) : une source de lumière dans une bulle, posée où l'on veut ;
- la lumière noire (Noir + Jaune).

| Salle | Ce qu'il faut faire | Pouvoir |
| --- | --- | --- |
| 1. La nef noire | La lumière montre les fresques des murs. Des ombres vivantes, deux yeux pâles dans le noir, sont attirées par elle et se tiennent à son bord. Un mécanisme mort devant la porte se réveille dans la lumière, et la porte monte. | Jaune seul |
| 2. La grille | Une grille barre le chemin. Derrière, à 400 de là, un mécanisme mort, trop loin pour la lumière de la main. La lampe passe entre les barreaux et se pose près de lui : il s'éveille, la grille monte. | **Blanc + Jaune** |
| 3. Les ombres solides (fiche, 2) | Une idole de pierre pendue au plafond. Son ombre, solide, se tient de l'autre côté de l'idole par rapport à la lumière la plus proche. La lumière de la main la fait tourner, hors d'atteinte. La lampe posée près de l'idole la fixe en marche, contre le mur, d'où l'on saute au couloir haut. | **Blanc + Jaune** |
| 4. La porte de la nuit | Un œil d'or au-dessus de la grille, ébloui par un cristal solaire qui brûle à côté : tant qu'il voit clair, la grille reste fermée. La lumière noire posée sur lui fait la nuit : il se ferme. | **Noir + Jaune** |
| 5. La lentille (fiche, 3) | Une lentille pendue au milieu d'une grande salle renvoie la lumière à l'opposé de sa source. Trois récepteurs : (a) derrière un pilier, par le miroir de la voûte, en se tenant sous la lentille ; (b) en haut à droite, la lampe basse à gauche ; (c) au fond d'une fosse sous une grille, la lampe au-dessus de la lentille (la main n'y monte jamais). | Jaune, **Blanc + Jaune** |
| 6. Le sanctuaire (fiche, 4) | Des rayons partent des récepteurs vers le grand soleil du sanctuaire, qui tourne et brûle. Les lampes s'allument une à une, le noir devient or, la caméra recule. Le fragment entre dans la main. | |

**Moteur** : rien de nouveau. Les ombres solides et la visée de la lentille sont des `follow2d.Follow` vers la lumière la plus proche (`toward`, `nearest`), avec `ahead` négatif. Le rayon de la lentille est un `beam2d.Beam` dont la portée suit cette distance. Deux couches de collision s'ajoutent : `receiver` et `temple_mirror`.

## La Cité figée (Orange)

Une ville arrêtée à l'instant de sa chute, au crépuscule : des tours penchées derrière les rues, des morceaux d'immeubles et de la poussière immobiles en l'air. Pouvoirs prêtés :

- l'Orange, dans la main droite : il fait passer des heures en quelques secondes ;
- le retour du temps (Noir + Orange) ;
- l'horloge dans une bulle (Blanc + Orange), qui travaille seule là où on la pose.

Le Blanc du tutoriel y sert d'une façon neuve : rien du dehors n'atteint ce qui est dans une bulle, le temps non plus (fiche Orange, « Règle »).

| Salle | Ce qu'il faut faire | Pouvoir |
| --- | --- | --- |
| 1. Le seuil | Deux vieux murs barrent la rue. L'Orange les use : ils noircissent, se fendent, tombent en poussière. | Orange seul |
| 2. Les ruines (fiche, 1) | Le pont est tombé dans un gouffre, et ses six pierres sont restées en l'air, en pleine chute. Noir + Orange tenu sur une pierre remonte son temps : elle remonte, se redresse, se pose à sa place dans un choc de pierre, et tient. On reconstruit le pont pierre par pierre, en marchant sur chaque pierre posée. | **Noir + Orange** |
| 3. Les engrenages (fiche, 2) | Une grille se lève quand on accélère son engrenage, mais un contrepoids la fait retomber dès qu'on lâche, bien avant qu'on l'atteigne. L'horloge posée sur l'engrenage le fait tourner seule, et sa bulle tient le contrepoids dehors. Entre les deux, un grand pendule balaie le passage et rejette le joueur. Une bulle du Blanc au sommet de sa course : il y entre, son temps s'arrête, il reste là-haut, et l'on passe dessous. | **Blanc + Orange**, puis le Blanc |
| 4. Le gardien (fiche, 3) | En entrant, la caméra recule : le gardien se tient devant le cadran de la grande horloge. Elle remonte sans cesse son temps : un filet de temps bleu va d'elle à lui. Ce que l'Orange lui fait s'efface aussitôt, et il rejette le joueur. L'horloge en bulle posée sur lui coupe le filet, et son temps file : il se fend, s'effrite, tombe en poussière. La grande horloge s'arrête. | **Blanc + Orange** |
| 5. La fin (fiche, 4) | Le fragment entre dans la main. Les aiguilles de la grande horloge se mettent à filer en avant : les tours se penchent et tombent, les morceaux en l'air et le pont chutent, la poussière retombe. | |

**Moteur** : `tween2d.Track` a un nouveau champ, générique, `clock` : une piste qui se joue au rythme d'un nombre plutôt qu'en comptant ses ticks. Ce qui accélère, arrête ou fait reculer ce nombre fait de même avec la piste. Exemples : un pendule qui balance à son propre temps, une porte qui suit son engrenage. Le temps du pendule et celui des aiguilles de l'horloge sont des `rules.Number` avancés par des `area2d.Area`, qu'une bulle tient dehors. Les pierres, l'engrenage et le gardien vieillissent par `spawner2d.Remains.age`, sur lequel agissent l'Orange, le retour et l'horloge. La bulle de l'horloge (Blanc + Orange) porte maintenant un disque `shield` : rien du dehors n'atteint ce qu'elle contient. Trois couches de collision s'ajoutent : `clockwork`, `ancient` et `clock_hand`.

## L'Objet impossible (Violet)

Une forme qui n'a pas de sens en deux dimensions. Ses murs sont des cubes vus à la fois d'en haut et d'en bas, et de grands losanges de lumière liés l'un dans l'autre (le motif du Violet) y respirent. Ses salles existent dans deux plans superposés. L'autre plan se voit en transparence, violet et sombre ; rien de ce qu'il contient ne touche le joueur. Pouvoirs prêtés :

- le Violet, dans la main droite : il fait passer dans l'autre plan, et dans la structure il permet d'en revenir ;
- le portail (Blanc + Violet), posé au pointeur : un seul à la fois, et ce qui y entre change de plan, le joueur comme les choses ;
- le portail brisé (Noir + Violet).

Les choses aussi sont dans un plan ou dans l'autre, et seul un portail les fait passer (fiche, « Ce qu'il touche »). À chaque changement de plan, un anneau violet part du joueur, et les deux plans échangent leur place en douceur.

| Salle | Ce qu'il faut faire | Pouvoir |
| --- | --- | --- |
| 1. Les deux plans (fiche, 1) | Un mur dans le premier plan, un mur dans l'autre, un gouffre dans le premier : on passe de l'un à l'autre pour les contourner. | Violet seul |
| 2. Le transfert (fiche, 2) | Une porte, dans les deux plans, ne se lève que si quelque chose pèse sur une plaque au fond d'une fosse ; fosse et plaque n'existent que dans le premier plan. Le seul bloc est dans l'autre plan, sur un sol qui passe au-dessus de la fosse. On le pousse jusque-là, on ouvre un portail devant lui, et on pousse encore : il passe dans le premier plan et tombe sur la plaque. On peut le suivre par le portail ; on sort de la fosse d'un saut chargé. | **Blanc + Violet** |
| 3. Les errants (fiche, 3) | Dans le couloir, dans le premier plan, des êtres de losanges de lumière viennent au joueur et le repoussent ; dans l'autre plan, un mur. Ils suivent les vivants, même depuis l'autre plan, et passent par les portails. On ouvre un portail derrière soi, ils nous y poussent : on est dans l'autre plan. Ils y viennent par le portail et nous repoussent encore. On brise le portail, puis le Violet seul nous ramène, seuls. Ils restent dans l'autre plan, fantômes qui nous suivent sans rien toucher. | **Blanc + Violet**, puis **Noir + Violet** |
| 4. La fin (fiche, 4) | Le fragment entre dans la main. Les plans se rejoignent : l'autre sol et ce qu'il porte prennent l'aspect du premier, les errants s'effacent, des anneaux violets partent du cœur. | |

**Moteur** : un correctif générique dans `terrain2d`. Une couche changée pendant un tick, après la construction du sol, ne comptait qu'au tick suivant pour les collisions ; elle compte maintenant tout de suite (test ajouté). Sans ce correctif, au changement de plan, un bloc qui tombait était repoussé hors du sol qu'il venait de quitter. Le reste se fait avec les modules existants :

- **Plan d'une chose.** Le plan d'une chose se compte depuis celui du joueur : c'est la parité de son plan de départ, du plan du joueur et de ses passages. Deux `bind` le calculent, et chaque passage ajoute 1 aux bornes du premier.
- **Collision et aspect.** Sa collision suit ce plan. Son aspect le suit en douceur, par `tween2d.Settle`.
- **Les portails.** Ils portent une nouvelle couche de collision, `portal`.

## La Toile (Rose)

Des îles de roche dans le vide. Derrière, la toile cosmique : des nœuds de lumière reliés par des filaments, qui respirent. Pouvoirs prêtés :

- le Rose, dans la main droite : un clic sur une chose, puis un clic sur une autre, les lie ;
- le grappin (Noir + Rose) ;
- le lien protecteur (Blanc + Rose).

Le Bleu, pouvoir d'avant, y revient : tenu avec le Rose, il montre la résonance. Un seul lien à la fois. Dans la Toile, le Rose porte plus loin (700).

| Salle | Ce qu'il faut faire | Pouvoir |
| --- | --- | --- |
| 1. Les filaments (fiche, 1) | Au bord de chaque gouffre, un nœud de lumière. Lier les deux nœuds d'un gouffre tend un pont de lumière, qui reste. Le second gouffre est trop large pour un lien : un nœud flotte en son milieu, et le premier pont tient quand on fait le second. | Rose seul |
| 2. Le grappin | Une falaise trop haute pour tout saut ; au-dessus de son bord, un nœud. Le lien qui attire s'y accroche et l'y emporte ; on lâche en passant, on se pose en haut. | **Noir + Rose** |
| 3. Le contrepoids (fiche, 2) | Au-dessus du gouffre suivant, un gardien de la Toile repousse les vivants : on ne peut ni l'approcher ni passer sur un pont. Avant lui, une lourde pierre et un trou dans le vide. On lie le gardien à la pierre, on pousse la pierre dans le trou : elle tombe et l'entraîne, sa lumière s'éteint. Une pierre poussée seule revient à sa place. On saute le trou (saut chargé), on tend le pont, on passe. | Rose |
| 4. Le vent | Au bout du couloir haut, un évent de résonance repousse le joueur, d'autant plus fort qu'il est près : on ne peut pas marcher jusqu'au puits du dôme. Le lien protecteur encaisse le vent à sa place : on avance et on tombe dans le dôme. | **Blanc + Rose** |
| 5. Le réseau (fiche, 3) | Dans le noir d'un dôme, cinq nœuds à peine visibles. Le Bleu tenu avec le Rose envoie ses particules vers le plus proche. Le Rose posé sur un nœud le relie au joueur : un filament part du nœud et le suit. Les cinq reliés, le dôme s'allume et le cœur s'ouvre : une image en petit de la fin, tout relié à lui. | **Bleu + Rose**, puis Rose |
| 6. La fin (fiche, 4) | Le fragment entre dans la main. Les filaments de la toile s'allument un à un. Sept courants de particules, une par couleur, partent de lui vers un même point, loin en haut : tous les guidages pointent vers un seul endroit. | |

**Moteur** : rien de nouveau. Le reste se fait avec les modules existants :

- **Les ponts** reconnaissent un lien par sa longueur à sa création (`tether2d.Tether.length`), et non par la distance du moment. Sinon, la pierre liée au gardien et poussée passerait par toutes les distances.
- **Le gardien** n'est entraîné que par un lien : sa vitesse vers le bas le fait lâcher son poste (`rules.Watch`), puis il tombe.
- **Le Rose** est senti là où il pointe, par une nouvelle couche de collision, `link`. Sa zone ne s'ouvre que pendant son usage (`bind`).
- **Les filaments du réseau** sont des rayons (`beam2d`) du nœud vers le joueur.

## Le retour des couleurs dans l'univers

Chaque fragment ajoute sa couleur à l'univers (GDD § 13). La première fois qu'on revient dans l'espace avec la nouvelle couleur, une vague part du personnage :

- deux anneaux de la couleur traversent le ciel ;
- des étincelles partent tout autour, un léger flash, un accord ;
- la caméra recule le temps de la vague ;
- derrière elle, les nébuleuses de la couleur apparaissent : bleutées, vertes, pourpres, dorées, orangées, violettes, roses. Le Bleu refroidit aussi les étoiles.

Dans la structure déjà, quand le fragment entre dans la main, la caméra se rapproche de la gemme qui arrive, puis un anneau de sa couleur et ses étincelles partent du personnage : la vague qu'il sera dans l'espace.

La sauvegarde garde ce qui a été montré : la vague ne se joue qu'une fois, et les fois suivantes les nébuleuses sont là d'emblée. Avec les sept couleurs, le ciel est plein de nébuleuses, comme le veut la fin du GDD.

## Ordre de travail

1. L'Observatoire : fait (`rules.Sequence`, le nouveau plan, les salles 3 à 6, les scénarios).
2. La Graine-monde : faite (les plantes dessinées, les salles 2 à 7, six scénarios).
3. La Forge : faite (le gardien, le lingot, la trémie, cinq scénarios).
4. Le Temple éteint : fait (la grille, les ombres solides, la porte de la nuit, la lentille, six scénarios), avec la vague de couleur dans l'univers.
5. La Cité figée : faite (les ruines, les engrenages, le gardien, la ville qui reprend sa chute, quatre scénarios).
6. L'Objet impossible : fait (les choses des deux plans, le transfert, les errants, les plans qui se rejoignent, trois scénarios).
7. La Toile : faite (les filaments, le grappin, le contrepoids, le vent, le réseau, cinq scénarios). Toutes les structures sont refaites.
