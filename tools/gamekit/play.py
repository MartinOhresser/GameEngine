"""Scenarios written as what a player does: press, hold, click, then what must be true."""


class Play:
    """A scenario (docs/TESTING.md). Its calls can be chained:

        Play("starts", "title", "Enter on Play starts the game.")
            .press("accept", 30).expect("scene is level_1").lasts(90)
    """

    def __init__(self, name, scene=None, comment="", save=None, screen=None, long=False):
        self.name, self.scene, self.comment = name, scene, comment
        self.save, self.screen, self.long = save, screen, long
        self.inputs, self.checks, self.ticks = [], [], 0

    def set(self, action, at, value=1):
        self.inputs.append({"tick": at, "action": action, "value": value})
        self.ticks = max(self.ticks, at + 30)
        return self

    def hold(self, action, start, end, value=1):
        return self.set(action, start, value).set(action, end, 0)

    def press(self, action, *ticks):
        """Presses an action for one tick, at each of these ticks."""
        for at in ticks:
            self.hold(action, at, at + 1)
        return self

    def click(self, place, at, click="menu_click"):
        """A click, or a finger, at a place in pixels (Kit.places has the buttons)."""
        self.set("pointer_x", at, round(place[0], 2)).set("pointer_y", at, round(place[1], 2))
        return self.hold(click, at + 1, at + 2)

    def expect(self, check, at=None):
        """What must be true at a tick, or at the end."""
        self.checks.append(check if at is None else {"at": at, "check": check})
        self.ticks = max(self.ticks, at or 0)
        return self

    def lasts(self, ticks):
        self.ticks = ticks
        return self

    def data(self):
        made = {"schema_version": 1, "name": self.name}
        if self.scene:
            made["scene"] = self.scene
        made["ticks"] = self.ticks
        for key in ("long", "screen", "save"):
            if getattr(self, key):
                made[key] = getattr(self, key)
        made["inputs"] = sorted(self.inputs, key=lambda item: item["tick"])
        made["expect"] = self.checks
        return made
