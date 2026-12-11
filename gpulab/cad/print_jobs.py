"""Pack the GPU lab printed parts into print plates for the build's printer.

Run with ``hwkit plates`` after ``hwkit cad``. The only printed part is the PSU
bracket, an AIPC library part: its bed orientation, margins and profiles come
from the shared hwkit component, so the plate matches AIPC's plate for the same
part. The board and the riser boards stand on metal standoffs on the deck.
"""

from __future__ import annotations

import json
from collections import Counter

from hwkit import paths, printers, spec
from hwkit.components import atx_psu_bracket as psu_bracket
from hwkit.plates import center_group, downward_overhang_area, make_3mf, make_svg, read_binary_stl

OUT = paths.PRINT
PRINTER = printers.get()
BED_W, BED_D = PRINTER.bed
EDGE_MARGIN = 12.0
PALETTE = {"psu": "#f59e0b"}
LABELS = {"psu_bracket": "PSU bracket"}
# job: (part, process profile, filament profile, nozzle, bed margin)
JOBS = {
    "01_psu_bracket": ("psu_bracket", psu_bracket.PROCESS, psu_bracket.FILAMENT, psu_bracket.NOZZLE, EDGE_MARGIN),
}
ORIENT = {
    "psu_bracket": (lambda mesh: mesh, psu_bracket.PRINT_NOTE, "none expected"),
}


def main():
    printed = {p.id: p for p in spec.load_all().values() if p.category == "printed"}
    for stale in (*OUT.glob("*.3mf"), *OUT.glob("*.svg"), *(OUT / "gcode").glob("*.gcode"), *(OUT / "gcode").glob("manifest.json")):
        stale.unlink()
    summary, counts, audit = {}, Counter(), {}
    for job, (part_id, process_ref, filament_ref, nozzle, margin) in JOBS.items():
        source = read_binary_stl(printed[part_id].model_stl)
        orient, orientation, overhang_note = ORIENT[part_id]
        mesh = orient(source)
        meshes = {part_id: mesh}
        copies = printed[part_id].quantity
        placements = center_group([(part_id, 0, 0)], meshes, PRINTER.bed)
        (_, x, y), (w, d, h) = placements[0], mesh[2]
        assert x >= margin and x + w <= BED_W - margin + 0.01, (job, "bed X margin", x, w)
        assert y >= margin and y + d <= BED_D - margin + 0.01, (job, "bed Y margin", y, d)
        make_3mf(OUT / f"{job}.3mf", placements, meshes)
        make_svg(OUT / f"{job}.svg", placements, meshes, PRINTER.bed, EDGE_MARGIN, PALETTE, LABELS)
        counts[part_id] += copies
        audit[part_id] = {"orientation": orientation, "downward_overhang_projected_mm2": downward_overhang_area(mesh),
                          "overhang_note": overhang_note}
        summary[job] = {"process_profile": process_ref, "filament_profile": filament_ref,
                        "required_nozzle": nozzle, "supports_required": False,
                        "copies": copies, "items": {part_id: 1}, "count": 1, "highest_part_mm": h,
                        "occupied_bounds_mm": [x, y, x + w, y + d]}
    assert dict(counts) == {pid: p.quantity for pid, p in printed.items()}, (dict(counts), "printed parts and plates disagree")
    (OUT / "manifest.json").write_text(json.dumps({
        "printer": f"{PRINTER.name} Orca preset", "bed_mm": [BED_W, BED_D],
        "edge_margin_mm": EDGE_MARGIN,
        "parts_total": sum(counts.values()), "installation_released": False,
        "gcode_status": "run `make gcode BUILD=gpulab`; print each plate `copies` times",
        "jobs": summary}, indent=2) + "\n")
    (OUT / "orientation-audit.json").write_text(json.dumps({"parts": audit}, indent=2) + "\n")
    print(f"Wrote {len(summary)} plates / {sum(counts.values())} printed parts to {OUT}")


if __name__ == "__main__":
    main()
