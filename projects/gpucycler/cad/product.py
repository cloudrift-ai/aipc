"""The product board: two channels, each cutting all +12 V to one GPU on a 12 V-only riser. Four layers, 2 oz,
fab-assembled (surface-mount parts on top; the through-hole connectors soldered with board preheat).

Each channel (one GPU) has three lanes, every one behind its own eFuse (TI TPS259850, latch-off):

- P: the card's main lead. A 12V-2x6 header (three eFuses in parallel, 100 A breaker) or, populated instead, an
  8-pin header (the stack's primary alone, 30 A breaker). Out through a soldered pigtail cut from an extension
  cable, so the card gains no connector pair; the 12V-2x6's four sideband wires pass straight through.
- S: a second 8-pin lead for cards that take two, 8-pin header in and out (30 A breaker).
- R: the riser's 12 V, from one 8-pin input the two channels share, out on a 6-pin header (12 A breaker).

Control: all five eFuses of a channel share one EN/UVLO node, pulled up to the logic 3.3 V (on). A dead-man
charge pump, which the controller must keep toggling, turns on a small NMOS that pulls EN down through a divider to
0.87 V: inside every eFuse's quick-output-discharge window (above VSD(F) 0.8 V, below the secondaries' VUVLO(F)
0.92 V), so the lane switches off and its own 12-27 mA sink drains the card. A second NMOS, in series with the first,
shorts the divider's lower resistor on command, taking EN under VSD(F) to clear latched faults. When the pump stops
(controller hung, unpowered, USB unplugged, the lock switch open), EN returns high: the channel is on. Faults latch
each lane off; the channel's FLT pins are wired together to the controller.

Measurement: each lane's IMON (the eFuse's current monitor, the breaker's sense resistor) goes straight to the
controller's ADC, calibrated per board; dividers read the P and R outputs; an NTC sits by each 12V-2x6 header.

Coordinates: mm, front-left corner (0, 0), X right, Y toward the input edge. Channel 1 is the left half; channel 2
mirrors its positions about the board's centre line (each eFuse cell keeps its own orientation). KiCad orientation
is counter-clockwise in this frame.
"""

from __future__ import annotations

import footprints
from footprints import lib_part
from netlist import Board, Comp, Zone, rect

L, W = 195.0, 82.0
OZ = {"F.Cu": 2.0, "In1.Cu": 2.0, "In2.Cu": 2.0, "B.Cu": 2.0}
XC = L / 2
EFUSE = lib_part("ti-tps259850rqpr")
H8 = lib_part("molex-455860005")
H6 = lib_part("molex-455580003")
H12 = lib_part("molex-2191160161")

FP_R = "Resistor_SMD:R_0603_1608Metric"
FP_C = "Capacitor_SMD:C_0603_1608Metric"
FP_C8 = "Capacitor_SMD:C_0805_2012Metric"
FP_SOT23 = "Package_TO_SOT_SMD:SOT-23"
FP_SOT236 = "Package_TO_SOT_SMD:SOT-23-6"
FP_SMC = "Diode_SMD:D_SMC"
FP_TO277 = "Package_TO_SOT_SMD:TO-277A"
FP_SOT223 = "Package_TO_SOT_SMD:SOT-223-3_TabPin2"
FP_LQFP = "Package_QFP:LQFP-64_10x10mm_P0.5mm"
FP_USB = "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal"
FP_DIP = "Button_Switch_SMD:SW_DIP_SPSTx02_Slide_6.7x6.64mm_W8.61mm_P2.54mm_LowProfile"
FP_LED = "LED_SMD:LED_0603_1608Metric"
FP_EFUSE = "custom:TI_RQP0026A_VQFN-HR-26_4.5x5mm"

RES, C0603, C0805 = "yageo-rc0603fr-07", "samsung-cl10b", "samsung-cl21b"

# --- eFuse settings (SLVSGG3A section 9.2: IOCP = VIREF / (GIMON * RIMON); RILIM = 1.1 * N * RIMON / 3) -------------
RIREF = 40.2e3  # VIREF = 25 uA * 40.2 k = 1.0 V for every lane
LANES = {  # devices in parallel, RIMON, RILIM per device; design.check_product checks each against the PCIe CEM
    "P12": {"n": 3, "rimon": 549.0, "rilim": 604.0},  # 12V-2x6 population: 100 A breaker
    "P8": {"n": 1, "rimon": 1820.0, "rilim": 665.0},  # 8-pin population of the P lane: 30 A
    "S": {"n": 1, "rimon": 1820.0, "rilim": 665.0},  # 30 A
    "R": {"n": 1, "rimon": 4530.0, "rilim": 1650.0},  # 12 A
}
C_ITIMER = 68e-9  # breaker blanking 28-93 ms
C_DVDT = 68e-9  # soft start
R_EN_UP, R_EN_OFF = 5.1e3, 1.82e3  # EN when off: 3.3 V * 1.82 / 6.92 = 0.868 V, the quick-output-discharge window
R_PULL = 10e3  # FLT, SWEN and the NTC's bias, to the logic 3.3 V
R_BLEED = 100e3
C_PUMP, C_HOLD = 100e-9, 2.2e-6
R_VHI, R_VLO = 100e3, 10e3  # output voltage dividers: 12.6 V reads 1.15 V
R_SENSE = 1e6  # the hold node into an ADC: a GPIO driven high through it raises the hold to 0.3 V, under the OFF switch's threshold

# Channel 1's layout; channel 2 mirrors X about the centre line.
X_S = 14.0  # S lane: input and output 8-pin headers, one eFuse
X_P12, X_PALT = 40.5, 63.0  # P lane's input headers: 12V-2x6 and the 8-pin alternative
P_DEV = (36.0, 52.0, 68.0)  # the P stack's eFuses (primary first)
Y_P, Y_S, Y_R = 45.0, 41.0, 52.0  # eFuse rows; each eFuse sits in a 7 mm band clear of the power pours
X_R = 82.0  # R lane's eFuse and its 6-pin output header
BAND = 5.5  # half-height of the signal band round an eFuse row
PIG_X = 31.0  # the P pigtail's first pad
MCU_XY = (XC, 27.0)
CTRL_X = (65.5, 69.5, 73.5)  # the channel's control block: three columns ...
CTRL_TOP = 33.0  # the output pour under the stack's outer eFuse stops here
CTRL_Y = 31.5  # ... from this row down, 2.2 mm apart


def mx(k: int, x: float) -> float:
    return x if k == 1 else L - x


