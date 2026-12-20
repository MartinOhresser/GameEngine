"""Makes everything in this game that is not written by hand: the pictures (art.py), and the prefabs,
the scenes and the manifest, from the levels described in chapter_*.py.

    python3 games/lueur/tools/make_assets.py            # everything (needs numpy and Pillow)
    python3 games/lueur/tools/make_assets.py --scenes   # only the files in JSON and the pictures of
                                                        # the menus: nothing but Python
    python3 games/lueur/tools/make_assets.py --sounds   # the same, the fonts and the sounds too
    python3 games/lueur/tools/routes.py [level...]      # then plays the levels and writes their
                                                        # scenarios (needs gerun)
"""
import sys

import chapters
import finish
import game_files


def main():
    only = {"--scenes", "--sounds"} & set(sys.argv)
    if not only:
        import art
        art.main()
    levels = chapters.levels()
    around = finish.Finish(levels)
    game_files.write_game(levels, around)
    if only != {"--scenes"}:
        around.write_fonts()
        around.sing()
    for level in levels:
        print(f"{level.name}: {level.width} units, {len(level.things)} things, "
              f"{level.secrets} secrets")


if __name__ == "__main__":
    main()
