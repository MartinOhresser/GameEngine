# CLAUDE.md — Game Engine

Ce fichier donne à Claude Code le contexte du projet, son objectif, les règles de travail et l'historique des demandes de l'utilisateur (Martin). Lis-le en entier avant d'agir, puis `README.md`, `CONTRIBUTING.md` et `docs/ROADMAP.md`.

## 1. Objectif du projet

Un **moteur de jeu en C++20, basé sur un ECS hyper modulable et très générique**. Ajouter un composant ou un système doit être très facile et ne jamais demander de modifier le cœur.

Ambition à terme : pouvoir faire **n'importe quel type de jeu** :

- 2D ou 3D ;
- entrées clavier, souris, manette, tactile ;
- solo ou réseau (lobby, matchmaking) ;
- interfaces : HUD, menus, inventaires ;
- plateformes : Linux, macOS, Windows, Android, iOS, WebAssembly.

Pari central : **un jeu est du JSON pur** (manifeste, préfabs, scènes, scénarios de test, entrées). Claude écrit ou modifie un jeu à partir d'un simple prompt, sans C++, en assemblant des **modules** existants. Quand le catalogue ne couvre pas un besoin, on **crée ou étend un module générique** (jamais du code propre à un jeu).

Ce que le projet n'est pas : un éditeur visuel, ni un concurrent d'Unity/Godot. C'est un socle propre, testé, extensible.

## 2. Architecture

| Dossier | Rôle |
| --- | --- |
| `include/ge/`, `src/` | Cœur : `core`, `ecs`, `app` (boucle, temps, actions, scènes), `json`, `module`, `game` (chargement, scénarios, export), `platform` (interfaces) |
| `modules/<nom>/` | Un module = `module.json` (source de vérité) + `src/` (systèmes) + `tests/` + `gen/` (code **généré**, ne jamais éditer) + `include/` (en-têtes offerts aux dépendants, facultatif) |
| `games/<nom>/` | Un jeu = `game.json` + `prefabs/` + `scenes/` + `scenarios/` + `input.json` (+ `tools/make_assets.py` qui génère images et scènes) |
| `platform/sdl/` | Seul endroit qui connaît SDL3 (fenêtre, rendu, entrées, audio) ; `platform/android/` : gabarit Gradle, script d'émulateur |
| `tools/gectl/` | CLI : `new-module`, `check`, `generate`, `schema`, `catalog`, `list`, `validate`, `export` (qui rejoue aussi les scénarios) |
| `tools/launcher/` | Le lanceur de jeux, lui-même un jeu JSON |
| `tools/modelkit/` | Modèles 3D low poly générés par script (Python, numpy) en `.glb`, avec aperçu three.js (ADR 0020) ; `tools/soundkit/` : sons générés par script (ambiances, pas, outils, pêche), mesurés et compressés, avec page d'écoute ; `tools/artkit`, `tools/gamekit` : images et écrans des jeux |
| `runner/` | `gerun`/`geplay` : joue un jeu ou ses scénarios |
| `schemas/` | Schémas JSON (module, jeu, préfab, scène, scénario, entrées), générés par `gectl schema` |
| `docs/` | Docs en français ; `docs/adr/` : décisions (0001 à 0015) ; `docs/MODULES.md` (dont « Recettes »), `AUTHORING.md`, `TESTING.md`, `UI.md`, `RENDERING.md`, `EXPORT*.md`, `GAMES.md` (besoin → jeu de référence), jeux (`GAME_*.md`) |
| `.claude/skills/` | Skills du dépôt : `engine-catalog`, `game-from-prompt`, `add-module`, `add-level`, `playtest-headless` (cohérence vérifiée par `scripts/check_skills.py`) |

