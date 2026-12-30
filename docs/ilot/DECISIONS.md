# Îlot — Décisions

Les arbitrages du jeu (ébauche 1, 21 décembre 2026). Les questions de design reviennent à Martin, les questions techniques sont tranchées dans les ADR. Chaque question a une proposition par défaut, que Martin confirme ou remplace.

## Décidé par Martin (21 décembre 2026)

- Un city builder en **vue à la première personne**, sur une **île fermée**.
- On commence en pêchant, en reconstruisant des épaves et en parlant aux villageois. Ensuite, on construit, on agrandit l'île et on traverse les âges : pierre, fer, argent et or, monnaie, révolution industrielle, technologie.
- Le but est de devenir **la plus grande fortune de la Terre**.
- Un aspect **contemplatif**. Le joueur fait beaucoup de choses lui-même au début, puis il embauche et devient manager, chef de village, maire, président, roi, empereur.
- Ça doit être beau : ombres, modèles glTF, matériaux riches, particules 3D, `postfx` en 3D, animations et ressenti.

## Validé par Martin (21 décembre 2026, après relecture)

- **Le premier, c'est toi** : toute nouveauté se fait une fois à la main avant d'être confiée.
- **L'œil du maître** : là où le joueur est présent, on travaille mieux ; les crises se règlent sur place.
- **Les bâtiments évoluent sur place** au lieu d'être démolis.
- **Agrandir l'île se fait sur des sites prévus** dans la carte, plutôt qu'en remodelant le terrain librement.
- **Le document est complété** : une section sur la pêche (40 espèces, dont 5 légendaires), l'âge 0 comme tutoriel, le confort en vue FPS.
- **Trois actes livrables** (âges 0 à 3, 4 et 5, 6 à 8), avec un âge décrit par un fichier de données.
- **Environ 300 habitants individuels au plus**, puis des quartiers simulés en bloc.
- **Un prototype gris de la délégation**, joué par un robot, en parallèle des modules de beauté.
- **Une scène de départ par âge**, pour les tests et une « nouvelle partie à l'âge N ».
- **Deux ADR** à écrire tôt : grands mondes, et modèles générés par script.
- **Refusé** : opposer la fortune du joueur au bonheur des habitants. **Remplacé par** : la fortune, c'est ce que vaut l'île (valeur foncière : accès, services, calme, beauté, vue), et trois voies vers la fortune (produire, prestige, finance) qui laissent chacune une île différente. Des rivaux par âge, et un épilogue qui raconte l'île sans la juger (GDD §7 et §12). *Proposé le 21 décembre 2026, à confirmer par Martin.*

## Propositions par défaut, adoptées

Le 21 décembre 2026, Martin a lancé la construction du jeu (« procède étape par étape ») sans revenir sur ces questions : les propositions ci-dessous sont **adoptées**. Martin peut en changer une à tout moment.

