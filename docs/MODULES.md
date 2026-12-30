# Modules

Un module ajoute des composants et des systèmes au moteur sans toucher au noyau. Il est décrit par un fichier `module.json`, dont le moteur génère le code des composants et l'enregistrement des systèmes. Il ne reste à écrire à la main que la logique de chaque système.

## Structure d'un module

```
modules/<nom>/
  module.json            la description (source de vérité)
  src/<nom>.cpp          les systèmes, écrits à la main
  gen/                   code généré par `gectl generate`, versionné
```

Le dossier porte le même nom que le module. Les modules sont des bibliothèques statiques : pas de chargement dynamique, donc le même code fonctionne sur desktop, mobile et web.

## `module.json`

```json
{
  "$schema": "../../schemas/module.schema.json",
  "schema_version": 1,
  "name": "screen_wrap",
  "version": "0.1.0",
  "description": "Les entités qui sortent d'un côté reviennent de l'autre.",
  "depends": ["transform2d"],
  "components": [
    {
      "name": "WrapArea",
      "replicable": false,
      "fields": [
        { "name": "width", "type": "f32", "default": 800 },
        { "name": "height", "type": "f32", "default": 600 }
      ]
    }
  ],
  "systems": [
    {
      "name": "wrap",
      "stage": "FixedUpdate",
      "reads": ["WrapArea"],
      "writes": ["transform2d.Position"],
      "after": ["transform2d.integrate"]
    }
  ]
}
```

| Clé | Rôle |
| --- | --- |
| `name`, `version` | Nom en `snake_case` et version `x.y.z`. |
| `depends` | Modules utilisés. Ils doivent être installés avant celui-ci. |
| `state[]` | Les ressources du module qui tiennent de l'état, par le nom de leur type (`"Kept"` pour `Kept::saved_as = "checkpoint.Kept"`). Le code généré appelle alors `void keep_state(app::App&)`, à définir dans le module. Rare : l'état va d'abord dans des composants. |
| `params[]` | Réglages que le manifeste d'un jeu peut changer : `name`, `type`, `default` (obligatoire), `min` et `max` optionnels (types numériques). |
| `components[].replicable` | Obligatoire : le composant fait-il partie de l'état qu'un jeu en réseau répliquerait ? |
| `components[].fields[]` | `name`, `type` (`i32 u32 i64 u64 f32 f64 bool`), `default` optionnel (zéro sinon), `ref` optionnel (champ `u32` seulement, `snake_case`) : le champ désigne un élément d'une liste du jeu (`"ref": "atlas"` pour un atlas) ; les fichiers de jeu peuvent écrire son nom au lieu de son numéro ; `ref_set` est le même principe pour un ensemble de noms (un masque de 32 bits au plus : des couches, des catégories), écrit comme un tableau de noms. |
| `systems[].stage` | `Startup`, `PreUpdate`, `FixedUpdate`, `Update` ou `PostUpdate`. La logique de jeu va dans `FixedUpdate`. |
| `systems[].reads`, `writes` | Composants touchés : `Nom` pour le module, `module.Nom` pour une dépendance. |
| `systems[].after`, `before` | Ordre par rapport à d'autres systèmes, même notation. |
| `systems[].while_paused` | `true` : un système de `FixedUpdate` qui tourne encore quand le jeu est en pause (`Time::paused`, mis par un `toggle.Toggle` qui a `pauses`). Les autres attendent. Réservé à ce qui doit marcher dans un menu de pause : `ui`, `phase`, `scene_switch`, `host`, `toggle`, et `grid2d.place` pour les grilles à l'écran. |

Le schéma `schemas/module.schema.json` donne l'autocomplétion dans les éditeurs. `gectl check` applique les mêmes règles, plus celles qu'un schéma ne sait pas exprimer : références entre modules, dépendances déclarées, cycles, nom du dossier.

## Ce qui est généré

`gectl generate` écrit dans `gen/` :

