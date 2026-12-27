# Options du joueur

Plein écran ou fenêtre, taille, VSync, images par seconde, volumes, langue, touches : ce que le joueur règle dans un menu d'options. Le jeu reste du JSON ; le moteur garde les choix, la plateforme les applique.

## La ressource `app::Settings`

Des valeurs (des textes, le plus souvent des nombres entiers) sous un nom :

- les **valeurs par défaut** viennent de la clé `settings` du manifeste (`{"display_mode": 2, "volume_music": 80}`) ;
- les **choix du joueur** passent devant ; eux seuls sont enregistrés, dans `settings.txt`, à côté de `save.txt` (dossier de données de l'utilisateur). Une nouvelle partie qui efface la sauvegarde ne touche donc pas aux options, et une nouvelle version du jeu peut changer ses valeurs par défaut.

Les options ne font pas partie de l'état du monde (pas d'empreinte) : un scénario part des valeurs du manifeste et de rien d'autre.

## Les noms que l'hôte comprend

| Nom | Valeur |
| --- | --- |
| `display_mode` | 0 plein écran (l'écran prend la taille `display_size`), 1 fenêtré, 2 sans bordure (une fenêtre sans bord sur tout l'écran, à sa taille). Un téléphone remplit toujours l'écran. |
| `display_size` | `"1920 x 1080"` : un élément de la liste d'exécution `display_sizes`, que l'hôte remplit avec les tailles de l'écran, la plus grande d'abord. Vide : la taille de l'écran en plein écran, celle du jeu (réduite pour tenir) en fenêtré. |
| `vsync` | 1 : attendre le rafraîchissement de l'écran (pas de déchirure) ; 0 : non. |
| `frame_rate` | au plus tant d'images par seconde ; 0 : sans limite. La simulation ne change pas : elle tourne toujours au `tick_rate` du jeu. |
| `interface_size` | la taille de l'interface, en centièmes (100 : normale ; de 50 à 200), pour un jeu dont la surface suit l'écran (`window.adapt`) : la surface de dessin devient plus petite, donc ce qui s'y pose paraît plus grand. Le monde en 3D ne change pas. |
| `volume_master`, `volume_music`, `volume_effects` | de 0 (muet) à 100 (par défaut) : le volume de tout, de la musique, des autres sons (`AudioDevice::set_mix`, voir [SOUND.md](SOUND.md)). |
| `language` | le numéro d'un des fichiers `strings` du manifeste, dans son ordre (0 : le premier). Appliqué par le module `settings`. |
| `input.<contrôle>` | les touches choisies pour un contrôle, séparées par des virgules (`input.jump key:j`). Un contrôle est une action (`jump`, ou le côté positif d'un axe : `move_x`) ou le côté négatif d'un axe (`move_x-`). Ces touches remplacent les touches et boutons de souris du fichier d'entrées pour ce contrôle ; la manette et le tactile restent. |

Un jeu peut garder d'autres options à lui : l'hôte les laisse.

L'hôte applique l'affichage seulement si le jeu en parle (une valeur par défaut ou un choix pour `display_mode`, `display_size` ou `vsync`) : un jeu sans options garde sa fenêtre.

## Le module `settings`

Les lignes d'un menu d'options. Les noms des options sont la liste `setting` du jeu (`"setting": ["display_mode", "volume_music", ...]`).

| Composant | Rôle |
| --- | --- |
| `Setting` | une option (`key`), sur une entité qui a un `tag.Tag` et un `ui.Button` (sa ligne). Presser la ligne passe au choix suivant ; tant qu'elle a le focus, `less` et `more` passent au précédent et au suivant. Les choix sont, dans l'ordre de préférence : ses `Option` ; sinon les éléments de la liste d'exécution `list` (on garde le texte de l'élément : `display_sizes`) ; sinon les nombres de `min` à `max` par `step`. `value` est le choix en cours. |
| `Option` | un choix d'une option : `value` (le nombre gardé), `string` (le texte qu'un `Show` affiche), dans l'ordre de `order`. |
| `Show` | sur un `text2d.Text` : affiche le choix en cours (le texte de l'`Option`, l'élément de la liste par un `text2d.Dynamic`, ou le nombre dans `{value}`). |
| `Step` | un bouton à côté d'une ligne, pour la souris : fait avancer l'option de `by` choix (-1 ou 1). |
| `Rebind` | une ligne qui donne une touche à un contrôle (`action`, `negative` pour le côté négatif d'un axe) : pressée, l'hôte prend la prochaine touche ou le prochain bouton de souris ; Échap abandonne. Ce qui pilote le contrôle est écrit dans l'élément `item` de la liste `list`, pour un texte avec `text2d.Dynamic` : le texte du jeu `input.<sorte>.<nom>` pour chaque touche (`input.key.space` : « Espace ») ou sinon son nom en capitales ; pendant l'attente, le texte `input.waiting`. |
| `Reset` | quand l'action est pressée, oublie les choix du joueur : tous, ou avec `keys` seulement les touches. |

```jsonc
// Une ligne « Affichage » qui passe de Plein écran à Fenêtré à Sans bordure.
{ "name": "mode", "components": {
    "tag.Tag": { "tag": "mode" },
    "transform2d.Position": { "x": 960, "y": 300 },
    "ui.Button": { "menu": "options", "order": 0, "width": 900, "height": 60 },
    "settings.Setting": { "key": "display_mode", "less": "menu_left", "more": "menu_right" } } },
{ "name": "mode_full",   "components": { "settings.Option": { "setting": "mode", "order": 0, "value": 0, "string": "options.full" } } },
{ "name": "mode_window", "components": { "settings.Option": { "setting": "mode", "order": 1, "value": 1, "string": "options.window" } } },
{ "name": "mode_value",  "components": {
    "transform2d.Position": { "x": 1300, "y": 300 },
    "text2d.Text": { "font": "font", "screen": true }, "settings.Show": { "setting": "mode" } } }
```

**Nommer une touche dans un texte.** Un texte du jeu qui dit une touche l'écrit `{key:action}` (`{key:jump}` ; `{key:move_x-}` pour le côté négatif d'un axe) : le joueur voit la touche qu'il a choisie, sous les mêmes noms que la page des commandes. Une invite, une phrase d'aide ou un tutoriel ne ment donc pas après un changement.

## Côté plateforme

`ge::platform::run_loop` applique les options à chaque changement de `Settings::revision` (voir [PLATFORM.md](PLATFORM.md)) ; `geplay` et le lanceur lisent et écrivent `settings.txt`. `ScriptedBackend` retient ce qu'on lui a demandé d'afficher (`display`, `displays`), le temps qu'on l'a fait attendre (`waited`) et des tailles d'écran (`set_display_sizes`), pour les tests.