def value_str(v: float, unit: str) -> str:
    for scale, prefix in ((1e6, "M"), (1e3, "k"), (1.0, ""), (1e-3, "m"), (1e-6, "u"), (1e-9, "n"), (1e-12, "p")):
        if abs(v) >= scale * 0.999:
            s = f"{v / scale:.3g}"
            return s.rstrip("0").rstrip(".") + prefix if "." in s else s + prefix
    return f"{v:g}"


def series_mpn(part: str, value: float) -> str:
    for p in lib_part(part).data["series"]["parts"]:
        if abs(p["value"] - value) <= 1e-6 * value:
            return p["mpn"]
    raise KeyError((part, value, "not in the series table"))


MAKER = {RES: "Yageo", C0603: "Samsung Electro-Mechanics", C0805: "Samsung Electro-Mechanics"}


class Product:
    def __init__(self):
        self.b = Board("gpucycler", L, W, layers=4, copper_oz=OZ)
        self.n = {"R": 0, "C": 0, "U": 0, "Q": 0, "D": 0, "J": 0, "TP": 0, "P": 0, "SW": 0, "TH": 0}
        self.variants: dict[str, dict] = {}

    def ref(self, kind: str) -> str:
        self.n[kind] += 1
        return f"{kind}{self.n[kind]}"

    def add(self, kind, part, fp, x, y, rot, pads, value="", height=1.0, **meta) -> Comp:
        c = Comp(self.ref(kind), part, fp, x, y, rot, pads, value=value, height=height, meta=meta)
        return self.b.add(c)

    def res(self, x, y, rot, a, b, ohms, **meta) -> Comp:
        return self.add("R", RES, FP_R, x, y, rot, {"1": a, "2": b}, value_str(ohms, ""), 0.55, manufacturer=MAKER[RES],
                        mpn=series_mpn(RES, ohms), ohms=ohms, **meta)

    def cap(self, x, y, rot, a, b, farads, **meta) -> Comp:
        part, fp = (C0805, FP_C8) if farads > 1.5e-6 else (C0603, FP_C)
        return self.add("C", part, fp, x, y, rot, {"1": a, "2": b}, value_str(farads, "F") + "F", 1.0, manufacturer=MAKER[part],
                        mpn=series_mpn(part, farads), farads=farads, **meta)

    def testpad(self, x, y, net, side="bottom") -> Comp:
        c = Comp(self.ref("TP"), "testpad", f"custom:{footprints.testpad()['name']}", x, y, 0.0, {"1": net}, value=net, height=0.0,
                 side=side, custom=footprints.testpad(), meta={"not_assembled": True, "label": net})
        return self.b.add(c)


def efuse_cell(pb: Product, k: int, lane: str, ex: float, ey: float, nets: dict, role: str) -> dict:
    """One TPS259850 and its own parts, all in the signal band round the device. role: "primary" (a lone eFuse or a
    stack's first) or "secondary". The setting parts stand in one column left of the device with their signal pad
    toward it; the VDD filter is above right, its resistor's top pad in the IN pour."""
    i = nets
    pads = {str(p): None for p in range(1, 27)}  # 1-3, the spare comparator, stay open: it drives no internal logic
    for p in (23, 24, 25, 26):
        pads[str(p)] = i["in"]
    for p in (10, 11, 12, 13):
        pads[str(p)] = i["out"]
    vdd = f"VDD_{lane}{k}{i['dev']}"
    ilim = f"ILIM_{lane}{k}{i['dev']}"
    pads.update({"4": i["dvdt"], "7": i["imon"], "8": ilim, "9": i["iref"], "14": "GND", "18": i["en"], "21": i["swen"], "22": vdd})
    if role == "primary":
        pads["20"] = i["flt"]  # a secondary's fault shuts the chain through SWEN and latches the primary (SLVSGG3A 8.3.7)
    meta = {}
    if role == "primary":
        pads["6"] = i["itimer"]
    else:
        pads["17"] = "GND"  # MODE to ground: a secondary; joined to pin 14 by a track round the DNC pins
        meta["no_fanout"] = ["17"]
        y0, y1 = ey - 0.4, ey - 1.7
        for a, b in (((ex + 2.35, y0), (ex + 3.05, y0)), ((ex + 3.05, y0), (ex + 3.05, y1)), ((ex + 3.05, y1), (ex + 2.35, y1))):
            pb.b.tracks.append({"from": [round(a[0], 4), round(a[1], 4)], "to": [round(b[0], 4), round(b[1], 4)], "width": 0.2,
                                "layer": "F.Cu", "net": "GND"})
    if i.get("pg"):
        pads["19"] = i["pg"]
    u = pb.add("U", EFUSE.id, FP_EFUSE, ex, ey, 0.0, pads, "TPS259850", EFUSE.dim("height"), custom=footprints.rqp26(),
               manufacturer="Texas Instruments", mpn="TPS259850RQPR", lane=f"{lane}{k}", efuse_role=role, **meta)
    parts = {"U": u.ref}
    parts["RVDD"] = pb.res(ex + 3.0, ey + BAND - 0.35, 270.0, i["in"], vdd, EFUSE.dim("vdd_r")).ref  # pad 1 up, in the pour
    parts["CVDD"] = pb.cap(ex + 4.6, ey + 2.4, 0.0, vdd, "GND", EFUSE.dim("vdd_c")).ref
    parts["CIN"] = pb.cap(ex - 3.0, ey + BAND + 0.35, 270.0, i["in"], "GND", 100e-9).ref
    # Rows in the pins' order (DVDT 4, ITIMER 6, IMON 7, ILIM 8, IREF 9, top to bottom) and 6 mm out, so the tracks fan
    # out from the 0.4 mm pitch in a staircase without crossing.
    col = ex - 6.0
    rows = [ey + 3.2 - 1.9 * j for j in range(5)]  # 1.9 mm: a track passes between the parts' ground vias
    if role == "primary":
        parts["CDVDT"] = pb.cap(col, rows[0], 180.0, i["dvdt"], "GND", C_DVDT).ref
        parts["CITIMER"] = pb.cap(col, rows[1], 180.0, i["itimer"], "GND", C_ITIMER).ref
        parts["RIMON"] = pb.res(col, rows[2], 180.0, i["imon"], "GND", i["rimon"]).ref
        parts["RILIM"] = pb.res(col, rows[3], 180.0, ilim, "GND", i["rilim"]).ref
        parts["RIREF"] = pb.res(col, rows[4], 180.0, i["iref"], "GND", RIREF).ref
    else:
        parts["RILIM"] = pb.res(col, ey - 1.2, 180.0, ilim, "GND", i["rilim"]).ref
    return parts


