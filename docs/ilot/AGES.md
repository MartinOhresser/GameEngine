# Îlot — Les âges de l'île

Le déroulé de la partie, âge par âge (ébauche 1, 21 décembre 2026). Les systèmes cités (délégation, outils de gestion, points de vue, beauté) sont décrits dans [GDD.md](GDD.md). Les durées sont des cibles, pour un total d'environ 20 heures.

## Vue d'ensemble

| Âge | Nom | Titre du joueur | Habitants | Durée | Ce qui change tout |
| --- | --- | --- | --- | --- | --- |
| 0 | Le naufrage | Naufragé | 1 → 3 | 45 min | survivre, puis réparer la première épave |
| 1 | La pierre | Chef de famille | 3 → 12 | 1 h 30 | montrer un geste à quelqu'un (délégation 2) |
| 2 | Le fer | Chef de village | 12 → 40 | 2 h | ateliers et contremaîtres (délégation 3) |
| 3 | L'argent et l'or | Maire | 40 → 120 | 2 h 30 | la monnaie, les salaires, le marché, l'export |
| 4 | Les navigateurs | Gouverneur, puis Roi | 120 → 400 | 3 h | lois et décrets (délégation 5), digues et ponts |
| 5 | La vapeur | Empereur, ou Premier consul | 400 → 1 500 | 3 h | machines (délégation 4), pollution, choix du régime |
| 6 | L'électricité | Président | 1 500 → 6 000 | 3 h | la nuit éclairée, la bourse, les tours |
| 7 | Le numérique | Magnat | 6 000 → 20 000 | 2 h 30 | entreprises, données, tourisme de luxe |
| 8 | Le sommet | Le plus riche du monde | — | 30 min | la dernière marche, l'épilogue, le jeu libre |

Les nombres d'habitants affichés comptent toute l'île. Environ 300 au plus vivent un par un ; au-delà, ce sont des quartiers simulés en bloc (voir [GDD.md](GDD.md), §6).

## Trois actes, trois sorties

La partie est découpée en trois actes, et chacun est un jeu complet qu'on peut sortir seul. Chaque âge est décrit en données (un fichier JSON par âge : ressources, bâtiments, conditions, textes), donc ajouter un âge ne touche pas aux autres.

| Acte | Âges | Durée | Ce qu'il raconte | Sa fin |
| --- | --- | --- | --- | --- |
| **I — L'île** | 0 à 3 | 6 h environ | du naufrage à la monnaie : survivre, fonder, organiser, échanger | la banque de l'île et l'entrée au classement mondial |
| **II — La mer** | 4 et 5 | 6 h | les navigateurs et la vapeur : gouverner, commercer, industrialiser | l'exposition universelle |
| **III — Le monde** | 6 à 8 | 6 h | l'électricité, le numérique, le sommet | la première fortune du monde, l'épilogue |

Pour tester et équilibrer, chaque âge a une **scène de départ** : une île déjà bâtie jusqu'à cet âge, avec ses habitants et ses réserves. Le jeu propose aussi « nouvelle partie à l'âge N » une fois l'âge atteint.

---

## Âge 0 — Le naufrage

*L'aube, une plage, une épave. Personne.*

**L'âge 0 est le tutoriel**, sans le dire. Chaque besoin apprend une commande ou un système : la soif apprend à regarder et utiliser (la source), la faim à pêcher, la nuit à bâtir (l'abri), le froid à faire un feu, l'épave à construire en plusieurs étapes, et le carnet sert de premier outil de gestion. Il n'y a ni fenêtre d'aide ni texte long : une invite discrète, et les pensées du personnage écrites dans le carnet.

