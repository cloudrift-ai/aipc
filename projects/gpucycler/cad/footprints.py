"""Footprints the boards draw themselves, from the makers' drawings (KiCad's library has none that match).

Each returns a ``custom`` dict for netlist.Comp: pads relative to the footprint origin in the board frame (Y up),
courtyard box and silkscreen. Sources are in each part's part.toml.

- PCIe 8-pin (Molex 45586-0005) and 12V-2x6 (Molex 219116-0161) right-angle headers: drawn in Molex's frame, origin on
  the board edge at the connector's centre line, +Y into the board; place with the rotation that turns +Y inward.
- TI TPS25985 RQP0026A land pattern (SLVSGG3A p.68), origin at the package centre, pin 1 top-left, IN fingers up.
"""

from __future__ import annotations

from hwkit import spec


def lib_part(part_id: str):
    """A part's library spec, whether or not this build lists it: the product draft's parts aren't in parts/, since
    only the prototype is being built."""
    return spec.load_library()[part_id]


def pcie_header(part: str = "molex-455860005") -> dict:
    """A Molex Mini-Fit PCIe right-angle header (45586 8-pin, 45558 6-pin) from its spec's [pcb] table: row 1 (the
    +12 V circuits) nearer the mating face. The pegs sit 6.3 mm either side of the centre line (8-pin) or at the
    outer circuits' x (6-pin), per the spec's peg positions."""
    h = lib_part(part)
    xs = h.data["pcb"]["circuit_x"]
    n = len(xs)
    y1 = h.dim("tail_row_to_face")
    y2 = y1 + h.dim("row_pitch")
    d = h.dim("hole_diameter")
    pad = round(d + 1.1, 2)  # 2.9 mm: the 0.55 mm ring a hand iron and 2 oz copper need; 1.3 mm between pads at 4.2 mm
    pads = [{"num": c, "shape": "rect" if c == "1" else "circle", "at": [xs[c], y1 if int(c) <= n // 2 else y2], "size": [pad, pad],
             "drill": d} for c in xs]
    peg = h.dim("peg_hole_diameter")
    yp = h.dim("face_to_peg")
    px = max(abs(v) for v in xs.values())
    pads += [{"num": "", "type": "np_thru_hole", "shape": "circle", "at": [x, yp], "size": [peg, peg], "drill": peg} for x in (-px, px)]
    w = h.dim("body_width") / 2
    name = {8: "Molex_45586-0005_PCIe_2x4_RA", 6: "Molex_45558-0003_PCIe_2x3_RA"}[n]
    return {"name": name, "pads": pads, "courtyard": [-w - 0.25, 0.0, w + 0.25, y2 + pad / 2 + 0.25],
            "silk_lines": [[-w, 0.3, -w, h.dim("body_depth")], [w, 0.3, w, h.dim("body_depth")]]}


def pcie8() -> dict:
    return pcie_header("molex-455860005")


def pcie_pins(part: str = "molex-455860005") -> dict[str, str]:
    """Pad -> role: the +12 V pins and ground (the sense pins ride on the cable's ground)."""
    h = lib_part(part)
    return {c: ("12V" if int(c) in h.data["pcb"]["pins_12v"] else "GND") for c in h.data["pcb"]["circuit_x"]}


def pcie8_pins() -> dict[str, str]:
    return pcie_pins("molex-455860005")


TIE_SLOT = (1.4, 3.0)  # mm, X by Y: a 2.5 x 1.0 mm cable tie passes through on edge (docs/pcb.md: strain relief)
TIE_GAP = 2.6  # mm from the outer pads' edge to the slot's centre line: room for the pad's outward spoke past the slot's clearance
WIRE_DRILL, WIRE_PAD = 1.8, 3.2  # 16 AWG stranded conductor about 1.5 mm across: hole at least the wire plus 0.25, 0.7 ring
SIDE_DRILL, SIDE_PAD = 1.0, 1.8  # sideband wires (22-28 AWG)


SPLIT_GAP = 2.0  # mm: one more pad position between the last 12 V wire and the first ground wire (no 0.8 mm 12 V-to-ground gaps)


def pigtail(n_power: int, n_side: int = 0, split: int | None = None) -> dict:
    """Plated holes for a cut cable's wires: the 16 AWG power wires in two staggered rows at 2 mm (4 mm along a row),
    then any thin sideband wires at 2.54 mm on the lower row, with a cable-tie slot either side of the bundle
    between the pads and the board edge: the wires run off the edge over the slots and the tie holds them to the
    board, so flexing doesn't break them at the joint. Pads are numbered power first, then sideband."""
    def at(i):  # staggered rows; past the split every pad moves one position on, so the rows keep alternating
        k = i + (1 if split is not None and i >= split else 0)
        return [2.0 * k + (SPLIT_GAP - 2.0 if split is not None and i >= split else 0.0), 5.0 * (k % 2)]

    pads = [{"num": str(i + 1), "shape": "rect" if i == 0 else "circle", "at": at(i), "size": [WIRE_PAD, WIRE_PAD], "drill": WIRE_DRILL}
            for i in range(n_power)]
    x = max(p["at"][0] for p in pads) + WIRE_PAD / 2 + 0.6 + SIDE_PAD / 2
    pads += [{"num": str(n_power + j + 1), "shape": "circle", "at": [x + 2.54 * j, 0.0], "size": [SIDE_PAD, SIDE_PAD], "drill": SIDE_DRILL}
             for j in range(n_side)]
    xs = [p["at"][0] for p in pads]
    right_pad = SIDE_PAD if n_side else WIRE_PAD
    sx, sy = TIE_SLOT
    tie_y = -WIRE_PAD / 2 - sy / 2 + 0.1  # the slots' centre, just past the bottom row toward the edge
    tie_x = (min(xs) - WIRE_PAD / 2 - TIE_GAP, max(xs) + right_pad / 2 + TIE_GAP)
    pads += [{"num": "", "type": "np_thru_hole", "shape": "oval", "at": [tx, tie_y], "size": [sx, sy], "drill": [sx, sy]} for tx in tie_x]
    court = [tie_x[0] - sx / 2 - 0.25, tie_y - sy / 2 - 0.25, tie_x[1] + sx / 2 + 0.25, 5.0 + WIRE_PAD / 2 + 0.25]
    return {"name": f"pigtail_{n_power}" + (f"_{n_side}" if n_side else ""), "pads": pads, "courtyard": court}


def testpad(d: float = 1.5) -> dict:
    """A round surface test pad for a probe or a pogo pin (docs/pcb.md: test points); no part fitted."""
    return {"name": f"TestPad_{d:g}mm", "pads": [{"num": "1", "type": "smd", "shape": "circle", "at": [0.0, 0.0], "size": [d, d],
                                                  "paste": False}],
            "courtyard": [-d / 2 - 0.25, -d / 2 - 0.25, d / 2 + 0.25, d / 2 + 0.25]}


def hdr12v2x6() -> dict:
    """Molex 219116-0161 in its own frame: origin on the board edge at the centre line, +Y inward."""
    h = lib_part("molex-2191160161")
    e = h.dim("edge_to_datum")
    xs, sb = h.data["pcb"]["power_x"], h.data["pcb"]["sideband_x"]
    yp1, yp2 = e + h.dim("power_row_y"), e + h.dim("power_row_y") + h.dim("row_pitch")
    pp = round(h.dim("power_hole") + 0.6, 2)  # 1.62 mm: 0.3 mm ring (2 oz needs 0.254)
    pads = [{"num": p, "shape": "rect" if p == "1" else "circle", "at": [xs[p], yp1 if int(p) <= 6 else yp2], "size": [pp, pp],
             "drill": h.dim("power_hole")} for p in xs]
    pads += [{"num": s, "shape": "circle", "at": [sb[s], e + h.dim("sideband_row_y")], "size": [h.dim("sideband_pad")] * 2,
              "drill": h.dim("sideband_hole")} for s in sb]
    w = h.dim("body_width") / 2
    return {"name": "Molex_219116-0161_12V-2x6_RA", "pads": pads, "courtyard": [-w - 0.25, 0.0, w + 0.25, yp2 + pp / 2 + 0.25],
            "silk_lines": [[-w, 0.3, -w, h.dim("body_depth")], [w, 0.3, w, h.dim("body_depth")]]}


def hdr12v2x6_notch() -> list[tuple[float, float]]:
    """The board-edge notch the 12V-2x6 housing drops into: the outline's path from where it leaves the edge on the
    left to where it returns on the right, in the header's frame (edge at Y = 0, +Y inward), with the R1.50
    dog-bone reliefs at the inner corners (2191160001-SD sheet 1)."""
    import math

    h = lib_part("molex-2191160161")
    half = h.dim("notch_width") / 2
    depth = h.dim("edge_to_datum") + h.dim("notch_past_datum")
    r, xr, yr = h.dim("notch_relief_r"), h.dim("notch_relief_x"), h.dim("edge_to_datum")
    y_side = yr - math.sqrt(r * r - (half - xr) ** 2)  # where each relief circle meets the notch's side
    x_top = xr - math.sqrt(r * r - (depth - yr) ** 2)  # where it meets the notch's inner edge
    a0 = math.atan2(y_side - yr, -half + xr)  # left circle, from the side ...
    a1 = math.atan2(depth - yr, -x_top + xr)  # ... clockwise over its outer side to the inner edge
    if a1 < a0:
        a1 += 2 * math.pi
    left = [(-xr + r * math.cos(a0 - (a0 + 2 * math.pi - a1) * k / 16), yr + r * math.sin(a0 - (a0 + 2 * math.pi - a1) * k / 16))
            for k in range(17)]
    right = [(-x, y) for x, y in reversed(left)]
    return [(-half, 0.0), (-half, y_side), *left[1:-1], (-x_top, depth), (x_top, depth), *right[1:-1], (half, y_side), (half, 0.0)]


def rqp26() -> dict:
    """TPS25985 RQP0026A land pattern (SLVSGG3A p.68), centred, pin 1 top-left; corner pins are L-shaped (two rects)."""
    pads = []
    side = {1: 1.975, 2: 1.2, 3: 0.8, 4: 0.4, 5: 0.0, 6: -0.4, 7: -0.8, 8: -1.2}
    for p, y in side.items():
        if p == 1:
            continue
        pads.append({"num": str(p), "type": "smd", "shape": "roundrect", "rratio": 0.25, "at": [-2.35, y], "size": [0.70, 0.20]})
    right = {15: -1.2, 16: -0.8, 17: -0.4, 18: 0.0, 19: 0.4, 20: 0.8, 21: 1.2}
    for p, y in right.items():
        pads.append({"num": str(p), "type": "smd", "shape": "roundrect", "rratio": 0.25, "at": [2.35, y], "size": [0.70, 0.20]})
    # Corner pins: a 0.70 x 0.40 foot on the pin row and a 0.35 x 0.55 leg running outward on its inner side, one
    # custom-shape pad each (two same-numbered pads would be two pins to the router).
    for p, sx, sy in ((1, -1, 1), (9, -1, -1), (14, 1, -1), (22, 1, 1)):
        leg = sorted((0.0, -sx * 0.35)) + sorted((sy * 0.2, sy * 0.75))
        pads.append({"num": str(p), "type": "smd", "shape": "custom", "at": [2.35 * sx, 1.70 * sy], "size": [0.70, 0.40],
                     "extra": [[leg[0], leg[2], leg[1], leg[3]]]})
    for p, x in zip((10, 11, 12, 13), (-1.5825, -0.6775, 0.2275, 1.1325), strict=True):
        pads.append({"num": str(p), "type": "smd", "shape": "roundrect", "rratio": 0.1, "at": [x, -1.125], "size": [0.25, 2.65]})
    for p, x in zip((23, 24, 25, 26), (1.5825, 0.6775, -0.2275, -1.1325), strict=True):
        pads.append({"num": str(p), "type": "smd", "shape": "roundrect", "rratio": 0.1, "at": [x, 1.125], "size": [0.25, 2.65]})
    return {"name": "TI_RQP0026A_VQFN-HR-26_4.5x5mm", "pads": pads, "courtyard": [-2.95, -2.7, 2.95, 2.7],
            "fab_boxes": [[-2.25, -2.5, 2.25, 2.5]]}


def acs773_pff() -> dict:
    """Allegro ACS773 CB package, PFF leadform (ACS773-DS Rev 15 p.29 PCB layout reference view): three signal holes at
    1.91 mm and two slotted primary pads 21.4 mm away, centred 5.0 mm either side of the middle signal pin. The
    recommended perimeter via rings are left out: their 0.5 mm holes in 0.8 mm pads miss the fab's 2 oz annular ring.
    The primary pads join the lane's pour solid (they carry the lane current; docs/pcb.md allows it after a test joint).
    Frame: pin 1 at the origin, the primary row toward +Y."""
    h = spec.get("allegro-acs773lcb-050b-pff")
    p = h.dim("signal_pitch")
    # Oval pads 1.45 mm across the 1.91 mm pitch: the house 0.3 mm ring round a 0.85 mm hole (the 0.75 mm lead diagonal
    # still fits at the fab's -0.08 mm tolerance) and 0.46 mm of mask between pads, the most this pitch leaves. The
    # ground pin (2) joins its pours solidly: there is no room for spokes between its neighbours.
    pads = [{"num": str(i + 1), "shape": "rect" if i == 0 else "oval", "at": [i * p, 0.0], "size": [1.45, 2.4], "drill": 0.85,
             **({"zone_connect": "full"} if i == 1 else {})} for i in range(3)]
    y = h.dim("primary_row_offset")
    off = h.dim("primary_offset")
    for num, x in (("4", p + off), ("5", p - off)):
        pads.append({"num": num, "shape": "oval", "at": [x, y], "size": [9.0, 6.0], "drill": [6.0, 2.0], "zone_connect": "full"})
    bl, bw = h.dim("body_length"), h.dim("body_width")
    return {"name": "Allegro_CB_PFF_no_perimeter_vias", "pads": pads,
            "courtyard": [p - off - 4.75, -1.45, p + off + 4.75, y + 3.25],
            "fab_boxes": [[p - bw / 2, 3.0, p + bw / 2, 3.0 + bl]], "silk_boxes": [[p - bw / 2, 3.0, p + bw / 2, 3.0 + bl]]}


def to220_flat(drill: float) -> dict:
    """A TO-220 lying flat, tab down (Vishay SUP60061EL, document 63020 outline): leads 1-3 at 2.54 mm in oval pads
    with 0.5 mm of mask between them, the lead row 4.5 mm from the body (past the datasheet's 3.32-3.82 mm lead
    shoulder, where the leads may bend), the tab's M3 hole as a slot along the leads (the hole sits 11.85-12.89 mm from
    the body's lead edge), and an exposed drain pad under the tab for a soldered or clamped tab. Pin 1 at the origin,
    the body toward +Y."""
    f = spec.get("vishay-sup60061el")
    row = 4.5
    hole_from_edge = (11.85, 12.89)  # datasheet min and max
    hy = row + sum(hole_from_edge) / 2
    slot = (f.dim("tab_hole_diameter") + 0.06, f.dim("tab_hole_diameter") + 0.06 + (hole_from_edge[1] - hole_from_edge[0]))
    pads = [{"num": str(i + 1), "shape": "rect" if i == 0 else "oval", "at": [2.54 * i, 0.0], "size": [2.04, 3.2], "drill": drill}
            for i in range(3)]
    pads.append({"num": "", "type": "np_thru_hole", "shape": "oval", "at": [2.54, hy], "size": list(slot), "drill": list(slot)})
    w = f.dim("body_width") / 2
    tab_top = hy - slot[1] / 2 - 0.6  # the drain pad stops short of the slot
    pads.append({"num": "2", "type": "smd", "shape": "rect", "at": [2.54, (row + 1.0 + tab_top) / 2], "size": [2 * w - 1.0, tab_top - row - 1.0],
                 "paste": False})
    return {"name": "TO-220_Flat_Slotted", "pads": pads,
            "courtyard": [2.54 - w - 0.25, -1.85, 2.54 + w + 0.25, row + f.dim("body_length") + 0.25],
            "silk_lines": [[2.54 - w, row, 2.54 - w, row + f.dim("body_length")], [2.54 + w, row, 2.54 + w, row + f.dim("body_length")]],
            "row_to_body": row}
