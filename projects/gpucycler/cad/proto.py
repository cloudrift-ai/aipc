"""The home prototype board: one channel (an 8-pin GPU lead and a riser feed), through-hole, two layers, 2 oz.

Each lane: 8-pin PCIe input header -> ATO fuse -> P-channel MOSFET high-side switch (gate pulled to ground: on
whenever its lead is live) -> Hall current sensor -> output pigtail pads. A 2N3906 per lane pulls the gate up to the
source (off) only while that lane's 2N3904 conducts, and both 2N3904s are driven from one dead-man pump that the
controller must keep toggling. A 2N3904 per lane switches a 220 ohm discharge load across the output. The
controller is a BlackPill (STM32F411) module on two sockets; the probe header reads the riser's slot 3.3 V and can
hold PERST# low.

Copper: each lane's +12 V runs in pours on the top layer (input, fused, switched, output); the bottom layer is the
ground pour, with tracks kept out of it under the lanes so the return current runs straight under its lane.

Coordinates: mm on the board, front-left corner at (0, 0), X right, Y toward the input edge (the headers' side).
KiCad orientation = counter-clockwise rotation in this frame (netlist.rot).
"""

from __future__ import annotations

from hwkit import spec

import footprints
from netlist import Board, Comp, Zone, rect, rot

L, W = 136.0, 120.0  # board outline
OZ = {"F.Cu": 2.0, "B.Cu": 2.0}
HDR = spec.get("molex-455860005")
FUSEHOLDER = spec.get("keystone-3557-2")
HALL = spec.get("allegro-acs773lcb-050b-pff")
PILL = spec.get("weact-blackpill-f411")
FET = spec.get("vishay-sup60061el")

# KiCad 10 library footprints; the PCB script asserts every pad the copper depends on lands where `expect_pads` says.
FP_HDR = "custom:Molex_45586-0005_PCIe_2x4_RA"  # drawn from Molex 455860000-SD (footprints.pcie8)
FP_FET = "custom:TO-220_Flat_Slotted"  # footprints.to220_flat
FP_HALL = "custom:Allegro_CB_PFF_no_perimeter_vias"  # footprints.acs773_pff
FP_TO92 = "Package_TO_SOT_THT:TO-92_Inline_Wide"
FP_R = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
FP_RPWR = "Resistor_THT:R_Axial_DIN0617_L17.0mm_D6.0mm_P25.40mm_Horizontal"
FP_C = "Capacitor_THT:C_Rect_L4.0mm_W2.5mm_P2.50mm"
FP_D = "Diode_THT:D_DO-35_SOD27_P10.16mm_Horizontal"
FP_DIP = "Button_Switch_THT:SW_DIP_SPSTx02_Slide_9.78x7.26mm_W7.62mm_P2.54mm"
FP_SOCK = "Connector_PinSocket_2.54mm:PinSocket_1x20_P2.54mm_Vertical"
FP_KK = "custom:KK254_RightAngle_1x03"

R1M, R100K, R10K, R1K = "yageo-cfr-25jb-52-1m", "yageo-cfr-25jb-52-100k", "yageo-cfr-25jb-52-10k", "yageo-cfr-25jb-52-1k"
C100N, C1U = "tdk-fg18x7r1h104k", "tdk-fg18x7r1e105k"
NPN, PNP = "onsemi-2n3904", "onsemi-2n3906"

# BlackPill pins used (row P1 from the USB end, weact-blackpill-f411 part.toml): ADC on PA1-PA5, control on PB.
PILL_P1 = [None, "GND", "+3V3", "PUMP", None, "PERST_DRV", "DIS", None, "HOLD_SNS", "SLOT_ADC", "V_R", "V_G", "I_R", "I_G",
           None, None, None, None, None, None]
PILL_P2 = [None] * 17 + [None, "GND", "+3V3"]
PILL_PINS = {"PUMP": "PB10", "HOLD_SNS": "PA6", "PERST_DRV": "PB1", "DIS": "PB0", "SLOT_ADC": "PA5", "V_R": "PA4", "V_G": "PA3",
             "I_R": "PA2", "I_G": "PA1"}


def place(b: Board, ref, part, fp, x, y, r, pads, value="", height=2.0, **meta) -> Comp:
    if fp == FP_TO92 and "ref_at" not in meta:  # TO-92: the label left of the body, clear of the parts above and below
        meta["ref_at"] = [x - 2.6, y]
        meta["ref_rot"] = 90.0
    if fp == FP_FET:  # TO-220 lying flat: the label right of the leads
        meta["ref_at"] = [x + 3.2, y]
    return b.add(Comp(ref, part, fp, x, y, r, pads, value=value, height=height, meta=meta))


def pigtail(ref: str, x: float, y: float, nets: list[str], label: str) -> Comp:
    """A cut cable's 16 AWG wires in plated holes, with cable-tie slots and a wider gap between the 12 V and ground
    wires (footprints.pigtail)."""
    custom = footprints.pigtail(len(nets), split=sum(1 for n in nets if n != "GND"))
    custom["name"] = label
    return Comp(ref, "pcie-pigtail", f"custom:{label}", x, y, 0.0, {str(i + 1): n for i, n in enumerate(nets)}, value=label, height=3.0,
                custom=custom, edge_exempt=True)


