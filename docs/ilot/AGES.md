# Îlot — Les âges de l'île

Le déroulé de la partie, âge par âge (ébauche 1 du 21 décembre 2026, revue par Martin le 23 décembre 2026). Les systèmes cités (délégation, outils de gestion, points de vue, beauté) sont décrits dans [GDD.md](GDD.md). Les durées sont des cibles, pour un total d'environ 20 heures.

## Vue d'ensemble

| Âge | Nom | Titre du joueur | Habitants | Durée | Ce qui change tout |
| --- | --- | --- | --- | --- | --- |
| 0 | Le naufrage | Naufragé | 1 → 3 | 1 h 30 | survivre, découvrir les gestes, confier les premières tâches, réparer la première épave |
| 1 | La pierre | Chef de famille | 3 → 40 | 1 h 30 | attribuer un rôle à quelqu'un (délégation 2) |
| 2 | Le fer | Chef de village | 40 → 200 | 2 h | ateliers et contremaîtres (délégation 3) |
| 3 | L'argent et l'or | Maire | 200 → 1 200 | 2 h 30 | la monnaie, les salaires, le marché, l'export, la police et la garde |
| 4 | Les navigateurs | Roi | 1 200 → 15 000 | 3 h | lois et décrets (délégation 5), exploration, l'île qu'on agrandit |
| 5 | La vapeur | Empereur | 15 000 → 100 000 | 3 h | machines (délégation 4), pollution, la révolution |
| 6 | L'électricité | Président | 100 000 → 1 000 000 | 3 h | la république, la nuit éclairée, la bourse, les tours |
| 7 | Le numérique | Magnat | 1 000 000 → 5 000 000 | 2 h 30 | entreprises, données, tourisme de luxe |
| 8 | Le sommet | Le plus riche du monde | — | 30 min | la dernière marche, l'épilogue, le jeu libre |

Les nombres d'habitants affichés comptent toute l'île. Environ 300 au plus vivent un par un ; au-delà, ce sont des quartiers simulés en bloc (voir [GDD.md](GDD.md), §6).

## Passer à l'âge suivant : réunir, puis bâtir

Chaque âge finit par une grande œuvre, et cette œuvre coûte **beaucoup de ressources**. On les réunit d'abord à la main ; ensuite, on construit des emplacements où des habitants récoltent et transforment à notre place.

| Âge | Conditions | Ressources à réunir | L'œuvre qui ouvre l'âge suivant |
| --- | --- | --- | --- |
| 0 | les deux cabanes bâties, Maëlle sauvée, de quoi nourrir le feu et se nourrir pendant une semaine | de quoi bâtir le grand feu et la maison en pierre | le grand feu sur la plage, puis **la maison en pierre** du joueur |
| 1 | 40 habitants, de la nourriture pour tous sur une saison, un filon de fer repéré dans la falaise | de quoi bâtir tout ce qui traite le fer : mine, fonderie, forge | **la forge** |
| 2 | 200 habitants, un an de réserves, toutes les chaînes du fer en marche, un filon d'argent et d'or trouvé dans la mine | de quoi bâtir une banque, et surtout son coffre-fort | **la banque de l'île** |
| 3 | 1 200 habitants, un an de réserves, 10 000 pièces en caisse | de quoi bâtir un port et un grand navire | **le port et le grand navire d'exploration** |
| 4 | 15 000 habitants, un an de réserves, cinq comptoirs, un ingénieur venu avec les plans de la machine à vapeur | de quoi bâtir la gare, le train, et les ponts ou tunnels vers d'autres îles | **la gare, le train, les ponts et les tunnels** |
| 5 | 100 000 habitants, un an de réserves, la révolution | de quoi bâtir une centrale électrique | **l'exposition universelle**, éclairée par la première centrale |
| 6 | 1 000 000 d'habitants, un an de réserves, une entreprise de l'île qui entre en bourse, le top 1 000 des fortunes du monde | de quoi se relier à l'internet mondial | **la tour de l'île** |
| 7 | 5 000 000 d'habitants, un an de réserves, la deuxième fortune du monde | de l'argent | le grand coup de l'âge 8 |