def power_zones(b: Board, net: str, x0: float, x1: float, y0: float, y1: float, devs: list[float], ey: float, side: str):
    """A lane's IN (side "in": up to y1) or OUT (down to y0) copper. The lane's current runs in In2.Cu (up to the
    device row) and B.Cu (up to the eFuse's signal band, which stays open for vias and crossings); F.Cu carries only
    a tongue onto each eFuse's fingers and a head over the band's edge, joined to the inner layers by vias in the
    tongue and in rows beside the band. F.Cu is the signal layer everywhere else."""
    s = 1 if side == "in" else -1
    edge = ey + s * BAND
    main = rect(x0, edge, x1, y1) if s > 0 else rect(x0, y0, x1, edge)
    b.zones.append(Zone(net, ["B.Cu"], main, priority=2, clearance=0.3, name=f"{net} B"))
    for ex in devs:
        near = ey + s * 0.45
        b.zones.append(Zone(net, ["F.Cu"], rect(ex - 1.7, min(near, edge), ex + 1.7, max(near, edge)), priority=2, clearance=0.3,
                            name=f"{net} fingers"))
        head = (edge - s * 0.2, edge + s * 2.6)
        b.zones.append(Zone(net, ["F.Cu"], rect(ex - 3.6, min(head), ex + 3.6, max(head)), priority=2, clearance=0.3, name=f"{net} head"))
        via_array(b, net, [ex - 0.85, ex + 0.85], [ey + s * 3.4, ey + s * 4.7])
        via_array(b, net, [ex - 2.4, ex - 0.8, ex + 0.8, ex + 2.4], [ey + s * (BAND + 2.2), ey + s * (BAND + 3.5)])
    inner = rect(x0, ey + 0.6, x1, y1) if s > 0 else rect(x0, y0, x1, ey - 0.6)
    b.zones.append(Zone(net, ["In2.Cu"], inner, priority=2, clearance=0.3, name=f"{net} In2"))


def local_pad(b: Board, net: str, x0: float, y0: float, x1: float, y1: float, vias: list[tuple[float, float]]):
    """A small F.Cu pour of a lane's net under one part's pad, joined to the lane's inner copper by vias."""
    b.zones.append(Zone(net, ["F.Cu"], rect(x0, y0, x1, y1), priority=2, clearance=0.3, name=f"{net} local"))
    for x, y in vias:
        b.vias.append({"xy": [round(x, 3), round(y, 3)], "net": net, "via": [1.0, 0.5]})


def tvs_pad(b: Board, net: str, x: float, y: float):
    """SMDJ12A (D_SMC, rotation 0): the cathode, pad 1, 3.4 mm left of centre."""
    local_pad(b, net, x - 6.0, y - 2.0, x - 2.0, y + 2.0, [(x - 5.4, y - 1.0), (x - 5.4, y + 1.0)])


def schottky_pad(b: Board, net: str, x: float, y: float):
    """V15P45 (TO-277A, rotation 90): the cathode, the large pad 1.04 mm right of centre."""
    local_pad(b, net, x - 1.7, y - 3.0, x + 4.9, y + 3.0, [(x + 4.2, y - 1.8), (x + 4.2, y), (x + 4.2, y + 1.8)])


def via_array(b: Board, net: str, xs: list[float], ys: list[float], via=(1.0, 0.5)):
    """Vias joining a lane's F.Cu and In2.Cu pours (the eFuse fingers are on F.Cu only)."""
    for x in xs:
        for y in ys:
            b.vias.append({"xy": [round(x, 3), round(y, 3)], "net": net, "via": list(via)})


def header(pb: Product, part, x, y, rot, nets_12v, net_gnd, name, kind) -> Comp:
    pins = footprints.pcie_pins(part.id)
    custom = footprints.pcie_header(part.id)
    c = Comp(pb.ref("J"), part.id, f"custom:{custom['name']}", x, y, rot, {p: (nets_12v if r == "12V" else net_gnd) for p, r in pins.items()},
             value=name, height=part.dim("body_height"), custom=custom, edge_exempt=True, meta={"model": kind})
    return pb.b.add(c)