- un `struct` par composant, avec ses valeurs par défaut, `operator==` et `hash` (donc inclus dans l'empreinte du monde) ;
- une structure `Params` (si le module déclare des `params`), stockée comme ressource : `world.resource<Params>()` ;
- pour chaque composant, une fonction qui le construit sur une entité à partir de valeurs lues dans un fichier de jeu (les champs absents gardent leur défaut) ; c'est ce qui permet de créer des entités depuis du JSON sans code ;
- la déclaration de chaque système, `void nom(ecs::World&)`, que le module doit définir : un système oublié fait échouer l'édition de liens ;
- `info()`, la description du module, et `install(App&)`, qui enregistre le module et ses systèmes sous le nom `module.systeme`, avec leur ordre.

Les fichiers générés sont versionnés pour que les cibles croisées (Android, iOS, WebAssembly) n'aient pas besoin de lancer `gectl`. La CI échoue s'ils ne correspondent plus au `module.json` (`gectl generate --check`).

## Utiliser un module

```cpp
ge::app::App app;
ge::mod::transform2d::install(app);
ge::mod::screen_wrap::install(app); // après transform2d, sa dépendance
// app.module_problems() et app.schedule().problems() doivent être vides.
```

## `gectl`

| Commande | Effet |
| --- | --- |
| `gectl check` | Valide tous les `module.json` et leurs liens. |
| `gectl catalog [--compact]` | Affiche en JSON ce que le moteur et les modules offrent : c'est ce que lit Claude pour choisir des modules. |
| `gectl generate [--check] [module...]` | Écrit (ou vérifie) le code généré. |
| `gectl new-module NOM [--depends A,B]` | Crée `modules/NOM` avec un exemple qui compile et passe son test. |
| `gectl validate JEU.json` | Valide un jeu (voir [MANIFEST.md](MANIFEST.md)). |
| `gectl schema [--check]` | Écrit les schémas JSON des fichiers de jeu. |

Codes de sortie : 0 succès, 1 invalide ou périmé, 2 erreur d'usage. Les erreurs indiquent le fichier, l'endroit dans le document et la raison.

## Ajouter un module

Un module est **un dossier** : CMake trouve tout dossier de `modules/` qui contient un `module.json` (ses `depends` deviennent des dépendances d'édition de liens) et le lanceur `gerun` le lie tout seul. Aucun fichier CMake à modifier.

1. `gectl new-module <nom> --depends <modules utilisés>` crée le squelette : `module.json`, `src/<nom>.cpp`, `tests/test_<nom>.cpp` et le code généré, avec un exemple qui compile et passe son test.
2. Décrire les composants et systèmes dans `module.json`, puis `gectl generate <nom>`.
3. Écrire les systèmes dans `src/<nom>.cpp` et leurs tests dans `modules/<nom>/tests/` (compilés avec les autres tests).
4. Relancer CMake (`cmake --preset dev`), puis `./scripts/check.sh` avant la pull request.

Claude suit la même marche avec le skill `add-module` ; voir [AUTHORING.md](AUTHORING.md).

## Recettes

Ce que les modules du dépôt ont appris, pour ne pas le réinventer.

### Rester générique

- **Un ensemble plutôt que des emplacements figés.** Quand un comportement a plusieurs variantes (plusieurs animations, plusieurs façons de se déplacer), chaque variante est une entité à part qui nomme son ensemble dans une liste du jeu (`"ref": "animation_set"`, `"ref": "mover_kind"`). Ce sont `sprite2d.AnimationClip` et `grid_moves.Pattern`, pas des champs `idle_frame`, `run_frame`, `jump_frame`. Toutes les copies d'un préfab partagent l'ensemble.
- **Un nombre nommé par le jeu.** Un champ `"ref": "field"` laisse le jeu désigner n'importe quel nombre (`"transform2d.Velocity.x"`, `"collision2d.Blocked.below"`). On le lit par la ressource `app::FieldTable` ; un booléen vaut 0 ou 1. Exemples : `sprite2d.FrameBind`, `sprite2d.AnimationClip`, `tween2d.Tween`, `rules.Watch`. « Aucun champ » s'écrit avec le défaut `4294967295`.
- **Une autre entité** se désigne par son étiquette (`"ref": "tag"`, `ge/mod/tag/find.hpp`), ou par `transform2d.Owner` pour une entité créée pour une autre.
- **`Disabled` arrête une entité.** Un module qui fait agir une entité (déplacer, sauter, tirer, compter) ne le fait pas quand elle a `transform2d.Disabled`. C'est ce qui permet à `phase.ActiveIn` de figer un personnage pendant une cinématique ou un menu.

### Entre modules

- **Un en-tête public** (`modules/<nom>/include/ge/mod/<nom>/…`, en-tête seul) offre une aide aux modules qui dépendent de celui-ci, sans appel d'un module à l'autre : `tag/find.hpp` (retrouver une entité), `transform2d/drawn.hpp` (où dessiner entre deux ticks), `sprite2d/layered.hpp` (dessiner sur une couche de sprites).
- **L'ordre ne se règle qu'avec ses dépendances.** `after` et `before` ne peuvent nommer qu'un système du module ou de ses `depends` : un nom inconnu est une erreur du programme (`schedule().problems()`). Un module qui lit l'état d'un autre sans en dépendre doit donc donner le même résultat quel que soit l'ordre. Il lit un fait stable (`collision2d.Blocked.below` : « posé au sol ») plutôt qu'une valeur qui change au milieu du tick (la vitesse verticale, que la gravité vient de modifier).

### Porter, déposer, user, bâtir, démolir

**Une limite de poids** (`reserve.Load`) : les stocks de l'entité et de ceux qui lui appartiennent pèsent `amount × unit_weight`. Un don qui dépasse est réduit, par multiples de `step`, et `refused_action` le dit ; ce qui est écrit droit dans un `amount` est repris au tick suivant.

```json
{"name": "porte", "components": {"tag.Tag": {"tag": "porte"}, "reserve.Load": {"max": 40, "refused_action": "trop_lourd"}}},
{"name": "porte_bois", "components": {"transform2d.Owner": {"entity": "porte"},
  "reserve.Reserve": {"kind": "wood", "amount": 0, "max": 99, "unit_weight": 8}}}
```

**Un stock commun à plusieurs dépôts** (`reserve.Stash` avec `store`) : le stock est une entité étiquetée avec ses `Reserve`, chaque dépôt n'en est qu'une porte, et le perdre ne perd rien. Une porte par geste : tout poser, ou reprendre un rondin.

```json
{"components": {"reserve.Stash": {"put": "deposer", "store": "stock", "carrier": "porte"}}},
{"components": {"reserve.Stash": {"take": "reprendre_bois", "store": "stock", "carrier": "porte", "kind": "wood", "take_amount": 1}}}
```

**Un outil qui s'use** (`reserve.Wear`) : n'activer l'entité que tant que l'outil est en main (`toggle`, `phase`). Au bout de `uses` coups, un exemplaire quitte le stock ; `left` (de 1 à 0) sert de jauge.

```json
{"components": {"reserve.Wear": {"kind": "axe", "action": "coup_utile", "uses": 30, "broken_action": "outil_casse"}}}
```

**Un chantier** (`build3d`) : `partial` laisse bâtir aussi loin que ce qui est là le permet ; `Bringer.ahead` apporte aussi pour les étapes à venir ; `Heap` montre ce qui attend, par ressource (ici un deuxième tas au-delà de 6).

```json
{"components": {"build3d.Site": {"stages": 2, "work": 8, "partial": true}}, "parts": [
  {"components": {"build3d.Supply": {"stage": 0, "kind": "plank", "amount": 20}}},
  {"components": {"build3d.Heap": {"kind": "plank"}, "model3d.Model": {"model": "tas_planches"}}},
  {"components": {"build3d.Heap": {"kind": "plank", "above": 6}, "model3d.Model": {"model": "tas_planches"}}}]}
```

**Démolir** (`build3d.Salvage`, sur l'entité du `Site`) : une part tirée entre `low` et `high` de chaque ressource revient. « Avec le bon outil » est l'affaire de `strike3d` : une partie bâtie est un `Sturdy` de la matière voulue (l'`Edge` de l'outil la choisit), qui verse ses coups dans `Salvage.effort`. La part revient à `carrier` tant que sa limite de poids le permet, le reste à `to`.

```json
{"components": {"build3d.Site": {"stages": 1}, "build3d.Salvage": {"low": 0.2, "high": 0.5, "work": 4, "carrier": "porte", "to": "stock", "action": "demoli"}},
 "parts": [{"components": {"build3d.InStage": {"first": 1}, "collision3d.Box": {"width": 2, "height": 2, "depth": 2},
   "strike3d.Sturdy": {"material": "wood", "strength": 0},
   "strike3d.Yield": {"field": "build3d.Salvage.effort", "amount": 1, "each_hit": true, "by_power": true}}}]}
```

**Jeter ce qu'on tient** (`reserve.Drop`, une entité par ressource, active tant qu'on la tient) : `action` retire `lot` unités et fait apparaître le préfab ramassable, `all_action` tout le stock (un objet par lot, 64 au plus par appui ; avec `field`, un seul objet à qui l'on dit combien il contient ; `pile` : le préfab de cet objet quand il en contient plus d'un lot). Un tas dont `interact3d.Usable.value` est ce nombre, avec `needs_each`, se ramasse autant qu'on a de place et garde le reste. Le préfab se place lui-même (`interact3d.PutDown`) ; avec `leaves` (une main, l'arrière d'un camion), on le voit partir de là, voler `seconds` secondes et se poser (`down_action` : le bruit de la chute), et personne ne le ramasse en l'air. Sans endroit ni préfab, rien ne quitte le stock. Appui court ou long : un `gesture.Charge`.

```json
{"components": {"gesture.Charge": {"action": "jeter", "min": 0.6, "short_action": "jeter_un", "released": "jeter_tout"}}},
{"components": {"reserve.Drop": {"kind": "coconut", "action": "jeter_un", "all_action": "jeter_tout", "prefab": "coconut", "carrier": "carried"}}}
```

**Le meilleur dépôt** (`checkpoint.Spot` avec `group`) : parmi les lieux ouverts d'un groupe, un seul a `best` : le plus haut `rank`, puis le plus anciennement ouvert. Il change seul quand un lieu ouvre ou ferme ; un lieu exclu n'a pas de `Spot` dans le groupe. `action` est levée quand un `Spot` devient ou cesse d'être le meilleur. On montre ses objets (et ses `Usable`, inutilisables une fois cachés) avec `bind.ShownWhen` sur `checkpoint.Spot.best`.

```json
{"components": {"tag.Tag": {"tag": "cabane_depot"}, "checkpoint.Spot": {"group": "depot", "rank": 2}, "toggle.ActiveBy": {"toggle": "cabane_batie"}}},
{"components": {"bind.ShownWhen": {"source": "checkpoint.Spot.best", "from": "cabane_depot", "min": 0.5, "max": 2}, "transform2d.Hidden": {}}}
```

**Une limite qui grandit** (sac à dos) : rien de neuf, `stats.Value` écrit `reserve.Load.max`, et un `stats.Modifier`, activé une fois le sac fait, l'augmente.

```json
{"components": {"reserve.Load": {"max": 50}, "stats.Value": {"field": "reserve.Load.max", "base": 50, "stat": "porte_max"}}},
{"components": {"stats.Modifier": {"stat": "porte_max", "add": 20}, "toggle.ActiveBy": {"toggle": "sac_fait"}}}
```

**Ajouter à un ouvrage** (`build3d.Mount` et `Plan.on` : une broche sur un feu, un canon sur une tour) : l'ouvrage porte un `Mount` d'un genre (`kind`), le plan qui vise ce genre (`on`) ne se place que là, une fois l'ouvrage bâti et tant qu'il n'en a pas (`why` 7 rien ici ne le prend, 8 il en a déjà un). L'amélioration est un `Site` à part, à qui le `Mount` appartient : on y apporte et on la bâtit ; inachevée, elle s'abandonne seule ; bâtie, elle ne tombe qu'avec son ouvrage, et chacun rend sa part.

```json
{"name": "foyer", "components": {"build3d.Mount": {"kind": "feu", "y": 0.0}}},
{"components": {"build3d.Plan": {"prefab": "broche", "on": "feu", "width": 1, "depth": 1}}}
```

### Simulation et dessin

- **La simulation** (`FixedUpdate`) ne lit que `Time`, `Random` et les actions. **Le dessin** (`Update`, `PostUpdate`) peut garder ses propres ressources ; il les exclut de l'empreinte du monde par un `hash` vide (`particles2d`, `transform2d::Trail`). Ainsi la vérification du déterminisme ne dépend pas de ce qui est dessiné.
- **Une ressource dit ce qu'elle devient** quand une partie est reprise, sinon elle ne compile pas ([ADR 0026](adr/0026-copie-du-monde.md)). Ce qui se refait à partir des composants : `static constexpr AfterLoad after_load = AfterLoad::Remade;`. Ce qui appartient à la fenêtre ou au son (un numéro d'image) : `Outside`. Ce qui est de l'état : `saved_as`, `save` et `load`, son nom dans la clé `"state"` du `module.json`, et `app.keep_state<R>()` dans la fonction `keep_state` du module. Exemples : `checkpoint`, `terrain2d`. Le plus simple reste de garder l'état dans un composant : il est écrit tout seul.
- **Prévoir sans mentir.** Un module qui montre l'avenir (le tracé d'un tir, `launch2d.Forecast`) rejoue les pas mêmes de la simulation, pas une formule à côté : ces pas vivent dans des en-têtes sans effet de bord (`gravity2d/fall.hpp`, `gravity2d/orbits.hpp`, `area2d/zone.hpp`) que le système et la prévision appellent tous deux. Un test exige l'égalité au bit près, tick par tick.
- **Le renderer** reçoit des `DrawCommand` ; un module de dessin n'appelle jamais SDL. Lumière, effets d'écran, couches : voir [RENDERING.md](RENDERING.md).