def fuseholder(ref: str, x: float, y: float, net_in: str, net_out: str) -> Comp:
    """Keystone 3557-2: four pins on a 13.5 x 3.4 mm rectangle, long axis along Y (input clip toward the header)."""
    # Keystone's 1.6 mm hole is narrower than the 1.57 mm pin after the fab's -0.08 mm tolerance: the pin's width
    # plus 0.25 mm at the tolerance limit instead (docs/pcb.md, hole size from the lead).
    d = round(max(FUSEHOLDER.dim("pcb_hole_diameter"), FUSEHOLDER.dim("pin_width") + 0.25 + 0.08), 2)
    a, b = FUSEHOLDER.dim("pin_spacing_cross") / 2, FUSEHOLDER.dim("pin_spacing_long") / 2
    size = d + 2 * 0.6
    pads = [{"num": "1", "at": [-a, b], "size": [size, size], "drill": d, "shape": "rect"},
            {"num": "1", "at": [a, b], "size": [size, size], "drill": d},
            {"num": "2", "at": [-a, -b], "size": [size, size], "drill": d}, {"num": "2", "at": [a, -b], "size": [size, size], "drill": d}]
    bw, bl = FUSEHOLDER.dim("body_width") / 2, FUSEHOLDER.dim("body_length") / 2
    return Comp(ref, FUSEHOLDER.id, "custom:Keystone_3557-2", x, y, 0.0, {"1": net_in, "2": net_out}, value="3557-2",
                height=FUSEHOLDER.dim("installed_height"),
                custom={"name": "Keystone_3557-2", "pads": pads, "courtyard": [-bw - 0.25, -bl - 0.25, bw + 0.25, bl + 0.25],
                        "silk_boxes": [[-bw - 0.1, -bl - 0.1, bw + 0.1, bl + 0.1]]})


def kk3(ref: str, x: float, y: float, nets: list[str]) -> Comp:
    """Molex 22-05-7038 right-angle KK header, 3 circuits, mating face toward -Y (the board's output edge)."""
    kk = spec.get("molex-22-05-7038")
    p = kk.dim("pitch")
    pads = [{"num": str(i + 1), "shape": "rect" if i == 0 else "circle", "at": [i * p, 0.0], "size": [1.9, 1.9],
             "drill": kk.dim("pcb_hole_diameter")} for i in range(3)]
    front = kk.dim("tail_row_to_face")
    court = [-p / 2 - 1.0, -front - 0.25, 2.5 * p + 1.0, 2.0]
    return Comp(ref, kk.id, FP_KK, x, y, 0.0, dict(zip(("1", "2", "3"), nets, strict=True)), value="KK 3", height=6.0,
                custom={"name": "KK254_RightAngle_1x03", "pads": pads, "courtyard": court}, edge_exempt=True)


def testpoint(ref: str, x: float, y: float, net: str) -> Comp:
    """A bare plated hole for a scope ground spring, a probe hook or a soldered wire loop (docs/pcb.md: test points)."""
    pads = [{"num": "1", "shape": "circle", "at": [0.0, 0.0], "size": [2.2, 2.2], "drill": 1.0}]
    return Comp(ref, "testpoint-hole", "custom:TestPoint_Hole_1.0mm", x, y, 0.0, {"1": net}, value=net, height=0.0,
                custom={"name": "TestPoint_Hole_1.0mm", "pads": pads, "courtyard": [-1.35, -1.35, 1.35, 1.35]})


SPOKE = 1.5  # mm: the +12 V pours' thermal spokes, four per pad (design.check_proto checks them against each pin's current)


def zone(b: Board, net: str, x0, y0, x1, y1, name=""):
    """A +12 V pour rectangle on the top layer; through-hole pads join it by four spokes (hand soldering, docs/pcb.md)."""
    b.zones.append(Zone(net, ["F.Cu"], rect(x0, y0, x1, y1), priority=2, clearance=0.4, name=name or net, solid=False, spoke=SPOKE))


