"""GPU power cycler: the prototype's placement, netlist, design checks, 3D model and reports, and the product draft's.

Run with ``hwkit cad`` (``make cad BUILD=gpucycler``). Writes:

- models/proto-pcb-input.json: the prototype's components, footprints, positions, pad nets, pours, keep-outs and
  power paths, which pcb/proto/make_pcb.py builds in KiCad (``hwkit pcb``);
- models/product-pcb-input.json: the same for the product draft (not built for now; its parts come from the
  library, not this build's parts/);
- models/gpucycler-assembly.step: the prototype with its connectors and tall parts;
- models/gpucycler-report.json: the electrical design checks (cad/design.py), with their inputs.

The prototype's checks: its P-FET gate drive, soft start and heat, fuse derating and I2t, Hall range, discharge
transistor, OFF chain, dead-man release and hold sense, and each lane pad's thermal spokes. The draft's: every eFuse
lane's breaker, fast trip and blanking against the PCIe CEM excursion limits, the soft start's SOA, the EN levels,
the dead-man release, the ADC ranges and the logic regulator's heat.
"""

from __future__ import annotations

import json
import math

import cadquery as cq

import design
import proto
from hwkit import paths, spec

try:
    import product
except ImportError:  # the product board's generator is written after the prototype's
    product = None
from hwkit.registry import classify_assembly

OUT = paths.MODELS
OUT.mkdir(parents=True, exist_ok=True)

# --- Boards -----------------------------------------------------------------------------------------------------
proto_board, proto_lanes = proto.build()
proto_checks = design.check_proto(proto_board, proto_lanes)
proto_board.write_input(OUT / "proto-pcb-input.json", "projects/gpucycler/cad/boards.py (proto.py)", proto.pcb_extra(proto_board, proto_lanes))

if product:
    prod_board, prod_info = product.build()
    prod_checks = design.check_product(prod_board, prod_info)
    prod_board.write_input(OUT / "product-pcb-input.json", "projects/gpucycler/cad/boards.py (product.py)",
                           product.pcb_extra(prod_board, prod_info))

# --- Quantities: each part placed on the prototype must match the build's parts/<id>.toml, so the parts list and
# the board can't drift apart. The product draft isn't being built: its parts come from the library, not parts/.
placed: dict[str, int] = {}
for c in proto_board.comps:
    placed[c.part] = placed.get(c.part, 0) + 1
build_parts = spec.load_all()
wrong = {pid: (n, build_parts[pid].data.get("quantity")) for pid, n in placed.items()
         if pid in build_parts and build_parts[pid].data.get("quantity") != n}
assert not wrong, ("parts/<id>.toml quantity differs from the boards (placed, listed)", wrong)

# --- 3D assembly: the prototype with its connectors and tall parts (the product draft isn't built) ----------------
assembly = cq.Assembly(name="gpucycler")
shapes = proto.model(proto_board, origin=(0.0, 0.0))
for shape, name, color in shapes:
    assembly.add(shape, name=name, color=color)
assembly.save(str(paths.ASSEMBLY_STEP))
bom = classify_assembly(assembly)
assert not bom["errors"], bom["errors"]

report = {
    "status": "design; nothing bought or built. Every value from a part spec carries that spec's evidence; the GPU-side "
              "figures (input capacitance, transients) are allowances until the prototype measures them.",
    "prototype": proto_checks,
    "product": prod_checks if product else None,
}
(OUT / "gpucycler-report.json").write_text(json.dumps(report, indent=2) + "\n")
print(f"cad: prototype {proto.L:g} x {proto.W:g} mm, {len(proto_board.comps)} parts" + (
    f"; product {product.L:g} x {product.W:g} mm, {len(prod_board.comps)} footprints, "
    f"{sum(1 for c in prod_board.comps if c.part.startswith('ti-tps2598'))} eFuse sites" if product else ""))
del math