- **Un an de réserves** : à partir de l'âge 2, il faut de la nourriture et des matières premières pour un an. Les matières nouvelles de chaque âge s'ajoutent à la liste.
- **Une puissance militaire à tous les âges** : l'île doit toujours pouvoir se protéger. Le détail par âge est plus bas (« La défense de l'île »).

## Trois actes, trois sorties

La partie est découpée en trois actes, et chacun est un jeu complet qu'on peut sortir seul. Chaque âge est décrit en données (un fichier JSON par âge : ressources, bâtiments, conditions, textes), donc ajouter un âge ne touche pas aux autres.

| Acte | Âges | Durée | Ce qu'il raconte | Sa fin |
| --- | --- | --- | --- | --- |
| **I — L'île** | 0 à 3 | 7 h 30 environ | du naufrage à la monnaie : survivre, fonder, organiser, échanger | le grand navire d'exploration et l'entrée au classement mondial |
| **II — La mer** | 4 et 5 | 6 h | les navigateurs et la vapeur : gouverner, commercer, industrialiser | l'exposition universelle |
| **III — Le monde** | 6 à 8 | 6 h | l'électricité, le numérique, le sommet | la première fortune du monde, l'épilogue |

Pour tester et équilibrer, chaque âge a une **scène de départ** : une île déjà bâtie jusqu'à cet âge, avec ses habitants et ses réserves. Le jeu propose aussi « nouvelle partie à l'âge N » une fois l'âge atteint.

---

## Âge 0 — Le naufrage

> **Refait en découverte libre** (retours de Martin, décembre 2026) : voir [AGE0_LIBRE.md](AGE0_LIBRE.md), qui compte dès qu'elle dit autre chose que cette section.

*L'aube, une plage, une épave. Personne.*

**L'âge 0 est le tutoriel**, sans le dire. Chaque besoin apprend une commande ou un système : la soif apprend à regarder et utiliser (la source, l'eau à faire bouillir), la faim à pêcher, la nuit à bâtir (l'abri), le froid à faire un feu, l'épave à construire en plusieurs étapes, et le carnet sert de premier outil de gestion. Il n'y a ni fenêtre d'aide ni texte long : une invite discrète, et les pensées du personnage écrites dans le carnet.

- **Le joueur fait** : ramasser du bois flotté, des noix de coco et des coquillages ; pêcher à la main dans les flaques, puis avec une canne de fortune ; allumer un feu ; faire bouillir l'eau ; fabriquer un abri, puis deux cabanes ; démonter l'épave ; explorer l'île ; remplir ses réserves.
- **Les ressources** : bois flotté, fibres, pierre, poisson, noix de coco, eau douce (la source sur la colline, ou la pluie), et ce qu'on tire de l'épave : planches, cordes, toile.
- **Ce qu'on fabrique et bâtit** : une hachette, une canne à pêche, un feu de camp, un abri de palmes, **deux cabanes** (celle du joueur, qui restera jusqu'à la fin, et celle de Maëlle), un séchoir à poisson, un récupérateur de pluie, puis **une maison en pierre**, la nouvelle maison du joueur.
- **Le premier projet** : l'épave. On en tire des planches et des cordes, et on répare sa barque sur la plage, morceau par morceau. La barque permet d'aller au large, et au loin un radeau dérive : on y trouve **Maëlle**, la première rescapée. À la fin de l'âge, l'épave est presque entièrement démontée : c'est elle qui fournit le bois des deux cabanes et de la maison.
- **Délégation** : les premières tâches. Le joueur fait tout à la main, puis confie une tâche à Maëlle (ramasser du bois, cueillir, pêcher). Elle aide un peu, moins vite que lui, ce qui prépare l'âge suivant.
- **Point de vue** : le rocher au sommet de la colline.
- **Outil de gestion** : le carnet de cuir trouvé dans l'épave, qui sert de journal, de plans et d'inventaire.
- **L'ambiance** : turquoise et sable ; vagues, mouettes, guitare seule.
- **La fin de l'âge**, dans l'ordre :
  1. le joueur a sa cabane, Maëlle est sauvée et a la sienne ;
  2. les réserves tiennent une semaine : le feu, la nourriture, l'eau ;
  3. on dresse **le grand feu** sur la plage. Un deuxième radeau le voit : une troisième personne arrive ;
  4. on bâtit **la maison en pierre**. Quand elle est finie, l'âge change : premier accéléré, et titre de Chef de famille.