| # | Question | Proposition par défaut | Pourquoi |
| --- | --- | --- | --- |
| 1 | Le nom du jeu | **Îlot** (titre de travail). Autres idées : *De l'île à l'empire*, *Naufrage & Fortune*, *Archipel* | court, contemplatif |
| 2 | Le monde extérieur | **Il avance avec l'île**, comme dans un jeu de civilisation : à l'âge du fer, les navires du monde sont des voiliers | sinon, pourquoi l'île passerait-elle par l'âge du fer si le monde est moderne ? C'est aussi ce qui donne un classement des fortunes à chaque âge |
| 3 | Le dernier rival du classement | **Un milliardaire de la tech fictif**, sans nom réel | mettre une personne réelle (Elon Musk) dans un jeu publié expose à des ennuis (nom, image) et vieillit mal ; un rival fictif peut avoir un visage, une voix, des répliques. On peut laisser un clin d'œil évident |
| 4 | L'ordre des titres | naufragé, chef de famille, chef de village, maire, **roi** (âge 4), **empereur** (âge 5), **président** (âge 6), magnat (revu par Martin le 23 décembre 2026) | l'ordre de l'idée de départ (président, roi, empereur) ne suit pas l'histoire ; la révolution de la fin de l'âge 5 fait passer de l'empire à la république |
| 5 | Guerre et conquête | **Pas de conquête**, mais une défense à tous les âges (Martin, 23 décembre 2026) : l'empire est commercial (flottes, comptoirs, rachats), et les risques sont des tempêtes, des pirates ou des krachs, jamais des batailles jouées | garde le ton contemplatif et évite un second jeu entier |
| 6 | Échec | **Pas de défaite.** Des habitants malheureux partent, une mauvaise gestion ralentit | pilier contemplatif |
| 7 | Durée | **environ 20 h** pour l'histoire, puis le jeu libre | assez pour neuf âges sans remplissage |
| 8 | Les plateformes | **PC d'abord**, puis Android et iOS en qualité réduite. Le web n'est pas prévu : SDL GPU n'y existe pas (ADR 0016) et le repli ne tient pas une ville | |
| 9 | Le style | **low poly stylisé et chaleureux**, avec des modèles générés par script et une lumière très soignée (voir les images de concept) | beau et faisable sans artiste |
| 10 | La branche | **tout passe par des PR vers `dev`**, avec la CI normale : les modules du moteur, et le jeu étape par étape (le jeu n'est que du JSON, des scripts et des modèles, et sa CI est courte) | une branche longue demanderait de l'exclure de `ci.yml` comme `complete-universe` ; décision technique du 21 décembre 2026, qui remplace la branche longue `ilot` proposée d'abord |
| 11 | La gestion en vue FPS | **toujours en vue FPS**, avec des points de vue gagnés à chaque âge (colline, tour, phare, ballon, dirigeable, hélicoptère, drone) pour planifier d'en haut | garde l'immersion, tout en rendant la gestion d'une ville possible |
| 12 | Ton | **doux, un peu d'humour** (dans les journaux, les rivaux, les habitants), jamais cynique | va avec la contemplation |

## L'âge 0 jouable : choix pris en le construisant (22 décembre 2026)

À confirmer par Martin en jouant ; chacun se change dans `games/ilot/tools/`.

- **Deux boutons** : E se sert de ce qu'on regarde, le clic gauche de ce qu'on tient.
- **La hachette coupe, le maillet bâtit** (retour de Martin, 24 décembre 2026). Rien à fabriquer : le maillet vient seul en main devant un chantier, et la hachette revient moins d'une seconde après qu'on s'en détourne. La touche de la hachette la rend tout de suite. Un coup de hachette sur un chantier ne bâtit rien, il fait venir le maillet. Avec la canne ou les mains vides, il ne vient qu'au clic, pour ne pas gêner la pêche.
- **Les réserves se déposent à la main** : une pression sur E pose tout ce qu'on porte de demandé, sans coup ni outil. Le feu, la broche, la marmite et le séchoir se servaient déjà ainsi. Le tas du grand feu reste un chantier : on y apporte le bois et on frappe, au maillet.
- **Le jour suit l'histoire** : chaque étape a son heure, vers laquelle le soleil glisse. Personne n'est pressé par la nuit, et chaque geste a la lumière qui lui va.
- **Pas de jauge de survie** (faim, soif, froid) : l'objectif les raconte.
- **Une seule nuit de feu** au lieu de trois : 10 à 15 minutes bien remplies d'abord.
- **La fin se regarde depuis la plage du réveil**, dans la même scène : le grand feu, un jour qui passe, un radeau qui répond. Elle ramène à l'écran titre : l'âge 1 n'existe pas encore, « la suite » ne mènerait nulle part.
- **On enjambe les rondins** d'un palmier abattu pour les ramasser, sans touche ni détour.
- **Les palmiers à abattre sont plus jeunes** (quatre cinquièmes de la taille des autres) et un peu en avant de la jungle : on les reconnaît, et ils tombent à découvert.

## Récit et interface de l'âge 0 (22 décembre 2026, proposés par la session ilot-recit)

Choix pris par défaut, conformes au GDD ; Martin peut en changer un à tout moment.

- **Le naufragé, c'est celui qui joue** : ni nom, ni visage, et aucune réplique ne dit si c'est un homme ou une femme. Ses pensées passent en bas de l'écran, une phrase à la fois, sans arrêter le jeu.
- **Maëlle est charpentière de marine**, et c'est elle qui avait construit l'épave. Elle vouvoie, elle pince sans rire. Elle a ramé toute la nuit vers le feu du joueur : c'est lui qui l'a sauvée sans le savoir.
- **On lui pose les questions qu'on veut**, dans l'ordre qu'on veut ; toutes les conversations finissent sur le projet du jour (la barque, puis le grand feu). Aucune réponse n'est mauvaise.
- **Rien à l'écran qui ne serve** : pas de barre de vie, pas de boussole ni de carte à l'âge 0 ; une jauge n'apparaît que lorsqu'elle baisse.
- Les textes sont dans `games/ilot/tools/words.py`, en français et en anglais. Une réplique tient en 78 lettres au plus (le script le vérifie).

### Maëlle sauvée en mer (23 décembre 2026, décidé par Martin)

Le sauvetage remplace l'arrivée de Maëlle sur la plage. L'ancienne scène reste dans `words.py` pour la démo 3 ; la nouvelle est dans `games/ilot/tools/words_sea.py`, de même forme : le jeu change de fichier, pas de code. Choix pris par défaut :

- **Le signe au large est le fanion jaune du radeau**, vu le matin après la première nuit. Il donne ensuite le cap, et la toile qui claque s'entend avant d'arriver.
- **Maëlle dérive depuis la tempête** ; elle a vu le feu de la veille et a ramé vers lui avec une planche. Elle reconnaît la barque : elle l'a construite, comme l'épave.
- **Les questions restent libres**, et toutes les conversations finissent sur « Montez ». Rien ne presse et rien ne se rate.
- **En ramant, on ne choisit rien** : les pensées et les répliques du retour passent seules, avec le nom de qui parle.
- **Les objectifs ne disent pas où aller** : ils nomment ce qu'on voit (le point jaune, le radeau, la plage).

Choix pris en l'assemblant dans le jeu (`games/ilot/tools/sea.py`), les plus simples à chaque fois :

- **La barque de l'épave est visible dès le premier jour**, crevée, à côté de l'épave ; on ne peut la réparer qu'au deuxième matin. Réparée, elle glisse d'elle-même à l'eau.
- **Regarder suffit pour le signe** : sur la plage, les yeux tournés vers le radeau une seconde, et la vue se resserre dessus. Pas de touche à trouver.
- **On rame dans la baie, pas autour de l'île** : le courant ramène à 88 m du milieu de la baie, bien avant le récif. Le radeau est à une demi-minute de rame (retour de Martin, 23 décembre 2026).
- **Maëlle descend juste après le joueur**, sans touche en plus, dès qu'il y a du sable à portée. Près du radeau, elle reste à bord.
- **Elle ne parle qu'une fois montée sur la plage** : elle passe devant le joueur, se retourne, et la conversation s'ouvre. Si quelque chose la bloque, elle parle au bout de dix secondes, là où elle est.
- **« R : débarquer » ne s'affiche que près de la plage.** Contre le radeau, la touche marche aussi : on peut y poser le pied, et remonter.

### Le long âge 0 (23 décembre 2026, proposés par la session ilot-recit)

Les textes du plan revu par Martin sont dans `games/ilot/tools/words_home.py`, qui contient aussi ceux du sauvetage : le jeu change encore de fichier, pas de code. Choix pris par défaut :

- **L'ordre des étapes** : le feu, les coquillages, l'eau, la canne, puis une première nuit sous un abri de palmes ; la cabane le deuxième jour ; le sauvetage ; « S'installer » ; le grand feu, Basile et la maison en pierre.
- **« S'installer » se fait dans l'ordre qu'on veut** : l'épave, la cabane de Maëlle, la pluie, le séchoir, les réserves, l'aide de Maëlle. Aucune phrase ne suppose qu'une autre ligne est finie.
- **Le sommet de la colline est facultatif.** Si le joueur y a vu la fumée du nord, la dernière pensée de l'âge en tient compte.
- **L'orage est petit** : il pleut, le feu baisse, on le sauve avec deux bois. Si on tarde, il s'éteint, et on frotte de nouveau les bâtons.
- **L'eau se fait bouillir dans une marmite de bord.** Son modèle n'existe pas encore.
- **La quille reste** : Maëlle laisse démonter tout son bateau, sauf elle. C'est ce qui demeure sur la plage aux âges suivants.
- **Le grand feu n'est plus promis pour le soir même** : à son arrivée, Maëlle demande d'abord un toit, de l'eau et des vivres. Rien ne presse.
- **On confie une tâche à Maëlle en lui parlant** : bois, noix de coco et palmes, poisson, ou repos. On change quand on veut. En revenant, elle ne dit pas deux fois de suite la même phrase, puis elle s'en tient à une courte.
- **Le titre de Chef de famille vient de Maëlle et de Basile**, le soir de la maison. Le joueur n'a rien demandé.

Choix pris en assemblant « S'installer » dans le jeu (`games/ilot/tools/settle.py`) :

- **On ne touche pas à l'épave sans l'accord de Maëlle.** Un point doré flotte au-dessus d'elle ; ensuite seulement la hachette prend.
- **L'épave se défait en neuf fois**, six planches à chaque fois et parfois une corde. Son image change trois fois, et la quille reste.
- **L'épave est solide** : on n'y marche plus au travers. Les six planches libres sont devant elle.
- **Maëlle vient voir sa cabane** dès qu'on en a choisi l'endroit, et remercie quand on va lui parler.
- **Un palmier abattu revient en dix minutes**, souche et rondins oubliés compris, seulement quand le joueur est à plus de 25 m.
- **Le grand feu demande 20 bois et la barque 12 planches**, comme dans le plan. Les autres lignes de « S'installer » (pluie, séchoir, réserves, tâches) arrivent avec leurs étapes ; l'âge finit encore au grand feu.

Choix pris pour le début rallongé (`games/ilot/tools/beginning.py`) :

- **Trois flaques entre le camp et l'épave**, quatre coquillages dans chacune, et quelques-uns sur le sable plus loin. L'île n'en montre plus aucun qu'on ne puisse prendre ; ils reviennent en sept minutes, quand le joueur est loin.
- **Le premier repas se mange près du feu**, crus, trois coquillages ouverts avec une pierre.
- **La barque se répare en trois fois quatre planches** : le fond, les flancs, puis les bancs avec la corde. La coque change à chaque fois. L'objectif compte les planches trouvées, même celles qui sont déjà posées, et la coque dit ce qui manque.

### Les retours de Martin sur la démo 6 (23 décembre 2026)

La règle qui en sort : tout ce qui ressemble à une chose qu'on peut prendre ou couper répond, et l'écran dit ce qu'il faut, combien, et pour faire quoi. Choix pris en l'appliquant :

- **L'objectif donne la recette** : chaque matière a son image et son compte (« Bois : 2 / 4 »). La cabane de Maëlle, qu'on fait quand on veut, a son propre panneau sous celui de l'étape.
- **Le chantier dit ce qui manque**, matière par matière, une fois retiré ce qu'on porte. Quand tout y est, il dit de frapper.
- **Le carnet montre la page de ce qu'on place**, avec son dessin et ce qu'il demande.
- **L'abri se bâtit** le premier soir (4 bois, 6 palmes) et on y dort. La cabane passe au deuxième jour, et tout ce qui suit est décalé d'un jour.
- **Aucune horloge** : le ciel dit l'heure, et une pensée prévient une fois que le soir approche.
- **Les deux poissons cuisent sur une broche**, 25 secondes chacun : ils brunissent, fument, puis une phrase et un son disent que c'est prêt. On mange chacun là où il pend.
- **Toute pierre de la taille d'un poing se ramasse** : celles du décor sont parties, remplacées par des pierres à prendre. Les rochers qui restent sont nettement plus gros.
- **Un grand palmier répond à la hachette** : un son sourd et une phrase qui dit pourquoi il ne tombe pas.
- **Les parties commencées avant ne se reprennent pas** (`save_edition` 2) : l'ordre des étapes a changé.

### L'eau, la pluie et les réserves (23 décembre 2026)

- **L'eau vient après le feu** : la marmite rejetée près de l'épave, la source sur la colline, puis le feu pour la faire bouillir. Le premier bol se boit sur place, les suivants se gardent (3 mesures par marmite). Le chemin de la source est dégagé et jalonné de points dorés, qu'on ne voit plus une fois la source trouvée.
- **Un seul feu, un usage à la fois** : la marmite, la broche et le bois de la nuit ne se proposent jamais ensemble.
- **Une fois Maëlle rentrée, les jours passent tout seuls** : 3 minutes de nuit pour 9 minutes de jour. On peut dormir dès la nuit tombée ; le grand feu la fait venir plus vite.
- **La première pluie est un orage, la nuit qui suit la toile.** Le feu baisse à vue d'œil pendant une minute et demie (flammes, lumière, bruit) : le temps de courir chercher deux morceaux de bois, qui le sauvent. Le premier lui rend vingt-cinq secondes.
  - **Si on tarde, il s'éteint pour de vrai** (Martin, 28 décembre 2026). Les pierres et le bois restent, avec un peu de fumée ; il se rallume en frottant les bâtons, sans rien repayer.
  - Rien n'est perdu ni bloqué : le poisson et la marmite attendent sur le feu éteint et reprennent où ils en étaient quand il se rallume. L'orage passe dans les deux cas, et on peut alors dormir ; on ne dort pas avant.
  - La pluie de cette nuit-là tombe tant que le sort du feu n'est pas joué.
- **Il pleut chaque nuit ensuite, et le récupérateur se remplit** : il donne 7 mesures d'un coup, contre 3 pour un aller à la source : bâtir épargne de la marche.
- **Le séchoir** prend cinq poissons à la fois, vingt secondes chacun.
- **La semaine de réserves se dépose au pied de l'abri** (10 poissons séchés, 8 noix de coco, 14 mesures d'eau, 14 bois) : on la voit monter, panier par panier.
- **Le bois et les noix de coco reviennent** : quatre morceaux échoués chaque matin, des noix qui retombent, jamais sous les yeux du joueur.
- **Rien ne revient là où le joueur a bâti** : ni noix, ni bois échoué, ni jeune cocotier. Ce qui traînait sous un ouvrage disparaît quand on le place.
- **Une image plutôt qu'un mot** : une ligne qui ne fait que nommer ce que montre son image devient cette image et « 2 / 4 ». Le mot reste la première fois (palmes, toile, poissons), pour « poissons séchés », et partout où la ligne dit où chercher ou quoi faire. « Il manque », près d'un chantier, est suivi des images et des nombres.
- **La carte du plan passe au-dessus du carnet tenu** : le dessin, le nom et les quantités, sans la petite phrase. Les deux se voient en entier.
- **Un gros rocher répond** : visé, il propose « Soulever le rocher » ; pris à la main ou frappé, il dit « Trop lourd pour moi. Une plus petite fera l'affaire. »
- **Le séchoir montre ses poissons un par un** : crus quand on les pend, dorés quand ils sont secs.
- **Les jeunes cocotiers sont une autre espèce à l'œil** : clairs, minces, deux fois moins hauts que les grands. C'est eux qu'on abat.
- **Ce que demande le prochain ouvrage est affiché un par un** : la cabane de Maëlle, puis le récupérateur, puis le séchoir. On peut les bâtir dans un autre ordre.
- **Les parties commencées avant ne se reprennent pas** (`save_edition` 3).