def channel(pb: Product, k: int) -> dict:
    b = pb.b
    X = lambda x: mx(k, x)  # noqa: E731
    pin, pout, sin, sout, rout = f"P{k}_IN", f"P{k}_OUT", f"S{k}_IN", f"S{k}_OUT", f"R{k}_OUT"
    en, flt, hold = f"EN{k}", f"FLT{k}", f"HOLD{k}"
    b.power_nets |= {pin, pout, sin, sout, rout}
    out = {"k": k, "nets": {"P_IN": pin, "P_OUT": pout, "S_IN": sin, "S_OUT": sout, "R_OUT": rout}, "devices": {}}

    # --- P lane: 12V-2x6 and 8-pin inputs (one populated), the stack, the pigtail ---------------------------------
    sb = {s: f"P{k}_{s}" for s in ("S1", "S2", "S3", "S4")}
    hpads = {p: (pin if int(p) <= 6 else "GND") for p in H12.data["pcb"]["power_x"]}
    hpads.update(sb)
    j12 = b.add(Comp(pb.ref("J"), H12.id, "custom:Molex_219116-0161_12V-2x6_RA", X(X_P12), W, 180.0, hpads, value="12V-2x6 in",
                     height=H12.dim("body_height"), custom=footprints.hdr12v2x6(), edge_exempt=True, meta={"model": "12v2x6"}))
    jpa = header(pb, H8, X(X_PALT), W, 180.0, pin, "GND", "8-pin in (P alt)", "pcie8")
    pig = footprints.pigtail(12, 4, split=6)
    span = max(p["at"][0] for p in pig["pads"] if p.get("num"))
    # Channel 2's pigtail is the same footprint shifted, not mirrored: its power nets swap ends so the 12 V wires
    # stay over the lane's output pour (the sideband wires are always at the right-hand end).
    pig_nets = ([pout] * 6 + ["GND"] * 6 if k == 1 else ["GND"] * 6 + [pout] * 6) + [sb["S1"], sb["S2"], sb["S3"], sb["S4"]]
    px = PIG_X if k == 1 else L - PIG_X - span
    pt = b.add(Comp(pb.ref("P"), "pcie-12v2x6-extension-cable", f"custom:{pig['name']}", px, 6.0, 0.0,
                    {str(n + 1): net for n, net in enumerate(pig_nets)}, value="GPU out pigtail", height=3.0, custom=pig, edge_exempt=True,
                    meta={"not_assembled": True}))
    # Every cell keeps its orientation (setting parts on its left), so channel 2's primary takes the inner end.
    devs = [X(x) for x in (P_DEV if k == 1 else reversed(P_DEV))]
    imon, iref, dvdt, itim, swen, pg = f"IMON_P{k}", f"IREF_P{k}", f"DVDT_P{k}", f"ITMR_P{k}", f"SWEN_P{k}", f"PG_P{k}"
    cells = []
    for d, ex in enumerate(devs):
        role = "primary" if d == 0 else "secondary"
        cell = efuse_cell(pb, k, "P", ex, Y_P, {"in": pin, "out": pout, "iref": iref, "dvdt": dvdt, "imon": imon, "itimer": itim,
                                                 "en": en, "flt": flt, "swen": swen, "pg": pg, "dev": "abc"[d],
                                                 "rimon": LANES["P12"]["rimon"], "rilim": LANES["P12"]["rilim"]}, role)
        cells.append(cell)
    out["devices"]["P"] = cells
    xa, xb = sorted((X(28.0), X(74.0)))
    xh0, xh1 = sorted((X(28.4), X(74.0)))
    power_zones(b, pin, xa, xb, 0.0, W - 0.5, devs, Y_P, "in")
    b.zones.append(Zone(pin, ["B.Cu", "In2.Cu"], rect(xh0, 60.0, xh1, W - 0.5), priority=2, clearance=0.3, name=f"{pin} headers"))
    xo0, xo1 = sorted((X(28.0), X(62.0)))
    power_zones(b, pout, xo0, xo1, 1.0, 0.0, devs, Y_P, "out")
    # Under the stack's outer device the output pour reaches across the strip; the control block is below it.
    xu0, xu1 = sorted((X(60.0), X(73.5)))
    b.zones.append(Zone(pout, ["B.Cu", "In2.Cu"], rect(xu0, CTRL_TOP, xu1, Y_P - BAND), priority=2, clearance=0.3, name=f"{pout} under"))
    # NTC beside the 12V-2x6 header, toward the S lane.
    ntc = pb.add("TH", "murata-ncu18xh103f60rb", FP_R, X(27.2), W - 11.0, 90.0, {"1": f"NTC{k}", "2": "GND"}, "10k NTC", 0.8,
                 manufacturer="Murata", mpn="NCU18XH103F60RB")
    # Input TVS and output Schottky.
    tvs_p = pb.add("D", "littelfuse-smdj12a", FP_SMC, X(50.0), 57.5, 0.0, {"1": pin, "2": "GND"}, "SMDJ12A", 2.4,
                   manufacturer="Littelfuse", mpn="SMDJ12A")
    tvs_pad(b, pin, X(50.0), 57.5)
    schottky_pad(b, pout, X(45.0), 24.0)
    sch_p = pb.add("D", "vishay-v15p45-m3-86a", FP_TO277, X(45.0), 24.0, 90.0, {"1": "GND", "2": "GND", "3": pout}, "V15P45", 1.1,
                   manufacturer="Vishay", mpn="V15P45-M3/86A")

    # --- S lane ---------------------------------------------------------------------------------------------------
    js_in = header(pb, H8, X(X_S), W, 180.0, sin, "GND", "8-pin in (S)", "pcie8")
    js_out = header(pb, H8, X(X_S), 0.0, 0.0, sout, "GND", "8-pin out (S)", "pcie8")
    sdev = X(X_S)
    s_cell = efuse_cell(pb, k, "S", sdev, Y_S, {"in": sin, "out": sout, "iref": f"IREF_S{k}", "dvdt": f"DVDT_S{k}", "imon": f"IMON_S{k}",
                                                "itimer": f"ITMR_S{k}", "en": en, "flt": flt, "swen": f"SWEN_S{k}", "dev": "",
                                                "rimon": LANES["S"]["rimon"], "rilim": LANES["S"]["rilim"]}, "primary")
    out["devices"]["S"] = [s_cell]
    xs0, xs1 = sorted((X(3.0), X(25.0)))
    power_zones(b, sin, xs0, xs1, 0.0, W - 0.5, [sdev], Y_S, "in")
    power_zones(b, sout, xs0, xs1, 11.5, 0.0, [sdev], Y_S, "out")
    tvs_s = pb.add("D", "littelfuse-smdj12a", FP_SMC, sdev, 53.0, 0.0, {"1": sin, "2": "GND"}, "SMDJ12A", 2.4,
                   manufacturer="Littelfuse", mpn="SMDJ12A")
    tvs_pad(b, sin, sdev, 53.0)
    schottky_pad(b, sout, sdev, 27.0)
    sch_s = pb.add("D", "vishay-v15p45-m3-86a", FP_TO277, sdev, 27.0, 90.0, {"1": "GND", "2": "GND", "3": sout}, "V15P45", 1.1,
                   manufacturer="Vishay", mpn="V15P45-M3/86A")

    # --- R lane: from the shared input, out on a 6-pin header -------------------------------------------------------
    rdev = X(X_R)
    r_cell = efuse_cell(pb, k, "R", rdev, Y_R, {"in": "R_IN", "out": rout, "iref": f"IREF_R{k}", "dvdt": f"DVDT_R{k}", "imon": f"IMON_R{k}",
                                                "itimer": f"ITMR_R{k}", "en": en, "flt": flt, "swen": f"SWEN_R{k}", "dev": "",
                                                "rimon": LANES["R"]["rimon"], "rilim": LANES["R"]["rilim"]}, "primary")
    out["devices"]["R"] = [r_cell]
    jr = header(pb, H6, rdev, 0.0, 0.0, rout, "GND", "6-pin out (R)", "pcie6")
    xr0, xr1 = sorted((X(76.0), X(88.0)))
    power_zones(b, rout, xr0, xr1, 11.5, 0.0, [rdev], Y_R, "out")
    schottky_pad(b, rout, rdev, 27.0)
    sch_r = pb.add("D", "vishay-v15p45-m3-86a", FP_TO277, rdev, 27.0, 90.0, {"1": "GND", "2": "GND", "3": rout}, "V15P45", 1.1,
                   manufacturer="Vishay", mpn="V15P45-M3/86A")

    # --- Control block: EN divider and its switch, the dead-man pump, pull-ups, output dividers, NTC bias ----------
    cx = [X(v) for v in CTRL_X]
    rows = [CTRL_Y - 2.2 * j for j in range(8)]
    psw, pac = f"PDRV{k}", f"PAC{k}"
    pb.res(cx[0], rows[0], 0.0, "+3V3", en, R_EN_UP)
    pb.res(cx[0], rows[1], 0.0, en, f"ENX{k}", R_EN_OFF)
    q_off = pb.add("Q", "aos-ao3400a", FP_SOT23, cx[1], rows[1] - 0.6, 0.0, {"1": hold, "2": "GND", "3": f"ENX{k}"}, "AO3400A", 1.1,
                   manufacturer="Alpha & Omega", mpn="AO3400A")
    # Latch clear: shorts the EN divider's lower resistor, so EN falls below VSD(F) and every latched fault clears.
    # It acts only through the OFF switch, so it can't hold the channel off once the pump stops.
    q_clr = pb.add("Q", "aos-ao3400a", FP_SOT23, cx[1], rows[7] - 0.6, 0.0, {"1": f"CLR{k}", "2": f"ENX{k}", "3": en}, "AO3400A", 1.1,
                   manufacturer="Alpha & Omega", mpn="AO3400A")
    pb.cap(cx[0], rows[2], 0.0, psw, pac, C_PUMP)
    pb.res(cx[0], rows[3], 0.0, f"PUMP{k}", psw, 1e3)  # limits the GPIO's edge current into the pump
    pb.res(cx[0], rows[6], 0.0, f"HSNS{k}", hold, R_SENSE)  # reads the hold node; too weak to charge it
    d_pump = pb.add("D", "onsemi-bat54slt1g", FP_SOT23, cx[1], rows[3] - 0.6, 0.0, {"1": "GND", "2": hold, "3": pac}, "BAT54S", 1.1,
                    manufacturer="onsemi", mpn="BAT54SLT1G")
    pb.cap(cx[0], rows[4], 0.0, hold, "GND", C_HOLD)
    pb.res(cx[0], rows[5], 0.0, hold, "GND", R_BLEED)
    pb.res(cx[2], rows[0], 0.0, "+3V3", flt, R_PULL)
    pb.res(cx[2], rows[1], 0.0, "+3V3", swen, R_PULL)
    pb.res(cx[2], rows[2], 0.0, "+3V3", f"SWEN_S{k}", R_PULL)
    pb.res(cx[2], rows[3], 0.0, "+3V3", f"SWEN_R{k}", R_PULL)
    pb.res(cx[2], rows[4], 0.0, "+3V3", f"NTC{k}", R_PULL)
    pb.res(cx[1], rows[5], 0.0, f"VP{k}", "GND", R_VLO)
    pb.res(cx[1], rows[6], 0.0, f"VR{k}", "GND", R_VLO)
    # The output dividers' top resistors sit on their lanes' pour edges.
    for net, rx, ry, r0 in ((pout, X(62.9), 30.0, 0.0 if k == 1 else 180.0), (rout, X(75.1), 34.5, 180.0 if k == 1 else 0.0)):
        pb.res(rx, ry, r0, net, f"V{net[0]}{k}", R_VHI)
        sgn = 1 if r0 == 0.0 else -1
        p1, v = rx - sgn * 0.82, rx - sgn * 1.92
        local_pad(b, net, min(p1, v) - 0.6, ry - 0.7, max(p1, v) + 0.6, ry + 0.7, [(v, ry)])
    # PERST# hold, not fitted: an NMOS to ground on a wire pad for the riser's PERST#.
    q_perst = pb.add("Q", "aos-ao3400a", FP_SOT23, cx[2], rows[6] - 0.6, 0.0, {"1": f"PRSTD{k}", "2": "GND", "3": f"PERST{k}"}, "AO3400A",
                     1.1, manufacturer="Alpha & Omega", mpn="AO3400A", dnp=True)
    q_perst.dnp = True
    pb.testpad(cx[2], rows[7] - 0.5, f"PERST{k}", side="top")
    for net, dx in ((en, 0), (flt, 3.0), (hold, 6.0)):
        pb.testpad(X(66.0 + dx), 16.5, net)
    out.update({"j12": j12.ref, "jpa": jpa.ref, "pig": pt.ref, "js_in": js_in.ref, "js_out": js_out.ref, "jr": jr.ref, "ntc": ntc.ref,
                "tvs": [tvs_p.ref, tvs_s.ref], "schottky": [sch_p.ref, sch_s.ref, sch_r.ref], "q_off": q_off.ref, "d_pump": d_pump.ref,
                "q_perst": q_perst.ref, "q_clr": q_clr.ref})
    return out


