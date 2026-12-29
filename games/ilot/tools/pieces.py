"""What the scripts of games/ilot put together: things to use, counters, building sites. The pieces are those of tools/gamekit
(entities.py, sites.py); here is what this island makes of them: its weights, its heaps, its models. Nothing here knows the story."""

from pathlib import Path

from atmosphere import works
from kit import AMOUNT, VALUE, as_parts, bind, burst, entity, flag, number, on_ground, spend, usable  # noqa: F401
from gamekit.holding import box_of
from gamekit.sites import Sites, in_stage, modelled, needs, piece, stakes, wall  # noqa: F401
from gamekit.stocks import Stocks

KILOS = {"wood": 4, "plank": 2, "stone": 2, "big_stone": 6, "coconut": 1, "fish": 0.5, "dried": 0.5, "stick": 0.5, "rope": 0.5, "leaf": 0.25, "shell": 0.1,
         "coconut_open": 1, "cooked": 0.5, "shell_cooked": 0.1}
GOODS = Stocks(KILOS)
carried, taken = as_parts, GOODS.taken


# --------------------------------------------------------------------------- what lies on the ground
def found(name, model, kind, at, *more, scale=1.0, yaw=0, radius=0.55):
    """Something to pick up: it swells a little when looked at."""
    return entity(name, on_ground(at, lean=1), {
        "transform3d.Rotation": {"yaw": yaw}, "model3d.Model": {"model": model, "scale": scale},
        "collision3d.Sphere": {"radius": radius},
        "interact3d.Usable": {"prompt": f"do.{kind}", "action": f"got_{kind}", "vanish": True, **taken(kind)}},
        bind("interact3d.Usable.aimed", "model3d.Model.scale", out_low=scale, out_high=round(scale * 1.15, 3)), *more)


# ------------------------------------------------------------------------------------- the models
MODELS = Path(__file__).resolve().parent.parent / "models"


def drawn(model, instead):
    """A model at its own size, or what takes its place until it is made: (its name, its scale)."""
    return (model, 1.0) if (MODELS / f"{model}.glb").exists() else instead


def bounds(model):
    """The corners of the box a model fills, at its own size: ((x, y, z), (x, y, z))."""
    return box_of(MODELS / f"{model}.glb")


# ------------------------------------------------------------------------------- what is built
HEAPED = {      # what lies on a site, by kind: (model, scale, how long along the side, from how many)
    "wood": ("tas_rondins_a", 1.0, 0.9, (0, 5, 11)), "plank": ("tas_planches_a", 1.0, 1.3, (0, 13)),
    "stone": ("tas_pierres_a", 1.0, 0.7, (0, 9, 19)), "leaf": ("tas_feuilles_a", 1.0, 0.8, (0,)),
    "stick": ("tas_batons_a", 1.0, 0.7, (0,)), "rope": ("corde", 1.0, 0.5, (0,)),
}
SITES = Sites(HEAPED, hard={"wood": 10, "stone": 8}, told=works)     # hard: the blows, by their power, that take down what is built of it
heaps, site = SITES.heaps, SITES.site
