"""Builds the models of Ilot into games/ilot/models (.glb files and models.json).

    python3 games/ilot/tools/models/make_models.py            # write
    python3 games/ilot/tools/models/make_models.py --check    # compare without writing
    python3 games/ilot/tools/models/make_models.py --only palmier cabane

numpy is needed (on Windows, run it in WSL). See docs/adr/0020-modeles-generes.md.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import age0  # noqa: E402,F401  (registers its models)
import age0_camp  # noqa: E402,F401
import age0_gather  # noqa: E402,F401
import age0_half  # noqa: E402,F401
import age0_hands  # noqa: E402,F401
import age0_house  # noqa: E402,F401
import age0_knap  # noqa: E402,F401
import age0_shore  # noqa: E402,F401
import age0_things  # noqa: E402,F401
import age0_tools  # noqa: E402,F401
import age1  # noqa: E402,F401
import age1_fer  # noqa: E402,F401
import age1_marchandises  # noqa: E402,F401
import age1_racks  # noqa: E402,F401
import age1_things  # noqa: E402,F401
import age1_village  # noqa: E402,F401
import age12  # noqa: E402,F401
import age3  # noqa: E402,F401
import age4  # noqa: E402,F401
import age5  # noqa: E402,F401
import people  # noqa: E402,F401
from common import kit  # noqa: E402

if __name__ == "__main__":
    sys.exit(kit.main())