# MCU pins (STM32F072RBT6 LQFP64, DS9826 Table 14). ADC inputs are 3.3 V only (TTa); every signal here stays under it.
MCU_PINS = {
    "1": "+3V3", "7": "NRST", "12": "GND", "13": "+3V3", "18": "GND", "19": "+3V3", "31": "GND", "32": "+3V3", "47": "GND", "48": "+3V3",
    "63": "GND", "64": "+3V3", "60": "BOOT0",
    # channel 1 (the package's bottom side, turned to face left)
    "20": "IMON_P1", "21": "IMON_S1", "22": "IMON_R1", "23": "VP1", "24": "VR1", "25": "NTC1", "28": "PUMP1", "30": "FLT1", "16": "HSNS1",
    "33": "PRSTD1", "26": "CLR1",
    # channel 2 (the package's left side, turned to face up, and its top side, turned to face right)
    "8": "IMON_P2", "9": "IMON_S2", "10": "IMON_R2", "11": "VP2", "14": "VR2", "15": "NTC2", "50": "PUMP2", "52": "FLT2", "17": "HSNS2",
    "53": "PRSTD2", "56": "CLR2",
    # USB, SWD, status
    "42": "VBUS_S", "44": "DM", "45": "DP", "46": "SWDIO", "49": "SWCLK", "54": "LED",
}
MCU_FUNC = {"20": "PA4", "21": "PA5", "22": "PA6", "23": "PA7", "24": "PC4", "25": "PC5", "28": "PB2", "30": "PB11", "16": "PA2", "17": "PA3",
            "33": "PB12", "26": "PB0", "56": "PB4", "8": "PC0", "9": "PC1", "10": "PC2", "11": "PC3", "14": "PA0", "15": "PA1", "50": "PA15",
            "52": "PC11", "53": "PC12", "42": "PA9", "44": "PA11", "45": "PA12", "46": "PA13", "49": "PA14", "54": "PD2"}


