"""What is owned: what someone carries, by its weight, and the common stock that everyone fills, seen as heaps in the best place that
stands; and what comes back by itself where it lay. No inventory screen: things are picked up, put down, and taken again from their heap.

    GOODS = Stocks({"brick": 3, "clay": 1})                         # how much each weighs
    prefabs = [GOODS.carried(strong=30), GOODS.stores()]
    scene += [{"name": "carried", "prefab": "carried"}, {"name": "stores", "prefab": "stores"}, *GOODS.doors({"brick": 4})]
    scene += keeping("shed", rank=1)                                # the stock is in the best of these that stands
    shed["parts"] += depot("shed", {"floor": 0, "brick": (1, 0, 0, 90), "down": ((0, 0, 0), (2, 0.1, 2))}, heaps={
        "brick": pile((1, "few_bricks", 1), (12, "many_bricks", 1))}, wide={"brick": 0.4}, door=(0, 2))

What is carried answers to the name of its kind (brick), what is stored to stores_<kind>. Made of the module reserve (Reserve, Load,
Stash), checkpoint (which place is the best one), renew (what comes back), interact3d and bind. See docs/GAMEKIT.md."""

from .entities import AMOUNT, ON, add, bind, counts, entity, on, on_ground, press, tag, told_by, watch, while_on, xyz

FLAT = ("transform2d.Position.x", "transform2d.Position.y")     # where something is on the board that workers walk (workers.py)


def stock(name, kind, *more, **fields):
    """So many of a kind, none to begin with, that nothing fills by itself."""
    return entity(name, tag(name), {"reserve.Reserve": {"kind": kind, "amount": 0, "max": 9999, "fill": 0, **fields}}, *more)


class Stocks:
    """What there is to own. weights: {kind: what one of it weighs}; carrier, stores: the tags of who carries and of the common stock;
    refused: raised when something is too heavy to be taken as well."""

    def __init__(self, weights, carrier="carried", stores="stores", refused="too_loaded"):
        self.weights, self.carrier, self.stores_tag, self.refused = weights, carrier, stores, refused

    def taken(self, kind, many=1):
        """The fields of an interact3d.Usable that is picked up: so many of a kind for who has the strength left to carry them,
        and who is told when they have not."""
        return {"source": kind, "field": AMOUNT, "value": many, "needs": self.weights[kind] * many, "needs_field": "reserve.Load.free",
                "needs_from": self.carrier, "refused_action": self.refused}

    def carried(self, strong, kinds=None, tools=(), sums=None, more=()):
        """The prefab of all that someone has on them, no more than `strong` of it by weight; their tools weigh nothing. sums:
        {number: the kinds it is the sum of} (entities.total); more: other stocks, of what is unlike the rest."""
        kinds = self.weights if kinds is None else kinds
        summed = lambda kind: next((counts(name) for name, own in (sums or {}).items() if kind in own), {})
        return {"schema_version": 1, "name": self.carrier, "components": {
            **tag(self.carrier), "reserve.Load": {"max": strong, "step": 1, "refused_action": self.refused}}, "parts": [
            *[stock(kind, kind, summed(kind), unit_weight=self.weights.get(kind, 0)) for kind in kinds],
            *[stock(f"tool_{tool}", tool, floor=1) for tool in tools], *more]}

    def stores(self, kept=None, tools=(), wears=lambda kind: ()):
        """The prefab of all that is put by. kept: the kinds that keep; all that is carried of them goes in at a press
        (<stores>_put). wears: what the stock of a kind has more (what a worker needs to bring some there: workers.wanted)."""
        name, kept = self.stores_tag, self.weights if kept is None else kept
        return {"schema_version": 1, "name": name, "components": {
            **tag(name), "reserve.Stash": {"put": f"{name}_put", "put_action": "stored", "carrier": self.carrier}}, "parts": [
            *[stock(f"{name}_{kind}", kind, *wears(kind)) for kind in kept], *[stock(f"{name}_{tool}", tool) for tool in tools]]}

    def doors(self, loads):
        """What takes some of a kind out of it (takes_<kind>, then took_<kind>). loads: {kind: how many at a press}."""
        return [entity(f"door_{kind}", {"reserve.Stash": {
            "store": self.stores_tag, "carrier": self.carrier, "kind": kind, "take_amount": many, "take": f"takes_{kind}", "take_action": f"took_{kind}"}})
            for kind, many in loads.items()]

    def at_hand(self, tools):
        """has_<tool>, while there is one on oneself: it may break, and be made again."""
        return [one for tool in tools for one in told_by(f"has_{tool}", f"tool_{tool}", AMOUNT, up=f"{tool}_held", down=f"{tool}_gone")]

    def some(self, kinds):
        """some_<kind>, while there is any in the common stock."""
        return [one for kind in kinds for one in told_by(f"some_{kind}", f"{self.stores_tag}_{kind}", AMOUNT, up=f"{kind}_in", down=f"{kind}_out")]

    def gives_back(self, name, gone, stocks=None, flags=None, kept=None):
        """What lies on something that is taken apart (the action gone) is not lost: it goes to who carries, as far as they have the
        strength, and the rest to the common stock (kept: the kinds that keep there). stocks: {kind: the tag of the stock of it that
        lies there, and goes with it}; flags: {kind: the flag that says that one lies there}."""
        gives, rest, over = f"{name}_gives", f"{name}_leaves", f"{name}_is_cleared"
        made = [entity(None, press(gone, gives, 1)), entity(None, press(gives, rest)), entity(None, press(rest, over))]
        for kind in dict.fromkeys([*(stocks or {}), *(flags or {})]):
            left = f"{name}_left_{kind}"       # as many as lie there; it is still known when they are gone
            made += [entity(left, tag(left), {"reserve.Reserve": {"kind": kind, "amount": 0, "max": 9999, "fill": 0},
                                              "reserve.Stash": {"carrier": self.carrier, "kind": kind, "take": gives}}),
                     entity(None, on(over, left, AMOUNT, 0))]
            if kind in (stocks or {}):
                made.append(entity(None, bind(AMOUNT, AMOUNT, stocks[kind], left, copy=True)))
            if kind in (flags or {}):
                made.append(entity(None, add(gone, left, AMOUNT, 1), while_on(flags[kind])))
            if kept is None or kind in kept:
                made.append(entity(None, {"reserve.Stash": {"store": self.stores_tag, "carrier": left, "kind": kind, "put": rest}}))
        return made


