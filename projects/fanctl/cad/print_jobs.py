"""Print plates for the fan controller enclosure.

Run with ``hwkit plates`` after ``hwkit cad``. Two plates, one part each, centred on the
bed (docs/printing.md: away from the cooler edges): the tray floor down as exported, and
the lid flat. Writes the 3MFs, SVG previews, the plate manifest the slicer reads and
the overhang screen.
"""

from __future__ import annotations

import json
from collections import Counter

from hwkit import paths, printers, spec
from hwkit.plates import center_group, downward_overhang_area, make_3mf, make_svg, read_binary_stl

OUT = paths.PRINT
PRINTER = printers.get()
BED_W, BED_D = PRINTER.bed
EDGE_MARGIN = 12.0
MIN_GAP = 8.0  # 2 mm between neighbouring 3 mm brims
PALETTE = {"base": "#3b82f6", "lid": "#22c55e"}
LABELS = {"fanctl_enclosure_base": "tray", "fanctl_enclosure_lid": "lid"}
ORIENTATION = {
    "fanctl_enclosure_base": "floor on the bed, open top up; notches open from the wall tops; no supports",
    "fanctl_enclosure_lid": "flat on the bed; no supports",
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = json.loads((paths.MODELS / "controller-report.json").read_text())
    intended = {row["part"]: row["quantity"] for row in report["printed_parts"]}
    printed = {p.id: p.quantity for p in spec.load_all().values() if p.category == "printed"}
    assert intended == printed, ("controller-report printed parts differ from the printed specs", intended, printed)
    source = {part: read_binary_stl(spec.get(part).model_stl) for part in intended}
    meshes = dict(source)
    audit = {part: {"orientation": ORIENTATION[part],
                    "original_downward_overhang_projected_mm2": downward_overhang_area(source[part]),
                    "print_downward_overhang_projected_mm2": downward_overhang_area(meshes[part])}
             for part in intended}

    for stale in (*OUT.glob("*.3mf"), *OUT.glob("*.svg"), *((OUT / "gcode").glob("*.gcode")), *((OUT / "gcode").glob("manifest.json"))):
        stale.unlink()
    jobs = {"01_enclosure_tray": "fanctl_enclosure_base", "02_enclosure_lid": "fanctl_enclosure_lid"}
    summary, counts = {}, Counter()
    for job, part in jobs.items():
        placements = center_group([(part, 0, 0)], meshes, PRINTER.bed)
        for _, x, y in placements:
            w, d, h = meshes[part][2]
            assert x >= EDGE_MARGIN and y >= EDGE_MARGIN, (part, "inside the bed edge margin")
            assert x + w <= BED_W - EDGE_MARGIN + 0.01 and y + d <= BED_D - EDGE_MARGIN + 0.01, (part, "off the bed margin")
            assert h <= 200
        make_3mf(OUT / f"{job}.3mf", placements, meshes)
        make_svg(OUT / f"{job}.svg", placements, meshes, PRINTER.bed, EDGE_MARGIN, PALETTE, LABELS)
        counts[part] += 1
        summary[job] = {
            "process_profile": "printer:process.json",
            "filament_profile": "printer:duramic-petg-240c.json",
            "required_nozzle": "0.4mm; original PETG setup",
            "supports_required": False,
            "copies": 1,
            "items": {part: 1},
            "count": 1,
            "highest_part_mm": meshes[part][2][2],
            "occupied_bounds_mm": [placements[0][1], placements[0][2], placements[0][1] + meshes[part][2][0],
                                   placements[0][2] + meshes[part][2][1]],
        }
    assert dict(counts) == intended, (dict(counts), intended)
    (OUT / "manifest.json").write_text(json.dumps({
        "printer": f"{PRINTER.name} Orca preset",
        "bed_mm": [BED_W, BED_D],
        "edge_margin_mm": EDGE_MARGIN,
        "minimum_part_gap_mm": MIN_GAP,
        "parts_total": sum(counts.values()),
        "installation_released": False,
        "gcode_status": "run `make gcode BUILD=fanctl` for provisional fit-prototype G-code",
        "jobs": summary,
    }, indent=2) + "\n")
    (OUT / "orientation-audit.json").write_text(json.dumps({
        "metric": "projected area of elevated mesh faces with normals within 45 degrees of downward vertical; bed contact excluded",
        "limit": "screening only; bridges and layer paths must also be checked in OrcaSlicer",
        "parts": audit,
    }, indent=2) + "\n")
    print(f"plates: {len(jobs)} plates, {sum(counts.values())} printed parts in {OUT.relative_to(paths.ROOT)}")


if __name__ == "__main__":
    main()