def logic(pb: Product):
    b = pb.b
    mxy = MCU_XY
    pads = {str(p): None for p in range(1, 65)}
    pads.update(MCU_PINS)
    u = pb.add("U", "st-stm32f072rbt6", FP_LQFP, *mxy, 270.0, pads, "STM32F072RBT6", 1.6, manufacturer="STMicroelectronics",
               mpn="STM32F072RBT6", pin_functions=MCU_FUNC)
    x, y = mxy
    # Decoupling (DS9826 Fig. 13): 100 nF per VDD pin, VDDIO2 and VDDA, 1 uF on VDDA, a bulk capacitor, NRST.
    pb.cap(x - 7.9, y + 3.0, 90.0, "+3V3", "GND", 100e-9)  # VDD 19 / VSS 18 (left side after the turn)
    pb.cap(x - 7.9, y - 3.6, 90.0, "+3V3", "GND", 100e-9)  # VDD 32 / VSS 31
    pb.cap(x + 7.9, y + 3.6, 90.0, "+3V3", "GND", 100e-9)  # VDD 64 / VSS 63
    pb.cap(x + 3.6, y - 7.9, 0.0, "+3V3", "GND", 100e-9)  # VDDIO2 48 / VSS 47
    pb.cap(x - 2.0, y + 7.9, 0.0, "+3V3", "GND", 100e-9)  # VDDA 13 / VSSA 12
    pb.cap(x - 2.0, y + 9.7, 0.0, "+3V3", "GND", 1e-6)
    pb.cap(x + 1.4, y + 9.7, 0.0, "NRST", "GND", 100e-9)
    pb.cap(x - 6.5, y - 7.6, 0.0, "+3V3", "GND", 2.2e-6)
    pb.res(x + 7.9, y + 0.4, 90.0, "BOOT0", "GND", R_PULL)
    # Logic supply from the shared riser input, ahead of the eFuses: MCP1792 (55 V input), 2.2 uF in and out.
    # Turned so its input pin (top of the pin column) meets a tongue of the R_IN pour; tab to the right.
    ldo = pb.add("U", "microchip-mcp1792-3302h-db", FP_SOT223, XC - 3.0, 56.0, 0.0, {"1": "R_IN", "2": "GND", "3": "+3V3"}, "MCP1792",
                 1.8, manufacturer="Microchip", mpn="MCP1792-3302H/DB")
    pb.cap(XC - 9.0, 59.6, 0.0, "R_IN", "GND", 2.2e-6)
    pb.cap(XC - 6.15, 50.4, 0.0, "+3V3", "GND", 2.2e-6)
    # Shared riser input.
    jrin = header(pb, H8, XC, W, 180.0, "R_IN", "GND", "8-pin in (risers)", "pcie8")
    b.power_nets |= {"R_IN"}
    tvs_r = pb.add("D", "littelfuse-smdj12a", FP_SMC, XC + 6.5, 60.0, 0.0, {"1": "R_IN", "2": "GND"}, "SMDJ12A", 2.4,
                   manufacturer="Littelfuse", mpn="SMDJ12A")
    # R_IN: the header and the top of the board's centre; necks down to each R eFuse and to the regulator's input pin.
    b.zones.append(Zone("R_IN", ["B.Cu"], rect(76.0, 58.5, L - 76.0, W - 0.5), priority=2, clearance=0.3, name="R_IN B"))
    b.zones.append(Zone("R_IN", ["In2.Cu"], rect(76.0, Y_R + 0.6, L - 76.0, W - 0.5), priority=2, clearance=0.3, name="R_IN In2"))
    for ex in (X_R, L - X_R):
        b.zones.append(Zone("R_IN", ["F.Cu"], rect(ex - 1.7, Y_R + 0.45, ex + 1.7, Y_R + BAND), priority=2, clearance=0.3, name="R_IN fingers"))
        b.zones.append(Zone("R_IN", ["F.Cu"], rect(ex - 3.6, Y_R + BAND - 0.2, ex + 3.6, Y_R + BAND + 2.6), priority=2, clearance=0.3,
                            name="R_IN head"))
        b.zones.append(Zone("R_IN", ["B.Cu"], rect(ex - 6.0, Y_R + BAND, ex + 6.0, 58.5), priority=2, clearance=0.3, name="R_IN step"))
        via_array(b, "R_IN", [ex - 0.85, ex + 0.85], [Y_R + 3.4, Y_R + 4.7])
        via_array(b, "R_IN", [ex - 2.4, ex - 0.8, ex + 0.8, ex + 2.4], [Y_R + BAND + 2.2, Y_R + BAND + 3.5])
    # The regulator's input pin and its capacitor's input pad on a small pour with a via to R_IN's inner copper.
    local_pad(b, "R_IN", XC - 10.6, 57.4, XC - 5.1, 60.6, [(XC - 5.6, 59.9)])
    tvs_pad(b, "R_IN", XC + 6.5, 60.0)
    # USB: device-only USB-C (5.1 k on each CC), ESD array, VBUS sensed through a divider (the board runs from R_IN).
    usb = pb.add("J", "gct-usb4105-gf-a-120", FP_USB, XC, 3.6, 0.0,
                 {"A1": "GND", "B12": "GND", "A12": "GND", "B1": "GND", "A4": "VBUS", "B9": "VBUS", "A9": "VBUS", "B4": "VBUS", "A5": "CC1",
                  "B5": "CC2", "A6": "DP", "B6": "DP", "A7": "DM", "B7": "DM", "A8": None, "B8": None, "SH": "GND"}, "USB-C", 3.3,
                 manufacturer="GCT", mpn="USB4105-GF-A-120", edge_exempt=True)
    usb.edge_exempt = True
    pb.res(XC - 7.0, 9.5, 90.0, "CC1", "GND", 5.1e3)
    pb.res(XC + 7.0, 9.5, 90.0, "CC2", "GND", 5.1e3)
    esd = pb.add("U", "st-usblc6-2sc6", FP_SOT236, XC, 12.0, 0.0, {"1": "DP", "6": "DP", "3": "DM", "4": "DM", "2": "GND", "5": "VBUS"},
                 "USBLC6-2SC6", 1.2, manufacturer="STMicroelectronics", mpn="USBLC6-2SC6")
    pb.res(XC - 4.5, 16.2, 0.0, "VBUS", "VBUS_S", R_PULL)
    pb.res(XC - 4.5, 14.4, 0.0, "VBUS_S", "GND", R_PULL)
    # Status LED, the lock switch (one position per channel, in series with that channel's pump drive), test pads.
    pb.res(x + 8.8, y - 6.0, 90.0, "LED", "LED_A", 1e3)
    pb.add("D", "everlight-19-217-ghc-yr1s2-6t", FP_LED, x + 8.8, y - 9.5, 90.0, {"1": "GND", "2": "LED_A"}, "green", 0.8,
           manufacturer="Everlight", mpn="19-217/GHC-YR1S2/6T")
    # Lock: each position shorts its channel's dead-man hold node to ground, so no firmware can hold that channel off.
    sw = pb.add("SW", "cts-219-2mstr", FP_DIP, XC, 41.5, 0.0, {"1": "HOLD1", "4": "GND", "2": "HOLD2", "3": "GND"}, "LOCK", 2.5,
                manufacturer="CTS", mpn="219-2MSTR")
    for i, net in enumerate(("+3V3", "SWDIO", "SWCLK", "NRST", "GND", "BOOT0")):
        pb.testpad(XC - 6.25 + 2.5 * i, 38.0, net)
    return {"mcu": u.ref, "ldo": ldo.ref, "usb": usb.ref, "esd": esd.ref, "lock": sw.ref, "j_rin": jrin.ref, "tvs_r": tvs_r.ref}