Jeux existants : `complete_universe` (le grand jeu, en pause depuis le 19 décembre 2026), `lueur` (le plateformer de l'ADR 0015, quatre chapitres), `prisme` (puzzle de lumière), `roulis` (une bille en 3D, ADR 0016), `ile3d` (le relief et la nature en 3D), `gestes3d` (les gestes à la première personne : pêcher, frapper, bâtir), `derniere_lueur` (hordes), `rallumer_la_nuit` (incrémental à fin, cent milliards d'étoiles), `orbites` (golf spatial), `profondeurs` (expéditions minières), `bastion` (défense d'un donjon par trois routes, à dessiner en 2.5D), `kit_demo` (les écrans de `tools/gamekit`), `doodle_jump`, `treasure_run`, `coin_dash`, `sideways_jump`, `sparks`, `pilot`, `move_sprite` (référence), et les trois jeux d'essai de l'ADR 0013 : `game_2048`, `chess`, `tower_defense`.

Modules (91) : `action_control`, `aim2d`, `area2d`, `attractor2d`, `autofire`, `beam2d`, `bind`, `blend`, `bounce2d`, `bounds2d`, `build3d`, `camera2d`, `camera3d`, `cellbody2d`, `checkpoint`, `collision2d`, `collision3d`, `combat2d`, `cord3d`, `crowd2d`, `debug_draw`, `dialogue`, `economy`, `flex3d`, `follow2d`, `fps3d`, `gesture`, `gravity2d`, `grid2d`, `grid_moves`, `health`, `host`, `interact3d`, `inventory`, `jump`, `launch2d`, `launch3d`, `lifetime`, `light2d`, `light3d`, `loadout`, `lottery`, `mesh3d`, `model3d`, `offer`, `particles2d`, `particles3d`, `path2d`, `patrol2d`, `phase`, `pickup`, `plant2d`, `postfx`, `progress`, `reaction`, `records`, `reserve`, `rigid2d`, `rigid3d`, `rules`, `scatter2d`, `scatter3d`, `scene_switch`, `screen_wrap`, `settings`, `sketch2d`, `slide_merge`, `sound`, `sound3d`, `spawner2d`, `sprite2d`, `starfield2d`, `stats`, `strike3d`, `tag`, `terrain2d`, `terrain3d`, `tether2d`, `text2d`, `toggle`, `touch_controls`, `transform2d`, `transform3d`, `tug`, `turns`, `tween2d`, `ui`, `water3d`, `waves`, `wind2d`, `wind3d`.

### Règles d'un module (vérifiées par `scripts/check_modules.py` et clang-tidy)

- Composants à champs **scalaires** seulement (`i32 u32 i64 u64 f32 f64 bool`), liens par `ref` / `ref_set` vers des listes du jeu.
- Systèmes déterministes (hasard via `Random`, temps via `Time`), simulation en `FixedUpdate`, entrées via `app::Actions` (jamais un clavier), pas de création/destruction d'entité pendant `world.each` (passer par `Commands`).
- Aucun code de plateforme. Le code livré n'inclut que les en-têtes du moteur, du module et de ses `depends`. **`depends` sert à ce que le code livré utilise vraiment** (un jeu doit lister les dépendances de chaque module qu'il utilise) ; les tests d'un module peuvent inclure n'importe quel module.
- Pas d'exceptions ni de RTTI ; pas de tableaux C, complexité cognitive ≤ 25, pas de `++` dans une expression (clang-tidy) ; pas de `std::to_chars` / `std::from_chars` flottants (absents sur iOS et WebAssembly) ; code portable GCC, Clang, MSVC, AppleClang, NDK, Emscripten.
- Un module doit être **le plus générique possible** : utilisable par n'importe quel jeu, aucun mot propre à un jeu ou à un genre dans son code, ses noms ni ses descriptions (un genre n'y est qu'un exemple parmi d'autres). **Il peut ne servir aucun jeu du dépôt s'il peut servir un futur jeu** (règle de Martin, 21 novembre 2026). Préférer étendre un module existant à un doublon.

## 3. Commandes utiles