def build():
    b = Board("gpucycler-proto", L, W, layers=2, copper_oz=OZ)
    b.power_nets = b.power_nets_all = {f"{t}_{n}" for t in ("G", "R") for n in ("IN", "FUSED", "SW", "OUT")}
    b.mount_holes = [(4.0, 4.0), (L - 4.0, 4.0), (4.0, W - 4.0), (L - 4.0, W - 4.0)]
    b.mount_keepout = 5.0  # an M3 washer (r 3.5) clear of the 12 V pours by 1.5 mm
    hdr_y = W - HDR.dim("tail_row_to_face")  # the +12 V tail row; the header's mating face sits on the board's top edge
    row2 = HDR.dim("row_pitch")
    fpl = FUSEHOLDER.dim("pin_spacing_long")
    lanes = []
    ri, ci, qi = 10, 1, 3
    for k, (tag, x0, fuse) in enumerate((("G", 13.0, "littelfuse-0287020"), ("R", 60.0, "littelfuse-0287010"))):
        n = k + 1
        inn, fused, sw, out, gate, pb, nc = (f"{tag}_IN", f"{tag}_FUSED", f"{tag}_SW", f"{tag}_OUT", f"{tag}_GATE", f"{tag}_PB",
                                             f"{tag}_NC")
        hdr_pads = {p: (inn if r == "12V" else "GND") for p, r in footprints.pcie8_pins().items()}
        hx = x0 + 1.5 * HDR.dim("pitch")  # the header's centre line (Molex's frame turned 180: circuit 1 at x0)
        b.add(Comp(f"J{n}", HDR.id, FP_HDR, hx, W, 180.0, hdr_pads, value="8-pin in", height=HDR.dim("body_height"),
                   custom=footprints.pcie8(), edge_exempt=True, meta={"expect_pads": {"1": [x0, hdr_y], "8": [x0 + 12.6, hdr_y - row2]}}))
        # Column down the lane: fuse, P-FET (lying flat, tab down), Hall sensor (primary slots), pigtail holes.
        fb = hdr_y - row2 - 9.5 - fpl  # the fused clip's pins
        fy = fb + fpl / 2
        b.add(fuseholder(f"F{n}", hx, fy, inn, fused))
        b.notes[f"F{n}"] = fuse
        qy = fb - 8.0  # P-FET lead row; rot 180: source, drain, gate from left to right, body below
        qs = hx - 1.0
        b.add(Comp(f"Q{n}", FET.id, FP_FET, qs + 5.08, qy, 180.0, {"1": gate, "2": sw, "3": fused}, value="SUP60061EL", height=6.0,
                   custom=footprints.to220_flat(MIN_DRILL[FET.id]),
                   meta={"ref_at": [qs + 8.3, qy], "solid_pads": ["2", "3"]}))  # whole lane current: solid (docs/pcb.md: test joint first)
        body_bottom = qy - 4.5 - FET.dim("body_length") - 1.0
        ux = qs  # Hall: rot 90, primary slots under the lane, signal pins 21.4 mm to the right
        uy = body_bottom - 3.5 - 4.5 - 6.91
        b.add(Comp(f"U{n}", HALL.id, FP_HALL, ux + HALL.dim("primary_row_offset"), uy, 90.0,
                   {"1": "+3V3", "2": "GND", "3": f"I_{tag}", "4": sw, "5": out}, value="ACS773", height=HALL.dim("body_thickness"),
                   custom=footprints.acs773_pff()))
        p4, p5 = (ux, uy + 6.91), (ux, uy - 3.09)  # IP+ and IP- slot centres (KiCad Allegro_CB_PFF turned 90)
        nets = [out] * 3 + ["GND"] * (5 if tag == "G" else 3)
        px = ux - 4.0
        b.add(pigtail(f"P{n}", px, 6.0, nets, f"pigtail_{len(nets)}"))
        # +12 V pours (top layer).
        # The input pour fills the whole header area on top: the ground row's pads are islands in it and join the bottom
        # pour only, so the 12 V crosses the ground row between and beside its pads.
        xl = x0 - (9.5 if tag == "G" else 8.0)  # the lane's pours reach this far left where the board has room
        zone(b, inn, xl, fy + fpl / 2 - 2.5, x0 + 3 * HDR.dim("pitch") + 4.0, W - 0.5)
        zone(b, inn, x0 + 3 * HDR.dim("pitch") + 3.0, fb + 19.6, x0 + 3 * HDR.dim("pitch") + 10.0, W - 0.5)  # above the gate drive
        zone(b, fused, xl, fb - 2.5, hx + 3.5, fb + 2.5)
        zone(b, fused, xl, qy - 1.5, qs + 1.27, fb - 2.0)  # down to the source pin (clear of the clip pads: one pour each)
        zone(b, sw, qs + 1.6, qy - 3.0, qs + 3.81, qy + 1.6)  # the drain pin, down into the pour under the tab
        # Under the whole tab (the drain) and 1 mm past the body's widest outline, down to the IP+ slot.
        zone(b, sw, xl, p4[1] - 5.0, qs + 2.54 + FET.dim("body_width") / 2 + 1.0, qy - 1.6)
        zone(b, out, x0 - 4.0 if tag == "R" else xl, 1.0, ux + 3.4, p5[1] + 4.7)  # IP- slot down to the pigtail's 12 V holes
        # Gate drive, right of the lane: the PNP's emitter and R_BE in a tab of the fused pour.
        cx = hx + 9.0
        place(b, f"Q{qi}", PNP, FP_TO92, cx, fb + 1.2, 0.0, {"1": fused, "2": pb, "3": gate}, "2N3906", 5.0)
        qi += 1
        place(b, f"R{ri}", R100K, FP_R, cx, fb - 3.5, 0.0, {"1": fused, "2": pb}, "100k", ref_at=[cx + 12.7, fb - 3.5])  # R_BE
        zone(b, fused, hx + 3.5, fb - 5.2, cx + 1.4, fb + 3.4)
        ri += 1
        place(b, f"R{ri}", R100K, FP_R, cx + 2.0, fb + 6.6, 0.0, {"1": pb, "2": nc}, "100k", ref_at=[cx + 14.7, fb + 6.6])  # R_B
        ri += 1
        place(b, f"Q{qi}", NPN, FP_TO92, cx + 2.0, fb + 11.3, 0.0, {"1": "GND", "2": f"{tag}_NB", "3": nc}, "2N3904", 5.0)
        qi += 1
        place(b, f"R{ri}", R100K, FP_R, cx + 2.0, fb + 16.7, 0.0, {"1": "PUMP_HOLD", "2": f"{tag}_NB"}, "100k", ref_at=[cx + 14.7, fb + 16.7])  # NPN base
        ri += 1
        place(b, f"R{ri}", R100K, FP_R, cx + 0.5, qy - 2.0, 0.0, {"1": gate, "2": "GND"}, "100k")  # R_G: the lane is on by default
        ri += 1
        place(b, f"C{ci}", C100N, FP_C, qs + 11.0, qy - 9.0, 0.0, {"1": sw, "2": gate}, "100n", 5.5)  # soft start, drain to gate
        zone(b, sw, hx + 5.0, qy - 10.6, qs + 12.2, qy - 7.4)
        ci += 1
        # Output: discharge load and voltage divider, their output pads in tabs of the output pour.
        place(b, f"R{ri}", "vishay-pr03-220r", FP_RPWR, ux + 5.0, 17.5, 0.0, {"1": out, "2": f"{tag}_DIS"}, "220R 3W", 6.0)
        ri += 1
        place(b, f"Q{qi}", NPN, FP_TO92, ux + 28.7, 10.5, 0.0, {"1": "GND", "2": f"{tag}_DB", "3": f"{tag}_DIS"}, "2N3904", 5.0)
        qi += 1
        place(b, f"R{ri}", R1K, FP_R, ux + 22.7, 4.5, 0.0, {"1": f"{tag}_DB", "2": "DIS"}, "1k")
        ri += 1
        place(b, f"R{ri}", R100K, FP_R, ux + 5.0, 23.5, 0.0, {"1": out, "2": f"V_{tag}"}, "100k")  # output voltage: 100k / 10k
        ri += 1
        place(b, f"R{ri}", R10K, FP_R, ux + 22.0, 23.5, 0.0, {"1": f"V_{tag}", "2": "GND"}, "10k")
        ri += 1
        zone(b, out, ux + 2.0, 15.5, ux + 7.0, 27.5)
        place(b, f"C{ci}", C100N, FP_C, ux + 26.0, uy - 0.6, 90.0, {"1": "+3V3", "2": "GND"}, "100n", 5.5,
              ref_at=[ux + 28.6, uy + 0.65])  # Hall bypass, 4.6 mm from its supply pin
        ci += 1
        b.add(testpoint(f"TP{n}", ux + 19.5, 9.5, "GND"))  # scope ground beside the lane's output pads and Hall pins
        lanes.append({"tag": tag, "n": n, "x0": x0, "hx": hx, "fy": fy, "fb": fb, "qy": qy, "qs": qs, "ux": ux, "uy": uy,
                      "nets": (inn, fused, sw, out, gate, pb, nc)})

    # The module, the dead-man pump and the lock switch.
    pitch = PILL.dim("pitch")
    mx, my = 106.0, W - 10.0  # BlackPill row P1, pin 1 (USB end toward the input edge)
    # WeAct's footprint, top view, USB end up: the column starting 5V, GND, 3V3, PB10 ... is on the right.
    place(b, "J3", "sullins-pptc201lfbn-rc", FP_SOCK, mx + 6 * pitch, my, 0.0, {str(i + 1): net for i, net in enumerate(PILL_P1)},
          "BlackPill P1", 8.5)
    place(b, "J4", "sullins-pptc201lfbn-rc", FP_SOCK, mx, my, 0.0, {str(i + 1): net for i, net in enumerate(PILL_P2)}, "BlackPill P2", 8.5)
    # Lock: switch 1 shorts the dead-man's hold node to ground, so no firmware can turn a lane off while it is closed.
    place(b, "SW1", "grayhill-78b02st", FP_DIP, 90.0, 108.0, 0.0, {"1": "PUMP_HOLD", "4": "GND", "2": None, "3": None}, "LOCK", 7.5)
    place(b, f"C{ci}", C100N, FP_C, 97.0, 97.0, 0.0, {"1": "PUMP_R", "2": "PUMP_AC"}, "100n", 5.5)
    place(b, f"R{ri}", R1K, FP_R, 89.0, 78.5, 0.0, {"1": "PUMP", "2": "PUMP_R"}, "1k")  # limits the GPIO's edge current into the pump
    ri += 1
    place(b, f"R{ri}", R1M, FP_R, 89.5, 70.5, 0.0, {"1": "HOLD_SNS", "2": "PUMP_HOLD"}, "1M")  # reads the hold; too weak to charge it
    ri += 1
    ci += 1
    place(b, "D1", "vishay-bat85s", FP_D, 91.0, 92.0, 0.0, {"1": "PUMP_AC", "2": "GND"}, "BAT85S")  # clamp: cathode (pad 1) on the AC node
    place(b, "D2", "vishay-bat85s", FP_D, 91.0, 87.5, 0.0, {"1": "PUMP_HOLD", "2": "PUMP_AC"}, "BAT85S")
    place(b, f"C{ci}", C1U, FP_C, 97.0, 82.5, 0.0, {"1": "PUMP_HOLD", "2": "GND"}, "1u", 5.5)
    ci += 1
    # The probe header: ground, the riser's slot 3.3 V (to PA5 through 1k) and the PERST# hold (a 2N3904 to ground).
    place(b, f"Q{qi}", NPN, FP_TO92, 106.0, 18.0, 0.0, {"1": "GND", "2": "PERST_B", "3": "PERST_HOLD"}, "2N3904", 5.0)
    qi += 1
    place(b, f"R{ri}", R1K, FP_R, 104.0, 25.0, 0.0, {"1": "PERST_B", "2": "PERST_DRV"}, "1k")
    ri += 1
    place(b, f"R{ri}", R10K, FP_R, 104.0, 30.5, 0.0, {"1": "SLOT_3V3", "2": "SLOT_ADC"}, "10k")  # under 0.3 mA into an unpowered pin
    ri += 1
    place(b, f"R{ri}", R100K, FP_R, 104.0, 36.0, 0.0, {"1": "PERST_B", "2": "GND"}, "100k")  # PERST# hold off while PB1 floats
    ri += 1
    place(b, f"R{ri}", R100K, FP_R, 104.0, 41.5, 0.0, {"1": "DIS", "2": "GND"}, "100k")  # discharge off while PB0 floats
    ri += 1
    b.add(testpoint("TP3", 100.6, 74.5, "PUMP_HOLD"))
    b.add(kk3("J5", 112.0, 6.0, ["GND", "SLOT_3V3", "PERST_HOLD"]))
    # Signal parts with a lead on a +12 V pour (milliamps): 0.5 mm spokes, which suit their small pads.
    for c in b.comps:
        if c.part in (R1M, R100K, R10K, R1K, C100N, C1U, PNP, NPN, "vishay-pr03-220r") and set(c.pads.values()) & b.power_nets_all:
            c.meta["spoke_width"] = 0.5
    # The fuse clips' two pins sit 3.4 mm apart, too close for a spoke between them: three wider spokes each.
    for n in (1, 2):
        b.get(f"F{n}").meta["spoke_width"] = FUSE_SPOKE
    # Holes from each lead (docs/pcb.md: largest lead plus 0.25 mm; the maker's own recommendation wins).
    for c in b.comps:
        if c.part in MIN_DRILL:
            c.meta["min_drill"] = MIN_DRILL[c.part]
        if c.part in EXACT_HOLE:
            c.meta["hole"] = EXACT_HOLE[c.part]
    return b, lanes


