"""Small words for a script that writes a game: entities, numbers that follow others, flags, tracks, things on the ground and
on the screen. Each one gives the components of an entity (a dictionary), and entity() puts them together:

    entity("lamp", tag("lamp"), on_ground((2, 3), 0.5), {"light3d.PointLight": {"radius": 6}}, while_on("is_night"))

The numbers that other parts read are named here once: AMOUNT (a stock), VALUE (a number apart), ON (a flag)."""

import json

AMOUNT, VALUE, ON = "reserve.Reserve.amount", "rules.Number.value", "toggle.Toggle.on"


def entity(name, *parts, **more):
    """An entity: its components, given as dictionaries that are put together."""
    made = {}
    for part in (*parts, more):
        made.update(part)
    out = {"components": made}
    return {"name": name, **out} if name else out


def rgb(colour, prefix=""):
    return {f"{prefix}red": colour >> 16, f"{prefix}green": colour >> 8 & 255, f"{prefix}blue": colour & 255}


def tag(name):
    return {"tag.Tag": {"tag": name}}


def xyz(x=0.0, y=0.0, z=0.0):
    return {"x": round(x, 3), "y": round(y, 3), "z": round(z, 3)}


# -------------------------------------------------------------------------------------- numbers
def bind(source, target, frm=None, onto=None, **more):
    """A number that follows another one."""
    made = {"source": source, "target": target}
    if frm:
        made["from"] = frm
    if onto:
        made["onto"] = onto
    return {"bind.Bind": {**made, **more}}


def on(action, target, field, value, **more):
    """When the action comes, the number of the entity tagged target becomes value."""
    return {"rules.OnAction": {"action": action, "source": target, "field": field, "value": value, **more}}


def add(action, target, field, value):
    return on(action, target, field, value, add=True)


def press(start, action, delay=0, ticks=1):
    """An action that brings another one, delay ticks later."""
    return {"rules.Press": {"start": start, "action": action, "delay": delay, "ticks": ticks}}


def watch(source, field, action, low, high=None, once=True):
    made = {"source": source, "own": False, "field": field, "min": low, "action": action, "once": once}
    if high is not None:
        made["max"] = high
    return {"rules.Watch": made}


def toggle(turn_on, off=None, **more):
    made = {"turn_on": turn_on, **more}
    if off:
        made["off"] = off
    return {"toggle.Toggle": made}


def while_on(name, inverse=False, also=None, also_inverse=False):
    """Works only while the toggle tagged name is on."""
    return {"toggle.ActiveBy": _pair(name, inverse, also, also_inverse)}


def shown_while(name, inverse=False, also=None, also_inverse=False):
    return {"toggle.ShownBy": _pair(name, inverse, also, also_inverse)}


def there_while(name, inverse=False, also=None, also_inverse=False):
    """Seen, and at work, only while the toggle tagged name is on."""
    return {**while_on(name, inverse, also, also_inverse), **shown_while(name, inverse, also, also_inverse)}


def both(name, one, other, inverse=False):
    """A toggle, tagged name, that is on while two others are (inverse: while one is, and not the other): for what waits for
    three things at once."""
    on, reads = "toggle.Toggle.on", {"low": 1, "high": 0} if inverse else {"copy": True}
    return [entity(name, tag(name), {"toggle.Toggle": {}}), entity(None, bind(on, on, other, name, rests=True, **reads), while_on(one)),
            entity(None, bind(on, on, one, name, copy=True, rests=True), while_on(one, True))]


def _pair(name, inverse, also, also_inverse):
    made = {"toggle": name}
    if inverse:
        made["inverse"] = True
    if also:
        made["also"] = also
    if also_inverse:
        made["also_inverse"] = True
    return made


def track(onto, field, start, keys, smooth=True, **more):
    """A number played along (tick, value) keys when an action comes each time it comes (again=False: the first time
    only), or as the scene starts (start None)."""
    made = {"field": field, "keys": len(keys), "smooth": smooth, "let_go": True}
    if onto:
        made["onto"] = onto
    if start:
        made["start"], made["again"] = start, True
    for i, (at, value) in enumerate(keys):
        made[f"t{i}"], made[f"v{i}"] = at, value
    return {"tween2d.Track": {**made, **more}}


def goes(action, phases, to):
    """An action that takes the hands from one of these phases to another."""
    return {"phase.Transition": {"action": action, "from": phases, "from_any": False, "to": to}}


def held(*phases):
    return {"phase.ShowIn": {"phases": list(phases)}, "phase.ActiveIn": {"phases": list(phases)}}


def flag(name, turned_on, off=None, *parts, **more):
    """A toggle of its own, that answers to its name: on from one action to another. parts: what it has besides; more: other
    fields of the toggle.Toggle."""
    return entity(name, tag(name), toggle(turned_on, off, **more), *parts)


def number(name):
    return entity(name, tag(name), {"rules.Number": {}})


def told_by(name, source, field, least=0.5, up=None, down=None):
    """A flag that is on while a number is at least so much, with an action each time it comes on and goes off."""
    up, down = up or f"{name}_on", down or f"{name}_off"
    return [flag(name, up, down), entity(None, watch(source, field, up, least, once=False)),
            entity(None, watch(source, field, down, -1, least - 0.01, once=False))]