### Les tâches de Maëlle (24 décembre 2026, session ilot-habitants)

- **Quand** : dès qu'un chantier est fini pour elle ou avec elle (sa cabane, la bâche à pluie ou le séchoir). Un point doré la signale jusqu'à la première demande.
- **Une tâche continue** : elle refait le trajet jusqu'à ce qu'on lui demande autre chose, ou de se reposer. On peut lui parler n'importe où, elle s'arrête pour répondre ; ce qu'elle porte est toujours déposé d'abord.
- **Où et combien** : le bois au tronc couché, au nord du camp (2 par voyage) ; une noix de coco et 2 palmes au petit palmier du sud ; un poisson au bord de l'eau. Un voyage dure de 55 à 80 secondes : elle aide, sans remplacer le joueur.
- **Le dépôt** est à la caisse du camp, avec un panier. Le compteur du joueur monte au moment où elle y arrive.
- **La nuit, orage compris**, elle pose sa charge et rentre dans sa cabane, ou à sa place sur la plage tant que la cabane n'existe pas. Elle s'arrête au pied des marches, se met dans l'axe, monte tout droit et passe la porte ; elle ne disparaît qu'à l'intérieur. Elle reprend le matin. La nuit du grand feu, elle reste dehors.
- **Son coup de main n'est pas obligatoire** : la ligne de l'objectif se coche au premier retour, mais l'étape finit sans elle.
- **Ses phrases de retour** ne se disent que si le joueur est à moins de 14 mètres, et au plus toutes les 90 secondes.
- **Les parties commencées avant ne se reprennent pas** (`save_edition` 4).

