"""Days that go by on their own: the hour, the night that comes and goes, and the sleep that brings the morning.

    DAYS = Days(wakes_at=7, evening=17, night=19.2, morning=29.5, day=9 * 3600, dark=3 * 3600)
    scene = [*sky(now=DAYS.wakes_at, **DAYS.sky()), DAYS.clock(), *DAYS.turns(), *DAYS.may_rest(), *DAYS.sleeps()]
    bed = usable("sleep", "rests", at, while_on("may_rest"))

The hour the sky follows (skies.py: blend.Blend.now of "day") only grows; the number "turn" is the same hour, brought back by a day
every morning: what comes at an hour is told from it. An hour after midnight is written over 24 (29.5: half past five).

It raises night_comes, morning_comes, evening_comes, and rested once a night was slept; it hears rests, and turns on is_night, evening
(from dusk to dawn) and may_rest. The screen goes dark and light again on go_dark and go_light, and whoever sleeps is held by
hold_still and let_go: a game hears these as it likes. Made of blend, rules, tween2d, toggle and bind."""

from .entities import VALUE, add, bind, entity, flag, on, press, tag, watch

FAR = 10000                         # hours: a Settle that goes there keeps the same pace for days
NOW, RATE, TOWARD = "blend.Blend.now", "tween2d.Settle.rate", "tween2d.Settle.toward"


class Days:
    """wakes_at: the hour of the first morning; evening: from when one may sleep; night, morning: when the dark comes, and when it is
    over; day, dark: the ticks of each; first: those of the first day, from wakes_at to the night."""
    WHO = (("day", NOW), ("turn", VALUE))       # the sky, and the hour

    def __init__(self, wakes_at, evening, night, morning, day, dark, first=None):
        self.wakes_at, self.evening, self.night, self.morning = wakes_at, evening, night, morning
        self.by_day, self.by_night = self.pace_of(24 - morning + night, day), self.pace_of(morning - night, dark)
        self.first = self.pace_of(night - wakes_at, first) if first else self.by_day

    @staticmethod
    def pace_of(hours, ticks):
        return hours / ticks / FAR

    def pace(self, action, rate, *when):
        """From this action on, the hours go by at this pace (by_day, by_night, pace_of; 0: they stop)."""
        return [entity(None, on(action, who, RATE, rate), *when) for who, _ in self.WHO]

    def sky(self):
        """What makes the sky follow, for the entity that is "day"."""
        return {"tween2d.Settle": {"field": NOW, "toward": FAR, "rate": self.first}}

    def clock(self):
        return entity("turn", tag("turn"), {"rules.Number": {"value": self.wakes_at}, "tween2d.Settle": {"field": VALUE, "toward": FAR, "rate": self.first}})

    def turns(self, steady=None, nears=None):
        """The night and the morning come. steady: when the two paces are the rule (a scene may have one of its own); nears: when the
        first evening is told a little before it (evening_nears)."""
        steady = [steady] if steady else []
        return [
            *self.pace("night_comes", self.by_night, *steady), *self.pace("morning_comes", self.by_day, *steady),
            entity(None, watch("turn", VALUE, "night_comes", self.night, self.morning, once=False)),
            entity(None, watch("turn", VALUE, "morning_comes", self.morning, once=False)), entity(None, add("morning_comes", "turn", VALUE, -24)),
            flag("is_night", "night_comes", "morning_comes"), flag("evening", "dusk", "dawn"),
            *([entity(None, watch("turn", VALUE, "evening_nears", self.evening), nears)] if nears else []),
            *[entity(None, press(start, end)) for start, end in (("night_comes", "dusk"), ("morning_comes", "dawn"))],
        ]

    def may_rest(self, *allowed):
        """One may sleep from the evening on, until the morning. allowed: what raises rest_allowed, when it is not that simple."""
        return [
            entity(None, watch("turn", VALUE, "evening_comes", self.evening, self.night, once=False)), flag("may_rest", "rest_allowed", "rest_over"),
            *(allowed or [entity(None, press(start, "rest_allowed", 30)) for start in ("evening_comes", "night_comes")]),
            entity(None, press("morning_comes", "rest_over")),
        ]

    def sleeps(self):
        """Who rests wakes up in the morning: the hours in between go by at once, in the dark."""
        wakes = self.morning + 0.2
        return [
            entity("to_morning", tag("to_morning"), {"rules.Number": {}}, bind(VALUE, VALUE, "turn", high=100, out_low=wakes, out_high=wakes - 100)),
            *[entity(None, press("rests", then, wait)) for then, wait in (("hold_still", 0), ("go_dark", 0), ("rested", 110), ("go_light", 150), ("let_go", 200))],
            *[entity(None, on("rested", who, field, 0, add=True, **{"from": "to_morning", "from_field": VALUE})) for who, field in self.WHO],
        ]
