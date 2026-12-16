"""BOM and placement (CPL) files for a fab-assembled board, in the columns JLCPCB's assembly service reads.

The BOM comes from the generator's netlist JSON (each component's value, maker, part number, LCSC number and
whether it is fitted); the placement comes from ``kicad-cli pcb export pos`` of the finished board, so positions
and rotations are KiCad's. A fab's own rotation convention can differ from KiCad's for some packages: a component
may carry ``cpl_rotation`` (degrees added) once the fab's preview has been checked, and the assembly review in
docs/pcb.md still checks every rotation in the fab's preview before ordering.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path


def write(spec_path: Path, pos_csv: Path, bom_out: Path, cpl_out: Path, variant: str | None = None) -> tuple[int, int]:
    """Write the BOM and placement files, for one population ``variant`` (the generator's ``variants`` table: per
    reference, fields that replace the component's own, such as ``dnp``, ``value`` and ``mpn``) or the board as drawn."""
    spec = json.loads(Path(spec_path).read_text())
    changes = spec.get("variants", {})[variant] if variant else {}
    components = [{**c, **changes.get(c["ref"], {})} for c in spec["components"]]
    comps = {c["ref"]: c for c in components}
    groups: dict[tuple, list[str]] = {}
    for c in components:
        if c.get("dnp") or c.get("not_assembled"):
            continue
        key = (c.get("value", ""), c.get("manufacturer", ""), c.get("mpn", ""), c.get("lcsc", ""), c["footprint"].split(":")[-1])
        groups.setdefault(key, []).append(c["ref"])
    with open(bom_out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "Manufacturer", "MPN", "LCSC Part #", "Quantity"])
        for (value, maker, mpn, lcsc, fp), refs in sorted(groups.items(), key=lambda kv: kv[1][0]):
            w.writerow([value, ",".join(sorted(refs, key=_natural)), fp, maker, mpn, lcsc, len(refs)])
    rows = 0
    with open(pos_csv) as f, open(cpl_out, "w", newline="") as g:
        w = csv.writer(g)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in csv.DictReader(f):
            ref = r["Ref"]
            c = comps.get(ref)
            if c is None or c.get("dnp") or c.get("not_assembled"):
                continue
            rot = (float(r["Rot"]) + float(c.get("cpl_rotation", 0.0))) % 360
            w.writerow(
                [ref, f"{float(r['PosX']):.4f}mm", f"{float(r['PosY']):.4f}mm", "Top" if r["Side"] == "top" else "Bottom", f"{rot:g}"]
            )
            rows += 1
    return len(groups), rows


def _natural(ref: str):
    head = ref.rstrip("0123456789")
    tail = ref[len(head) :]
    return head, int(tail) if tail else 0