### Les textes de l'âge 1 (23 décembre 2026, proposés par la session ilot-recit)

Les textes sont dans `games/ilot/tools/words_age1.py`, en français et en anglais. Ils s'ajoutent à ceux de l'âge 0 dans la même partie. Choix pris par défaut ; Martin peut en changer un à tout moment.

- **Douze personnes, toutes présentées** : le joueur et Maëlle ; Basile, venu sur le deuxième radeau ; Joss et ses deux matelots muets ; Salomé, herboriste, et Pim ; Anouk, Tiago, la grand-mère et la petite sœur.
- **Basile tenait les comptes d'un navire.** Il ne sait rien faire de ses mains : c'est à lui qu'on montre le premier geste. C'est aussi lui qui compte les vivres et la valeur des réserves dans le carnet, et il pourra tenir la banque à l'âge 3.
- **Pim attend ses parents**, qui sont sur la troisième épave. Les trois épaves racontent donc une seule histoire. Aucune réplique ne dit si Pim est un garçon ou une fille.
- **Tiago est boulanger** : il attend le blé, qui arrive à l'âge 2.
- **On devient Chef de village par un vote**, le soir du cercle de pierres. Le joueur n'a rien demandé.
- **Rien ne se perd** : une colline mal replantée glisse et le dit, personne ne meurt et personne ne part fâché.
- **Laissé de côté** : tout ce qui dépend de la place des huttes, que Martin doit trancher, et le temps accéléré, dont la commande n'est pas choisie.

