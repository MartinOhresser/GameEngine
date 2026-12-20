"""What the pictures and the scenes of rallumer_la_nuit share: sizes, places, the constellations.
Units of the world; the scenery is 1600 wide (a long phone sees more than the usual 1280)."""

WIDE, HIGH = 1600, 720
HORIZON = 490                      # from the top of the view
FAR_HIGH = 190                     # the mountains, from their top to the water
TIP = (1230, 352)                  # the end of the pole
HERO = (1318, 575)                 # the feet of the lamplighter
TILE = 1600                        # the Milky Way is drawn again every so many units

# The cells of the stars atlas.
CELLS = ["sleeping", "star", "gold", "giant", "galaxy", "flash", "ring", "soft", "spark", "node",
         "node_lit", "streak", "line"]

# Each constellation is drawn in a frame; NODES are where its six stars are, LINKS what joins them:
# each star opens the one at the other end.
FRAME = (520, 270)
NODES = {
    "fox": [(98, 96), (168, 130), (262, 138), (344, 176), (420, 128), (470, 62)],
    "sower": [(252, 48), (246, 122), (334, 108), (418, 158), (206, 214), (292, 222)],
    "lantern": [(258, 36), (194, 92), (326, 92), (196, 190), (322, 190), (260, 142)],
    "whale": [(82, 146), (172, 92), (276, 92), (366, 134), (436, 90), (218, 186)],
}
LINKS = {
    "fox": [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)],
    "sower": [(0, 1), (1, 2), (2, 3), (1, 4), (1, 5)],
    "lantern": [(0, 1), (0, 2), (1, 3), (3, 4), (0, 5)],
    "whale": [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5)],
}
