"""Print plates for the fan controller enclosure.

Run with ``hwkit plates`` after ``hwkit cad``. Three plates, centred on the bed
(docs/printing.md: away from the cooler edges): the test pieces first, then the tray floor
down as exported, and the lid flat. Writes the 3MFs, SVG previews, the plate manifest the slicer reads and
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
PALETTE = {"base": "#3b82f6", "lid": "#22c55e", "test": "#f59e0b"}
LABELS = {"fanctl_enclosure_base": "tray", "fanctl_enclosure_lid": "lid", "fanctl_test_front": "test front",
          "fanctl_test_back": "test back", "fanctl_test_left": "test left", "fanctl_test_lid": "test lid"}
ORIENTATION = {
    "fanctl_enclosure_base": "floor on the bed, open top up; notches open from the wall tops; no supports",
    "fanctl_enclosure_lid": "flat on the bed; no supports",
    "fanctl_test_front": "floor on the bed, as the tray; no supports",
    "fanctl_test_back": "floor on the bed, as the tray; no supports",
    "fanctl_test_left": "floor on the bed, as the tray; no supports",
    "fanctl_test_lid": "outer face on the bed, as the lid; no supports",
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
    # Each plate in rows: the parts in a row side by side, the rows one behind the other, MIN_GAP apart.
    jobs = {"00_test_pieces": [["fanctl_test_lid", "fanctl_test_back", "fanctl_test_left"], ["fanctl_test_front"]],
            "01_enclosure_tray": [["fanctl_enclosure_base"]], "02_enclosure_lid": [["fanctl_enclosure_lid"]]}
    summary, counts = {}, Counter()
    for job, rows in jobs.items():
        parts = [part for row in rows for part in row]
        group, y = [], 0.0
        for row in rows:
            x = 0.0
            for part in row:
                group.append((part, x, y))
                x += meshes[part][2][0] + MIN_GAP
            y += max(meshes[part][2][1] for part in row) + MIN_GAP
        placements = center_group(group, meshes, PRINTER.bed)
        for part, x, y in placements:
            w, d, h = meshes[part][2]
            assert x >= EDGE_MARGIN and y >= EDGE_MARGIN, (part, "inside the bed edge margin")
            assert x + w <= BED_W - EDGE_MARGIN + 0.01 and y + d <= BED_D - EDGE_MARGIN + 0.01, (part, "off the bed margin")
            assert h <= 200
            counts[part] += 1
        make_3mf(OUT / f"{job}.3mf", placements, meshes)
        make_svg(OUT / f"{job}.svg", placements, meshes, PRINTER.bed, EDGE_MARGIN, PALETTE, LABELS)
        summary[job] = {
            "process_profile": "printer:process.json",
            "filament_profile": "printer:duramic-petg-240c.json",
            "required_nozzle": "0.4mm; original PETG setup",
            "supports_required": False,
            "copies": 1,
            "items": {part: 1 for part in parts},
            "count": len(parts),
            "highest_part_mm": max(meshes[part][2][2] for part in parts),
            "occupied_bounds_mm": [min(x for _, x, _ in placements), min(y for _, _, y in placements),
                                   max(x + meshes[p][2][0] for p, x, _ in placements),
                                   max(y + meshes[p][2][1] for p, _, y in placements)],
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
