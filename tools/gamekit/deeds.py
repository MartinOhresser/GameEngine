"""What a Robot (robot.py) does with the parts that gamekit makes: it carries and picks up (stocks.py), takes a thing in hand and
strikes (holding.py), chooses in the notebook (recipes.py), brings to a site and builds (sites.py), talks, fishes and rows (the modules
dialogue, tug and boat3d). Each deed takes the player first, and gives it back:

    class Player(Doer):
        KILOS, BOOK = {"wood": 4}, Notebook(GAME, ["tools", "buildings"])

    picks(p, "log_", "wood", 3)
    crafts(tool(p, "axe"), "stool")

What a game calls by another name, it says in its own class. What to gather, in which order and from where, is the game's."""

import math

from .robot import Robot, uncommented


class Doer(Robot):
    """A Robot that knows what the parts of a game are called."""
    CARRIED, STORES = "carried_{}", "stores_stores_{}"      # the names of what is carried and stored (prefabs carried and stores)
    LOAD = "carried"
    KILOS = {}          # how much each kind weighs
    LYING = None        # (field, value) that says a thing is there to be taken; none: it is, as long as it exists
    BOOK = None         # a Notebook
    PLANNER, BEARS, LACKS = "planner", "bears", "lack_{}"       # who places plans, what may be put down before one, what a site lacks
    BUSY = "held_still"                                         # on while one is spoken to
    SEEN = ("hands.phase.Phase.current",)
    KNOWN = (*Robot.KNOWN, "stands")

    def remembers(self):
        self.stands = {}            # where what was built stands, by its name in the notebook
        self.refused = set()        # what could not be taken: something stands before it

    def lacks_tool(self, name):
        """A tool that one has no more: made again, by a game that knows how."""
        self.fail(f"there is no {name}")


# ------------------------------------------------------------------------------- what is carried
def amount(p, kind):
    return p.see(f"{p.CARRIED.format(kind)}.reserve.Reserve.amount") or 0


def carries(p):
    held = {kind: amount(p, kind) for kind in p.KILOS}
    return ", ".join(f"{many:g} {kind}" for kind, many in held.items() if many) or "nothing"


def stored(p, kind):
    return p.see(f"{p.STORES.format(kind)}.reserve.Reserve.amount") or 0


def room(p, kind):
    """How many more of it can be carried."""
    return int((p.see(f"{p.LOAD}.reserve.Load.free") + 0.01) / p.KILOS[kind])


def lies(p, name):
    """Whether this thing is there to be taken."""
    if p.LYING is None:
        return p.see(f"{name}.transform3d.Position.x") is not None
    return p.see(f"{name}.{p.LYING[0]}") == p.LYING[1]


def there(p, start, far=1e9):
    """The nearest thing of this name (start, then a number) that is there to be taken, or None."""
    x, _, z, *_ = p.body()
    left = [(math.dist((x, z), (at["x"], at["z"])), name) for name, at in p.places.items()
            if name.startswith(start) and name[len(start):].isdigit() and name not in p.refused]
    for away, name in sorted(left):
        if away > far:
            return None
        if lies(p, name):
            return name
    return None


# ------------------------------------------------------------------------------------ in hand
def tool(p, name):
    """In the hand, made again if the last one broke."""
    if not p.is_on(f"has_{name}"):
        p.lacks_tool(name)
    return p.press(f"take_{name}", 2, 24)


def in_hand(p, name):
    """Anything one has, by the wheel."""
    for _ in range(24):
        if p.is_on(f"holds_{name}"):
            return p
        p.press("next_tool", 2, 6)
    return p.fail(f"{name} does not come in the hand")


def strikes(p, blows, rest=42):
    for _ in range(blows):
        p.press("act", 2, rest - 2)
    return p


# ------------------------------------------------------------------------------ the notebook
class Notebook:
    """What the notebook of recipes.py holds, as the game is given it (its prefabs make_<name>), and where to click: the tabs in this
    order, the last one a page apart when apart says so (one great recipe alone on it, its tab at the right)."""
    MIDDLE = (640, 360)     # of the screen, in pixels
    ROWS, TAB, HIGH = 6, 144, -257

    def __init__(self, game, order, apart=False):
        self.apart, self.last, pages = apart, len(order) - 1, {}
        for path in (game / "prefabs").glob("make_*.json"):
            one = uncommented(path)
            its = one["components"]["recipes.Recipe"]
            takes = {part["components"]["recipes.Ingredient"]["kind"]: part["components"]["recipes.Ingredient"]["amount"]
                     for part in one["parts"] if "recipes.Ingredient" in part["components"]}
            pages[one["name"][5:]] = (order.index(its["category"]), its.get("order", 0), takes, bool(its.get("closes")))
        self.pages = {name: (tab, sorted(other[1] for other in pages.values() if other[0] == tab).index(at), takes, closes)
                      for name, (tab, at, takes, closes) in pages.items()}

    def takes(self, recipe):
        """What it is made of: {kind: how many}."""
        return self.pages[recipe][2]

    def closes(self, recipe):
        return self.pages[recipe][3]