def _diag(w: float, t: float) -> float:
    return round((w * w + t * t) ** 0.5 + 0.25, 2)


MIN_DRILL = {
    "vishay-sup60061el": _diag(FET.dim("lead_width"), FET.dim("lead_thickness")),
    "onsemi-2n3904": _diag(spec.dim("onsemi-2n3904", "lead_width"), spec.dim("onsemi-2n3904", "lead_thickness")),
    "onsemi-2n3906": _diag(spec.dim("onsemi-2n3906", "lead_width"), spec.dim("onsemi-2n3906", "lead_thickness")),
    "vishay-pr03-220r": round(spec.dim("vishay-pr03-220r", "lead_diameter") + 0.25, 2),
    "vishay-bat85s": round(spec.dim("vishay-bat85s", "lead_diameter") + 0.25, 2),
    "tdk-fg18x7r1h104k": round(spec.dim("tdk-fg18x7r1h104k", "lead_diameter") + 0.25, 2),
    "tdk-fg18x7r1e105k": round(spec.dim("tdk-fg18x7r1e105k", "lead_diameter") + 0.25, 2),
    "grayhill-78b02st": _diag(spec.dim("grayhill-78b02st", "pin_width"), spec.dim("grayhill-78b02st", "pin_thickness")),
    "yageo-cfr-25jb-52-100k": round(spec.dim("yageo-cfr-25jb-52-100k", "lead_diameter") + 0.25, 2),
    "yageo-cfr-25jb-52-10k": round(spec.dim("yageo-cfr-25jb-52-10k", "lead_diameter") + 0.25, 2),
    "yageo-cfr-25jb-52-1k": round(spec.dim("yageo-cfr-25jb-52-1k", "lead_diameter") + 0.25, 2),
    "yageo-cfr-25jb-52-1m": round(spec.dim("yageo-cfr-25jb-52-1m", "lead_diameter") + 0.25, 2),
}
EXACT_HOLE = {"sullins-pptc201lfbn-rc": spec.dim("sullins-pptc201lfbn-rc", "pcb_hole_diameter")}


