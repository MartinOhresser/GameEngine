"""Small words shared by the scripts that write games/ilot: entities, numbers that follow others,
things on the screen. Nothing here is about the island."""

import json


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