# --------------------------------------------------------------------------------- how a heap looks
def pile(*looks):
    """One heap, that grows: (from how many, model, scale), each in the place of the one before."""
    return [(least, looks[i + 1][0] - 0.5 if i + 1 < len(looks) else 1e6, model, scale, (0, 0, 0), {}) for i, (least, model, scale) in enumerate(looks)]


def one_by_one(model, scale, places, **turned):
    """Things that are told apart, one more at each of these counts: {how many: where it lies}."""
    return [(least, 1e6, model, scale, at, {**turned, **({"yaw": turned.get("yaw", 0) + 77 * i} if not turned else {})}) for i, (least, at) in enumerate(places.items())]


# ----------------------------------------------------------------------------------- where it is kept
def keeping(name, rank, *stands, group="stores", demands=()):
    """What goes with each place that may hold the common stock: <name>_keeps, on while it is in that one. The best that stands has
    it, the first built among equals (checkpoint.Spot). stands: the components that say when it may be; demands: the stocks that
    workers bring to, which go to its door (depot)."""
    spot, keeps, comes = f"{name}_spot", f"{name}_keeps", f"{name}_takes_stores"
    return [
        entity(spot, tag(spot), {"checkpoint.Spot": {"rank": rank, "group": group}}, *stands),
        entity(keeps, tag(keeps), {"toggle.Toggle": {}}, bind("checkpoint.Spot.best", ON, spot, copy=True)),
        # Who brings something goes there from then on.
        entity(None, watch(keeps, ON, comes, 1, once=False)),
        *[entity(None, on(comes, demand, field, 0, **{"from": f"{name}_door", "from_field": field})) for demand in demands for field in FLAT],
    ]