# Continuous current per lane for the copper checks: the 8-pin lead's 150 W, the riser's 75 W slot power plus its
# own 3.3 V converter (PCIe CEM; cpayne-cp0231 part.toml).
LANE_AMPS = {"G": 12.5, "R": 6.5}


TAB_NUT_R = 4.0  # mm: an M3 nut and washer (7 mm across) under the P-FET's tab hole, plus margin
DATE = "2026-12"
REVISION = "A"


def tab_hole(b: Board, n: int) -> tuple[float, float]:
    """The TO-220 tab's mounting hole (KiCad TO-220-3_Horizontal_TabDown: 2.54, -16.66 from pin 1, turned 180)."""
    q = b.get(f"Q{n}")
    return q.x - 2.54, q.y - 16.66


def silkscreen(b: Board, lanes: list[dict]) -> list[dict]:
    """What a person builds and wires the board from (docs/pcb.md: silkscreen a person can build from): each custom
    footprint's reference, every connector's pinout by net and wire colour, the fuse ratings, the lock switch's
    positions, the module's direction, the probe points on the solder side and the board's name and revision."""
    t = []

    def add(text, x, y, rot=0.0, side="top"):
        t.append({"text": text, "xy": [round(x, 3), round(y, 3)], "rot": rot, "side": side})

    pad_hdr = 2.9
    for ln in lanes:
        n, tag, hx, x0 = ln["n"], ln["tag"], ln["hx"], ln["x0"]
        row2 = W - HDR.dim("tail_row_to_face") - HDR.dim("row_pitch")
        name = {"G": "GPU", "R": "RISER"}[tag]
        add(f"J{n} {name} 8-PIN IN", hx, row2 - pad_hdr / 2 - 0.95)
        add("1-3 12V  4-8 GND", hx, row2 - pad_hdr / 2 - 2.65)
        add("1", x0 - 2.6, row2 + HDR.dim("row_pitch") / 2)
        fuse = spec.get(b.notes[f"F{n}"])
        add(f"F{n} {fuse.dim('rating'):g}A ATO", hx - FUSEHOLDER.dim("body_width") / 2 - 2.3, ln["fy"], rot=90.0)
        u = b.get(f"U{n}")
        add(f"U{n}", u.x, u.y - 2.1)
        p = b.get(f"P{n}")
        at = {q["num"]: q["at"][0] for q in p.custom["pads"] if q.get("num")}
        x12 = [p.x + at[k] for k, v in p.pads.items() if v == ln["nets"][3]]
        xg = [p.x + at[k] for k, v in p.pads.items() if v == "GND"]
        for label, xs in (("12V", x12), ("GND", xg)):  # under the bottom row and over the top row
            add(label, (min(xs) + max(xs)) / 2, 2.6)
        add(f"P{n} {name} OUT", (min(x12) + max(xg)) / 2 - 6.0, 13.7)
        add("12V YEL | GND BLK", (min(x12) + max(xg)) / 2, 13.7, side="bottom")
        tp = b.get(f"TP{n}")
        add(f"TP{n} GND", tp.x, tp.y + 2.3)
        add("GATE", b.get(f"Q{n}").x, ln["qy"] - 2.6, side="bottom")
    sw = b.get("SW1")
    add("1 ON: LOCKED ON", sw.x + 1.5, sw.y + 5.6)
    add("1 OFF: HOST CAN CUT", sw.x + 1.5, sw.y + 7.4)
    tp = b.get("TP3")
    add("HOLD", tp.x, tp.y - 2.3)
    j3, j4 = b.get("J3"), b.get("J4")
    mid = (j3.x + j4.x) / 2
    add("USB \u2191", mid, j3.y + 2.6)
    add("BLACKPILL F411", mid, j3.y - 20.0, rot=90.0)
    names = {"GND": "GND", "+3V3": "3V3", "PUMP": "PUMP", "HOLD_SNS": "HOLD", "PERST_DRV": "PERST", "DIS": "DIS", "SLOT_ADC": "SLOT",
             "V_R": "V_R", "V_G": "V_G", "I_R": "I_R", "I_G": "I_G"}
    pitch = PILL.dim("pitch")
    # Solder-side names beside each used socket pin, between the two sockets.
    for sock, row, sgn in ((j3, PILL_P1, -1), (j4, PILL_P2, 1)):
        for i, net in enumerate(row):
            if net:
                label = names[net]
                add(label, sock.x + sgn * (1.25 + 0.5 * 0.95 * len(label)), sock.y - i * pitch, side="bottom")
    j5 = b.get("J5")
    for i, label in enumerate(("GND", "SLOT 3V3", "PERST#")):
        add(label, j5.x + i * 2.54, j5.y + 2.8 + 0.5 * 0.95 * len(label), rot=90.0)
    add("J5 PROBE", j5.x + 10.0, j5.y + 1.0, rot=90.0)
    add(f"gpucycler-proto rev {REVISION}  {DATE}", 120.0, 49.0)
    add("2 layers  2 oz Cu  1.6 mm", 120.0, 47.2)
    return t