def clicks(p, right, down):
    """A click on the page, so far from the middle of the screen (gamekit.recipes lays it out)."""
    p.set("pointer_x", p.BOOK.MIDDLE[0] + right)
    p.set("pointer_y", p.BOOK.MIDDLE[1] + down)
    return p.wait(3).press("menu_click", 2, 6)


def turns_to(p, recipe):
    """Opens the notebook, and chooses a recipe that is known."""
    book = p.BOOK
    tab, place, *_ = book.pages[recipe]
    p.on("book_at_hand").press("open_book").on("craft_book").wait(30)      # (it takes a moment to open)
    alone = book.apart and tab == book.last
    clicks(p, 384 if alone else tab * book.TAB - 384, book.HIGH)
    if not alone:
        if sum(its[0] == tab for its in book.pages.values()) > book.ROWS:
            clicks(p, -292, 232)        # (it opens where it was left)
        for _ in range(place // book.ROWS):     # (so many to a page, then an arrow)
            clicks(p, -180, 232)
        clicks(p, -236, place % book.ROWS * 60 - 142)
    return p if p.see(f"make_{recipe}.recipes.Recipe.state") else p.fail(f"{recipe} is not known yet")


def off_the_page(p):
    """The mouse is put away: left where it was, it would choose what comes under it, in a talk for one."""
    p.set("pointer_x", 0)
    p.set("pointer_y", 0)
    return p


def closes(p):
    off_the_page(p).press("book_close")
    return p.wait(6) if not p.is_on("craft_book") else p.fail("the notebook does not close")


def crafts(p, recipe):
    """Makes it, there and then; what is built closes the notebook, and its place is to be chosen."""
    turns_to(p, recipe)
    if not p.see(f"make_{recipe}.recipes.Recipe.craftable"):
        p.fail(f"{recipe} cannot be made with {carries(p)}")
    counted = recipe in p.KILOS
    had = amount(p, recipe) if counted else 0
    clicks(p, 236, 206)
    if counted and p.wait(6) and amount(p, recipe) <= had:
        p.fail(f"no {recipe} is made")
    lasts = int(p.see(f"make_{recipe}.recipes.Recipe.ticks") or 0)
    if lasts:       # it is made before one's eyes, and the notebook closes by itself (crafting.py)
        return off_the_page(p).wait(lasts + 12)
    return off_the_page(p).wait(12) if p.BOOK.closes(recipe) else closes(p)


# ------------------------------------------------------------------------------------- what is built
def places_it(p, name, x, z, away, known=None):
    """Chooses it in the notebook, seen from away metres, and lays its plan at x, z, or as near as it goes."""
    planner = f"{p.PLANNER}.build3d.Builder."
    before = p.see(planner + "placed")
    spot = lambda dx, dz: p.go(x + dx + away * 0.6, z + dz + away * 0.8, 0.6).look(x + dx, p.ground(x + dx, z + dz), z + dz)
    crafts(spot(0, 0), name)
    for dx, dz in ((0, 0), (0, 2), (1.5, 0), (0, -2), (-1.5, 1), (0, 4), (2, 4), (0, -4), (0, 6)):
        spot(dx, dz).wait(20)
        if p.see(planner + "why") == 0:
            p.press("act", 2, 30)
            if p.see(planner + "placed") > before:
                p.stands[known or name] = p.see(planner + "x", planner + "z")
                p.places[known or name] = dict(zip("xz", p.stands[known or name]))
                return p
    return p.fail(f"{name} is not placed, why {p.see(planner + 'why')}")


def brings(p, x, z, near):
    """Puts down on the site all that it takes of what is carried."""
    held = f"{p.BEARS}.build3d.Shortage.held"
    for closer in (0, 0.5, 1, 0):
        p.go(x, z, near - closer).look(x, p.ground(x, z) + 0.2, z).wait(6)
        if p.see(held):
            break
        p.hold("move_x", 40, 1).wait(4)      # (from another side)
    for _ in range(40):
        if not p.see(held):    # (from then on the key is for what lies there)
            break
        p.press("use", 2, 14)
    return p


def lacks(p, kinds):
    """What the site one stands by still asks for."""
    return {kind: p.see(f"{p.LACKS.format(kind)}.build3d.Shortage.needed") for kind in kinds}


def assembles(p, name, x, z, near, done, strikes_with="mallet"):
    """Strikes with the tool of a builder, all around, until it stands."""
    tool(p, strikes_with)
    for turn in range(12):
        side = turn * math.pi / 4 + 0.6
        p.go(x + (near + 1) * math.sin(side), z + (near + 1) * math.cos(side), 1.0)
        for _ in range(9):
            p.look(x, p.ground(x, z) + 0.8, z)
            strikes(p, 1, 44)
            if done():
                return p.wait(30)
        if not p.is_on(f"has_{strikes_with}"):
            tool(p, strikes_with)
    return p.fail(f"{name} never stands")


# ------------------------------------------------------------------------------------ with someone
def talks(p, until, answers=()):
    """Listens, and gives these answers when asked, until this toggle is on."""
    answers = iter(answers)
    for _ in range(40):
        if p.is_on(until):
            break
        if p.see("talk.dialogue.Conversation.state") == 3:
            for _ in range(next(answers)):
                p.press("menu_down", 2, 20)
            p.press("accept", 2, 60)
        else:  # the rest of the line, then the next one
            p.press("talk_on", 2, 90)
    return p.on(until)


def takes_leave(p):
    """Out of a talk one did not mean to begin: its last answer is always the one that ends it."""
    for _ in range(20):
        if not p.is_on(p.BUSY):
            break
        state, choices = p.see("talk.dialogue.Conversation.state", "talk.dialogue.Conversation.choices")
        if state == 3:
            for _ in range(int(choices) - 1):
                p.press("menu_down", 2, 20)
            p.press("accept", 2, 60)
        else:
            p.press("talk_on", 2, 90)
    return p


def meets(p, who, told, answers=()):
    """Goes to someone, wherever they are, and talks with them until told is on."""
    where = lambda: p.see(*(f"{who}.transform3d.Position.{axis}" for axis in "xyz"))
    for _ in range(4):      # (at work, they may walk on just as one speaks to them)
        for _ in range(8):
            x, _, z = where()
            p.go(x, z, 2.2)
            at = where()    # where they are now: they may have walked on
            p.look(at[0], at[1] + 0.25, at[2])
            if p.see(f"{who}.fps3d.WalkTo.arrived"):  # they do not go anywhere any more
                break
            p.wait(60)
        if p.look(at[0], at[1] + 0.25, at[2]).press("use", 2, 60).is_on(p.BUSY):
            break
    return talks(p, told, answers)


# --------------------------------------------------------------------------------------- on the water
def catches(p, kind, many, line="catcher", fight="fight"):
    """Casts, waits for the bite, answers it, and keeps the tension where it must be, until so many are carried."""
    for _ in range(12):
        p.hold("act", 50).wait(90)
        p.until(f"{line}.reaction.Cue.state", lambda state: state == 2, 2400, 8)
        p.press("act", 2, 1)
        for _ in range(400):
            if not p.is_on(fight):
                break
            tension, center = p.see(f"{line}.tug.Tug.tension", f"{line}.tug.Tug.center")
            if tension < center:
                p.hold("act", 6)
            else:
                p.wait(6)
        p.wait(30)
        if amount(p, kind) >= many:
            return p
        p.press("cancel", 2, 60)
    return p.fail(f"no {kind}")


def hull(boat="boat"):
    """What to see of a boat: where it is and which way it goes."""
    return f"{boat}.transform3d.Position.x", f"{boat}.transform3d.Position.z", f"{boat}.transform3d.Rotation.yaw"


def boards(p, boat="boat", rows_when="rows"):
    x, z, _ = p.see(*hull(boat))
    p.go(x, z, 3).look(x, p.height(boat) + 0.6, z).press("use")
    return p.until(f"{p.WALKER}.ride3d.Rider.stage", lambda stage: stage == 2).on(rows_when).wait(20)


def rows(p, x, z, near, done=None, step=48, boat="boat"):
    """Rows to a point, a look at the heading every now and then, in rhythm where the way is straight."""
    p.set("move_y", -1)
    turned, ahead = 0, -1
    for _ in range(400):
        px, pz, yaw = p.see(*hull(boat))
        if math.hypot(x - px, z - pz) < near or (done and p.see(done)):
            break
        aside = (math.degrees(math.atan2(px - x, pz - z)) - yaw + 180) % 360 - 180
        turn = round(max(-1.0, min(1.0, -aside / 25)), 2) if abs(aside) > 4 else 0
        go = 0 if abs(aside) > 60 else -1  # a sharp turn is made on the spot
        if turn != turned:
            p.set("move_x", turn)
        if go != ahead:
            p.set("move_y", go)
        turned, ahead = turn, go
        left = 96 - p.see(f"{boat}.boat3d.Oars.time") * 60
        if 0 < left < step and abs(aside) < 20:  # the next stroke starts: a press in time
            p.wait(max(1, int(left)))
            p.press("act", 2, max(1, step - int(left)))
        else:
            p.wait(step)
    else:
        p.fail(f"never within {near} of {x}, {z} (at {p.see(*hull(boat))})")
    p.set("move_x", 0)
    p.set("move_y", 0)
    return p


__all__ = [name for name in dir() if not name.startswith("_") and name not in ("math", "Robot", "uncommented")]