def total(name):
    """The sum of all that counts in it (counts)."""
    return entity(name, tag(name), {"rules.Number": {}, "stats.Value": {"field": VALUE, "stat": name}})


def counts(stat, field=AMOUNT):
    """The number of this entity counts in a sum of several (total)."""
    return {"stats.Modifier": {"stat": stat}, **bind(field, "stats.Modifier.add", copy=True)}


def spend(action, kind, price, done, refused="lacking"):
    return {"reserve.Purchase": {"action": action, "kind": kind, "price": price, "done_action": done,
                                 "refused_action": refused}}


# -------------------------------------------------------------------------------------- sounds
def once(sound, action, many=1, volume=1.0, pitch=1.0, spread=0.05, *placed, name=None):
    """A sound when an action comes. many: how many variants it has, one of which is heard."""
    return entity(name, {"sound.Sound": {
        "sound": sound, "action": action, "volume": volume, **({"variants": many} if many > 1 else {}),
        **({"pitch": pitch} if pitch != 1 else {}), **({"pitch_spread": spread} if spread else {})}}, *placed)


def loop(name, sound, volume=1.0, fade=1.5, *more):
    """A sound that goes on, that answers to its name."""
    return entity(name, tag(name), {"sound.Loop": {"sound": sound, "volume": volume, "fade": fade}}, *more)


def again(sound, every, many=1, volume=1.0, first=1.0, pitch=1.0, spread=0.06, **more):
    """A sound that comes again and again while its own volume is not nothing."""
    return {"sound.Repeat": {"sound": sound, "variants": many, "field": "sound.Repeat.volume", "low": 0.02, "every": every,
                             "first": first, "volume": volume, "pitch": pitch, "pitch_spread": spread, **more}}


def from_there(full, reach, **more):
    """It is heard from where the entity is: as loud as it is up to full metres, not at all from reach."""
    return {"sound3d.Source": {"full": full, "reach": reach, **more}}


# ------------------------------------------------------------------------------ on the ground, in 3D
def on_ground(at, height=0.0, **more):
    return {"transform3d.Position": xyz(at[0], 0, at[1]), "terrain3d.OnGround": {"offset": height, **more}}


def as_parts(things):
    """The same things, now parts of what they are put on, wherever that is: (the parts, what has no place). Each keeps
    how far it was from (0, 0), and lies as high over the ground there."""
    parts, rest = [], []
    for one in things:
        own = one["components"]
        if "terrain3d.OnGround" not in own:
            rest.append(one)
            continue
        at = own["transform3d.Position"]
        own |= {"transform3d.Position": {}, "transform3d.Attach": xyz(at["x"], 0, at["z"])}
        if "toggle.ShownBy" in own:
            own.setdefault("transform2d.Hidden", {})
        if "toggle.ActiveBy" in own:
            own.setdefault("transform2d.Disabled", {})
        parts.append(one)
    return parts, rest


def usable(prompt, action, at, *more, radius=0.8, height=0.4, **fields):
    """Something to look at and to use: a point over the ground with a prompt."""
    return entity(None, on_ground(at, height), {
        "collision3d.Sphere": {"radius": radius},
        "interact3d.Usable": {"prompt": f"do.{prompt}", "action": action, **fields}}, *more)


def burst(name, at, height, action, count, **fields):
    """A handful of particles when an action comes."""
    return entity(name, on_ground(at, height), {"particles3d.Emitter": {
        "action": action, "burst": count, "rate": 0, **fields}})


# ----------------------------------------------------------------------------------- the screen
def on_screen(ax, ay, dx=0.0, dy=0.0):
    return {"transform2d.Position": {},
            "transform2d.Anchor": {"anchor_x": ax, "anchor_y": ay, "offset_x": dx, "offset_y": dy}}


def text(string, size, colour=0xFFFFFF, alpha=255, pivot=(0.5, 0.5)):
    return {"text2d.Text": {"string": string, "font": "font", "size": size, "screen": True, "pivot_x": pivot[0],
                            "pivot_y": pivot[1], **rgb(colour), "alpha": alpha}}


def rect(width, height, colour, alpha=255, **more):
    return {"debug_draw.Rect": {"width": width, "height": height, **rgb(colour), "alpha": alpha, "screen": True,
                                **more}}


# --------------------------------------------------------------------------------------- files
def laid_out(data, indent=0):
    """JSON with what is short on one line."""
    line = json.dumps(data, ensure_ascii=False)
    if len(line) + indent <= 118 or not isinstance(data, (dict, list)):
        return line
    pad = " " * (indent + 2)
    if isinstance(data, dict):
        rows = [f"{json.dumps(key)}: {laid_out(value, indent + 2)}" for key, value in data.items()]
        return "{\n" + ",\n".join(pad + row for row in rows) + "\n" + " " * indent + "}"
    return "[\n" + ",\n".join(pad + laid_out(value, indent + 2) for value in data) + "\n" + " " * indent + "]"


def one_line_each(entities):
    return ",\n    ".join(json.dumps(one, ensure_ascii=False) for one in entities)
