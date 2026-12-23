# ADR 0023 : les animations des modèles 3D

Statut : proposé (jeu « Îlot », étape « habitants » ; suite des ADR 0017 et 0020).

## Contexte

Les personnages d'Îlot (ADR 0020) sont des fichiers `.glb` à **parties rigides** : un nœud par os, 13 à 15 mailles, une matière, 3 400 à 4 600 triangles, sans `skins`. Ils portent huit animations (`repos`, `marche`, `course`, `porter`, `frapper`, `pecher`, `saluer`, `asseoir`) que le moteur ne lisait pas. Il faut les jouer pour quelques personnages vus de près, puis pour des centaines d'habitants vus d'en haut, sans rien de propre à un jeu : la même chose doit servir à un animal, une porte ou une machine.

## Décision

### 1. Le lecteur `.glb` lit `animations`

- Lus : les canaux `translation`, `rotation`, `scale` d'un nœud, en `LINEAR` ou `STEP` ; `extras.loop` (vrai par défaut), `extras.speed` (mètres par seconde que l'animation parcourt, donc la longueur de sa foulée), `extras.hit` (la seconde du coup).
- **Refusés avec leur raison** par `gectl validate` : `skins`, `CUBICSPLINE`, les cibles `weights`, une animation sans nom ou deux du même nom, des temps qui ne croissent pas, un nœud animé posé par une `matrix`.
- Les noms d'animations et de points d'accroche deviennent deux listes du jeu, tirées de ses modèles : `model_animation` et `model_socket`. Un nom mal écrit est signalé avec « vouliez-vous dire … ? ».

### 2. La simulation compte le temps, le dessin calcule les poses

- `model3d.Pose` ne contient que des nombres : l'animation, son moment, celle qu'on quitte, son moment, la part de la nouvelle. **La simulation n'avance que ces nombres** (déterministe, sans fenêtre, sauvegardable).
- **La pose est calculée par le processeur au moment de dessiner**, par `app::add_pose` : une fonction pure du modèle et de ces nombres, qui rend une matrice par nœud (sa place animée × l'inverse de sa place au repos). Les sommets ne changent pas, aucun shader non plus. Entre deux ticks, le dessin recule le moment du reste de tick : le mouvement est fluide à 144 Hz comme à 30.
- Écarté pour l'instant : calculer les poses sur le GPU. Avec 18 nœuds rigides, le calcul ne pèse presque rien (voir les mesures) ; le GPU demanderait des tampons de stockage que certains téléphones n'ont pas dans l'étage des sommets.

### 3. Un module `animation3d`, à part de `model3d`

`model3d` sait **montrer** une pose (`Pose`) et une chose tenue (`Held`, posée à `socket_<nom>`) ; `animation3d` **choisit et joue**. Un jeu peut donc piloter `Pose` autrement (un curseur, une jauge, une scène écrite) sans les règles de choix, et un décor immobile n'emporte rien.

- `Clip` : une entité par règle, « quand ce champ est entre ces bornes, joue cette animation » (priorité, fondu, vitesse, objet tenu, action levée au moment du coup). Les états d'un personnage sont des données du jeu, comme `rules` ou `phase`.
- `Animator` : joue les `Clip` de son jeu d'animations et mesure la vitesse au sol, quel que soit ce qui déplace l'entité.
- **Pas de pied qui glisse** : une animation qui a une foulée avance de la distance parcourue, à l'échelle du modèle ; de la marche à la course, elle garde sa phase.
- `Heading` : tourne vers là où l'on va, ou vers qui s'approche.

### 4. Le fondu

0,2 s par défaut. Les deux poses se mélangent nœud par nœud (droite pour les places, nlerp pour les rotations). Un fondu interrompu repart de la plus présente des deux poses : deux animations au plus sont calculées par personnage.

### 5. Le rendu : une instanciation par nœud

Les copies d'un même modèle sont dessinées ensemble, **un appel par nœud** et non par personnage : dix modèles de quinze mailles font 150 appels, pour vingt ou pour trois cents habitants. Les ombres suivent le même chemin.

### 6. Au loin

`model3d.Model.lod` : à partir de cette distance, le modèle est remplacé par `<nom>.lod1`, puis `<nom>.lod2` (2,5 fois plus loin), qui portent les mêmes noms d'animations et de points d'accroche. La pose suit sans rien changer à la simulation.

## Mesures

`games/personnages3d`, `geplay --stats --no-vsync`, 1280 × 720, RTX 3070, ombres en trois cascades et image de film. **Le PC compilait autre chose en même temps** : ce sont des ordres de grandeur, à refaire au calme.

| Scène | Simulation | Dessin | Images par seconde |
| --- | --- | --- | --- |
| `crowd_100` | 0,9 ms | 13 ms | 71 |
| `crowd_300` | 2,5 à 3,6 ms | 20 à 25 ms | 35 à 44 |

La scène sans foule (maisons, pavés, fontaine) prend déjà une bonne part de ces 13 ms. Cinq cents personnages n'ont pas été mesurés. Trois cents font environ 1,2 million de triangles dans l'image et autant dans chaque cascade : la première économie est la version légère au loin (§ 6), qui attend les fichiers `.lod1.glb` des personnages (ADR 0020). Le jeu demande déjà `lod` : il les prendra dès qu'ils seront listés.

## Pas encore

- `skins` (maille souple), mélange par parties du corps (marcher en saluant), regard, pieds posés sur une pente.
- Poses partagées entre personnages lointains, cadence réduite au loin : à faire si la mesure le demande.
