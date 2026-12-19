"""All the levels, in the order they are played."""
import functools

import chapter_1
import chapter_2
import chapter_3
import chapter_4
import epilogue


@functools.cache
def levels():
    made = [*chapter_1.levels(), *chapter_2.levels(), *chapter_3.levels(), *chapter_4.levels()]
    return made + epilogue.levels(made)


def extra():
    """What the manifest needs besides the levels."""
    return {"start": "prologue", "modules": ["records"],
            "lists": {"record": [key for level in levels() if level.name == "ending"
                                 for key in level.stars]}}