def notch_outline() -> list[tuple[float, float]]:
    """The board outline, counter-clockwise, with each 12V-2x6 header's edge notch in the top edge."""
    pts = [(0.0, 0.0), (L, 0.0), (L, W)]
    for hx in sorted((X_P12, L - X_P12), reverse=True):  # along the top edge from right to left
        pts += [(hx - u, W - v) for u, v in footprints.hdr12v2x6_notch()]
    pts.append((0.0, W))
    return [(round(x, 4), round(y, 4)) for x, y in pts]


def build():
    pb = Product()
    b = pb.b
    b.power_nets = set()
    b.mount_holes = [(4.0, 30.0), (L - 4.0, 30.0), (XC, 49.5), (26.5, 56.0), (L - 26.5, 56.0)]
    b.mount_keepout = 5.0  # an M3 washer (r 3.5) clear of the 12 V copper by 1.5 mm
    chans = [channel(pb, 1), channel(pb, 2)]
    info = {"channels": chans, "logic": logic(pb)}
    # The logic 3.3 V is a pour on In2.Cu: the centre, a strip along the output edge under the riser headers' rows,
    # and each channel's control block; every 3.3 V pad reaches it through its own fan-out via.
    b.power_nets |= {"+3V3"}
    top = CTRL_TOP - 0.5
    v3 = [(62.0, 1.0), (L - 62.0, 1.0), (L - 62.0, top), (L - 76.0, top), (L - 76.0, 11.0), (XC + 9.0, 11.0), (XC + 9.0, 52.0),
          (XC - 9.0, 52.0), (XC - 9.0, 11.0), (76.0, 11.0), (76.0, top), (62.0, top)]
    b.zones.append(Zone("+3V3", ["In2.Cu"], [(x, y) for x, y in v3], priority=1, clearance=0.3, name="+3V3 In2"))
    b.power_nets_all = set(b.power_nets)
    # Populations: each channel takes a 12V-2x6 card (the board as drawn) or an 8-pin card (the P stack's primary
    # alone, its settings for 30 A, the secondaries and the 12V-2x6 header left off), with or without its S lane.
    variants = {}
    for name, pops in (("12v2x6-12v2x6", ("P12", "P12")), ("8pin2-8pin", ("P8S", "P8")), ("8pin-riser", ("P8", "R")),
                       ("12v2x6-8pin", ("P12", "P8"))):
        ch = {}
        for c, pop in zip(chans, pops, strict=True):
            ch.update(population(pb, c, pop))
        variants[name] = ch
    info["variants"] = variants
    return b, info


def population(pb: Product, c: dict, pop: str) -> dict:
    """Changes to the drawn board (every part fitted, P as 12V-2x6, S fitted) for one channel's population: "P12"
    (12V-2x6, no S lane), "P8" (one 8-pin lead), "P8S" (two 8-pin leads), "R" (a riser-only card)."""
    b = pb.b
    out = {}
    p_cells, s_cells = c["devices"]["P"], c["devices"]["S"]

    def dnp(ref):
        out[ref] = {"dnp": True}

    def setv(ref, ohms):
        out[ref] = {"value": value_str(ohms, ""), "mpn": series_mpn(RES, ohms)}

    s_off = pop in ("P12", "P8", "R")
    p8 = pop in ("P8", "P8S")
    if s_off:
        for ref in s_cells[0].values():
            dnp(ref)
        dnp(c["js_in"])
        dnp(c["js_out"])
        dnp(c["tvs"][1])
        dnp(c["schottky"][1])
    if p8 or pop == "R":
        for cell in p_cells[1:]:
            for ref in cell.values():
                dnp(ref)
        dnp(c["j12"])
        dnp(c["ntc"])
        setv(p_cells[0]["RIMON"], LANES["P8"]["rimon"])
        setv(p_cells[0]["RILIM"], LANES["P8"]["rilim"])
    else:
        dnp(c["jpa"])
    if pop == "R":
        for ref in p_cells[0].values():
            dnp(ref)
        dnp(c["jpa"])
        dnp(c["tvs"][0])
        dnp(c["schottky"][0])
    del b
    return out