def pcb_extra(b: Board, lanes: list[dict]) -> dict:
    """What the PCB script needs beyond the netlist: rules, the ground pours, keep-outs and the power paths."""
    e = 0.5
    full = rect(e, e, L - e, W - e)
    zones = [{"net": "GND", "layers": ["B.Cu"], "outline": full, "priority": 0, "clearance": 0.4, "name": "GND B.Cu", "solid": False,
              "spoke": GND_SPOKE}]
    hy = W - HDR.dim("tail_row_to_face") - HDR.dim("row_pitch") - 6.0  # below the headers' areas
    xs = [e] + [v for ln in lanes for v in (ln["x0"] - (9.5 if ln["tag"] == "G" else 8.0), ln["x0"] + 3 * HDR.dim("pitch") + 10.0)] + [L - e]
    tops = [rect(e, e, L - e, hy)] + [rect(xs[i], hy, xs[i + 1], W - e) for i in range(0, len(xs) - 1, 2) if xs[i + 1] - xs[i] > 6.0]
    zones += [{"net": "GND", "layers": ["F.Cu"], "outline": t, "priority": 0, "clearance": 0.4, "name": "GND F.Cu", "solid": False,
               "spoke": GND_SPOKE} for t in tops]
    keepouts = []
    paths = []
    for ln in lanes:
        tag, x0, n = ln["tag"], ln["x0"], ln["n"]
        inn, fused, sw, out = ln["nets"][:4]
        # No tracks or vias in the bottom ground pour under the lane: the return current runs straight under it.
        keepouts.append({"name": f"{tag} ground return", "layers": ["B.Cu"], "outline": rect(x0 - 4.0, 4.0, x0 + 4 * HDR.dim("pitch") + 2.0,
                                                                                            W - 3.0), "tracks": True, "vias": False,
                         "fills": False})
        # The router doesn't hold tracks the edge clearance off a non-plated slot: keep them off the tie slots.
        pig = b.get(f"P{n}")
        for pad in pig.custom["pads"]:
            if pad.get("type") == "np_thru_hole":
                (sx, sy), (cx_, cy_) = pad["size"], (pig.x + pad["at"][0], pig.y + pad["at"][1])
                m = 0.5 + 0.35  # the edge clearance plus half a track
                keepouts.append({"name": f"P{n} tie slot", "layers": ["F.Cu", "B.Cu"],
                                 "outline": rect(cx_ - sx / 2 - m, cy_ - sy / 2 - m, cx_ + sx / 2 + m, cy_ + sy / 2 + m),
                                 "tracks": True, "vias": True, "fills": False})
        # The P-FET's tab hole takes an M3 screw: no bottom copper under its nut (the tab is the drain, at +12 V).
        hx_, hy_ = tab_hole(b, n)
        keepouts.append({"name": f"Q{n} tab nut", "layers": ["B.Cu"], "outline": circle(hx_, hy_, TAB_NUT_R), "tracks": True, "vias": True,
                         "fills": True})
        a = LANE_AMPS[tag]
        hdr12 = [[f"J{n}", p] for p, r in footprints.pcie8_pins().items() if r == "12V"]
        hdrg = [[f"J{n}", p] for p, r in footprints.pcie8_pins().items() if r == "GND"]
        pig = b.get(f"P{n}")
        pig12 = [[f"P{n}", k] for k, net in pig.pads.items() if net == out]
        pigg = [[f"P{n}", k] for k, net in pig.pads.items() if net == "GND"]
        paths += [{"net": inn, "source": hdr12, "sink": [[f"F{n}", "1"]], "amps": a},
                  {"net": fused, "source": [[f"F{n}", "2"]], "sink": [[f"Q{n}", "3"]], "amps": a},
                  {"net": sw, "source": [[f"Q{n}", "2"]], "sink": [[f"U{n}", "4"]], "amps": a},
                  {"net": out, "source": [[f"U{n}", "5"]], "sink": pig12, "amps": a},
                  {"net": "GND", "source": pigg, "sink": hdrg, "amps": a}]
    return {
        "rules": {},  # the house rules (docs/pcb.md), 2 oz: wider than the 2 oz fab minimums
        "netclasses": {"Supply": {"track": 0.5, "clearance": 0.3, "via": [1.0, 0.4], "nets": ["+3V3"]}},
        "pour_net": "GND", "pour_layers": ["F.Cu", "B.Cu"], "spoke_lanes": True,
        # Every ground pad is a through-hole pad that the bottom pour (kept free of tracks under the lanes) also joins, so
        # on the top layer, where neighbouring pads crowd it, one spoke is enough.
        "dru_extra": '(rule "top ground spokes"\n  (layer F.Cu)\n  (condition "A.NetName == \'GND\' || B.NetName == \'GND\'")\n'
                     '  (constraint min_resolved_spokes 1))\n' + lane_spoke_rules(b, lanes),
        "zones_extra": zones, "keepouts_extra": keepouts,
        "power_paths": paths, "copper_temp_c": 70.0, "rise_c_max": 20.0, "copper_pitch_mm": 0.4,
        "title": "gpucycler-proto: GPU power cycler prototype, one channel",
        "silk": silkscreen(b, lanes),
    }


