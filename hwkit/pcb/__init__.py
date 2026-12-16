"""Printed circuit boards: the shared pipeline every build's PCB script uses.

- ``hwkit.pcb.ipc``: copper sizing formulas (pure Python; also imported inside KiCad).
- ``hwkit.pcb.kicad``: board building blocks for a build's ``pcb/make_pcb.py`` (needs KiCad 10's ``pcbnew``).
- ``hwkit.pcb.readback``: the independent netlist read-back (IPC-D-356 against the generator's netlist).
- ``hwkit.pcb.copper``: resistance, current density and via current of the poured power copper (host, numpy).
- ``hwkit.pcb.fab``: BOM and placement files for fab assembly.
- ``hwkit.pcb.build``: runs place, route, finish, DRC, read-back and the exports (``hwkit pcb``).

Nothing here imports pcbnew at package import time, so the host's hwkit and KiCad's Python can both use it.
"""
