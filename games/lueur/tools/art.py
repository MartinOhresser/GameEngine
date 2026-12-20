"""Draws every picture of lueur (numpy and Pillow: apt install python3-numpy python3-pil)."""
import art_life
import art_places
import art_things


def main():
    art_places.main()
    art_things.main()
    art_life.main()


if __name__ == "__main__":
    main()