LANE_PAD_SPOKES = 4  # resolved spokes every lane-current pad must keep (DRC rule below; design.check_proto sizes them)
FUSE_PAD_SPOKES = 3  # the fuse clips' pins: no room for a spoke between the two pins of a clip
FUSE_SPOKE = 2.0  # mm
GND_SPOKE = 0.8  # mm: the ground pours' spokes


def lane_pads(b: Board, lanes: list[dict]) -> list[dict]:
    """Every pad that carries a lane's current through thermal spokes: the input header's pins, the fuse clips and
    the pigtail's wires, with the layer whose pour feeds it, its spoke width and how many pads share the current."""
    out = []
    for ln in lanes:
        n = ln["n"]
        inn, fused, _sw, out_net = ln["nets"][:4]
        for ref in (f"J{n}", f"F{n}", f"P{n}"):
            c = b.get(ref)
            for net in sorted(set(c.pads.values())):
                share = sum(1 for v in c.pads.values() if v == net)
                if ref.startswith("F"):
                    share = 2  # each clip: two pins in parallel (the pad map holds one entry per number)
                layer, spoke = ("B.Cu", GND_SPOKE) if net == "GND" else ("F.Cu", SPOKE)
                spokes = LANE_PAD_SPOKES
                if ref.startswith("F"):
                    spoke, spokes = FUSE_SPOKE, FUSE_PAD_SPOKES
                out.append({"ref": ref, "net": net, "layer": layer, "spoke": spoke, "spokes": spokes, "pads": share, "lane": ln["tag"]})
    return out