```bash
cmake --preset dev && cmake --build --preset dev && ctest --preset dev   # cycle rapide
CLANG_FORMAT=clang-format-18 ./scripts/check.sh                          # contrôles locaux avant une PR : seulement ce que la branche change
CHECK=all CLANG_FORMAT=clang-format-18 ./scripts/check.sh                # tout, parties longues comprises (> 1 h) : une fois par lot de fonctionnalités, pas à chaque modification
./build/dev/tools/gectl catalog                  # modules, composants, réglages disponibles
./build/dev/tools/gectl new-module <nom> --depends a,b
./build/dev/tools/gectl generate                 # code généré des modules (obligatoire après toute modif de module.json)
./build/dev/tools/gectl schema                   # schémas JSON
./build/dev/tools/gectl validate games/<jeu>/game.json
./build/dev/runner/gerun games/<jeu>/game.json --test   # rejoue les scénarios sans fenêtre
./build/dev/tools/gectl list                     # jeux du dépôt et validité
./build/dev/tools/gectl export games/<jeu>/game.json --target windows|linux|android
./gameEngine.sh                                  # compile et ouvre le lanceur
```

Scénarios (`docs/TESTING.md`) : entrées scriptées et vérifications sans fenêtre ; la clé facultative `"screen": {"width","height"}` joue le scénario sur un écran de téléphone (vue adaptée, pointeur en pixels de cette vue).

## 4. Workflow git, PR et CI

