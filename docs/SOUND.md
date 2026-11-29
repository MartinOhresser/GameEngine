# Son et musique

Un jeu apporte ses sons, comme ses images : des fichiers `.wav` ou `.mp3` dans le dossier `sounds/` du jeu. Le moteur n'en génère pas et n'a pas de banque à lui. Chaque fichier est un son nommé d'après son nom de fichier, sans l'extension (`sounds/footstep_1.mp3` → `footstep_1`). L'export embarque le dossier.

## Le moteur

`app::AudioDevice` (ressource `AudioBackend`) joue des **voix** :

- `start({son, volume, pitch, loop, bus})` démarre une voix et rend son numéro (0 : son inconnu ou pas de carte son) ;
- `set_volume(voix, v)` et `stop(voix)` agissent sur une voix en cours ;
- `set_mix(général, musique, effets)` : les volumes du joueur, que la boucle applique d'après les options `volume_master`, `volume_music`, `volume_effects` (voir [SETTINGS.md](SETTINGS.md)).

Plusieurs voix s'entendent ensemble, le même son plusieurs fois aussi. Une voix sans `loop` s'arrête seule à la fin du son ; une voix en boucle tourne jusqu'à `stop`. Deux bus : `Music` et `Effects`.

Côté SDL, chaque voix est un flux audio SDL branché sur un seul périphérique, qui les mélange (64 voix au plus : au-delà, la plus ancienne qui ne boucle pas laisse sa place). Un `.mp3` de plus de 1 Mo (une musique) est décodé pendant qu'il joue, un peu en avance, par `dr_mp3` (domaine public, `platform/sdl/third_party`) ; les autres sont décodés une fois au chargement.

Sans fenêtre (tests, scénarios), `NullAudio` ne joue rien et `RecordingAudio` note chaque demande (`started()`, `playing()`, `mix()`).

## Le module `sound`

Les sons d'un jeu sont nommés par sa liste `sound` (`"sound": ["footstep_1", "footstep_2", "music_fill", ...]`), chaque nom étant un fichier de `sounds/`.

| Composant | Rôle |
| --- | --- |
| `Sound` | joue un son quand une action est pressée (un bouton de menu, une touche) |
| `OnChange` | joue un son quand un nombre d'une entité grandit (un compteur de sauts, de barrières), passe au-dessus d'une valeur (`crosses` : un rayon qui quitte 0) ou descend (`falls`) |
| `Repeat` | joue un son à intervalle régulier tant qu'un nombre (et un second, `also`) reste entre deux bornes : des pas tant qu'il marche au sol |
| `Loop` | un son qui tourne en boucle tant qu'il est voulu (l'entité existe, marche, `on`, `volume` > 0), avec fondu (`fade`). Son volume peut suivre n'importe quel nombre par un `bind.Bind`. `music` le met avec la musique. Plusieurs `Loop` d'un même son n'en font qu'un, au plus fort de leurs volumes, et il continue d'une scène à l'autre si la suivante le veut aussi : une musique qui ne s'interrompt pas. |

Pour `Sound`, `OnChange` et `Repeat` : `variants` choisit à chaque fois un des sons qui suivent dans la liste (`footstep_1` à `footstep_5`), `pitch_spread` varie un peu la hauteur, pour qu'un son entendu souvent ne soit jamais tout à fait le même. Ce hasard ne puise pas dans le `Random` du jeu : avec ou sans son, le jeu joue pareil. `OnChange` et `Repeat` se taisent pendant la pause ; `Sound` non (les menus de pause font du bruit).

Un scénario vérifie le son par les compteurs : `steps.sound.Repeat.plays >= 3`, `music.sound.Loop.audible == 1`.