def lane_spoke_rules(b: Board, lanes: list[dict]) -> str:
    """DRC: each lane-current pad keeps LANE_PAD_SPOKES spokes on the layer whose pour carries its current."""
    rules = ""
    for layer in ("F.Cu", "B.Cu"):
        for count in sorted({p["spokes"] for p in lane_pads(b, lanes)}):
            pads = [p for p in lane_pads(b, lanes) if p["layer"] == layer and p["spokes"] == count]
            if not pads:
                continue
            refs = " || ".join(f"A.memberOfFootprint('{r}')" for r in sorted({p["ref"] for p in pads}))
            nets = " || ".join(f"A.NetName == '{n}'" for n in sorted({p["net"] for p in pads}))
            rules += (f'(rule "lane pad spokes {layer} {count}"\n  (layer {layer})\n'
                      f'  (condition "A.Type == \'Pad\' && ({refs}) && ({nets})")\n  (constraint min_resolved_spokes {count}))\n')
    return rules


def circle(x: float, y: float, r: float, n: int = 24) -> list[list[float]]:
    """A polygon round a circle (its flats at r)."""
    import math

    rc = r / math.cos(math.pi / n)
    return [[round(x + rc * math.cos(2 * math.pi * k / n), 4), round(y + rc * math.sin(2 * math.pi * k / n), 4)] for k in range(n)]


def model(b: Board, origin: tuple[float, float]) -> list:
    """The board and its tall parts as simple bodies, named for the build's parts/<id>.toml [assembly] match."""
    import cadquery as cq

    ox, oy = origin
    t = 1.6
    out = [(cq.Workplane("XY").box(L, W, t, centered=False).translate((ox, oy, 0)), "proto_pcb", cq.Color(0.1, 0.4, 0.15))]

    def box(name, x0, y0, x1, y1, h, color=(0.2, 0.2, 0.22)):
        out.append((cq.Workplane("XY").box(x1 - x0, y1 - y0, h, centered=False).translate((ox + x0, oy + y0, t)), name, cq.Color(*color)))

    for ln in lanes_of(b):
        n = ln
        j = b.get(f"J{n}")
        w = HDR.dim("body_width") / 2
        box(f"proto_J{n}_pcie8_header", j.x - w, W - HDR.dim("body_depth"), j.x + w, W, HDR.dim("body_height"), (0.15, 0.15, 0.15))
        f = b.get(f"F{n}")
        hl, hw = FUSEHOLDER.dim("body_length") / 2, FUSEHOLDER.dim("body_width") / 2
        box(f"proto_F{n}_fuseholder", f.x - hw, f.y - hl, f.x + hw, f.y + hl, FUSEHOLDER.dim("body_height"), (0.1, 0.1, 0.1))
        fuse = spec.get(b.notes[f"F{n}"])
        box(f"proto_F{n}_fuse_{fuse.id}", f.x - 2.55, f.y - fuse.dim("body_width") / 2, f.x + 2.55, f.y + fuse.dim("body_width") / 2,
            FUSEHOLDER.dim("installed_height"), (0.9, 0.8, 0.1) if "020" in fuse.id else (0.8, 0.2, 0.2))
        q = b.get(f"Q{n}")
        row = footprints.to220_flat(MIN_DRILL[FET.id])["row_to_body"]  # leads bent this far from the body
        w = FET.dim("body_width") / 2
        box(f"proto_Q{n}_pfet", q.x - 2.54 - w, q.y - row - FET.dim("body_length"), q.x - 2.54 + w, q.y - row, FET.dim("body_thickness"))
        u = b.get(f"U{n}")
        box(f"proto_U{n}_hall", u.x - 21.4 + 4.0, u.y - 5.0, u.x - 3.5, u.y + 5.0, HALL.dim("body_thickness"), (0.15, 0.15, 0.15))
    for c in b.comps:
        if c.part == "vishay-pr03-220r":
            box(f"proto_{c.ref}_discharge_resistor", c.x + 4.2, c.y - 2.6, c.x + 21.2, c.y + 2.6, 5.2, (0.3, 0.5, 0.7))
    s = b.get("J3")
    box("proto_J3_socket", s.x - 1.27, s.y - 19 * 2.54 - 1.27, s.x + 1.27, s.y + 1.27, 8.5, (0.1, 0.1, 0.1))
    s2 = b.get("J4")
    box("proto_J4_socket", s2.x - 1.27, s2.y - 19 * 2.54 - 1.27, s2.x + 1.27, s2.y + 1.27, 8.5, (0.1, 0.1, 0.1))
    x0 = min(s.x, s2.x) - (PILL.dim("width") - PILL.dim("row_spacing")) / 2
    y1 = s.y + PILL.dim("first_pin_from_usb_end")
    out.append((cq.Workplane("XY").box(PILL.dim("width"), PILL.dim("length"), PILL.dim("pcb_thickness"), centered=False)
                .translate((ox + x0, oy + y1 - PILL.dim("length"), t + 8.5 + 2.5)), "proto_blackpill_module", cq.Color(0.05, 0.05, 0.08)))
    return out


def lanes_of(b: Board) -> list[int]:
    return sorted(int(c.ref[1:]) for c in b.comps if c.ref.startswith("J") and c.part == HDR.id)