- **Le joueur fait** : ramasser du bois flotté, des noix de coco et des coquillages ; pêcher à la main dans les flaques, puis avec une canne de fortune ; allumer un feu ; fabriquer un abri, puis une cabane ; explorer l'île.
- **Les ressources** : bois flotté, fibres, pierre, poisson, noix de coco, eau douce (la source sur la colline).
- **Ce qu'on bâtit** : un feu de camp, un abri de palmes puis une cabane (celle qui restera jusqu'à la fin), un séchoir à poisson, un récupérateur de pluie.
- **Le premier projet** : la petite épave du récif. On plonge pour récupérer des planches et des cordes, et on répare la coque sur la plage, morceau par morceau. Une fois réparée, la barque permet d'aller au large, et au loin un radeau dérive : on y trouve **Maëlle**, la première rescapée.
- **Délégation** : aucune. Maëlle aide d'elle-même au feu et à la cueillette, ce qui prépare l'âge suivant.
- **Point de vue** : le rocher au sommet de la colline.
- **Outil de gestion** : le carnet de cuir trouvé dans l'épave, qui sert de journal, de plans et d'inventaire.
- **L'ambiance** : turquoise et sable ; vagues, mouettes, guitare seule.
- **Pour passer à l'âge suivant** : la cabane est bâtie, Maëlle est sauvée et le feu ne s'éteint jamais (de quoi le nourrir pendant trois jours). L'œuvre de fin d'âge est **le grand feu** sur la plage, visible de la mer, qui attire un deuxième radeau. Viennent ensuite le premier accéléré et le titre de Chef de famille.

## Âge 1 — La pierre

*Un hameau autour d'un feu.*