- **Les PR visent toujours `dev`, jamais `main`.** `main` avance par le workflow « Promote dev to main ». Pas de commit direct sur `dev` ni `main`.
- **On ne teste que ce qui a changé** (règle de Martin, 28 décembre 2026). `scripts/what_changed.py` en décide, pour la CI comme pour `check.sh` : des textes → aucun build ; un jeu → un build et ce jeu ; un module → tous les compilateurs et les jeux qui l'utilisent ; le moteur → tout. **Les parties de bout en bout ne se jouent qu'une fois**, quand toutes les fonctionnalités d'un lot sont là, puis après un lot de corrections groupées.
- Avant chaque push : `CLANG_FORMAT=clang-format-18 ./scripts/check.sh` doit passer (`CHECK_BASE=<branche>` pour une branche posée sur une autre). AddressSanitizer et clang-tidy ne tournent **pas** en CI.
- Commits en conventional commits (le titre de PR aussi, contrôlé par la CI). Pied de commit : `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` et `Claude-Session: <url de session>` ; corps de PR en français, terminé par `🤖 Generated with [Claude Code](https://claude.com/claude-code)` et l'URL de session.
- Dépôt : `MartinOhresser/GameEngine`. Avec `gh`, GraphQL est bloqué dans l'environnement cloud : utiliser l'API REST (`gh api repos/MartinOhresser/GameEngine/pulls ...`, fusion par `gh api -X PUT .../pulls/N/merge -f merge_method=merge`).
- **CI à deux niveaux** (`.github/workflows/ci.yml`, refonte de la PR #61) : une PR vers `dev` ne lance que ce qu'elle touche (job `changes`, `scripts/what_changed.py`) : format, modules, skills et lint toujours ; build GCC et scénarios des jeux concernés ; les autres compilateurs si du C++ change ; lecteur SDL, exports réels et émulateur Android si le moteur ou l'export changent. `main` / promotion / PR vers `main` : tout, avec couverture ≥ 90 % et exports des trois jeux d'essai. Un push sur `dev` relance ce qu'il change, seulement pour réchauffer les caches (personne ne l'attend ; un échec y ouvre une issue `ci-failure`).
- **Caches** : chaque job qui compile passe par `.github/actions/ccache` (ccache, utilisé tout seul par CMake via `cmake/GeCompilerCache.cmake`, y compris dans les builds lancés par `gectl export`). **Pas de cache apt** : `cache-apt-pkgs-action` a été essayé et retiré (sans `apt-get update`, il prend des 404 pour un succès et met en cache une liste vide). Export Windows : en PR, `gectl export` avec Ninja + ccache (environnement MSVC, `CMAKE_GENERATOR=Ninja`) ; à la promotion seulement, `scripts\export.cmd` comme un utilisateur (générateur Visual Studio, pas de ccache, compilé sur tous les cœurs : `--parallel`, `UseMultiToolTask`). Un nouveau job qui compile doit utiliser l'action `ccache`.
- Échecs d'infrastructure fréquents : Maven Central « 429 », apt « 503 » → `scripts/ci_retry.sh`, cache Gradle, miroir Maven (`scripts/ci_gradle_mirror.sh`, CI seulement), action `.github/actions/sdl-deps`. Un job qui tombe pour cette raison se relance sans rien changer.
- Un gabarit Android livré aux utilisateurs (`platform/android/template`) ne doit pas être modifié pour les besoins de la CI.

## 5. Environnement de travail

Depuis le 20 novembre 2026, Martin travaille dans **Claude Code (application de bureau) sur son PC Windows 11** :

- Dépôt : `C:\Users\Martin\Desktop\GameEngine`. Visual Studio 2026 Community (CMake fourni dans `Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin`, pas dans le PATH d'un PowerShell ordinaire), WSL 2 Ubuntu pour `check.sh`, `gh` dans `C:\Program Files\GitHub CLI\gh.exe` (connecté). Pas de Python côté Windows (seulement dans WSL). L'exécution de scripts `.ps1` est désactivée : passer par des `.cmd` ou bash.
- **Il veut voir les commandes longues dans un terminal visible** (panneau Terminal de l'app) : builds, tests, exports, `check.sh`.
- Les dossiers `build/<preset>` du dépôt Windows sont des builds MSVC : **ne pas lancer de build Linux depuis WSL dans `/mnt/c/...`** (même dossiers, et le disque Windows vu de WSL est lent). Les builds et `check.sh` côté Linux se font dans un clone sur le disque de WSL, `~/ge-verify`, qui récupère la branche du dépôt Windows (`git fetch /mnt/c/Users/Martin/Desktop/GameEngine <branche>`). Outils de WSL (installés le 23 novembre 2026 par `scripts/setup_linux.sh --dev --android`) : ccache, clang, clang-tidy-18, clang-format-18, SDK et NDK Android (`~/Android/Sdk`), numpy et Pillow (images des jeux). XTest (`libxtst-dev`, demandé par SDL 3.4) n'y est pas encore : passer `-DSDL_X11_XTEST=OFF` aux builds du backend SDL dans WSL (`GE_TIDY_CMAKE_ARGS` pour le tidy ciblé). Ne pas lancer de build Windows et de build WSL en même temps : le PC (Core Ultra 7 255U, 15 Go, dont 7,6 pour WSL) sature et tout ralentit. **Formater avec le `clang-format-18` de WSL**, pas avec celui de Visual Studio (version 22, qui diffère de la CI sur certaines lignes). clang 18 y prend par erreur la chaîne GCC 14 sans sa libstdc++ : configurer le preset `tidy` avec `-DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/13`.

Ancien environnement (sandbox cloud du projet Claude, avant le 20 novembre 2026), pour mémoire :

- Réseau du shell coupé : **pas d'installation de paquets** (pip, npm, apt). Travailler avec les outils présents (clang-format-18, g++, cmake, gradle, Python). Si un outil manque, le dire.
- Proxy sortant : ne jamais contourner un refus, le signaler. `sleep` long bloqué : attendre avec une boucle bornée ou une tâche de fond.
- Ne pas éditer pendant qu'un `check.sh` compile.
- Les docs de projet durables vivent aussi dans le projet Claude « Game Engine » (outil Projects) : `claude/adr-0012-export-android.md`, `claude/adr-0013-2048-echecs-tower-defense.md`.

## 6. Historique des demandes de l'utilisateur (dans l'ordre)

1. **Socle** : ECS modulable, jeux décrits en JSON, modules générés (`module.json` → `gectl generate`), scénarios, skills du dépôt (ADR 0001–0006), plateforme SDL3 et rendu 2D (0007–0008), interface et inventaire par données (0009), monde généré et sauvegarde (0010), lanceur et export Windows/Linux (0011).
2. **ADR 0012 — export Android** : `gectl export --target android` (APK via NDK + Gradle), CI avec émulateur qui joue le jeu (tape, glisse, joystick) ; plein écran réel sur Android.
3. **ADR 0013 — trois jeux sans C++** (G1–G11 faits) : `game_2048` (module `slide_merge`), `chess` (échecs complets : `grid_moves`, `turns`, `grid2d`, `rules`), `tower_defense` (`path2d`, `autofire`, `waves`, `economy`, `health`, `bounds2d`). Chaque besoin a donné un module **générique**. PR #60 fusionnée dans `dev`. Optionnel non fait : G12 `sfx`.
4. **« Vérifie que tous les nouveaux modules sont bien génériques… »** puis **« enchaîne toutes les PR »** : audit de généricité des modules créés pour les trois jeux, PR enchaînées vers `dev`.
5. **« La CI a échoué » / « ça a re-fail »** : correction des échecs d'export Android (fenêtre 24 px trop courte à cause de la barre d'état → plein écran ; Maven 429).
6. **Demande en trois parties (20 novembre 2026)** :
   1. **Nettoyer la CI GitHub** : trop longue (≈ 2/3 du temps du projet passé dessus) et trop instable. Chercher les récurrences d'échec et **adapter les skills** (ajout/modification de modules, création de jeux…) pour les éviter ; **ne tester sur GitHub que ce qui ne peut pas l'être en local**. → **Fait** : PR #61 fusionnée dans `dev` (CI à deux niveaux, ~10 min de temps de mur au lieu de ~30 pour l'export Windows seul, reprises et miroir Maven, scénarios `"screen"` pour tester les touchers de téléphone en local). **Reste** : intégrer les leçons de CI dans les skills (voir §7).
   2. **Vérifier, un par un, que tous les skills (et modules) sont génériques**, sans spécialisation à un jeu ou à un genre. Cas cités : **l'inventaire de treasure run et l'échiquier, ou les tuiles en général, semblent faire doublon.** → **En cours** (audit fait, correctifs partiels, voir §7).
   3. **Ensuite seulement** : discuter de pistes pour **améliorer les graphismes** en ajoutant d'autres modules de rendu avec un autre style graphique. Discussion, pas de code avant d'avoir fini 1 et 2.
7. **20 novembre 2026, 21 h 49** : « C'est pas du tout assez efficace. On arrête tout. » → passage du projet Claude (sandbox cloud) à **Claude Code sur son PC** (§5) ; le travail non poussé de la branche `chore/audit-modules` du sandbox a été perdu.
8. **20–21 novembre 2026, Claude Code** : « Je veux que la CI soit plus optimisée et rapide » → PR #62 à #64 (ccache local et en CI, export Windows des PR avec Ninja + ccache, clés de cache) : une PR passe de ~10 min à ~5,5 min. Puis « refait l'audit des modules : le plus générique possible, pouvoir servir à n'importe quel jeu ; un module qui ne sert à aucun jeu mais peut servir un futur jeu, c'est bien aussi » → branche `refactor/audit-modules` (§7).
9. **23 novembre 2026, objectifs à très long terme** : une grande bibliothèque de modules (jeux faciles à faire et **beaux, dignes des jeux récents**), la 3D ou la 2D isométrique, le multijoueur (à définir). **Sprint en cours : rendre les jeux beaux** → un plateformer 2D façon Ori / Limbo (préférés à Little Nightmares, Hollow Knight, Inside), validé par Martin :
   - style « silhouettes de Limbo, lumière d'Ori », avec une petite cinématique ;
   - images générées par numpy + Pillow dans WSL ;
   - **un seul renderer, l'existant amélioré** (pas un second).

   Plan : **ADR 0015** (étapes B1 à B9).
10. **24 novembre 2026, « Complete Universe »** : un jeu complet de 5 à 10 heures, décrit par le GDD et les fiches fragments de Martin (`docs/complete_universe/`). Tout se fait sur la **branche longue `complete-universe`**, avec le **minimum de CI et de contrôles** : voir la section suivante. Roadmap globale, roadmap du tutoriel, décisions de Martin et propositions par défaut : `docs/complete_universe/ROADMAP.md`, `TUTORIEL.md`, `DECISIONS.md`. Pour une question de design (le jeu), demander à Martin ; pour la technique, décider seul et noter le choix dans `DECISIONS.md`.

11. **19 décembre 2026** : le jalon Complete Universe est dans `dev` et `main` (PR #216 et #217). Martin met le jeu **en pause** : « on progresse à présent sur game engine global ». Le travail du moteur passe par des PR vers `dev` (§4). La branche `complete-universe` n'existe plus sur GitHub ; ne pas la recréer ni proposer d'étape du jeu avant qu'il le demande. Première étape, validée : finir l'ADR 0014 (**fait**). Deuxième, demandée par Martin : la manette (**fait** : sources `pad:…`, `docs/PLATFORM.md`). Proposée ensuite, à confirmer : `spawner2d.Generator` ; la 2D isométrique, la 3D et le multijoueur demandent chacun un ADR et ses choix.

### Travailler sur `ilot`

Règle de Martin, 28 décembre 2026 : **d'abord un jeu qui marche, qui a du sens et qui lui plaît ; la robustesse ensuite.** Pour Îlot, ces règles remplacent celles du §4 :

- Tout le travail sur Îlot se pousse directement sur la branche `ilot` : ni PR, ni CI, ni export, ni `check.sh`.
- Avant de pousser : le jeu se régénère, il est valide (`gectl validate`), il se lance, et ce qu'on vient de faire marche (une partie courte, regardée à l'image). Rien d'autre.
- Les parties enregistrées ne sont pas tenues à jour ici. Elles se réenregistrent une fois, après l'accord de Martin.
- Le lanceur de Martin est compilé depuis cette branche : elle doit toujours se jouer.
- **Rien d'Îlot ne va dans `dev` avant que Martin dise que le jeu est bon.** Viennent alors, en une fois : les parties complètes, `CHECK=all ./scripts/check.sh`, les autres systèmes, les exports, puis une PR `ilot` → `dev`.
- Un module ou un changement du moteur dont Îlot a besoin se fait aussi sur `ilot`, avec ses tests unitaires.

### Travailler sur `complete-universe` (en pause)

Ces règles remplacent celles du §4 pour cette branche :

- Chaque étape est une PR vers `complete-universe`, pas vers `dev`. Martin la fusionne.
- La CI ne tourne pas sur ces PR (exclues de `ci.yml`).
- Avant de pousser :
  - `gectl generate` et `gectl schema` si un `module.json` change ;
  - la compilation Windows ;
  - les tests du module touché ;
  - `gerun games/complete_universe/game.json --test`.
- Pas de `check.sh`, ni de clang-tidy, de clang-format, de WSL ou d'export entre deux jalons.
- **Aux jalons J1 à J7 seulement** : la vérification complète (`check.sh` dans WSL, tous les tests, `gectl list`, export Windows), puis une PR `complete-universe` → `dev` avec la CI normale. Le protocole est dans `docs/complete_universe/ROADMAP.md`.

## 7. État de l'audit des modules (21 novembre 2026)

### Fait sur `refactor/audit-modules`

- Nouveau module **`tag`** (`tag.Tag`, `ge/mod/tag/find.hpp` : `tag::find`, `tag::tagged`) : remplace `ui.Tag`, qui n'avait rien d'UI ; la recherche « entité la plus ancienne portant ce nom » existait en 4 copies (`ui`, `rules`, `records`, `path2d`).
- `depends` réduits au code livré (`autofire`, `economy`, `grid_moves`, `path2d`, `rules`, `slide_merge`) ; `check_modules.py` laisse les tests d'un module inclure n'importe quel module.
- `action_control.Controlled.action_x/action_y` (défaut `move_x`/`move_y`) ; `bounce2d.Bouncy.kills` retiré (identique à `vanish`) ; commentaires d'`economy` sans « tower ».
- Jeux, scènes, préfabs, `make_assets.py`, docs, tests et schémas migrés ; skill `add-module` et règle de généricité (§2) mis à jour. Les ADR 0009 et 0013 citent encore `ui.Tag` (historique).

### Décisions en attente de Martin (ne pas coder avant)

1. ~~Doublon grille / curseur~~ : fait (ADR 0014, option A, terminée le 19 décembre 2026) : une seule grille (`grid2d.Grid`, dans le monde ou à l'écran), un seul curseur de cases (`GridCursor`), que lit `inventory.Hand` ; `ui.Menu` reste pour les boutons posés librement.
2. **`spawner2d.Generator`** : choix de préfabs en emplacements figés (`prefab`, `alt_prefab`, `alt2_prefab`, `extra_prefab`, chacun avec chance de départ et de fin) taillés pour doodle_jump/sideways_jump ; plus générique : une liste d'entités « choix » (préfab, poids, progression), comme `grid_moves.Pattern`. Cassant pour ces deux jeux.
3. **Ramassage** : `pickup.Collector.score` additionne dans son propre champ, `economy.Wallet` et `inventory` ont leurs propres façons de recevoir ; piste : un `Pickup` qui ajoute sa valeur à n'importe quel champ (comme `rules.OnAction`).
4. Petits : `debug_draw.Square` = `Rect` carré (10 fichiers de jeux l'utilisent) ; `patrol2d` (aller-retour entre deux limites) et `path2d` (suite de points) restent distincts.

### Reste à faire ensuite

- ~~Skills~~ : fait avec B9 (24 novembre 2026) : `docs/GAMES.md`, skills sans liste figée ni affirmation périmée, leçons de CI dans `add-module` et `docs/MODULES.md` (« Recettes »), `"screen"` documenté.
- **Rappels à donner à Martin** : promouvoir `dev` → `main` (workflow « Promote dev to main »), activer « Automatically delete head branches », lancer une fois le workflow « Flaky tests ».
- Les graphismes (§6, point 9) : ADR 0015 faite de B0 à B9 (24 novembre 2026) ; seul reste, mis de côté, le niveau à shader de B6.

## 8. Façon de travailler avec Martin

- Il parle **français** ; documentation du projet en français, code et commentaires d'API en anglais.
- **Il déteste les longs silences et le temps perdu.** Envoyer régulièrement un court message de statut (une ou deux phrases) quand une tâche dure ; dire d'emblée ce qu'on fait.
- **Efficacité d'abord** : des étapes courtes, vérifiées localement et ciblées ; éviter les refontes tentaculaires lancées d'un bloc et les vérifications de 30 minutes quand un contrôle ciblé suffit. Un `check.sh` complet seulement avant un push de code C++.
- Pour un changement **cassant et large** (migration de nombreux fichiers de jeux, nouvelle architecture), **cadrer et demander** avant de coder, plutôt que de découvrir l'ampleur en cours de route.
- Il a autorisé d'enchaîner les PR vers `dev` quand le travail est clair, mais pas de toucher `main`.
- Les tâches doivent déboucher sur quelque chose d'utilisable (PR fusionnable, doc à jour), pas sur un compte rendu d'efforts.
