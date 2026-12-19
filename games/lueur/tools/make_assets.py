"""Makes everything in this game that is not written by hand: the pictures (art.py), and the prefabs,
the scenes and the manifest, from the levels described in chapter_*.py.

    python3 games/lueur/tools/make_assets.py            # everything (needs numpy and Pillow)
    python3 games/lueur/tools/make_assets.py --scenes   # no picture: nothing but Python
    python3 games/lueur/tools/routes.py [level...]      # then plays the levels and writes their
                                                        # scenarios (needs gerun)
"""
import sys

import chapters
import game_files


def main():
    if "--scenes" not in sys.argv:
        import art
        art.main()
    levels = chapters.levels()
    game_files.write_game(levels, chapters.extra())
    for level in levels:
        print(f"{level.name}: {level.width} units, {len(level.things)} things, "
              f"{level.secrets} secrets")


if __name__ == "__main__":
    main()