def pcb_extra(b: Board, info: dict) -> dict:
    e = 0.5
    full = rect(e, e, L - e, W - e)
    zones = [{"net": "GND", "layers": ["In1.Cu"], "outline": full, "priority": 0, "clearance": 0.3, "name": "GND In1", "solid": True},
             {"net": "GND", "layers": ["B.Cu"], "outline": full, "priority": 0, "clearance": 0.3, "name": "GND B.Cu", "solid": True},
             {"net": "GND", "layers": ["F.Cu", "In2.Cu"], "outline": full, "priority": 0, "clearance": 0.3, "name": "GND fill", "solid": True}]
    paths = []
    for c in info["channels"]:
        k = c["k"]
        n = c["nets"]
        p_in = [[c["j12"], p] for p in H12.data["pcb"]["power_x"] if int(p) <= 6]
        p_gnd = [[c["j12"], p] for p in H12.data["pcb"]["power_x"] if int(p) > 6]
        fingers_in = [[cell["U"], str(p)] for cell in c["devices"]["P"] for p in (23, 24, 25, 26)]
        fingers_out = [[cell["U"], str(p)] for cell in c["devices"]["P"] for p in (10, 11, 12, 13)]
        pig = b.get(c["pig"])
        pig12 = [[pig.ref, p] for p, net in pig.pads.items() if net == n["P_OUT"]]
        pigg = [[pig.ref, p] for p, net in pig.pads.items() if net == "GND"]
        a = LANE_AMPS["P"]
        paths += [{"net": n["P_IN"], "source": p_in, "sink": fingers_in, "amps": a},
                  {"net": n["P_OUT"], "source": fingers_out, "sink": pig12, "amps": a},
                  {"net": "GND", "source": pigg, "sink": p_gnd, "amps": a}]
        for lane, jin, jout, net_in, net_out in (("S", c["js_in"], c["js_out"], n["S_IN"], n["S_OUT"]),):
            u = c["devices"][lane][0]["U"]
            pins_in = [[jin, p] for p, r in footprints.pcie_pins(H8.id).items() if r == "12V"]
            pins_out = [[jout, p] for p, r in footprints.pcie_pins(H8.id).items() if r == "12V"]
            paths += [{"net": net_in, "source": pins_in, "sink": [[u, str(p)] for p in (23, 24, 25, 26)], "amps": LANE_AMPS[lane]},
                      {"net": net_out, "source": [[u, str(p)] for p in (10, 11, 12, 13)], "sink": pins_out, "amps": LANE_AMPS[lane]}]
        u = c["devices"]["R"][0]["U"]
        paths += [{"net": n["R_OUT"], "source": [[u, str(p)] for p in (10, 11, 12, 13)],
                   "sink": [[c["jr"], p] for p, r in footprints.pcie_pins(H6.id).items() if r == "12V"], "amps": LANE_AMPS["R"]}]
        del k
    jr = info["logic"]["j_rin"]
    paths.append({"net": "R_IN", "source": [[jr, p] for p, r in footprints.pcie_pins(H8.id).items() if r == "12V"],
                  "sink": [[c["devices"]["R"][0]["U"], str(p)] for c in info["channels"] for p in (23, 24, 25, 26)], "amps": 2 * LANE_AMPS["R"]})
    return {
        # Fab-assembled four-layer board (docs/pcb.md, proposed section): finer rules than the hand-soldered house rules.
        "rules": {"track": 0.18, "clear": 0.2, "route_extra": 0.0, "via": [0.8, 0.35], "power_clear": 0.2, "assembly_gap": 0.25,
                  "tall_gap": 1.0, "edge_part": 0.5},
        "netclasses": {},
        "pour_net": "GND", "pour_layers": ["In1.Cu", "B.Cu"], "spoke_lanes": False,
        "fanout": {"nets": ["GND", "+3V3"], "via": [0.8, 0.35], "track": 0.3},
        "stitch_via": [0.8, 0.35],
        "zones_extra": zones, "keepouts_extra": [],
        "power_paths": paths, "copper_temp_c": 85.0, "rise_c_max": 20.0, "copper_pitch_mm": 0.4,
        "outline": notch_outline(),
        "variants": info["variants"],
        "title": "gpucycler: GPU power cycler, two channels",
        "silk": silkscreen(b, info),
    }


# Continuous current per lane for the copper checks: 12V-2x6 600 W, 8-pin 150 W, riser 75 W slot power plus its
# own 3.3 V converter (PCIe CEM; cpayne-cp0231 part.toml).
LANE_AMPS = {"P": 50.0, "S": 12.5, "R": 6.5}


def silkscreen(b: Board, info: dict) -> list[dict]:
    t = []

    def add(text, x, y, rot=0.0, side="top"):
        t.append({"text": text, "xy": [round(x, 3), round(y, 3)], "rot": rot, "side": side})

    for c in info["channels"]:
        k = c["k"]
        X = (lambda x, k=k: mx(k, x))  # noqa: E731
        add(f"CH{k} 12V-2x6 IN", X(X_P12), W - 15.0)
        add(f"CH{k} 8-PIN IN (ALT)", X(X_PALT), W - 22.0)
        add(f"CH{k} 2ND 8-PIN IN", X(X_S), W - 22.0)
        add(f"CH{k} 2ND 8-PIN OUT", X(X_S), 22.0)
        add(f"CH{k} RISER 6-PIN OUT", X(X_R), 22.0)
        pig = b.get(c["pig"])
        at = {p["num"]: p["at"][0] for p in pig.custom["pads"] if p.get("num")}
        for label, want in (("12V", c["nets"]["P_OUT"]), ("GND", "GND"), ("S1-S4", None)):
            xs = [at[n] for n, net in pig.pads.items() if (net == want if want else net and net.startswith(f"P{k}_S"))]
            add(label, pig.x + (min(xs) + max(xs)) / 2, 2.6)
        add(f"CH{k} GPU OUT: 12V YEL x6, GND BLK x6, S1-S4", pig.x + 16.0, 14.4)
    add("RISERS 8-PIN IN", XC, W - 22.0)
    add("LOCK: ON = CHANNEL STAYS ON", XC, 46.0)
    add("1=CH1 2=CH2", XC, 36.4)
    add("gpucycler rev A  2026-12  4 layers 2 oz", XC, 63.2, side="bottom")
    add("3V3 SWDIO SWCLK NRST GND BOOT0", XC, 40.0, side="bottom")
    return t


def model(b: Board, origin: tuple[float, float]) -> list:
    """The board and its connectors as simple bodies, named for the build's parts/<id>.toml [assembly] match."""
    import cadquery as cq

    ox, oy = origin
    t = 1.6
    out = [(cq.Workplane("XY").box(L, W, t, centered=False).translate((ox, oy, 0)), "prod_pcb", cq.Color(0.1, 0.3, 0.12))]

    def box(name, x0, y0, x1, y1, h, color=(0.15, 0.15, 0.15)):
        out.append((cq.Workplane("XY").box(x1 - x0, y1 - y0, h, centered=False).translate((ox + x0, oy + y0, t)), name, cq.Color(*color)))

    for c in b.comps:
        kind = c.meta.get("model")
        if not kind:
            continue
        part = {"12v2x6": H12, "pcie8": H8, "pcie6": H6}[kind]
        w, d = part.dim("body_width") / 2, part.dim("body_depth")
        y0, y1 = (W - d, W) if c.y > W / 2 else (0.0, d)
        box(f"prod_{c.ref}_{kind}", c.x - w, y0, c.x + w, y1, part.dim("body_height"))
    return out
