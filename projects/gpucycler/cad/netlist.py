"""A small netlist and placement model for the GPU power cycler's boards.

The generator (boards.py) describes each board here: every component with its library part, footprint, position,
rotation, side and the net on each pad, plus the power pours and keep-outs. ``Board.write_input`` writes the
JSON the board's PCB script (pcb/<board>/make_pcb.py, in KiCad's Python) builds from and the read-back
(hwkit.pcb.readback) checks against. There is no schematic: this is the source of truth for the netlist.

Coordinates are mm on the board, from its front-left corner (the corner nearest the output edge, on the left as
seen from the component side), X right, Y toward the input edge. Rotation is in degrees counter-clockwise, as
KiCad's footprint orientation.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Comp:
    ref: str
    part: str  # library part id (parts/<category>/<id>)
    footprint: str  # KiCad "Lib:Name", or "custom:<name>" built by the PCB script from `custom`
    x: float
    y: float
    rot: float = 0.0
    pads: dict[str, str | None] = field(default_factory=dict)  # pad number -> net (None: not connected)
    value: str = ""
    side: str = "top"
    height: float = 1.0  # mm above the board, for the tall-part spacing rule and the 3D model
    dnp: bool = False  # footprint on the board, part not fitted (in this population)
    custom: dict | None = None  # geometry of a custom footprint (pads, drills, courtyard)
    edge_exempt: bool = False  # connectors and pads that sit at the board edge by design
    meta: dict = field(default_factory=dict)  # mpn, manufacturer, lcsc, label text, ...


@dataclass
class Zone:
    net: str
    layers: list[str]
    outline: list[tuple[float, float]]
    priority: int = 1
    clearance: float = 0.3
    name: str = ""
    solid: bool = True  # solid pad connections (power), else thermal spokes
    spoke: float | None = None  # thermal spoke width, where not solid


class Board:
    def __init__(self, name: str, length: float, width: float, *, layers: int, copper_oz: dict[str, float]):
        self.name = name
        self.length, self.width = length, width
        self.layers = layers
        self.copper_oz = copper_oz
        self.comps: list[Comp] = []
        self.zones: list[Zone] = []
        self.keepouts: list[dict] = []
        self.mount_holes: list[tuple[float, float]] = []
        self.mount_keepout: float | None = None  # copper-free radius round each mounting hole (the house rule if None)
        self.power_nets: set[str] = set()
        self.notes: dict = {}
        self.vias: list[dict] = []  # fixed vias the generator places (power arrays, fan-outs)
        self.tracks: list[dict] = []  # fixed tracks the generator places (short fan-outs)

    def add(self, comp: Comp) -> Comp:
        assert comp.ref not in {c.ref for c in self.comps}, ("duplicate reference", comp.ref)
        self.comps.append(comp)
        return comp

    def get(self, ref: str) -> Comp:
        return next(c for c in self.comps if c.ref == ref)

    @property
    def nets(self) -> list[str]:
        return sorted({n for c in self.comps for n in c.pads.values() if n} | {z.net for z in self.zones}
                      | {v["net"] for v in self.vias})

    def pads_on(self, net: str) -> list[tuple[str, str]]:
        return [(c.ref, p) for c in self.comps for p, n in c.pads.items() if n == net]

    def check(self) -> None:
        """Every net touches at least two pads (or a zone/via joins it), net names fit IPC-D-356, references unique."""
        for net in self.nets:
            assert len(net) <= 14, ("net name longer than IPC-D-356's 14 characters", net)
            assert len(self.pads_on(net)) >= 2 or net in self.power_nets, ("net with one pad", net, self.pads_on(net))

    def write_input(self, path: Path, generated_by: str, extra: dict) -> None:
        self.check()
        extra = dict(extra)
        zones_extra, keepouts_extra = extra.pop("zones_extra", []), extra.pop("keepouts_extra", [])
        outline = extra.pop("outline", None)
        comps = []
        for c in self.comps:
            entry = {"ref": c.ref, "part": c.part, "footprint": c.footprint, "xy": [round(c.x, 4), round(c.y, 4)],
                     "rot": c.rot, "side": c.side, "height": round(c.height, 2), "dnp": c.dnp, "edge_exempt": c.edge_exempt,
                     "value": c.value, "pads": {p: {"net": n} for p, n in c.pads.items()}}
            if c.custom:
                entry["custom"] = c.custom
            entry.update(c.meta)
            comps.append(entry)
        data = {
            "generated_by": generated_by,
            "board": {"name": self.name, "length": self.length, "width": self.width, "layers": self.layers,
                      "copper_oz": self.copper_oz, "mount_holes": [[round(x, 3), round(y, 3)] for x, y in self.mount_holes],
                      **({"outline": outline} if outline else {}),
                      **({"mount_keepout": self.mount_keepout} if self.mount_keepout else {})},
            "coordinates": "mm from the board's front-left corner, X right, Y toward the input edge; KiCad flips Y",
            "nets": self.nets,
            "power_nets": sorted(self.power_nets),
            "components": comps,
            "zones": [{"net": z.net, "layers": z.layers, "outline": [[round(x, 4), round(y, 4)] for x, y in z.outline],
                       "priority": z.priority, "clearance": z.clearance, "name": z.name, "solid": z.solid,
                       **({"spoke": z.spoke} if z.spoke else {})} for z in self.zones] + zones_extra,
            "keepouts": self.keepouts + keepouts_extra,
            "vias": self.vias,
            "tracks": self.tracks,
            **extra,
        }
        path.write_text(json.dumps(data, indent=1) + "\n")


def rect(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rot(x: float, y: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