- **Le joueur fait** : tailler la pierre (haches, pointes), couper du bois, cueillir, planter un potager, pêcher au filet dans le lagon, fumer le poisson, porter des charges.
- **Les ressources** : bois, pierre taillée, argile, fibres, poisson, fruits, légumes, herbes médicinales, cuir de chèvre (les chèvres sauvages de la colline).
- **Ce qu'on bâtit** : des huttes, un fumoir, un potager, un enclos à chèvres, un four d'argile (poteries), un ponton de bois, un premier chemin.
- **Délégation 2 (Montrer)** : on fait le geste une fois devant un habitant, et il le reprend dans la zone qu'on lui désigne. Son efficacité suit sa compétence, qui monte avec la pratique.
- **Les habitants** : les épaves de la côte nord (trois à réparer) ramènent **Joss**, un vieux marin qui sait réparer les coques, une herboriste, un enfant, une famille.
- **Agrandir l'île** : défricher la forêt de l'est (en replantant, sinon la colline s'érode) et tracer les premiers chemins.
- **Économie** : troc entre habitants et dons. Le carnet affiche la « valeur » des réserves.
- **Point de vue** : une plateforme dans le grand arbre.
- **L'ambiance** : ocre et vert ; tambours, flûte, rires autour du feu.
- **Pour passer à l'âge suivant** : 12 habitants, de la nourriture pour tous sur une saison et une veine de minerai trouvée dans la falaise. L'œuvre de fin d'âge est **le cercle de pierres** sur la colline, un calendrier des saisons. Titre suivant : Chef de village.

## Âge 2 — Le fer

*Un vrai village, des ateliers, la fumée d'une forge.*

- **Le joueur fait** : miner, fondre, forger (un mini-jeu de frappe en rythme qui fige l'image au contact), faire de la charpente, poser les pièces des chantiers. Il passe de plus en plus de temps à organiser.
- **Les ressources** : minerai de fer, charbon de bois, lingots, outils, planches, tuiles, blé, farine, pain, laine.
- **Ce qu'on bâtit** : une mine, une fonderie, une forge, une scierie, des maisons de pierre et de bois, un moulin à vent, des champs en terrasses, un four à pain, une cabane de pêcheurs, des bateaux de pêche, une tour de guet.
- **Délégation 3 (Organiser)** : des bâtiments à métiers, des contremaîtres, des quotas, des priorités et des stocks. On voit les premières chaînes de production : minerai → fonderie → forge → outils.
- **Agrandir l'île** : terrasses sur les pentes, quais de bois, carrière (qui creuse la colline en gradins).
- **Économie** : le troc s'organise autour d'un entrepôt commun. Apparaissent les premiers besoins de confort : meubles, outils, vêtements.
- **Point de vue** : la tour de guet.
- **Outil de gestion** : le tableau d'atelier, où l'on accroche les ordres de travail, et un registre des habitants.
- **L'ambiance** : pierre grise, cuivre, fumée bleue ; marteaux, moulin qui grince, chants de travail.
- **Pour passer à l'âge suivant** : 40 habitants, toutes les chaînes du fer en marche, et la découverte d'un filon d'argent et d'or au cœur de la mine. L'œuvre de fin d'âge est **le phare de pierre**. Titre suivant : Maire.

## Âge 3 — L'argent et l'or

*La monnaie change tout : l'île devient un marché.*

- **Le joueur fait** : surtout gérer. Il frappe la première pièce lui-même (une cinématique jouable), négocie avec les premiers navires marchands, fixe les impôts et préside le conseil. Il garde quelques gestes : pêcher, visiter les chantiers, discourir sur la place.
- **Les ressources** : argent, or, pièces de monnaie, bijoux, vin, épices de la serre, verre.
- **Ce qu'on bâtit** : un atelier de frappe, un orfèvre, une halle du marché, une mairie, un entrepôt du port, une taverne, une école, des rues pavées, un port de pierre.
- **La monnaie** : les salaires remplacent les faveurs (embaucher au lieu de convaincre). Viennent les prix, un impôt réglable, un budget de l'île et une trésorerie personnelle du joueur.
- **L'export** : les navires marchands passent selon un calendrier et achètent les surplus aux prix du monde. Le joueur entre au **classement mondial des fortunes**, au bas de la liste.
- **Agrandir l'île** : le port de pierre, et les premiers remblais derrière les quais.
- **Gouvernance** : un conseil de village de cinq habitants qui votent les grands projets. Le joueur propose et convainc.
- **Point de vue** : la lanterne du phare.
- **Outil de gestion** : le registre des comptes et le bureau du maire.
- **L'ambiance** : or chaud, pavés mouillés ; cloche de la mairie, criée du port, accordéon.
- **Pour passer à l'âge suivant** : 120 habitants, un commerce régulier avec trois routes maritimes et une trésorerie de 10 000 pièces. L'œuvre de fin d'âge est **la banque de l'île**. Titre suivant : Gouverneur.

## Âge 4 — Les navigateurs

*L'île devient une puissance de la mer.*

- **Le joueur gère** des flottes, des routes, des comptoirs et des lois. Ses gestes deviennent rares et solennels : baptiser un navire, poser la première pierre, être couronné.
- **Les ressources** : navires, cartes, toile, cordages, livres, tabac, sucre, porcelaine, crédits bancaires.
- **Ce qu'on bâtit** : un chantier naval, une université, un palais, une place royale, des jardins, une bibliothèque, un théâtre, une douane, des digues et des moulins à eau.
- **Délégation 5 (Gouverner)** : des décrets valables pour toute l'île (« un jour de fête par semaine », « exporter tout surplus de sucre », « les nouvelles maisons en pierre seulement »). Viennent aussi les guildes, qui gèrent elles-mêmes un métier, et des ministres, qui sont des habitants nommés.
- **Le commerce** : sur une carte du monde, on ouvre des routes vers des comptoirs. Le monde est abstrait : on ne le visite pas, on y envoie des navires. Chaque voyage a ses risques, tirés au hasard (tempêtes, pirates, cargaison avariée), et ses contrats.
- **Agrandir l'île** : digues et polders sur le lagon, et les îlots voisins reliés par des ponts. L'île double de surface.
- **Le couronnement** : à mi-âge, le conseil propose la couronne. Le joueur devient Roi, ce qui débloque les décrets et le palais.
- **Le tourisme** commence : des voyageurs viennent voir la belle île.
- **Point de vue** : un ballon captif au-dessus du palais.
- **Outil de gestion** : la grande carte sur la table du palais.
- **L'ambiance** : blanc et bleu marine, voiles et drapeaux ; orchestre, coups de canon de salut.
- **Pour passer à l'âge suivant** : 400 habitants, cinq comptoirs et un ingénieur venu du continent avec les plans d'une machine à vapeur. L'œuvre de fin d'âge est **l'arsenal royal**.

## Âge 5 — La vapeur

*Les cheminées, le rail, la suie : la richesse explose, la beauté souffre.*

- **Le joueur gère** des usines, des machines, l'énergie et la main-d'œuvre. Il visite les usines (on y trouve des gestes d'ingénieur : régler une machine, réparer une fuite).
- **Les ressources** : charbon de mine, acier, vapeur, machines, textiles, conserves, rails, verre industriel.
- **Ce qu'on bâtit** : une mine de charbon profonde, une aciérie, des usines (textile, conserverie), des chalutiers à vapeur, un chemin de fer autour de l'île, une gare, des cités ouvrières, un télégraphe, une usine à gaz (l'éclairage des rues).
- **Délégation 4 (Automatiser)** : les machines remplacent les gestes répétitifs. Une conserverie fait le travail de dix pêcheurs, mais il faut des ouvriers, du charbon et de l'entretien.
- **Choix du régime** : au milieu de l'âge, une grève générale et des pétitions forcent un choix. Le joueur devient soit **Empereur** (empire commercial, décrets forts, bonus sur la flotte et les colonies de commerce), soit **Premier consul** (république naissante, meilleur bonheur, bonus sur l'innovation). Ce choix change les titres suivants et quelques bâtiments.
- **Pollution** : la fumée assombrit le ciel (l'étalonnage de l'image change réellement), l'eau du port se trouble, les poissons s'éloignent et la beauté baisse. On peut choisir de garder des coins préservés.
- **Agrandir l'île** : un terre-plein industriel gagné sur la mer, une carrière géante et des tunnels.
- **Point de vue** : un dirigeable.
- **Outil de gestion** : les journaux (événements, prix, classement) et le télégraphe (ordres aux usines).
- **L'ambiance** : brique, suie, lumière au gaz ; sifflets de vapeur, cuivres, machines rythmées.
- **Pour passer à l'âge suivant** : 1 500 habitants, une première centrale électrique et le top 100 du classement mondial. L'œuvre de fin d'âge est **l'exposition universelle de l'île**.

## Âge 6 — L'électricité

*La nuit s'allume : tours, néons, bourse.*

- **Le joueur dirige** des entreprises, des quartiers, l'énergie et la bourse. Il est surtout dans son bureau en haut d'une tour, et descend en ville pour les inaugurations et pour pêcher le soir.
- **Les ressources** : électricité, pétrole (de la plateforme en mer), béton, automobiles, appareils, médicaments, films.
- **Ce qu'on bâtit** : une centrale, un réseau électrique, des tramways puis le métro, des immeubles, des gratte-ciels, une bourse, un hôpital, un cinéma, un stade, un aéroport sur remblai, une plateforme pétrolière en mer.
- **Entreprises** : on fonde des sociétés (pêche, énergie, transports…), on en nomme les dirigeants, on les fait entrer en bourse et on rachète les concurrents du monde, qui sont abstraits. La fortune personnelle se détache du budget de l'île.
- **Gouvernance** : la république, présidée par le joueur, avec des élections. La popularité compte, et des partis représentent les habitants. Si le joueur a choisi l'empire, c'est une monarchie constitutionnelle, et le joueur reste Empereur avec un premier ministre.
- **Écologie** : les filtres, les égouts et les parcs commencent à réparer l'âge 5.
- **Agrandir l'île** : l'aéroport, des quartiers gagnés sur la mer et la ville en hauteur.
- **Point de vue** : un hélicoptère.
- **Outil de gestion** : le téléphone et un bureau avec vue.
- **L'ambiance** : béton, néon, nuit électrique ; jazz, puis pop ; klaxons et foule.
- **Pour passer à l'âge suivant** : 6 000 habitants, le top 10 du classement et le premier ordinateur de l'université. L'œuvre de fin d'âge est **la tour de l'île**, la plus haute du monde.

## Âge 7 — Le numérique

*Le verre, les données, et la nature qui revient.*

- **Le joueur décide** des investissements, des rachats, de la recherche et de l'image de l'île. Il fait peu de gestes, mais ils sont symboliques.
- **Les ressources** : puces (issues du sable de silice de l'île), données, logiciels, énergie solaire et éolienne, tourisme de luxe, brevets.
- **Ce qu'on bâtit** : des centres de données (refroidis par la mer), des campus, des éoliennes en mer, des fermes solaires, une usine de dessalement, des hôtels de luxe, une marina, des îles artificielles, une base de lancement.
- **Économie** : des start-up à financer, des rachats géants, des cours de bourse qui suivent les annonces, et le tourisme de luxe, qui récompense une île belle et propre.
- **Écologie** : on peut rendre l'île propre et la reverdir, avec une **renaturation** des terre-pleins de l'âge 5. La beauté devient la première source de revenus.
- **Agrandir l'île** : des îles artificielles en forme libre, une ville flottante et des fermes en mer.
- **Point de vue** : un drone, qu'on pilote librement.
- **Outil de gestion** : une tablette, et les écrans de la salle de contrôle.
- **L'ambiance** : verre, végétal, lumière froide et douce ; électronique douce, mais la guitare de l'âge 0 revient le soir.
- **Pour passer à l'âge suivant** : 20 000 habitants et la deuxième place du classement, juste derrière le dernier rival, un milliardaire de la tech fictif.

## Âge 8 — Le sommet

*La dernière marche, puis le retour au début.*

- **L'enjeu** : dépasser le dernier rival. Il faut un grand coup, un par voie de la fortune ([GDD.md](GDD.md), §7) :
  - **Produire : le lancement spatial** depuis la base de l'île, avec la fusée construite sur place ;
  - **Finance : le rachat** de l'empire du rival, une bataille boursière jouée sur plusieurs jours ;
  - **Prestige : l'île la plus convoitée du monde**, qui organise un grand événement (des jeux, une exposition, un sommet), pour que la valeur foncière de l'île dépasse tout.

  Le pari le plus facile est celui de la voie la plus développée, mais les trois restent possibles.
- **L'épilogue** : le joueur passe premier. On le retrouve à la cabane du début, au coucher du soleil, une canne à la main. L'accéléré final montre toute l'histoire de l'île depuis la plage, puis le générique se déroule sur les lumières de la ville.
- **Le jeu libre** : la partie continue sans fin, avec des défis optionnels (une île sans pollution, une île sans tour, une partie en 10 heures, collectionner toutes les espèces de poissons).

---

## Ce que chaque âge apporte au joueur

| Âge | Gestes nouveaux | La première fois, à la main | Délégation | Outil de gestion | Point de vue | Véhicule |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | pêcher, cueillir, réparer | la coque de la barque | — | carnet | rocher de la colline | barque |
| 1 | tailler, planter, filet | le premier filet noué | montrer | carnet | grand arbre | pirogue |
| 2 | miner, forger, charpenter | le premier lingot coulé | organiser | tableau d'atelier | tour de guet | charrette |
| 3 | négocier, présider | la première pièce frappée | embaucher (salaires) | registre, bureau | phare | voilier |
| 4 | baptiser, être couronné | la quille du premier navire | gouverner (décrets) | carte du palais | ballon captif | galion |
| 5 | régler, réparer une machine | la première machine à vapeur | automatiser | journaux, télégraphe | dirigeable | train |
| 6 | inaugurer | le premier réseau électrique | entreprises | téléphone | hélicoptère | voiture, métro |
| 7 | investir, annoncer | la première ligne de code | rachats | tablette | drone | yacht |

À tous les âges, l'œil du maître (un lieu où le joueur est présent travaille mieux) et les crises à régler sur place gardent le joueur dans les rues.
