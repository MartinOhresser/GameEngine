"""Several of the same thing: a kiln, a fire, a machine are each written once, as if there were only one, and copied here as many
times as may stand at once.

    KILNS = Family("kiln", 3, prefabs=[kiln, plan("kiln", ...)], rules=[flag("kiln_hot", "kiln_lit", "kiln_down")], anys=["kiln_hot"])
    prefabs += KILNS.prefabs();  scene += KILNS.rules();  scene += KILNS.relays([*scene, *other_prefabs])

A copy has names of its own: its tags, and the actions that it raises and hears itself, get its number after them (kiln_lit
becomes kiln_lit_2), in its prefab and in the rules of the scene that go with it, so that what one does is not done by the
others. What it only hears, or reads, is of the whole game and keeps its name; so does what it only tells.

The rest of the game never says which one. An action that a copy hears itself (kiln_down_3) raises the plain one too
(kiln_down, a tick later: relays). A flag of its own that others read is on while that of one copy at least is (anys), and
how many stand is a number, count_<name>, with has_<name> while there is one."""

import json

from .entities import VALUE, entity, flag, press, tag, total, watch, while_on
from .sites import in_stage

# The fields that raise an action, or give one to raise.
RAISES = {
    "rules.Press": ("action",), "rules.Watch": ("action",), "rules.Change": ("action",), "rules.Chance": ("action",),
    "interact3d.Usable": ("action", "refused_action"), "build3d.Salvage": ("action",), "reserve.Purchase": ("done_action", "refused_action"), "reserve.Reserve": ("empty_action",),
    "reserve.Stash": ("put_action", "take_action"), "tween2d.Track": ("end_action",), "collision3d.Sensor": ("action",),
    "strike3d.Sturdy": ("hit_action", "falling_action", "broken_action"),
    "build3d.Site": ("supplied_action", "lacking_action", "stage_action", "built_action", "ruined_action"),
}
# What a string is not the name of a tag nor of an action under.
OTHERS = {"kind", "model", "sound", "prompt", "string", "part", "part2", "recipe", "material", "field", "source_field", "from_field", "also_field",
          "target", "stat", "from_kind", "to", "gives"}


def walk(node, found):
    """found(component, fields) for every component of these entities."""
    if isinstance(node, dict):
        for key, value in node.items():
            if "." in key and isinstance(value, dict):
                found(key, value)
            walk(value, found)
    elif isinstance(node, list):
        for value in node:
            walk(value, found)


def raised(things):
    names = set()
    walk(things, lambda component, fields: names.update(
        fields[field] for field in RAISES.get(component, ()) if isinstance(fields.get(field), str)))
    return names


def tags(things):
    names = set()
    walk(things, lambda component, fields: names.add(fields["tag"]) if component == "tag.Tag" else None)
    return names


def heard(things):
    """Every string that may be a tag read or an action heard."""
    names = set()

    def found(component, fields):
        if component != "tag.Tag":
            names.update(value for key, value in fields.items()
                         if isinstance(value, str) and key not in OTHERS and key not in RAISES.get(component, ()))
    walk(things, found)
    return names


def numbered(things, names, number):
    """These things with the number after each of these names."""
    def renamed(node, key=None):
        if isinstance(node, dict):
            # (a Transfer names stocks by their kind)
            return {at: value if at == "reserve.Transfer" else renamed(value, at) for at, value in node.items()}
        if isinstance(node, list):
            return [renamed(value, key) for value in node]
        return f"{node}_{number}" if isinstance(node, str) and key not in OTHERS and node in names else node
    made = renamed(json.loads(json.dumps(things)))
    for one in made:
        if one.get("name") and not one["name"].endswith(f"_{number}"):
            one["name"] = f"{one['name']}_{number}"
    return made


class Family:
    """What may stand several times. prefabs: those of one of them, itself first; rules: what goes with it in the scene; anys:
    its flags that the rest of the game reads; own: the actions the rest of the game raises for one of them, by its number."""

    def __init__(self, name, many, prefabs, rules=(), anys=(), own=()):
        self.name, self.many, self.anys = name, many, anys
        root = prefabs[0]
        root["parts"].append(entity("counted", {"stats.Modifier": {"stat": f"count_{name}", "add": 1}},
                                    in_stage(root["components"]["build3d.Site"]["stages"])))
        both = [prefabs, list(rules)]
        both[1] += [entity(None, {"stats.Modifier": {"stat": f"any_{one}", "add": 1}}, while_on(one), {"transform2d.Disabled": {}}) for one in anys]
        self.base, self.told = both, raised(both)
        self.names = tags(both) | (self.told & heard(both)) | {one["name"] for one in prefabs} | set(own)

    def numbers(self):
        return range(1, self.many + 1)

    def prefabs(self):
        return [one for number in self.numbers() for one in numbered(self.base[0], self.names, number)]

    def rules(self):
        """What goes with each of them, then what they are together."""
        made = [one for number in self.numbers() for one in numbered(self.base[1], self.names, number)]
        for sum_of, on in ((f"count_{self.name}", f"has_{self.name}"), *((f"any_{one}", one) for one in self.anys)):
            made += [total(sum_of),
                     entity(None, watch(sum_of, VALUE, f"{on}_on", 1, once=False)), entity(None, watch(sum_of, VALUE, f"{on}_off", -1, 0, once=False)),
                     flag(on, f"{on}_on", f"{on}_off")]
        return made

    def relays(self, others):
        """The plain action, for each one of its own that the rest of the game hears."""
        listened = heard(others)
        unread = (tags(self.base) & listened) - set(self.anys) - {f"has_{self.name}"}
        assert not unread, f"{self.name}: the rest of the game reads {sorted(unread)}, of which there are several"
        twice = self.names & self.told & raised(others)
        assert not twice, f"{self.name}: {sorted(twice)} is raised by the rest of the game too"
        return [entity(None, press(f"{name}_{number}", name)) for name in sorted(self.names & self.told & listened) for number in self.numbers()]
