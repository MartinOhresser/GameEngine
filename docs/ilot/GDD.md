# Îlot — Document de conception (ébauche 1, 21 décembre 2026)

> Titre de travail. Ébauche à partir de l'idée de Martin du 21 décembre 2026 : un city builder en vue à la première personne sur une île fermée, de la pêche du naufragé jusqu'à la plus grande fortune du monde. Les détails de chaque âge sont dans [AGES.md](AGES.md), les questions ouvertes dans [DECISIONS.md](DECISIONS.md), le plan de travail dans [ROADMAP.md](ROADMAP.md). Les images de concept sont dans `img/`, et leur scène dans `concept/`.

![L'aube du naufrage](img/ilot-1-naufrage.jpg)
*Âge 0 : l'aube du premier jour, sur la plage du naufrage.*

![Le village à l'heure dorée](img/ilot-2-village.jpg)
*Âge 2 : l'heure dorée au village de l'âge du fer, depuis le ponton de pêche.*

![L'empire au crépuscule](img/ilot-3-empire.jpg)
*Âge 7 : la ville de l'empire au crépuscule, vue depuis la cabane du début.*

## 1. Le jeu en une phrase

Naufragé sur une île minuscule, on pêche pour survivre ; de geste en geste, puis de recrue en recrue, on y bâtit une civilisation entière, de l'âge de pierre à l'ère numérique, jusqu'à devenir la plus grande fortune du monde, **sans jamais quitter l'île**.

On commence avec ses mains : on pêche, on coupe, on porte, on construit. On finit avec sa tête : on embauche, on organise, on légifère, on investit. Le titre du joueur suit ce glissement : naufragé, chef de famille, chef de village, maire, roi, empereur, président, magnat (détail dans [AGES.md](AGES.md)).

## 2. Les piliers

1. **Faire, puis faire faire.** Chaque activité se fait d'abord soi-même, avec un geste en vue à la première personne, puis se confie à quelqu'un, puis s'organise, puis s'automatise, puis se gouverne. Deux règles gardent les mains du joueur utiles jusqu'à la fin (voir §5) :
   - **le premier, c'est toi** : toute nouveauté est fabriquée une fois à la main avant de pouvoir être confiée ;
   - **l'œil du maître** : là où le joueur est présent, on travaille mieux.

   Un empereur peut encore aller pêcher.
2. **Une île fermée.** Tout ce qu'on construit vient de l'île et de la mer autour. Le sol est rare : on agrandit en terrassant, en remblayant, en bâtissant en hauteur, en creusant. Les ressources vivantes (poissons, forêts, sol) se renouvellent si on les ménage.
3. **Contempler.** Il n'y a ni défaite ni minuteur. On a un cycle du jour et de la nuit, la météo, la musique et des belvédères à découvrir, et la pêche reste toujours un plaisir. La beauté de l'île compte dans le jeu : elle rend les habitants heureux et, plus tard, rapporte (tourisme, luxe).
4. **Une richesse qui se voit.** La fortune du joueur, c'est ce que vaut l'île : une île désirable vaut cher (voir §7). L'île change physiquement à chaque âge. Chaque passage d'âge se termine par un accéléré tourné depuis la plage du naufrage : on voit la ville pousser autour de la cabane du début.

## 3. Le monde

- **L'île** : quelques centaines de mètres au départ (une plage, une colline, une source, une petite forêt, des rochers), entourée d'un lagon, d'un récif et de la haute mer. Une seule carte, faite à la main et soignée, qui grandit pendant la partie.
- **La mer** : la pêche (côte, lagon, large), les épaves qui s'échouent, puis les routes de commerce. Le monde extérieur n'est jamais visité : on le voit par ses navires, ses lettres, ses journaux, sa bourse. Plus tard, il passe par Internet.
- **Le monde extérieur avance avec l'île** (proposition, voir [DECISIONS.md](DECISIONS.md)). Comme dans un jeu de civilisation, chaque âge de l'île a un monde au même âge : à l'âge du fer, les navires sont des voiliers, à l'âge industriel des vapeurs. Le classement des fortunes montre les plus riches de chaque âge, tous fictifs.
- **Le temps** : une journée dure environ 20 minutes de jeu, et quatre saisons font une année. On peut accélérer le temps (×2, ×4, ×8) dès que des habitants travaillent pour soi, ce qui est utile en mode gestion.

## 4. Les boucles de jeu

| Échelle | Durée | Ce qu'on fait | Ce qu'on gagne |
| --- | --- | --- | --- |
| Le geste | secondes | pêcher, couper, miner, porter, poser une pièce, parler | des ressources, de l'amitié, de l'expérience de métier |
| Le projet | 10 à 60 min | reconstruire une épave, bâtir un bâtiment, agrandir un rivage, terminer une recherche | un habitant, un métier, un plan, du terrain |
| L'âge | 1 h 30 à 3 h | remplir les conditions de l'âge suivant, puis son œuvre (un monument, une découverte) | un titre, des outils de gestion, un nouveau visage pour l'île |
| La partie | 20 h environ | remonter le classement mondial des fortunes | la première place, puis le jeu libre |

Au début, la boucle est presque entièrement faite de gestes. À la fin, c'est surtout des décisions : où bâtir, quelle loi, quel investissement. Les gestes deviennent des plaisirs qu'on choisit : la pêche du soir, la visite d'un chantier, le discours sur la place.

## 5. Faire, puis faire faire : la délégation

C'est le cœur du jeu. Chaque activité (pêche, bois, pierre, cuisine, charpente…) passe par cinq niveaux. Le joueur débloque chaque niveau par l'âge et le titre, et peut monter une activité sans les autres.

| Niveau | Ce que fait le joueur | Ce qu'il faut | Exemple : la pêche |
| --- | --- | --- | --- |
| 1. Faire | le geste lui-même, en vue FPS | un outil | lancer la ligne, ferrer, ramener |
| 2. Montrer | faire le geste une fois devant un habitant, qui le reprend dans une zone | un habitant libre, un outil pour lui | « Viens, je te montre » : il pêche au même endroit, moins bien que toi au début |
| 3. Organiser | poser un bâtiment, nommer un responsable, fixer des quotas et des priorités | un atelier, un contremaître | une cabane de pêcheurs : trois pêcheurs, un fumoir, un stock d'au moins 20 poissons |
| 4. Automatiser | installer une machine qui remplace ou multiplie les gestes | l'âge industriel ou plus tard, de l'énergie | un chalutier à vapeur, une conserverie |
| 5. Gouverner | une règle valable pour toute l'île | un titre politique | « La pêche au large est réservée aux bateaux de la coopérative », « Exporter tout surplus de conserves » |

- **Les compétences** : un habitant progresse dans un métier en le pratiquant. Le joueur aussi, et ses gestes deviennent plus rapides. Un maître pêcheur peut former les autres, ce qui fait gagner du temps au joueur.
- **Les outils de gestion changent avec l'âge et restent dans le monde.** Ce sont des objets qu'on prend en main, pas des menus abstraits : un carnet de cuir (âges 0 et 1), un tableau d'atelier (âge 2), un registre et un bureau de maire (âge 3), une carte sur la table du palais (âge 4), un télégraphe et des journaux (âge 5), un téléphone et un bureau en haut d'une tour (âge 6), une tablette et des écrans (âge 7). L'interface raconte elle aussi l'histoire.
- **Le premier, c'est toi.** Toute nouveauté (un bâtiment, une chaîne, une machine, une technologie) se fait une première fois à la main par le joueur, avec un geste propre à cette nouveauté. On ne peut la confier qu'ensuite. Exemples :
  - âge 1 : le premier filet noué ;
  - âge 2 : le premier lingot coulé ;
  - âge 3 : la première pièce frappée ;
  - âge 4 : la quille du premier navire, posée ;
  - âge 5 : la première machine à vapeur, montée pièce par pièce ;
  - âge 6 : le premier réseau électrique, branché ;
  - âge 7 : la première ligne de code d'une entreprise, tapée (un mini-jeu de rythme).

  Le geste FPS reste ainsi au cœur du jeu jusqu'à la fin, et ces premières fois sont les moments forts de chaque âge.
- **L'œil du maître.** Un atelier, un chantier ou une usine où le joueur est présent travaille mieux (+25 % par exemple), et un habitant à qui l'on parle reprend du cœur à l'ouvrage. Les crises se règlent sur place, en y allant : un incendie, une grève, une machine en panne, un navire en détresse, un bâtiment qui s'effondre. Marcher dans sa ville reste utile, même président.
- **La vue d'en haut, gagnée et non donnée.** Gérer une ville en vue FPS demande parfois du recul. Chaque âge offre un point de vue plus haut d'où l'on peut planifier : le sommet de la colline, la tour de guet, le phare, un ballon captif, un dirigeable, un hélicoptère, un drone. Le joueur reste dans le monde : il y monte, il regarde, il pose des plans, il redescend.

## 6. Les habitants

- **D'où ils viennent.** Aux âges 0 et 1, chaque épave réparée ramène des rescapés (un pêcheur, une herboriste, un vieux marin…). Ensuite, l'île attire selon sa prospérité et sa beauté, et il y a des naissances. Plus tard viennent des immigrants, des ingénieurs, des banquiers et des touristes.
- **Qui ils sont.** Chacun a un nom, un visage, un métier, des compétences, des besoins, une humeur et des liens avec les autres (famille, amitiés, rivalités). Une poignée de personnages ont une histoire qui court sur toute la partie. Exemples : Maëlle, la première rescapée, qui deviendra la conseillère du joueur ; le vieux Joss, marin, qui sait réparer les coques ; l'ingénieure Ada, à l'âge industriel ; un rival venu du continent à l'âge moderne.
- **Combien ils sont.** Environ 300 habitants au plus vivent un par un : ils ont un nom, on les voit et on leur parle. Au-delà, la ville est faite de **quartiers simulés en bloc** : un nombre d'habitants, des besoins, une production et une valeur foncière, avec des passants dessinés autour du joueur pour donner vie aux rues. Le compteur peut afficher 5 000 000 d'habitants (l'île agrandie et les îles reliées) sans que le moteur suive 5 000 000 d'entités, ce qui garde le jeu fluide sur téléphone.
- **Ce qu'ils veulent.** Les besoins forment une pyramide qui monte avec les âges : manger et s'abriter, puis le confort (meubles, eau courante), puis la sécurité et la santé, puis la culture (taverne, théâtre, école), puis le luxe et le prestige. Un habitant heureux travaille mieux, reste et attire d'autres habitants. Un habitant malheureux ralentit, puis part par le prochain bateau. On ne perd jamais la partie, mais on avance moins vite.
- **Leur vie.** Un emploi du temps (travail, repas, repos, fête), des trajets visibles sur l'île, et des conversations où l'on apprend des demandes, des idées de bâtiments ou des rumeurs du monde. Des fêtes de saison rythment l'année.

## 7. L'économie

- **Les ressources** s'ajoutent à chaque âge, de poisson, bois et pierre jusqu'aux métaux, au charbon, à l'électricité, aux puces et aux données (liste par âge dans [AGES.md](AGES.md)). Elles se transforment en chaînes de production visibles. Par exemple : minerai → fonderie → lingots → forge → outils ; or → atelier de frappe → pièces.
- **Avant la monnaie** (âges 0 à 2), on échange par troc entre habitants et on mesure la richesse en valeur des biens.
- **La monnaie** arrive à l'âge 3, quand on frappe l'or et l'argent de l'île. Viennent alors les salaires (embaucher au lieu de convaincre), les prix, les impôts, le marché, puis l'export par le port.
- **La fortune, c'est ce que vaut l'île.** La fortune du joueur compte sa trésorerie, plus la valeur de ce qu'il possède : terrains, bâtiments, stocks, entreprises, parts. Chaque parcelle a une **valeur foncière**, calculée et visible (une couleur, vue du point de vue en hauteur). Elle dépend de :
  - l'accès : chemins, port, rail, métro ;
  - les services : eau, marché, école, hôpital ;
  - le calme : pas d'usine ni de bruit à côté ;
  - la beauté autour : arbres, eau, monuments ;
  - la vue sur la mer.

  Rendre l'île agréable et désirable l'enrichit donc naturellement, sans morale ni jauge de bonheur à opposer à la richesse. La pollution, elle, fait baisser la valeur de ce qui l'entoure.
- **Trois voies vers la fortune**, que l'on mélange librement et qui laissent chacune une île différente :

  | Voie | Comment | Rythme | L'île qu'elle laisse |
  | --- | --- | --- | --- |
  | **Produire** | ateliers, mines, usines, export de biens | rapide, puis plafonne (ressources finies, pollution qui fait baisser la valeur) | une île-atelier, de cheminées et de quais |
  | **Prestige** | beauté, monuments, culture, tourisme, luxe | lente au début, puis la plus forte (la valeur foncière s'additionne) | une île-jardin, de villas et de parcs |
  | **Finance** | commerce, banque, bourse, rachats | volatile : des coups énormes et des krachs | une île-banque, de tours et de marinas |

  Aucune n'est la bonne. Les meilleures parties les combinent selon l'âge : on produit pour démarrer, on finance pour accélérer, et le prestige paie sur la durée.
- **Une fortune qui se voit.** La maison du joueur grandit avec elle : la cabane (qu'il garde toujours), une maison, une demeure, un palais, puis un penthouse. Sa salle des richesses aussi : un coffre, une chambre forte, une salle des marchés. On peut s'y promener et regarder l'accumulé, ce qui reste contemplatif.
- **Des rivaux, à chaque âge.** Le classement mondial des fortunes compte dix noms fictifs par âge (marchands, banquiers, barons de l'acier, rois du pétrole, géants de la tech). On y entre au bas de la liste à l'âge 3. Le plus riche de chaque âge est un **personnage** : il écrit, il se moque, il réagit. Il vend sur les mêmes marchés que l'île (les prix baissent), tente des rachats, débauche des ingénieurs. Le battre ferme l'histoire de l'âge, et le dernier est un milliardaire de la tech fictif.
- **Le marché mondial** : les prix d'export varient selon les âges et les événements (une bonne année pour l'épice, un krach). Plus tard s'y ajoutent la bourse et les entreprises qu'on fonde, rachète et fait entrer en bourse.

## 8. Une île fermée : écologie et beauté

- **Le terrain** est la ressource rare. On gagne aussi en hauteur (immeubles, tours) et en profondeur (mines, caves, métro).
- **Agrandir l'île se fait sur des sites prévus**, dessinés à l'avance dans la carte : terrasses, quais, digues, polders, ponts vers les îlots, terre-pleins, puis îles artificielles. Le joueur choisit lesquels réaliser, dans quel ordre et dans quel style (un polder en champs ou en quartier). C'est le joueur qui mène chaque chantier (« le premier, c'est toi » : il pose la première pierre de la digue), et chaque site a sa mise en scène. Cela garde l'île belle et la navigation simple à tenir à jour, et chaque agrandissement reste testable.
- **Les bâtiments évoluent sur place.** Une parcelle d'habitation passe de la hutte à la maison de pierre, puis de brique, puis à l'immeuble et à la tour, quand l'âge et les besoins le permettent. Pareil pour un atelier, qui devient une manufacture puis une usine, et pour un ponton, qui devient un quai puis un port. On démolit rarement : la ville change sous les yeux, ce que montrent les accélérés de fin d'âge. Côté travail, un kit de modèles par âge s'applique aux mêmes parcelles.
- **Le vivant se renouvelle** si on le ménage : stocks de poissons, forêts replantées, fertilité du sol, eau douce (source, pluie, puis dessalement).
- **La pollution**, de l'âge 5 à l'âge 6, salit l'air et l'eau : la pêche diminue, les habitants toussent et l'île est moins belle. Les âges 6 et 7 apportent les solutions : filtres, énergies propres, parcs.
- **La beauté** se mesure là où l'on est : végétation, propreté, architecture, vues dégagées, monuments. Elle fait monter la valeur foncière autour d'elle (§7), attire de nouveaux habitants et des touristes dès l'âge 4, puis le tourisme de luxe à l'âge 7. C'est le moteur de la voie du prestige.

## 9. Contempler

- **Le cycle du jour et de la nuit** : l'aube rose, la lumière dure de midi, l'heure dorée, les fenêtres qui s'allument, la nuit étoilée avec la lumière du phare.
- **La météo** : pluie, orage, brume du matin, vent qui fait onduler les herbes. Les saisons changent les couleurs et les poissons.
- **La pêche, toujours là** (voir §9 bis), avec son carnet de prises.
- **Les belvédères** : des points de vue à trouver, qui débloquent un plan de caméra pour le mode photo et le meilleur accéléré de fin d'âge.
- **La musique** grandit avec l'île : une guitare et des vagues au début, un orchestre à l'âge 4, des cuivres et des machines à l'âge 5, de l'électronique douce à l'âge 7. Le soir, elle se calme toujours.
- **Le mode photo**, et les **accélérés de fin d'âge**, toujours vus depuis la cabane du début.

## 9 bis. La pêche

C'est le geste emblème du jeu : le premier de la partie, le dernier de l'épilogue, et celui qu'on garde pour le plaisir.

- **Le geste.** On choisit un coin, on lance (la durée d'appui règle la distance), on attend en regardant l'eau et le bouchon. Ça mord : un son, une vibration de la manette, le bouchon qui plonge. On ferre au bon moment, puis on ramène en gardant la tension de la ligne dans une zone qui bouge, sans la casser. Le geste est court, lisible, et doux plutôt que difficile.
- **Les lieux et les moments.** Chaque espèce a ses lieux (plage, rochers, lagon, récif, large, port, et plus tard le bassin du parc), ses heures, sa météo et sa saison. Les appâts et les cannes s'améliorent avec les âges.
- **40 espèces**, dont 5 légendaires. Chacune a un modèle, une fiche dans le carnet (dessinée à la main dans le style de l'âge) et un record de taille. Les légendaires demandent un lieu, une heure et un temps précis, avec un indice donné par un habitant.
- **La pêche au fil des âges.** C'est d'abord de la nourriture (âges 0 et 1), puis un métier qu'on montre et qu'on organise, puis une industrie (chalutiers, conserverie). Elle reste toute la partie un loisir pour le joueur, avec un concours annuel de pêche (une fête de saison).
- **Les stocks** de chaque zone baissent quand on les surexploite et remontent quand on les laisse tranquilles. La pollution les fait fuir.

## 10. Le joueur en vue FPS

- **Le corps** : marcher, courir, sauter, nager, grimper aux échelles, s'asseoir, monter dans les véhicules des âges avancés (charrette, bateau, train, voiture, hélicoptère).
- **Les mains** : un outil visible en vue FPS (canne, hache, pioche, marteau, puis plume, tampon, téléphone). Le geste est court et lisible, et rend bien grâce aux sons, aux particules et à l'image qui se fige une fraction de seconde au contact.
- **Interagir** : on regarde quelque chose et on l'utilise. Une invite discrète s'affiche (« E — Pêcher », « E — Parler à Maëlle »).
- **Construire** : on choisit un plan dans le carnet, on voit un fantôme dans le monde, on le pose. Ensuite, le chantier progresse à vue : on y travaille soi-même ou on y envoie des ouvriers.
- **Les commandes** :
  - au clavier et à la souris : ZQSD ou WASD, souris, E pour interagir, Tab pour le carnet ;
  - à la manette : deux sticks, A pour interagir, Y pour le carnet ;
  - sur téléphone : deux sticks tactiles, un toucher pour interagir, une interaction automatique quand on regarde un objet, une visée assistée.
- **Le confort** : le champ de vision se règle, le balancement de la tête se désactive, et l'accélération du regard s'ajuste. Un point central peut s'afficher, et les changements de point de vue se font par fondu, pour éviter le mal des transports. Les sous-titres et la taille des textes se règlent.

## 11. Direction artistique

- **Un low poly stylisé et chaleureux**, comme un diorama : des formes simples, des matériaux riches (bois, pierre, laiton, tuile, verre) et une lumière très soignée. Ce style est beau et possible sans artiste : les modèles sont générés par des scripts, comme les images de `lueur` (voir [ROADMAP.md](ROADMAP.md)).
- **La lumière est la signature du moteur** (ADR 0015, puis 0016). Elle passe par des ombres douces, un ciel dynamique, un brouillard qui donne la profondeur, un halo sur les lumières chaudes, un étalonnage des couleurs propre à chaque âge, et des particules (fumées, écume, braises, poussière dorée).
- **Une palette par âge** :
  - âge 0 : turquoise et sable ;
  - âge 1 : ocre et vert ;
  - âges 2 et 3 : pierre grise et cuivre ;
  - âge 4 : blanc et bleu marine ;
  - âge 5 : brique, suie et lumière au gaz ;
  - âge 6 : béton, néon et nuit électrique ;
  - âge 7 : verre, végétal et lumière froide.
- **Le ressenti** : de petites animations partout, avec des voiles qui claquent, des drapeaux, des fumées et des oiseaux. Les impacts figent l'image une fraction de seconde, les explosions de mine font trembler l'écran, et chaque geste a son son.

## 12. Fin et jeu libre

Le jeu se termine quand le joueur passe premier au classement mondial. Une dernière scène le ramène à la cabane du début, au coucher du soleil, une canne à la main. L'accéléré final montre toute l'histoire de l'île : l'île que le joueur a faite.

L'épilogue ne juge pas, il raconte. Les journaux du monde décrivent l'île selon la part de chaque voie dans la fortune (§7) : « l'île-atelier qui fournit le monde », « l'île-jardin que tout le monde rêve de visiter », « l'île-banque où se décide la bourse », ou un mélange. Il y a trois textes d'épilogue et leurs combinaisons, sur la même image de fin. Ensuite, le jeu continue en mode libre, avec des défis comme une île sans pollution, une île sans tour ou une île en 10 heures.

## 13. Les plateformes

On vise d'abord le PC (Windows, Linux), puis Android et iOS, avec des réglages de qualité et une distance d'affichage réduite. Le web dépend de ce que conclut l'ADR 0016 sur SDL GPU et WebAssembly. Le jeu reste entièrement testable sans fenêtre, par scénarios, comme tous les jeux du moteur.
