"""Build, route and finish the gpucycler board in KiCad from the generator's placement and netlist.

Run through `hwkit pcb` (make pcb BUILD=gpucycler), which calls this inside the KiCad 10 Flatpak:

  python3 make_pcb.py place    reads ../../models/product-pcb-input.json (written by cad/boards.py), places every
                               footprint, assigns each pad its net, adds the pours and keep-outs, and writes
                               gpucycler.kicad_pcb and build/gpucycler.dsn (signal nets only)
  (host) freerouting-cli       routes build/gpucycler.dsn into build/gpucycler.ses
  python3 make_pcb.py finish   imports the routes, fills the pours, stitches ground and writes pcb-report.json
                               and build/copper.json (the copper checks run on the host, in hwkit.pcb.build)

The generic steps are in hwkit/pcb/board.py; this file only names the paths and the board's title.
"""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD_DIR = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(os.path.dirname(BUILD_DIR)))  # the repo root, for hwkit.pcb
from hwkit.pcb import board  # noqa: E402

NAME = "gpucycler"
SPEC = os.path.join(BUILD_DIR, "models", "product-pcb-input.json")
PCB = os.path.join(HERE, NAME + ".kicad_pcb")
SCRATCH = os.path.join(HERE, "build")
FPLIB = os.environ.get("KICAD_FOOTPRINTS", "/app/extensions/Library/Footprints/footprints")
TITLE = "gpucycler: GPU power cycler, two channels"
REVISION = "A"

if __name__ == "__main__":
    os.makedirs(SCRATCH, exist_ok=True)
    if sys.argv[1] == "place":
        board.place(SPEC, PCB, os.path.join(SCRATCH, NAME + ".dsn"), os.path.join(HERE, NAME + ".kicad_dru"), FPLIB,
                    title=TITLE, revision=REVISION)
    else:
        board.finish(SPEC, PCB, os.path.join(SCRATCH, NAME + ".ses"), os.path.join(HERE, "pcb-report.json"),
                     os.path.join(SCRATCH, "copper.json"), title=TITLE, revision=REVISION)