### La fin de l'âge 0 (24 décembre 2026)

- **Le grand feu brûle une nuit.** On l'allume au crépuscule. L'image passe au noir, puis on regarde la mer depuis la plage du réveil : la nuit est complète, une lumière répond au large, un radeau approche, le jour se lève. Au matin il reste des braises qui fument.
- **Basile débarque près du camp**, marche jusqu'à la plage et attend qu'on lui parle. On lui parle encore ensuite, comme à Maëlle.
- **La maison en pierre** demande 60 pierres, 20 planches, 12 bois et 8 palmes, en quatre étapes : fondations (20 pierres), murs (40 pierres), charpente (20 planches, 12 bois), toit (8 palmes). Le sol est aplani au début du chantier ; un mètre dix de dénivelé est admis. L'objectif compte ce qu'on porte et ce qui est déjà dans les murs.
- **Des rochers à fendre** : douze le long de la plage, cinq pierres chacun, à la hachette. À la main, le jeu dit quoi faire. Un rocher fendu revient au bout d'un quart d'heure, quand on n'est pas à côté.
- **On ne peut pas être bloqué.** Les pierres, le bois et les palmes reviennent. Les planches ne reviennent pas : l'épave et les débris en donnent 66, tout ce qui se bâtit en demande 60, et rien d'autre n'en dépense. `ending.enough()` refuse de fabriquer le jeu si ce compte change.
- **On entre dans la maison finie** : sa porte est dessinée ouverte, sans animation. Dedans, un âtre, un lit, un coffre et une table, qui ne servent encore à rien. Le jour y entre comme dans les cabanes, et un petit feu brûle le soir.
- **Le changement d'âge** : le soir venu, les trois sont devant la porte. Les jours défilent sur la maison, puis sur la plage entière, et le titre est donné : « Chef de famille ».