- **Les quantités**, proposées et à régler en jouant (un palmier donne environ six bois) :

  | Construction | Ressources |
  | --- | --- |
  | abri de palmes | 4 bois, 6 palmes |
  | cabane du joueur | 10 bois, 4 palmes |
  | barque réparée | 12 planches, 1 corde |
  | cabane de Maëlle | 24 planches, 8 bois, 6 palmes, 2 cordes |
  | séchoir à poisson | 6 bois, 2 cordes |
  | récupérateur de pluie | 4 planches, 1 toile, 1 corde |
  | réserves d'une semaine | 10 poissons séchés, 8 noix de coco, 14 mesures d'eau, 14 bois |
  | grand feu | 20 bois |
  | maison en pierre | 60 pierres, 20 planches, 12 bois, 8 palmes |

## Âge 1 — La pierre

> **Détaillé et revu avec Martin** dans [AGE1.md](AGE1.md), qui compte dès qu'elle dit autre chose que cette section. L'œil du maître (travailler plus vite en présence du joueur) n'existe pas à l'âge 1.

*Un hameau autour d'une maison en pierre.*

- **Le joueur fait** : tailler la pierre (haches, pointes), couper du bois, cueillir, planter un potager, pêcher au filet dans le lagon, fumer le poisson, porter des charges ; puis visiter l'île et repérer les filons de fer.
- **Les ressources** : troncs, branches, planches, pierre taillée, argile, fibres, poisson, fruits, légumes, herbes médicinales, cuir de chèvre (les chèvres sauvages de la colline).
- **Ce qu'on bâtit** : des maisons (abris, cabanes, puis maisons de pierre), un fumoir, un potager, un enclos à chèvres, un four d'argile (poteries), un ponton de bois, un premier chemin.
- **Délégation 2 (Attribuer un rôle)** : on fait le geste une fois devant un habitant, puis on lui donne ce rôle et une zone ou un emplacement de travail (coupe, carrière, pêche, potager). Son efficacité suit sa compétence, qui monte avec la pratique.
- **Les habitants** : les épaves de la côte nord (trois à réparer) ramènent **Joss**, un vieux marin qui sait réparer les coques, une herboriste, un enfant, une famille.
- **Agrandir l'île** : défricher la forêt de l'est (en replantant, sinon la colline s'érode) et tracer les premiers chemins.
- **Économie** : troc entre habitants et dons. Le carnet affiche la « valeur » des réserves.
- **Point de vue** : une plateforme dans le grand arbre.
- **L'ambiance** : ocre et vert ; tambours, flûte, rires autour du feu.
- **Pour passer à l'âge suivant** : 40 habitants, de la nourriture pour tous sur une saison et un filon de fer repéré dans la falaise. On réunit de quoi bâtir tout ce qui traite le fer : la mine, la fonderie et la forge. L'œuvre de fin d'âge est **la forge**. Titre suivant : Chef de village.

## Âge 2 — Le fer

*Un vrai village, des ateliers, la fumée d'une forge.*

- **Le problème de l'âge** : les outils et les métiers se multiplient, et le troc ne suffit plus. Les habitants finissent par demander une monnaie.
- **Le joueur fait** : miner, fondre, forger (un mini-jeu de frappe en rythme qui fige l'image au contact), faire de la charpente, poser les pièces des chantiers. Il passe de plus en plus de temps à organiser.
- **Les ressources** : minerai de fer, charbon de bois, lingots, outils, planches, tuiles, blé, farine, pain, laine.
- **Ce qu'on bâtit** : une scierie (la mine, la fonderie et la forge viennent d'ouvrir l'âge et s'agrandissent), des maisons de pierre et de bois, un moulin à vent, des champs en terrasses, un four à pain, une cabane de pêcheurs, des bateaux de pêche, une tour de guet.
- **Délégation 3 (Organiser)** : des bâtiments à métiers, des contremaîtres, des quotas, des priorités et des stocks. On voit les premières chaînes de production : minerai → fonderie → forge → outils.
- **Agrandir l'île** : terrasses sur les pentes, quais de bois, carrière (qui creuse la colline en gradins).
- **Économie** : le troc s'organise autour d'un entrepôt commun. Apparaissent les premiers besoins de confort : meubles, outils, vêtements.
- **Point de vue** : la tour de guet.
- **Outil de gestion** : le tableau d'atelier, où l'on accroche les ordres de travail, et un registre des habitants.
- **L'ambiance** : pierre grise, cuivre, fumée bleue ; marteaux, moulin qui grince, chants de travail.
- **Pour passer à l'âge suivant** : 200 habitants, de la nourriture et des matières premières pour un an, toutes les chaînes du fer en marche, et la découverte d'un filon d'argent et d'or au cœur de la mine. L'œuvre de fin d'âge est **la banque de l'île**, et surtout son coffre-fort. Titre suivant : Maire.

## Âge 3 — L'argent et l'or

*La monnaie change tout : l'île devient un marché.*

- **Le joueur fait** : surtout gérer. Il frappe la première pièce lui-même (une cinématique jouable), négocie avec les premiers navires marchands, fixe les impôts et préside le conseil. Il garde quelques gestes : pêcher, visiter les chantiers, discourir sur la place.
- **Les ressources** : argent, or, pièces de monnaie, bijoux, vin, épices de la serre, verre.
- **Ce qu'on bâtit** : un atelier de frappe, un orfèvre, une halle du marché, une mairie, un entrepôt du port, une taverne, une école, des rues pavées, un port de pierre.
- **La monnaie** : les salaires remplacent les faveurs (embaucher au lieu de convaincre). Viennent les prix, un impôt réglable, un budget de l'île et une trésorerie personnelle du joueur.
- **L'export** : les navires marchands passent selon un calendrier et achètent les surplus aux prix du monde. Le joueur entre au **classement mondial des fortunes**, au bas de la liste.
- **Agrandir l'île** : le port de pierre, et les premiers remblais derrière les quais.
- **L'ordre** : la population augmente vite. Il faut une police et une garde, sinon les vols et les disputes se multiplient.
- **Gouvernance** : un conseil de village de cinq habitants qui votent les grands projets. Le joueur propose et convainc.
- **Point de vue** : la lanterne du phare.
- **Outil de gestion** : le registre des comptes et le bureau du maire.
- **L'ambiance** : or chaud, pavés mouillés ; cloche de la mairie, criée du port, accordéon.
- **Pour passer à l'âge suivant** : 1 200 habitants, un an de réserves et une trésorerie de 10 000 pièces. L'œuvre de fin d'âge est **le port et le grand navire d'exploration**. Titre suivant : Roi.

## Âge 4 — Les navigateurs

*L'île devient une puissance de la mer.*

- **Le joueur gère** des flottes, des routes, des comptoirs et des lois. Ses gestes deviennent rares et solennels : baptiser un navire, poser la première pierre, être couronné.
- **Les ressources** : navires, cartes, toile, cordages, livres, tabac, sucre, porcelaine, crédits bancaires.
- **Ce qu'on bâtit** : un chantier naval, une université, un palais, une place royale, des jardins, une bibliothèque, un théâtre, une douane, des digues et des moulins à eau.
- **Délégation 5 (Gouverner)** : des décrets valables pour toute l'île (« un jour de fête par semaine », « exporter tout surplus de sucre », « les nouvelles maisons en pierre seulement »). Viennent aussi les guildes, qui gèrent elles-mêmes un métier, et des ministres, qui sont des habitants nommés.
- **Le commerce** : sur une carte du monde, on ouvre des routes vers des comptoirs. Le monde est abstrait : on ne le visite pas, on y envoie des navires. Chaque voyage a ses risques, tirés au hasard (tempêtes, pirates, cargaison avariée), et ses contrats.
- **Agrandir l'île** : on est à l'étroit. L'île est riche en ressources et en talents, mais elle manque de place : on l'agrandit avec des matériaux importés (digues, polders), puis on la relie à d'autres îles. Une fois agrandie, il faut un train pour s'y déplacer.
- **Le couronnement** : au départ du grand navire, le conseil propose la couronne. Le joueur devient Roi, ce qui débloque les décrets et le palais.
- **Le tourisme** commence : des voyageurs viennent voir la belle île.
- **Point de vue** : un ballon captif au-dessus du palais.
- **Outil de gestion** : la grande carte sur la table du palais.
- **L'ambiance** : blanc et bleu marine, voiles et drapeaux ; orchestre, coups de canon de salut.
- **Pour passer à l'âge suivant** : 15 000 habitants, un an de réserves, cinq comptoirs et un ingénieur venu du continent avec les plans d'une machine à vapeur. L'œuvre de fin d'âge est **la gare, le premier train, et les ponts ou tunnels** vers les îles voisines. Titre suivant : Empereur.

## Âge 5 — La vapeur

*Les cheminées, le rail, la suie : la richesse explose, la beauté souffre.*

- **Le joueur gère** des usines, des machines, l'énergie et la main-d'œuvre. Il visite les usines (on y trouve des gestes d'ingénieur : régler une machine, réparer une fuite).
- **Les ressources** : charbon de mine, acier, vapeur, machines, textiles, conserves, rails, verre industriel.
- **Ce qu'on bâtit** : une mine de charbon profonde, une aciérie, des usines (textile, conserverie), des chalutiers à vapeur, le chemin de fer prolongé autour de l'île, des cités ouvrières, un télégraphe, une usine à gaz (l'éclairage des rues).
- **Délégation 4 (Automatiser)** : les machines remplacent les gestes répétitifs. Une conserverie fait le travail de dix pêcheurs, mais il faut des ouvriers, du charbon et de l'entretien.
- **La révolution** : les gens travaillent dur, à la main, et ils en ont assez. À la fin de l'âge éclate une révolution populaire et industrielle. Le joueur, Empereur, prend la tête du mouvement démocrate : il promet l'électricité pour rendre la vie plus facile, met fin à l'empire et fonde la république.
- **Pollution** : la fumée assombrit le ciel (l'étalonnage de l'image change réellement), l'eau du port se trouble, les poissons s'éloignent et la beauté baisse. On peut choisir de garder des coins préservés.
- **Agrandir l'île** : un terre-plein industriel gagné sur la mer, une carrière géante et des tunnels.
- **Point de vue** : un dirigeable.
- **Outil de gestion** : les journaux (événements, prix, classement) et le télégraphe (ordres aux usines).
- **L'ambiance** : brique, suie, lumière au gaz ; sifflets de vapeur, cuivres, machines rythmées.
- **Pour passer à l'âge suivant** : 100 000 habitants, un an de réserves, et la révolution menée à son terme. On réunit de quoi bâtir la première centrale électrique. L'œuvre de fin d'âge est **l'exposition universelle de l'île**. Titre suivant : Président.

## Âge 6 — L'électricité

*La nuit s'allume : tours, néons, bourse.*

- **Le joueur dirige** des entreprises, des quartiers, l'énergie et la bourse. Il est surtout dans son bureau en haut d'une tour, et descend en ville pour les inaugurations et pour pêcher le soir.
- **Les ressources** : électricité, pétrole (de la plateforme en mer), béton, automobiles, appareils, médicaments, films.
- **Ce qu'on bâtit** : une centrale, un réseau électrique, des tramways puis le métro, des immeubles, des gratte-ciels, une bourse, un hôpital, un cinéma, un stade, un aéroport sur remblai, une plateforme pétrolière en mer.
- **Entreprises** : on fonde des sociétés (pêche, énergie, transports…), on en nomme les dirigeants, on les fait entrer en bourse et on rachète les concurrents du monde, qui sont abstraits. La fortune personnelle se détache du budget de l'île.
- **Gouvernance** : la jeune république, présidée par le joueur, avec des élections. La popularité compte, et des partis représentent les habitants. La démocratie entraîne un grand élan de productivité, qui mène au numérique.
- **Écologie** : les filtres, les égouts et les parcs commencent à réparer l'âge 5.
- **Agrandir l'île** : l'aéroport, des quartiers gagnés sur la mer et la ville en hauteur.
- **Point de vue** : un hélicoptère.
- **Outil de gestion** : le téléphone et un bureau avec vue.
- **L'ambiance** : béton, néon, nuit électrique ; jazz, puis pop ; klaxons et foule.
- **Pour passer à l'âge suivant** : 1 000 000 d'habitants, un an de réserves, une entreprise de l'île qui entre en bourse et l'arrivée du joueur dans le top 1 000 des fortunes du monde. On réunit de quoi se relier à l'internet mondial. L'œuvre de fin d'âge est **la tour de l'île**, la plus haute du monde.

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
- **Pour passer à l'âge suivant** : 5 000 000 d'habitants, un an de réserves et la deuxième place du classement, juste derrière le dernier rival, un milliardaire de la tech fictif. Ce qu'il faut réunir, c'est de l'argent.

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

## La défense de l'île

Tout au long de la partie, l'île a besoin d'une puissance militaire pour se protéger (Martin, 23 décembre 2026). Elle grandit avec les âges. Le tableau est une proposition :

| Âge | Ce qui protège l'île |
| --- | --- |
| 0 | rien : personne ne connaît l'île |
| 1 | un guetteur dans le grand arbre, une palissade |
| 2 | la tour de guet, des armes de fer, une milice |
| 3 | la garde et la police, les canons du port |
| 4 | l'arsenal et la flotte royale |
| 5 | les forts, les cuirassés à vapeur |
| 6 | l'armée de la république, l'aviation |
| 7 | la défense numérique, les drones |

## Ce que chaque âge apporte au joueur

| Âge | Gestes nouveaux | La première fois, à la main | Délégation | Outil de gestion | Point de vue | Véhicule |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | pêcher, cueillir, démonter, bâtir | la coque de la barque | premières tâches | carnet | rocher de la colline | barque |
| 1 | tailler, planter, filet | le premier filet noué | attribuer un rôle | carnet | grand arbre | pirogue |
| 2 | miner, forger, charpenter | le premier lingot coulé | organiser | tableau d'atelier | tour de guet | charrette |
| 3 | négocier, présider | la première pièce frappée | embaucher (salaires) | registre, bureau | phare | voilier |
| 4 | baptiser, être couronné | la quille du premier navire | gouverner (décrets) | carte du palais | ballon captif | galion |
| 5 | régler, réparer une machine | la première machine à vapeur | automatiser | journaux, télégraphe | dirigeable | train |
| 6 | inaugurer | le premier réseau électrique | entreprises | téléphone | hélicoptère | voiture, métro |
| 7 | investir, annoncer | la première ligne de code | rachats | tablette | drone | yacht |

À tous les âges, l'œil du maître (un lieu où le joueur est présent travaille mieux) et les crises à régler sur place gardent le joueur dans les rues.
