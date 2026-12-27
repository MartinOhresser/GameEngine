"""What is put by for a week, in games/ilot: fish dried on a rack, coconuts that fall again, wood the tide leaves, and the
pile under the shelter where it is all brought.

Flags that the screen reads too: has_dryer, has_week, and step_week while the player is near the pile."""

from kit import add, bind, entity, on, press, tag, there_while, watch, while_on, xyz
from pieces import AMOUNT, VALUE, flag, mark, modelled, number, on_ground, piece, site, spend, stakes

RACK, DRIES = 5, 20                 # how many fish hang at once, and the seconds each one takes
WEEK = {"dried": 10, "coconut": 8, "water": 14, "wood": 14}
BROUGHT = AMOUNT
WORDS = {                           # said here until words_home.py says it
    "do.store": ("Déposer les provisions", "Put the stores down"),
    "say.nothing_to_store": ("Je n'ai rien à y mettre.", "I have nothing to put there."),
}
FALLS, DROPS = (240, 420), 14       # seconds before another coconut falls, and how far one has to be, in metres


# ------------------------------------------------------------------------------------- the dryer
def dryer():
    """Two trestles and three poles: a fish is hung there, and taken down once it is dry."""
    part = {"transform3d.Position": {}}

    def use(name, prompt, action, *when):
        return entity(name, part, {
            "transform3d.Attach": xyz(0, 1.1, 0), "collision3d.Sphere": {"radius": 1.0},
            "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, "range": 4}}, while_on(*when))

    def seen(model, number, *more):
        """One fish at each place, while the number of them reaches it."""
        return [entity(f"{model}_{i + 1}", part, {
            "transform3d.Attach": {**xyz(0.36 * (i - (RACK - 1) / 2), 1.58, 0), "around": False, "roll": 90},
            "model3d.Model": {"model": f"dorade_broche_{model}", "scale": 0.95},
            "bind.ShownWhen": {**number, "min": i + 1, **({"also": AMOUNT, "also_from": "dry", "also_min": 0, "also_max": i}
                                                          if more else {})}, "transform2d.Hidden": {}}) for i in range(RACK)]

    return site("dryer", (3.0, 1.8), 2, 4, [{"wood": 6}, {"rope": 2}], [
        *stakes(1.3, 0.7), modelled("poles", "bois_flotte_a", 1, 1),
        entity("rack", part, {
            "transform3d.Attach": {}, "model3d.Model": {"model": "sechoir_poisson"}, "model3d.Switch": {"part": "poissons"},
            "build3d.InStage": {"first": 2}, "transform2d.Hidden": {}, "transform2d.Disabled": {}}),
        # As many as were hung, golden once they are dry.
        *seen("crue", {"source": VALUE, "from": "on_rack"}, "not dry"), *seen("doree", {"source": AMOUNT, "from": "dry"}),
        piece("trestles", 2, None, (0, 0.8, 0), **{
            "collision3d.Box": {"width": 2.4, "height": 1.6, "depth": 0.5}, "collision3d.Solid": {}}),
        # In a site that is not built yet, nothing can be hung: the flags wait for it.
        use("hang", "hang", "hangs", "rack_free", False, "some_dried", True),
        use("full", "hang", "rack_is_full", "rack_full", False, "some_dried", True),
        use("unhook", "unhook", "unhooks", "some_dried"),
    ], "dryer_built")


def drying():
    return [
        flag("has_dryer", "dryer_built"),
        # Hung, dry, and how many are on the rack in all.
        *[entity(kind, tag(kind), {"reserve.Reserve": {"kind": kind, "amount": 0, "max": RACK}}) for kind in ("hung", "dry")],
        number("on_rack"),
        entity(None, spend("hangs", "fish", 1, "hung_one")), entity(None, add("hung_one", "hung", AMOUNT, 1)),
        entity(None, add("hung_one", "on_rack", VALUE, 1)),
        entity("drying", {"production.Recipe": {"recipe": "drying", "work": DRIES}}),
        entity(None, {"production.Ingredient": {"recipe": "drying", "kind": "hung", "amount": 1}}),
        entity(None, {"production.Ingredient": {"recipe": "drying", "kind": "dry", "amount": 1, "makes": True}}),
        entity("wind_and_sun", {"production.Producer": {"recipe": "drying", "base": 1}}),
        # Free until it is full; what is dry comes down first.
        flag("rack_free", "rack_opens", "rack_fills"), flag("rack_full", "rack_fills", "rack_opens"),
        entity(None, press("dryer_built", "rack_opens", 30)), entity(None, press("unhooked", "rack_opens", 1)),
        entity(None, watch("on_rack", VALUE, "rack_fills", RACK, once=False)),
        flag("some_dried", "fish_dries", "unhooked"), entity(None, watch("dry", AMOUNT, "fish_dries", 1, once=False)),
        # Taken down, all at once.
        flag("unhooking", "unhooks", "unhooked"), entity(None, press("unhooks", "unhooked", 3)),
        entity(None, {"reserve.Transfer": {"from": "dry", "to": "dried"}}, while_on("unhooking")),
        entity(None, on("unhooked", "on_rack", VALUE, 0, **{"from": "hung", "from_field": AMOUNT})),
        entity(None, press("unhooked", "first_dried", 30)),
    ]


# -------------------------------------------------------------------------------------- the pile
def week_pile():
    """Under the shelter: one press puts down all that is carried and still asked for, and it is seen there."""
    part = {"transform3d.Position": {}}

    def seen(kind, least, model, at, yaw=0, scale=1.0):
        return entity(f"{kind}_{least}", part, {
            "transform3d.Attach": {**xyz(*at), "around": False, "yaw": yaw}, "model3d.Model": {"model": model, "scale": scale},
            "bind.ShownWhen": {"source": BROUGHT, "from": f"week_{kind}", "min": least}, "transform2d.Hidden": {}})

    return {"schema_version": 1, "name": "week_pile", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "tag.Tag": {"tag": "week_pile"}, "scatter3d.Clearing": {"radius": 1.9},
        "reserve.Stash": {"put": "stores", "put_action": "stored"}}, "parts": [
        *[entity(f"week_{kind}", tag(f"week_{kind}"), {"reserve.Reserve": {"kind": kind, "amount": 0, "max": amount}})
          for kind, amount in WEEK.items()],
        entity("deposit", part, {
            "transform3d.Attach": xyz(0, 0.4, 0), "collision3d.Sphere": {"radius": 0.9},
            "interact3d.Usable": {"prompt": "do.store", "action": "stores", "range": 4}}, while_on("step_settle", False, "has_week", True)),
        # Marked out once stores are asked for: the shelter is there long before.
        *stakes(1.2, 0.8, there_while("step_settle", False, "has_week", True)),
        seen("dried", 1, "panier_c", (-0.95, 0, 0.35), 20), seen("dried", 6, "panier_c", (-0.95, 0, -0.35), 80),
        seen("coconut", 1, "panier_b", (-0.35, 0, 0.4), 50), seen("coconut", 5, "panier_b", (-0.35, 0, -0.3), 10),
        seen("water", 1, "poterie_a", (0.15, 0, 0.4)), seen("water", 6, "poterie_a", (0.2, 0, -0.1), 60),
        seen("water", 11, "poterie_a", (0.15, 0, -0.6), 130),
        seen("wood", 1, "buches_a", (0.9, 0, 0.1), 90), seen("wood", 8, "buches_b", (0.9, 0, -0.5), 90),
    ]}


def week(at):
    zone = ("step_settle", False, "has_week", True)
    return [
        {"name": "week_pile", "prefab": "week_pile", "components": {
            "transform3d.Position": xyz(at[0], 0, at[1]), "transform3d.Rotation": {"yaw": 78}, "terrain3d.OnGround": {},
            **while_on("step_settle")}},
        flag("has_week", "week_ready"), *[entity(None, watch("week_pile", "reserve.Stash.held", told, sum(WEEK.values()) * share))
                                          for told, share in (("week_half", 0.5), ("week_ready", 1))],
        # With empty hands, it says so.
        flag("just_stored", "stored", "stores_said"), entity(None, press("stores", "stores_told", 4)), entity(None, press("stores", "stores_said", 8)),
        entity(None, press("stores_told", "nothing_to_store"), while_on("just_stored", True)),
        entity("by_the_pile", tag("by_the_pile"), on_ground(at), {
            "collision3d.Sphere": {"radius": 5}, "collision3d.Sensor": {}}),
        entity("step_week", tag("step_week"), {"toggle.Toggle": {"off": "week_ready"}}),
        entity(None, bind("collision3d.Sensor.inside", "toggle.Toggle.on", "by_the_pile", "step_week", rests=True), while_on(*zone)),
        entity(None, watch("step_week", "toggle.Toggle.on", "begin_week", 1)),
        mark("week", at, 1.9, there_while(*zone), tag("mark_week")),
        # It is under the shelter, wherever that is.
        *[entity(None, on("shelter_placed", who, f"transform3d.{field}", 0, **{"from": "planner", "from_field": f"build3d.Builder.{own}"}))
          for who, places in (("week_pile", ("x", "z", "yaw")), ("by_the_pile", ("x", "z")), ("mark_week", ("x", "z")))
          for own in places for field in ("Rotation.yaw" if own == "yaw" else f"Position.{own}",)],
    ]


# ---------------------------------------------------------------------- what comes back by itself
def coconut():
    return {"schema_version": 1, "name": "coconut", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"offset": 0, "lean": 1},
        "model3d.Model": {"model": "noix_de_coco_a", "scale": 1.2}, "collision3d.Sphere": {"radius": 0.5},
        "interact3d.Usable": {"prompt": "do.take_coconut", "action": "got_coconut", "vanish": True, "source": "coconut",
                              "field": AMOUNT},
        **bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=1.2, out_high=1.38)}, "parts": []}


