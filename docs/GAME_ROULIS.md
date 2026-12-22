# Roulis

Une bille de lumière roule sur des plateformes de pierre qui flottent au crépuscule. Elle ramasse des éclats, évite de tomber (une chute la ramène à la dernière lanterne) et doit atteindre la sortie, sur trois niveaux. C'est le premier jeu en 3D du moteur ([ADR 0016](adr/0016-rendu-3d-sdl-gpu.md)) et le jeu de référence de la physique 3D.

```
geplay games/roulis/game.json
gerun games/roulis/game.json --test
```

## Jouer

| Action | Clavier | Manette | Écran tactile |
| --- | --- | --- | --- |
| Rouler | flèches, ZQSD ou WASD | stick gauche, croix | stick de gauche |
| Tourner la vue | J et L | stick droit | stick de droite |
| Rapprocher, éloigner la vue | I et K | gâchettes | |
| Rejouer (écran de fin) | Entrée, Espace | bouton du bas | un toucher |

On pousse la bille dans le sens de la vue : « haut » l'éloigne de la caméra, quelle que soit la direction où l'on regarde. Une bille lancée continue de rouler : pour s'arrêter, on pousse dans l'autre sens. En l'air, elle répond moins.

## Les niveaux

1. **Le seuil** : de larges dalles, une passerelle, une pente douce jusqu'à la sortie. 4 éclats.
2. **Les passerelles** : des chemins étroits, une montée, deux virages au-dessus du vide. 5 éclats.
3. **La descente** : une longue pente entre des poteaux qui renvoient la bille, deux autres pentes jusqu'à la sortie. 6 éclats.

L'écran de fin dit combien d'éclats ont été recueillis sur les quinze.

## Comment il est fait

Tout est en JSON, sans code propre au jeu. `tools/make_assets.py` écrit le manifeste, les scènes (chaque niveau est une courte liste de pièces : dalles, pentes, poteaux, éclats, lanternes, sortie), les textes, les scénarios et l'image des sticks ; la police vient de `scripts/make_font.py`.

| Ce qu'on voit | Ce qui le fait |
| --- | --- |
| La bille qui roule et brille | `rigid3d.Body` (gravité), `rigid3d.Push` (les actions `move_x`, `move_y` dans le repère de la caméra, entité `camera`), `rigid3d.Roll`, `collision3d.Sphere`, `mesh3d.Sphere` + `Material.glow`, `light3d.PointLight` |
| Les dalles et les pentes | `collision3d.Box` + `collision3d.Solid` ; une pente est une boîte tournée (`transform3d.Rotation`), la même pour le dessin (`mesh3d.Box`) |
| Les poteaux qui renvoient la bille | `collision3d.Sphere` + `Solid { bounce: 1.1 }` |
| Les éclats | `collision3d.Sensor` : ajoute 1 à `rules.Number.value` de l'entité `score` et disparaît |
| Les lanternes | `collision3d.Sensor` qui lève `save` ; `checkpoint.Checkpoint` garde alors tous les nombres de la bille (`checkpoint.Saved`) |
| La chute | `rules.Watch` lève `fell` quand la bille passe sous y = -12 ; le `Checkpoint` remet la bille ; un tick plus tard (`rules.Press` lève `settle`), trois `rules.OnAction` annulent sa vitesse |
| La sortie | `collision3d.Sensor` qui lève `exit` ; un `scene_switch.GoToScene` passe au niveau suivant |
| Le compte des éclats d'un niveau à l'autre | l'entité `score` est `scene_switch.Persistent` |
| La caméra qui suit et tourne | `camera3d.Orbit` (centre : la bille, `camera3d.Target`), `follow` pour un suivi souple, `yaw_action` et `zoom_action` |
| Le crépuscule | `light3d.Sky` avec `below` (le vide sombre sous les îles), `light3d.Sun` bas et chaud avec `rim`, `light3d.Fog { sky }` : les îles lointaines se fondent dans le ciel |
| Le HUD et les sticks | `text2d` + `bind.Bind` (le compte), `touch_controls.TouchStick` |

## Les scénarios

- `level_1_is_won`, `level_2_is_won`, `level_3_is_won` : chaque niveau est gagné par un parcours scripté (la vue ne tourne pas : « haut » va vers -Z, « droite » vers +X), qui vérifie le passage aux lanternes, le compte des éclats et le changement de scène. Ils ont été trouvés en essayant avec `gerun` ; une pièce déplacée de quelques décimètres peut les faire échouer : rejouer alors le parcours et ajuster ses ticks.
- `a_shard_is_gathered`, `a_fall_returns_to_the_start`, `the_camera_turns_and_the_way_turns_with_it`, `the_end_starts_again` : les règles une à une.

## Pistes

Des plateformes qui bougent (il faudrait un module de trajets en 3D, à la manière de `patrol2d`), un chronomètre et des records (`records`), des sons de roulement et de chocs (`sound`, en lisant `collision3d.Contacts.impact`), plus de niveaux.
