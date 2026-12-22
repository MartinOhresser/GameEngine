# Faire parler quelqu'un (`dialogue`)

Une réplique est une entité. Le jeu nomme ses échanges et ses personnages dans `lists`, ses mots sont dans ses fichiers de langue, et la boîte de dialogue est faite de ses propres entités. Décision : [ADR 0024](adr/0024-dialogues.md).

```jsonc
"lists": { "talk": ["rencontre", "le_phare", "bonjour"], "speaker": ["gardien"], "action": ["parler_gardien", "avancer"] }
```

## Un échange

```jsonc
// Qui parle : son nom, sa couleur, la voix qui murmure toutes les trois lettres.
{ "name": "gardien", "components": { "dialogue.Speaker": { "id": "gardien", "name": "nom.gardien", "red": 255, "green": 210, "blue": 140, "voice": "voix_gardien" } } },
{ "name": "r0", "components": { "dialogue.Line": { "talk": "rencontre", "order": 0, "speaker": "gardien", "text": "gardien.qui_va_la" } } },
{ "name": "r1", "components": { "dialogue.Line": { "talk": "rencontre", "order": 1, "speaker": "gardien", "text": "gardien.le_phare_est_eteint" } } },
// Deux réponses. La première mène à un autre échange et compte un point d'amitié.
{ "name": "c0", "components": { "dialogue.Choice": { "talk": "rencontre", "order": 0, "text": "moi.je_vous_aide", "to": "le_phare" },
                                "dialogue.Effect": { "source": "gardien", "field": "rules.Number.value", "value": 1, "add": true } } },
{ "name": "c1", "components": { "dialogue.Choice": { "talk": "rencontre", "order": 1, "text": "moi.au_revoir" } } }
```

| Besoin | Comment |
| --- | --- |
| Ouvrir un échange | `Start { action, talk }` : l'action d'un `interact3d.Usable`, d'un bouton, d'un `rules.Watch` |
| Une phrase la première fois, une autre ensuite | deux `Start` sur la même action, le premier avec `priority: 1` et `once` |
| Une phrase quand quelque chose est fait | un `Start` ou une `Line` avec `Condition { source, field, min, max }` |
| Aller à un autre échange selon une condition | une `Line` sans texte, avec `Condition` et `to` |
| Donner, prendre, retenir | `Effect` sur la réplique ou le choix ; au-delà, `action` et `rules.OnAction` |
| Un geste, un son, une porte pendant une réplique | `Line.action` |
| Une question qu'on ne pose qu'une fois | `Choice.once` |
| Une pensée qui passe toute seule | `Line.hold` (secondes), dans une `Conversation` sans `advance` |
| Ne pas perdre une pensée si une autre est en cours | `Start.busy: 1` (elle attend son tour) |

## La boîte

```jsonc
{ "name": "parole", "components": { "tag.Tag": { "tag": "parole" },
    "dialogue.Conversation": { "advance": "avancer", "opened": "on_parle", "closed": "on_se_tait" } } },
// La phrase, écrite lettre par lettre, coupée à 620 pixels.
{ "name": "phrase", "components": { "transform2d.Position": {}, "transform2d.Anchor": { "anchor_x": 0.5, "anchor_y": 1, "offset_y": -120 },
    "text2d.Text": { "font": "font", "size": 28, "pivot_x": 0.5, "wrap": 620, "screen": true }, "dialogue.Said": {} } },
// Une réponse : un bouton de ui.Menu ; « row » est sa place parmi celles qu'on peut donner.
{ "name": "reponse_0", "components": { "dialogue.ChoiceRow": { "row": 0 }, "ui.Button": { "menu": "reponses", "order": 0, "width": 620, "height": 40 }, "text2d.Text": { } } }
```

- `ShownWhile` montre une entité dans certains états : le fond (les trois états), la marque « il y a une suite » (`waiting` seul).
- `opened` et `closed` servent à figer le joueur : un `toggle.Toggle` avec `turn_on` et `off`, et `toggle.ActiveBy` sur le corps et l'œil. Un corps `fps3d` arrêté rend le pointeur : les réponses se cliquent.
- La touche qui ouvre peut être celle qui avance : une action levée est pressée au tick suivant, la même pression ne fait jamais les deux.
- Listez `ui` et `text2d` avant `dialogue` dans `modules`.

## Le tester

Un scénario passe les répliques avec l'action `advance` : une pression finit d'écrire la phrase, la suivante passe à la prochaine. Il vérifie `parole.dialogue.Conversation.open`, `.state` (0 fermé, 1 écrit, 2 attend, 3 choix) ou `r1.dialogue.Line.times`.