def flotsam():
    """The wood of one tide."""
    return {"schema_version": 1, "name": "flotsam", "components": {
        "transform3d.Position": {}, "transform3d.Rotation": {}, "terrain3d.OnGround": {"offset": 0, "lean": 1},
        "model3d.Model": {"model": "bois_flotte_b", "scale": 1.05}, "collision3d.Sphere": {"radius": 0.8},
        "interact3d.Usable": {"prompt": "do.wood", "action": "got_wood", "vanish": True, "source": "wood", "field": AMOUNT},
        **bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=1.05, out_high=1.2)}, "parts": []}


def comes_back(nuts, shore):
    """Coconuts under the palms, and four pieces of wood along the shore each morning; none where something was built."""
    return [
        *[entity(f"coconut_{i + 1}", on_ground(at), {
            "transform3d.Rotation": {"yaw": 60 * i}, "build3d.Covered": {"margin": 0.6}, "renew.Spot": {
                "barred": "build3d.Covered.over",
                "prefab": "coconut", "after": FALLS[0], "after_high": FALLS[1], "source": "walker", "away": DROPS}})
          for i, at in enumerate(nuts)],
        *[entity(f"tide_{i + 1}", on_ground(at), {
            "transform3d.Rotation": {"yaw": 70 * i}, "build3d.Covered": {"margin": 0.6}, "renew.Spot": {
                "barred": "build3d.Covered.over",
                "prefab": "flotsam", "after": 1, "source": "walker", "away": DROPS, "on_action": "morning_comes",
                "at_start": False}}) for i, at in enumerate(shore)],
    ]


def everything(pile, nuts, shore):
    return [*drying(), *week(pile), *comes_back(nuts, shore)]