### Ce qui fait échouer la CI (à vérifier en local)

- **La même partie sur tous les systèmes** : `ge::math::sin`, `cos`, `tan`, `atan2`, `asin`, `acos`, `hypot`, `exp`, `log`, `pow` et `lerp` (`ge/core/math.hpp`) au lieu de leurs homonymes de `std::`, dont la dernière décimale dépend de la bibliothèque du système. `std::sqrt`, `abs`, `floor`, `round`, `fmod` et `remainder` sont exacts partout. `check_modules.py` refuse les autres dans `include/`, `src/` et `modules/` (hors tests) ; s'il en manque une, l'ajouter à `math.hpp`, avec son essai. Dans `platform/`, qui ne fait que dessiner, `std::` convient. De même, un seul tirage au hasard par expression : dans `a() * b()` ou `f(a(), b())`, chaque compilateur choisit lequel vient d'abord.
- Portabilité : le code doit compiler avec GCC, Clang, MSVC, AppleClang, le NDK et Emscripten. Pas de `std::to_chars` / `std::from_chars` sur des flottants (absents sur iOS et WebAssembly). Pas d'exceptions, de RTTI ni de tableaux C.
- Conversions explicites : `-Wdouble-promotion` refuse un `float` passé là où un `double` est attendu sans `static_cast<double>` ; MSVC refuse les conversions qui perdent de la précision.
- clang-tidy : complexité cognitive ≤ 25 par fonction, et **les `CHECK` d'un test comptent**. Un long test se coupe en plusieurs, ou en petites fonctions d'aide. Pas de `++` dans une expression. `auto` pour une variable initialisée par un `static_cast`.
- Couverture ≥ 90 % sur `main` : chaque branche d'un système a son test.
- `./scripts/check.sh` ne contrôle que ce que la branche change, clang-tidy compris : quelques minutes au lieu d'une demi-heure.

## Règles vérifiées en CI

`scripts/check_modules.py` échoue si un module :

- inclut un module qui n'est pas dans son `depends` ;
- inclut du code de plateforme (fenêtre, système, graphique) : un module passe par des interfaces du moteur ;
- ne respecte pas `schemas/module.schema.json`.