### Le temps libre (27 décembre 2026, première étape de [AGE0_LIBRE.md](AGE0_LIBRE.md))

Ce qui suit remplace « Le jour suit l'histoire », « Une seule nuit de feu » et les points dorés des sections plus haut. Choix pris par défaut :

- **Les heures passent seules dès le réveil.** Le premier jour dure 15 minutes, de l'aube à la nuit ; les suivants 9 minutes, et les nuits 3.
- **L'histoire suit des faits, plus des étapes.** On dort sous un toit dès qu'il fait nuit, sans rien devoir au feu. Le radeau est là au matin de la première nuit sous un toit.
- **Se réveiller près du feu après s'être évanoui n'est pas une nuit sous un toit** : le radeau n'en vient pas.
- **Il pleut la nuit une fois le récupérateur ou la cabane de Maëlle bâtis**, et plus une fois le grand feu dressé, jusqu'à l'arrivée de Basile. Qui dort déjà n'est pas mouillé.
- **L'orage vient la première nuit après la cabane de Maëlle.** Si le grand feu est dressé avant, il ne vient pas.
- **Aucune pensée ne donne d'ordre ni de quantité** : elles disent ce qu'on ressent, au moment où la chose arrive. Celles qui relançaient au bout de deux minutes sont parties.
- **Les parties commencées avant ne se reprennent pas** (`save_edition` 7).

### Le vrai carnet (27 décembre 2026, deuxième étape de [AGE0_LIBRE.md](AGE0_LIBRE.md))

Le carnet se ramasse sur le sable, dans la première image au réveil. Il remplace l'établi, ses pages feuilletées à la main et les étapes de ce qui se fabrique. Choix pris par défaut :

- **Le maillet coûte 2 bois et 1 pierre**, sans corde : les cordes sont comptées, et la canne en prend une.
- **Un bâtiment se demande avec tout ce qu'il coûte dans les poches**, mais rien n'est pris : le chantier prend son dû sous le maillet. On peut donc renoncer à l'endroit sans rien perdre.
- **Un seul plan à la fois**, celui de la recette choisie en dernier. Une fois posé, le carnet dit que son chantier attend déjà.
- **Le maillet se voit deux secondes quand on le fabrique**, puis la hachette revient. Ensuite il vient tout seul devant un chantier.
- **Le carnet ne s'ouvre ni pendant qu'on parle, ni aux rames, ni la ligne à l'eau.**
- **La recette suivie est lâchée dès que son bâtiment est posé** : c'est le chantier qui dit alors ce qui manque.
- **On ne dort plus sous l'abri une fois la cabane debout** : la nuit, le lit prenait la place du tas de réserves qui est dessous.
- **La seconde cabane, le séchoir et le récupérateur** arrivent dans le carnet quand Maëlle est à terre, le grand feu quand tout est installé, la maison quand Basile est accueilli.
- **Les parties commencées avant ne se reprennent pas** (`save_edition` 8).

### Le sac (27 décembre 2026, troisième étape de [AGE0_LIBRE.md](AGE0_LIBRE.md))

- **La rangée de compteurs en haut à gauche s'en va** : le sac et la recette suivie disent déjà ce qu'on a. Les gains (« +6 Bois ») et les deux jauges restent.
- **Le poisson se grille à tout moment**, avec un poisson cru et un feu allumé, tant que la marmite n'y est pas ; deux à la fois. Le feu se libère dès qu'on les prend. On les mange quand on veut, depuis le sac ou avec C.
- **La liste ne demande plus de manger les poissons**, seulement de les pêcher et de les griller.
- **À la manette, le sac s'ouvre en appuyant sur le stick droit** : le petit bouton près de Start ouvre déjà le carnet.
- **Un petit rappel dans le coin dit la touche du sac**, à partir de la première hachette et jusqu'à ce qu'on l'ouvre.
- **Le maillet n'entre dans le sac que fabriqué**, plus avec la hachette.

### Plus rien n'est demandé (27 décembre 2026, suite de [AGE0_LIBRE.md](AGE0_LIBRE.md))

Le jeu ne dit plus quoi faire. Choix pris par défaut :