def depot(name, places, heaps, wide, door, spares=None, hung=(), apart=None, stores="stores"):
    """The parts of a place that are for the common stock: what one looks at to put things down, and the heaps, that are looked at to
    take some. All of it is there while the stock is in that one (<name>_keeps), and nowhere else.

    places: "floor", how high it is (None: on the ground itself); each kind: (across, how high over it, how far to the front, how
    it is turned); "down": the middle and the size of what one looks at to put down; "hangs": the spare tools, in a row along a
    wall: (x, y, z, how far from one to the next, how they are turned); a tool with a place of its own stands there.
    heaps: {kind: pile(...) or one_by_one(...)}; wide: {kind: how large it is to the eye}; door: where a worker puts down what it
    brings; spares: {tool: model}; hung: the kinds that hang from a pole, seen from its side; apart: {tool: how many places it takes more}."""
    keeps, floor, apart = f"{name}_keeps", places["floor"], apart or {}
    lies = (lambda up: {"terrain3d.OnGround": {"offset": round(up, 3)}}) if floor is None else (lambda up: {})
    part, unseen = {"transform3d.Position": {}}, {"transform2d.Hidden": {}}

    def at(x, up, z, **turned):
        return {"transform3d.Attach": {**xyz(round(x, 3), round((floor or 0) + up, 3), round(z, 3)), **({"around": False} if turned else {}), **turned}, **lies(up)}

    def use(called, prompt, action, where, shape, *when):
        return entity(called, part, where, shape, {"interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, "range": 3.4}}, while_on(*when))

    def shown(kind, least, most):
        return {**unseen, "bind.ShownWhen": {"source": AMOUNT, "from": f"{stores}_{kind}", "min": least - 0.5, "max": most, "also": ON, "also_from": keeps}}

    middle, size = places["down"]
    x, z = door
    made = [entity(f"{name}_door", tag(f"{name}_door"), part, {"transform3d.Attach": xyz(x, 0.9, z), "transform3d.ToPlane": {}, "transform2d.Position": {"x": 0, "y": 0}}),
            use(f"{stores}_put", "store", f"{stores}_put", at(*middle), {"collision3d.Box": dict(zip(("width", "height", "depth"), size))}, keeps)]
    for kind, looks in heaps.items():
        x, up, z, yaw = places[kind]
        for i, (least, most, model, scale, (dx, dy, dz), turned) in enumerate(looks):
            dx, dz = (dz, dx) if kind in hung and yaw else (dx, dz)      # (in a row along what they hang from)
            made.append(entity(f"heap_{kind}_{i + 1}", part, at(x + dx, up + dy, z + dz, **{**turned, "yaw": yaw + turned.get("yaw", 0)}),
                               {"model3d.Model": {"model": model, "scale": scale}}, shown(kind, least, most)))
        middle = (x, up + 0.15, z) if kind not in hung else (x + (0.28 if yaw else 0), up, z + (0 if yaw else 0.28))
        made.append(use(f"heap_{kind}", f"takes_{kind}", f"takes_{kind}", at(*middle), {"collision3d.Sphere": {"radius": wide[kind]}}, keeps, False, f"some_{kind}"))
    for i, (tool, model) in enumerate((spares or {}).items()):
        i, stands = i + apart.get(tool, 0), places.get(tool)
        x, up, z, step, yaw = places["hangs"]
        where = stands[:3] if stands else (x, up, z + i * step) if yaw else (x + i * step, up, z)
        made += [entity(f"spare_{tool}", part, at(*where, yaw=yaw), {"model3d.Model": {"model": model}}, shown(tool, 1, 1e6)),
                 use(f"spare_{tool}_taken", f"takes_{tool}", f"takes_{tool}", at(where[0], where[1] + (0.9 if stands else 0.3), where[2]),
                     {"collision3d.Sphere": {"radius": 0.25 if stands else 0.16}}, keeps, False, f"some_{tool}")]
    return made


# ------------------------------------------------------------------------------- what comes back by itself
def comes_back(name, spots, prefabs, after, who, away, margin=0.4, turned=67, **more):
    """Things to pick up at these places (x, z), each of them again some time after it was taken: after, the seconds, from and to; once
    `who` is so far away that it is not seen to come; never where something was built. more: renew.Spot (spent: what says that
    it is no longer whole)."""
    return [entity(f"{name}_{i + 1}", on_ground(at), {
        "transform3d.Rotation": {"yaw": turned * i % 360}, "build3d.Covered": {"margin": margin}, "renew.Spot": {
            "barred": "build3d.Covered.over", "prefab": prefabs[i % len(prefabs)], **more, "after": after[0], "after_high": after[1], "source": who, "away": away}})
        for i, at in enumerate(spots)]
