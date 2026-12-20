"""What every game needs around its game: menus, words, a font, sounds, what is saved. A game's
tools/make_assets.py uses it; see docs/GAMEKIT.md and games/kit_demo. Python 3 alone, no library."""
from . import fonts, pictures, sounds, texts
from .menus import Kit, active, shown, write_json
from .play import Play
from .theme import Theme

__all__ = ["Kit", "Play", "Theme", "active", "fonts", "pictures", "shown", "sounds", "texts",
           "write_json"]