- **Le panneau d'objectifs disparaît en entier, et le dernier point doré avec lui.** À l'écran, il ne reste que la recette que le joueur a choisi de suivre. L'histoire continue de suivre ce qui est fait (`step_…`), sans l'afficher.
- **Le feu est une recette du carnet** (Utilitaires, deux bois), connue une fois la hachette faite. On le pose où l'on veut, sur un sol assez plat et libre, puis on frotte les bâtons. Tout ce qui va avec le suit : flammes, marmite, broche, coquillages, orage, bruit, endroit où l'on se réveille.
- **On ne bâtit pas sur le feu**, et Maëlle le contourne où qu'il soit.
- **Il n'y a qu'un feu, et on le démonte pour le poser ailleurs** (28 décembre 2026) : en visant ses pierres, « Démonter le feu » rend les deux morceaux de bois, et le carnet propose de nouveau la recette. La broche, une fois faite, se retrouve au-dessus du feu suivant ; il faut le rallumer.
  - On ne démonte pas un feu où cuit un poisson, où chauffe la marmite, ni celui que la pluie est en train d'éteindre. Rien ne se perd donc. Éteint par l'orage, il se démonte, sauf s'il porte encore un poisson ou la marmite.
  - Juste après avoir servi (un poisson pris, l'eau bue, un coquillage ouvert), il attend une seconde : appuyer une fois de trop ne le défait pas.
  - Si l'orage arrive quand aucun feu ne brûle, il n'y a rien à sauver : l'orage passe, et on peut dormir.
- **La broche est la recette d'après** (deux bois), connue quand le feu brûle. Elle se place toute seule au-dessus du feu, et s'efface tant que la marmite y est.
- **Comment faire se lit sur l'objet regardé** : « Frotter les bâtons, vite ! », « Griller le poisson », « Mettre du bois au feu ». Un seul coquillage en poche suffit pour que le feu propose de l'ouvrir ; avant, il en fallait trois.
- **La réserve de la semaine dit ce qu'elle contient quand on la regarde**, matière par matière, et plus dès qu'on passe à côté.
- **Une recette faite ne montre plus ses quantités**, seulement « Déjà fabriqué ».
- **Une annonce remplace celle d'avant au même endroit** : plusieurs outils fabriqués à la suite ne s'écrivent plus l'un sur l'autre. Rien ne s'annonce par-dessus le sac ouvert.
- **Le carnet est appuyé contre une caisse**, dans la première image au réveil.
- **Une cabane se pose sur la pente de la plage** : ses poteaux rattrapent le creux, et l'on monte ses marches jusqu'à la porte.

## Le plan des âges revu par Martin (23 décembre 2026)

Martin a rempli le tableau des âges. [AGES.md](AGES.md) le suit. Ce qui change :

- **Chaque âge finit par une œuvre très coûteuse**, qui ouvre l'âge suivant : la maison en pierre, la forge, la banque et son coffre-fort, le port et le grand navire, la gare et le train, puis la centrale, l'internet et l'argent.
- **L'âge 0 s'allonge** : l'eau à faire bouillir, deux cabanes, l'épave presque entièrement démontée, les premières tâches confiées à Maëlle, une semaine de réserves, une troisième personne attirée par le grand feu, et la maison en pierre.
- **La population est bien plus grande** : 40 habitants à la fin de l'âge 1, et 5 millions à la fin de l'âge 7.
- **Titres** : ni Gouverneur ni Premier consul. La révolution de l'âge 5 remplace le choix du régime.
- **Une puissance militaire** protège l'île à tous les âges.

Conséquences, réglées par défaut :

- **Le cercle de pierres, le phare et l'arsenal ne sont plus des œuvres de fin d'âge.** Leurs modèles existent : le phare reste un point de vue, l'arsenal sert à la défense, et le cercle de pierres devient facultatif. Les textes de l'âge 1 (`words_age1.py`) qui parlent du cercle et des douze personnes sont à reprendre avant de construire cet âge.
- **La troisième personne est Basile**, venu sur le deuxième radeau, comme l'écrivent déjà les textes de l'âge 1.
- **L'âge 0 vise 1 h 30** au lieu de 45 minutes (Martin), puisque son contenu a plus que doublé. La durée sera mesurée avec un joueur.
- **Les quantités de l'âge 0** sont proposées dans AGES.md. Celles des autres âges se fixeront quand on les construira.

À trancher par Martin, plus tard : les attaques contre l'île se jouent-elles à la première personne, ou se règlent-elles comme les autres crises ?

## L'âge 0 après la partie complète de Martin (28 décembre 2026)

[AGE0_RESSOURCES.md](AGE0_RESSOURCES.md) dit ce que Martin a décidé, et remplace ce qui précède quand les deux se contredisent. Ce qui a été réglé par défaut en le construisant :

- **Ce qu'on porte et ce qu'on a en réserve sont deux stocks différents.** Une recette prend sur soi, un chantier aussi. La réserve commune s'ouvre de n'importe quel abri et de n'importe quelle cabane : un panier où l'on dépose tout d'un coup, et un tas par matière, que l'on regarde pour en reprendre.
- **Le poisson cru, les coquillages et la broche ne se déposent pas.** Tout le reste se garde.
- **On apporte avec la touche de ce qu'on regarde**, quel que soit l'outil en main, deux unités par appui. Le maillet ne sert qu'à bâtir. Sur un chantier incomplet, il monte déjà ce qui peut l'être.
- **Combien il peut y en avoir à la fois** : quatre feux, deux abris, deux établis, six cabanes, trois séchoirs, trois récupérateurs de pluie. Au-delà, le carnet le dit : « Il y en a bien assez comme ça ».
- **Ce que font les outils avant de casser** (réglage) : 60 coups de hachette, 45 de pioche, 90 de maillet, 12 poissons pour la canne. L'outil suivant se fabrique, ou se prend dans la réserve.
- **On démonte avec l'outil de la matière** : la hachette pour le bois, les feuilles et le feu, la pioche pour la maison en pierre. Ce qui ne tient pas sur soi va dans la réserve commune.
- **La cabane de Maëlle est la deuxième qui est bâtie**, où qu'elle soit. S'il y en a déjà deux à son arrivée, elle s'y installe tout de suite. Si on la démonte, elle prend la suivante.
- **La nourriture du grand feu est ce qui est en réserve et se mange** : noix de coco et poissons séchés, une part chacun. Elle doit y être, et elle y reste.
- **Une broche prend une place du feu, la marmite l'autre** : un feu qui porte une broche refuse la marmite, et il faut un second feu. Faire bouillir coûte un bâton.
- **Rien ne s'épuise.** Les pierres du rivage reviennent en 7 à 12 minutes et les bâtons en 4 à 8, comme déjà les noix, les palmiers et les rochers : dès qu'on s'en éloigne, et jamais là où quelque chose est bâti. Un outil cassé se refait donc toujours.
- **La pierre était ce qui durait le plus** au grand feu et à la maison. Les coûts de Martin restent ; un rocher donne 8 pierres au lieu de 6 et revient en 8 minutes au lieu de 15, et six rochers de plus sont derrière le camp.
- **Un chantier où rien n'est encore bâti s'abandonne** avec la touche qui renonce au plan (clic droit ou R) : il disparaît et rend tout ce qu'on y a posé, sans perte. Dès le premier coup de maillet, on le finit, puis il se démonte à l'outil, comme le reste, contre 20 à 50 %.
- **Les planches sciées s'empilent par terre, au bout de l'établi**, et c'est le tas qu'on vise pour les prendre. Posées sur l'établi, elles flottaient au-dessus de la scie.
- **Le chantier passe avant le caillou.** Tant qu'on porte de quoi le nourrir, la touche dépose, même si une pierre traîne au milieu.

### Après les retours du 29 décembre 2026

« Retours du 29 décembre 2026 », dans [AGE0_RESSOURCES.md](AGE0_RESSOURCES.md), remplace ce qui précède. Réglé par défaut en le construisant :

- **Le stock commun est à l'intérieur d'un seul logement**, le meilleur debout (`checkpoint.Spot`, groupe `stores`). On entre, on regarde le sol et on dépose tout ; on regarde un tas et on en prend. Dans la maison en pierre, le coffre a laissé sa place aux tas.
- **Chaque matière a sa place** (`stores.PLACES`) : les tas longent les murs, la corde, les cocos et les poissons se comptent à l'œil, les outils de réserve pendent au mur, ou à la poutre de l'abri.
- **On se couche en regardant le lit**, plus la porte : elle sert maintenant à entrer se servir.
- **Maëlle porte ce qu'elle rapporte** dans ses bras (un fagot, une noix, un poisson) et le dépose devant la porte du logement qui tient le stock.
- **La broche se bâtit sur un feu** (`build3d.Mount`, `book.ADDED`) : un seul plan pour tous les feux, 3 bâtons, aucun coup de maillet. Le feu tombe avec elle, et les coups de hachette comptent où qu'on vise sur lui.
- **Ce qui ne se garde pas reste sur soi**, et le reste se dépose quand même.
- **La scie s'ouvre avec le maillet, le sac à dos et le récupérateur avec la première corde.** Un récupérateur ou un séchoir bâti avant l'arrivée de Maëlle compte : dès qu'elle s'installe, on peut lui donner une tâche.

### Les outils qui se taillent (29 décembre 2026)

La première partie d'[AGE0_RESSOURCES.md](AGE0_RESSOURCES.md) l'emporte. Réglé par défaut en le construisant :

- **La corde s'ouvre avec le carnet**, et dix paquets de feuilles tombées (2 feuilles chacun) se ramassent à la main sur la plage, les premiers en vue du carnet. Ils reviennent en 3 à 6 minutes.
- **On peut toujours refaire une hachette** : feuilles tombées, bâtons et pierres se ramassent sans outil et reviennent tous. Le rondin du maillet vient d'un palmier, donc de la hachette.
- **La grosse pierre pèse 6 kg.** Dix se trouvent près des rochers, dont cinq à moins de 16 m du point de départ ; chacune revient en 8 à 13 minutes.
- **Douze coquillages au départ au lieu de vingt-trois** : deux par flaque et six sur le sable.
- **L'établi est à la mesure du rondin qu'on ramasse** : 0,7 m de long, son terrain passe de 3,2 × 1,6 m à 2,2 × 1,4 m.
- **Les parties commencées avant ne se reprennent pas** (`save_edition` 14).
