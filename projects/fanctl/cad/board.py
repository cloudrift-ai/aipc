"""ESP32 fan controller: perfboard layout, netlist, wire list, enclosure and rack checks.

Run with ``hwkit cad`` (``make cad BUILD=fanctl``). Places every component on the
perfboard's 2.54 mm grid, checks the netlist and the firmware's pins against each
other, writes the wire list and the board drawings, builds the printed enclosure
around the board, and checks the board against the fans of each rack that uses it
(airack's Thermaltake CT200 banks and the garage rack's Orion OD254AP fans).

Circuit, per fan channel k (1-4): the fan header's pin 4 (PWM) goes to an NPN
collector; the emitter to ground; the base through 1 kOhm to a GPIO. GPIO high pulls
the PWM line low, so the firmware inverts its output. With the GPIO idle or the
ESP32 unpowered the transistor is off, the fan's own pull-up holds PWM high and the
fan runs at full speed. Pin 3 (tach) is pulled up to 3.3 V by 10 kOhm and goes to a
pulse-counter GPIO. Pins 1 and 2 are ground and +12 V straight from the jack.
The DS18B20 probe's three wires solder straight into the board, with a 4.7 kOhm pull-up
on its data line.

Coordinates (mm): X along the board from its left edge, Y across from its front edge
(the fan header side), Z up from the board's underside; the enclosure moves the
board onto its bosses. Grid holes are (column, row) from the front-left hole,
counted from 0 here and from 1 in the drawings and the wire list.

Outputs in models/: the assembly STEP, assembly-bom.json, board-wiring.md,
board-component-side.svg, board-solder-side.svg and controller-report.json.
"""

from __future__ import annotations

import itertools
import json
import math
import re
from dataclasses import dataclass, field

import cadquery as cq

from hwkit import paths, spec
from hwkit.export import export_print
from hwkit.registry import classify_assembly

OUT = paths.MODELS
OUT.mkdir(parents=True, exist_ok=True)
FIRMWARE = paths.ROOT / "firmware"

BOARD = spec.get("busboard-pad2")
DEVKIT = spec.get("espressif-esp32-s3-devkitc-1")
SOCKET = spec.get("sullins-pptc221lfbn-rc")
BUCK = spec.get("pololu-d24v10f5")
HEADER = spec.get("molex-22-05-7048")  # right-angle KK 254 header with friction lock
HOUSING = spec.get("molex-22-01-3047")  # KK 2695 housing the fan cables are re-pinned into
NPN = spec.get("onsemi-2n3904")
R_BASE = spec.get("yageo-cfr-25jb-52-1k")
R_PULL = spec.get("yageo-cfr-25jb-52-10k")
R_WIRE = spec.get("yageo-cfr-25jb-52-4k7")
CAP = spec.get("panasonic-eeu-fr1e471")
JACK = spec.get("same-sky-pj-005a")
SUPPLY = spec.get("meanwell-gst60a12-p1j")
PROBE = spec.get("adafruit-381-ds18b20-probe")
LIBRARY = spec.load_library()

# --- Design allowances (not part dimensions) ------------------------------------------------
CHANNELS = 4
LEAD_STANDOFF = 1.0  # transistor body and capacitor above the board, on their leads
SCREW_HEAD = (5.5, 2.2)  # M3 pan head diameter and height on the board's mounting holes
WALL = 2.5  # enclosure walls and floor; 2.5 mm is within the jack's 3.2 mm panel limit
LID = 2.5
BOSS_H = 6.0  # board above the floor: room for the wires on the solder side
BOSS_R = 5.25  # 4 mm of plastic around the 2.5 mm pilot (docs/printing.md)
PILOT = 2.5  # M3 thread-forming screw into PETG
POST_R = 5.25  # lid-screw posts in the four inside corners: 4 mm around the pilot
POST_PILOT_DEPTH = 12.0
PAD_R = 0.9  # solder joint on the board's underside, around a pin
MOUNT_KEEPOUT = BOSS_R + PAD_R + 0.25  # no pin within this radius of a mounting hole: boss and solder tails below, M3 head above
WIRE_R = 1.0  # insulated 20 AWG under the board
LID_HOLE = 3.4  # M3 clearance
LID_SCREW = 10.0  # M3 x 10 pan head into the posts
BOARD_SCREW = 6.0  # M3 x 6 pan head with a 0.5 mm washer into the bosses
WASHER_T = 0.5
WALL_FILLET = 5.0  # 45-degree fillet inside the jack wall at the floor
MARGIN_X = 2 * POST_R + 1.0  # board ends clear the corner posts
MARGIN_Y_BACK = 1.0  # board to the back wall (docs/printing.md: at least 0.5 mm)
CUTOUT_CLEAR = 0.5  # per side around a rectangular plug (docs/printing.md)
GRIP_MIN = 3.0  # mated fan housing standing proud of the wall, to pull it by
PROTRUDE_MAX = 3.0  # most the header's lock wall may stand proud of the wall
PROBE_NOTCH_W = PROBE.dim("cable_diameter") + 0.5  # a cable tie inside the wall is the strain relief; the lid tab only closes the notch
LIP = (3.0, 1.6, 0.3)  # lid locating lip: height, thickness, clearance to the walls per side
TAB_CLEAR = 0.25  # lid tab or skirt in its wall opening, per side (docs/printing.md snug fit)
SKIRT_GAP = 0.2  # lid skirt above the lowered front wall
NOTCH_CHAMFER = 1.0  # 45-degree chamfer on the probe notch's inner and outer floor edges
EAR = (14.0, 14.0, 4.0)  # four mounting ears at the floor corners: width (Y), reach (X), thickness
EAR_HOLE = 4.5  # M4 or #8 screw
LID_GAP = 2.0  # clearance from the tallest part to the lid's underside
DC_PLUG_D, DC_PLUG_L = 12.0, 45.0  # plug overmould and strain relief outside the wall, until measured
FAN_CABLE = 20.0  # fan cable bending away from the plug outside the wall
DEVKIT_W = 0.8  # DevKit running continuously: ESP32-S3 receiving on Wi-Fi (about 0.1 A at 3.3 V), the LDO's drop, CP2102N, LEDs
CONTACT_OHM = 0.02  # per power contact (jack, KK pin), until measured; neither datasheet gives one
WIRE_OHM_PER_M = 0.0333  # 20 AWG copper at 20 C
AMBIENT_MAX = 45.0  # hottest air the box sits in: rack exhaust or a summer garage


def grid_xy(c: int, r: int) -> tuple[float, float]:
    p = BOARD.dim("pitch")
    return BOARD.dim("first_hole_x") + c * p, BOARD.dim("first_hole_y") + r * p


COLS, ROWS = int(BOARD.dim("columns")), int(BOARD.dim("rows"))
P = BOARD.dim("pitch")
T = BOARD.dim("thickness")
BL, BW = BOARD.dim("length"), BOARD.dim("width")
assert abs(grid_xy(COLS - 1, 0)[0] - (BL - BOARD.dim("first_hole_x"))) < 0.05, "grid not centred along the board"
assert abs(grid_xy(0, ROWS - 1)[1] - (BW - BOARD.dim("first_hole_y"))) < 0.05, "grid not centred across the board"

MOUNTS = [(mx, my) for mx in (BOARD.dim("mount_hole_x"), BL - BOARD.dim("mount_hole_x"))
          for my in (BOARD.dim("mount_hole_y"), BW - BOARD.dim("mount_hole_y"))]


def box(x0, x1, y0, y1, z0, z1) -> cq.Workplane:
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl_z(x, y, z0, h, d) -> cq.Workplane:
    return cq.Workplane("XY").circle(d / 2).extrude(h).translate((x, y, z0))


def cyl_axis(x0, y0, z, length, d, axis) -> cq.Workplane:
    """Cylinder of diameter d lying along X or Y from (x0, y0), axis at height z."""
    if axis == "x":
        return cq.Workplane("YZ").circle(d / 2).extrude(length).translate((x0, y0, z))
    return cq.Workplane("XZ").circle(d / 2).extrude(-length).translate((x0, y0, z))


@dataclass
class Comp:
    ref: str  # assembly instance name and drawing label
    part: str
    pins: dict[str, tuple[int, int]]  # pin name -> grid hole
    body: cq.Workplane
    lead: float  # widest dimension of a lead or tail, which must pass a board hole
    label: str = ""
    nc: set[str] = field(default_factory=set)  # pins deliberately left unconnected


COMPS: list[Comp] = []


def add(comp: Comp) -> Comp:
    COMPS.append(comp)
    return comp


# --- Footprints ------------------------------------------------------------------------------
def axial(ref, part, c, r, axis, label):
    """Axial resistor flat on the board, leads bent to the 0.4 in pitch; pin "1" at (c, r)."""
    span = round(part.dim("lead_pitch") / P)
    assert abs(span * P - part.dim("lead_pitch")) < 0.05, (ref, "lead pitch off the grid")
    c2, r2 = (c + span, r) if axis == "x" else (c, r + span)
    (x1, y1), (x2, y2) = grid_xy(c, r), grid_xy(c2, r2)
    d, length = part.dim("body_diameter"), part.dim("body_length")
    mid = ((x1 + x2) / 2, (y1 + y2) / 2)
    if axis == "x":
        body = cyl_axis(mid[0] - length / 2, mid[1], T + d / 2, length, d, "x")
    else:
        body = cyl_axis(mid[0], mid[1] - length / 2, T + d / 2, length, d, "y")
    return add(Comp(ref, part.id, {"1": (c, r), "2": (c2, r2)}, body, part.dim("lead_diameter"), label))


def to92(ref, c, r, label):
    """TO-92, leads spread to 2.54 mm in a row along X, flat face toward the back (+Y).

    Seen from the flat face the leads are E, B, C left to right; from the back that is
    E at the highest X, so C sits at column c and E at c + 2.
    """
    x, y = grid_xy(c + 1, r)
    w, t, h = NPN.dim("body_width"), NPN.dim("body_thickness"), NPN.dim("body_height")
    body = box(x - w / 2, x + w / 2, y - t / 2, y + t / 2, T + LEAD_STANDOFF, T + LEAD_STANDOFF + h)
    assert NPN.dim("lead_pitch_formed_min") <= P <= NPN.dim("lead_pitch_formed_max"), "TO-92 leads cannot be formed to the grid"
    lead = math.hypot(NPN.dim("lead_width"), NPN.dim("lead_thickness"))
    return add(Comp(ref, NPN.id, {"C": (c, r), "B": (c + 1, r), "E": (c + 2, r)}, body, lead, label))


def fan_header(ref, c, r, label):
    """Right-angle 4-pin KK header, tails in row r, mating face toward the front edge (-Y).

    Lock wall on top. Seen from the front with the wall up, fan pin 1 (GND) is the
    right-hand pin, so pins 4..1 run left to right from column c.
    """
    xs = [grid_xy(c + i, r)[0] for i in range(4)]
    _, y_tail = grid_xy(c, r)
    xm = (xs[0] + xs[-1]) / 2
    length = HEADER.dim("length")
    face = y_tail - HEADER.dim("tail_row_to_face")  # datum C, where the housing seats
    wafer = box(xm - length / 2, xm + length / 2, face, face + HEADER.dim("wafer_depth"), T, T + HEADER.dim("body_height"))
    top = T + HEADER.dim("body_height")
    wall = box(xm - length / 2, xm + length / 2, face - HEADER.dim("wall_length"), face, top - HEADER.dim("wall_thickness"), top)
    axis = T + HEADER.dim("mating_axis_height")
    pins = box(xs[0] - 0.4, xs[-1] + 0.4, face - HEADER.dim("pin_length_mating"), face, axis - 0.4, axis + 0.4)
    tails = box(xs[0] - 0.4, xs[-1] + 0.4, face + HEADER.dim("wafer_depth"), y_tail + 0.4, T, axis + 0.4)
    body = wafer.union(wall).union(pins).union(tails)
    names = {c + 3: "1", c + 2: "2", c + 1: "3", c: "4"}
    return add(Comp(ref, HEADER.id, {names[cc]: (cc, r) for cc in range(c, c + 4)}, body, HEADER.dim("pin_diagonal"), label))


def radial_cap(ref, c, r, label):
    """Radial electrolytic standing on its leads, + at (c, r), - toward +X."""
    span = round(CAP.dim("lead_spacing") / P)
    assert abs(span * P - CAP.dim("lead_spacing")) < 0.3, "capacitor lead spacing off the grid"
    (x1, y), (x2, _) = grid_xy(c, r), grid_xy(c + span, r)
    body = cyl_z((x1 + x2) / 2, y, T + LEAD_STANDOFF, CAP.dim("length"), CAP.dim("diameter"))
    return add(Comp(ref, CAP.id, {"+": (c, r), "-": (c + span, r)}, body, CAP.dim("lead_diameter"), label))


def socket(ref, c, r, label):
    """1 x 22 socket along X from column c."""
    n = int(SOCKET.dim("positions"))
    (x0, y), (x1, _) = grid_xy(c, r), grid_xy(c + n - 1, r)
    xm, length, width = (x0 + x1) / 2, SOCKET.dim("length"), SOCKET.dim("width")
    body = box(xm - length / 2, xm + length / 2, y - width / 2, y + width / 2, T, T + SOCKET.dim("insulator_height"))
    pins = {str(i + 1): (c + i, r) for i in range(n)}
    tail = math.hypot(SOCKET.dim("tail_width"), SOCKET.dim("tail_thickness"))
    return add(Comp(ref, SOCKET.id, pins, body, tail, label))


def regulator(ref, c, r, label):
    """D24V10F5 flat on its header, pin edge toward the back, board reaching toward the front.

    Seen from the component side with the pin edge toward the viewer, the pins are PG,
    SHDN, VIN, GND, VOUT left to right (VOUT at the inductor end). With the pin edge
    away from the front, VOUT is at the left, column c.
    """
    names = ["VOUT", "GND", "VIN", "SHDN", "PG"]
    assert len(names) == int(BUCK.dim("pin_count"))
    pins = {n: (c + i, r) for i, n in enumerate(names)}
    x0 = grid_xy(c, r)[0] - BUCK.dim("pin_first_offset")
    y_edge = grid_xy(c, r)[1] + BUCK.dim("pin_row_offset")
    z0 = T + BUCK.dim("header_spacer_height")
    pcb = box(x0, x0 + BUCK.dim("width"), y_edge - BUCK.dim("length"), y_edge, z0, z0 + BUCK.dim("pcb_thickness"))
    parts_top = box(x0, x0 + BUCK.dim("width"), y_edge - BUCK.dim("length"), y_edge, z0 + BUCK.dim("pcb_thickness"),
                    z0 + BUCK.dim("pcb_thickness") + BUCK.dim("height"))
    spacer = box(x0, x0 + BUCK.dim("width"), y_edge - 2 * BUCK.dim("pin_row_offset"), y_edge, T, z0)
    body = pcb.union(parts_top).union(spacer)
    return add(Comp(ref, BUCK.id, pins, body, 0.0, label, nc={"SHDN", "PG"}))


# --- Placement -------------------------------------------------------------------------------
# Fan channels along the front edge, eight columns each from column 5.
CH_COL0, CH_PITCH, HEADER_ROW, Q_ROW, R_ROW0 = 5, 8, 1, 5, 7
# DevKit: J1 (signals) toward the front on row 18, J3 on the row the 22.86 mm spacing gives,
# pin 1 at column 0 so the antenna overhangs the board's left edge, away from the copper.
DK_COL, J1_ROW = 0, 17
row_cells = round(DEVKIT.dim("header_row_spacing") / P)
assert abs(row_cells * P - DEVKIT.dim("header_row_spacing")) < 0.05, "DevKit rows off the 2.54 mm grid"
J3_ROW = J1_ROW + row_cells

fans = []
for k in range(CHANNELS):
    b = CH_COL0 + k * CH_PITCH
    n = k + 1
    fans.append({
        "header": fan_header(f"fan_header_{n}", b, HEADER_ROW, f"FAN{n}"),
        "npn": to92(f"npn_{n}", b, Q_ROW, f"Q{n}"),  # collector under the PWM pin
        # Base resistor: pin 2 to the base, pin 1 toward the GPIO.
        "r_base": axial(f"r_base_{n}", R_BASE, b + 1, R_ROW0, "y", f"R{n}"),
        # Tach pull-up: pin 1 to the tach line, pin 2 to 3.3 V.
        "r_tach": axial(f"r_tach_{n}", R_PULL, b + 3, R_ROW0, "y", f"R{n + 4}"),
    })
sock_j1 = socket("socket_j1", DK_COL, J1_ROW, "J1 socket")
sock_j3 = socket("socket_j3", DK_COL, J3_ROW, "J3 socket")
r_wire = axial("r_onewire", R_WIRE, 3, 12, "y", "R9")
reg = regulator("regulator", 28, 20, "U2 5 V")
cap = radial_cap("cap_bulk", 34, 24, "C1")
# Leads from outside the board: the jack in the right wall, and the probe through the left wall.
PADS = {"jack": {"+": (37, 14), "-": (37, 16)},
        "probe": {"GND": (1, 8), "DQ": (1, 9), "VDD": (1, 10)}}

# --- Netlist ---------------------------------------------------------------------------------
# DevKit pins by header and number: (socket, pin) -> signal, from the J1/J3 tables in its spec.
J1 = {1: "3V3", 2: "3V3", 4: "GPIO4", 5: "GPIO5", 6: "GPIO6", 7: "GPIO7", 8: "GPIO15", 9: "GPIO16",
      10: "GPIO17", 11: "GPIO18", 12: "GPIO8", 21: "5V", 22: "GND"}
PWM_GPIO = ["GPIO4", "GPIO5", "GPIO6", "GPIO7"]
TACH_GPIO = ["GPIO15", "GPIO16", "GPIO17", "GPIO18"]
ONEWIRE_GPIO = "GPIO8"
j1_pin = {sig: n for n, sig in J1.items() if sig not in ("3V3",)}
j1_pin["3V3"] = 1


def pin(comp: Comp, name: str) -> tuple[str, str]:
    return comp.ref, name


NETS: dict[str, list[tuple[str, str]]] = {
    "+12V": [("jack", "+"), pin(cap, "+"), pin(reg, "VIN")],
    "GND": [("jack", "-"), pin(cap, "-"), pin(reg, "GND"), pin(sock_j1, str(j1_pin["GND"])), ("probe", "GND")],
    "+5V": [pin(reg, "VOUT"), pin(sock_j1, str(j1_pin["5V"]))],
    "+3V3": [pin(sock_j1, str(j1_pin["3V3"])), pin(r_wire, "2"), ("probe", "VDD")],
    "1-WIRE": [pin(sock_j1, str(j1_pin[ONEWIRE_GPIO])), pin(r_wire, "1"), ("probe", "DQ")],
}
for k, f in enumerate(fans):
    n = k + 1
    NETS["+12V"].append(pin(f["header"], "2"))
    NETS["GND"] += [pin(f["header"], "1"), pin(f["npn"], "E")]
    NETS["+3V3"].append(pin(f["r_tach"], "2"))
    NETS[f"PWM{n}"] = [pin(f["header"], "4"), pin(f["npn"], "C")]
    NETS[f"BASE{n}"] = [pin(f["npn"], "B"), pin(f["r_base"], "2")]
    NETS[f"GPIO-PWM{n}"] = [pin(f["r_base"], "1"), pin(sock_j1, str(j1_pin[PWM_GPIO[k]]))]
    NETS[f"TACH{n}"] = [pin(f["header"], "3"), pin(f["r_tach"], "1"), pin(sock_j1, str(j1_pin[TACH_GPIO[k]]))]
POWER_NETS = {"+12V", "GND"}
POWER_GAUGE = int(LIBRARY["fanctl-board-wiring"].dim("power_wire_gauge"))

# --- Board checks ----------------------------------------------------------------------------
holes: dict[tuple[int, int], tuple[str, str]] = {}
for comp in COMPS:
    for name, (c, r) in comp.pins.items():
        assert 0 <= c < COLS and 0 <= r < ROWS, (comp.ref, name, "off the grid", (c, r))
        assert (c, r) not in holes, ("two pins in one hole", (c, r), holes[(c, r)], (comp.ref, name))
        holes[(c, r)] = (comp.ref, name)
        x, y = grid_xy(c, r)
        for mx, my in MOUNTS:
            assert math.hypot(x - mx, y - my) >= MOUNT_KEEPOUT, (comp.ref, name, "inside a mounting hole keepout")
    assert comp.lead < BOARD.dim("hole_diameter"), (comp.ref, "lead or tail too wide for the board's holes",
                                                    round(comp.lead, 2), BOARD.dim("hole_diameter"))
for owner, pads in PADS.items():
    for name, (c, r) in pads.items():
        assert (c, r) not in holes, (owner, name, "pad on a component pin")
        holes[(c, r)] = (owner, name)

comp_by_ref = {c.ref: c for c in COMPS}


def hole_of(ref: str, name: str) -> tuple[int, int]:
    return PADS[ref][name] if ref in PADS else comp_by_ref[ref].pins[name]


seen = {}
for net, members in NETS.items():
    assert len(members) >= 2, (net, "a net needs two pins")
    for m in members:
        assert m not in seen, ("pin in two nets", m, seen.get(m), net)
        seen[m] = net
for comp in COMPS:
    for name in comp.pins:
        if comp.ref.startswith("socket_"):
            continue  # unused DevKit pins stay unconnected
        assert (comp.ref, name) in seen or name in comp.nc, (comp.ref, name, "pin in no net")
for owner, pads in PADS.items():
    for name in pads:
        assert (owner, name) in seen, (owner, name, "pad in no net")

# The firmware must use exactly the board's pins.
common = (FIRMWARE / "common.yaml").read_text()
fw_pwm = dict(re.findall(r"id: pwm_(\d)\n\s+pin: (GPIO\d+)", common))
fw_tach = dict(re.findall(r"id: rpm_(\d)\n(?:.*\n){1,2}?\s+pin: \{ number: (GPIO\d+)", common))
fw_wire = re.findall(r"one_wire:\n\s+- platform: gpio\n\s+pin: (GPIO\d+)", common)
assert fw_pwm == {str(k + 1): g for k, g in enumerate(PWM_GPIO)}, ("firmware PWM pins differ from the board", fw_pwm)
assert fw_tach == {str(k + 1): g for k, g in enumerate(TACH_GPIO)}, ("firmware tach pins differ from the board", fw_tach)
assert fw_wire == [ONEWIRE_GPIO], ("firmware 1-Wire pin differs from the board", fw_wire)
fw_freq = float(re.search(r"frequency: (\d+) Hz", common).group(1))
assert all(f"frequency: {int(fw_freq)} Hz" in block for block in common.split("- platform: ledc")[1:]), "PWM outputs differ in frequency"
assert "inverted: true" in common, "the NPN stage inverts: the firmware outputs must be inverted"
assert PROBE.dim("pullup") == R_WIRE.dim("resistance"), "1-Wire pull-up differs from the probe datasheet's"


# --- Wire list -------------------------------------------------------------------------------
def mst(points: list[tuple[int, int]]) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """Shortest wiring tree by grid (Manhattan) length: one wire per edge."""
    done, edges = {points[0]}, []
    while len(done) < len(points):
        a, b = min(((a, b) for a in done for b in points if b not in done),
                   key=lambda e: (abs(e[0][0] - e[1][0]) + abs(e[0][1] - e[1][1]), e))
        edges.append((a, b))
        done.add(b)
    return edges


def label(h: tuple[int, int]) -> str:
    return f"C{h[0] + 1}-R{h[1] + 1}"


WIRES = []
for net, members in NETS.items():
    pts = sorted({hole_of(*m) for m in members})
    for a, b in mst(pts):
        (xa, ya), (xb, yb) = grid_xy(*a), grid_xy(*b)
        WIRES.append({"net": net, "from": a, "to": b, "length_mm": round(abs(xa - xb) + abs(ya - yb), 1),
                      "power": net in POWER_NETS})



def seg_dist(p, a, b) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


for w in WIRES:  # no wire under the board may cross a boss
    a, b = grid_xy(*w["from"]), grid_xy(*w["to"])
    for m in MOUNTS:
        assert seg_dist(m, a, b) >= BOSS_R + WIRE_R, (w["net"], label(w["from"]), label(w["to"]), "wire over a board boss")

# --- DevKit, jack and enclosure geometry ------------------------------------------------------
sx0, sy1 = grid_xy(DK_COL, J1_ROW)
dk_pin1_x = sx0
dk_front = sy1 - DEVKIT.dim("header_row_offset")  # J1-side long edge
dk_left = dk_pin1_x - (DEVKIT.dim("pcb_length") - DEVKIT.dim("header_first_pin_offset"))
dk_right = dk_left + DEVKIT.dim("pcb_length")
dk_z0 = T + SOCKET.dim("insulator_height") + DEVKIT.dim("header_spacer_height")
dk_z1 = dk_z0 + DEVKIT.dim("pcb_thickness")
devkit = box(dk_left, dk_right, dk_front, dk_front + DEVKIT.dim("pcb_width"), dk_z0, dk_z1)
mod_y0 = dk_front + DEVKIT.dim("module_offset")
devkit = devkit.union(box(dk_left - DEVKIT.dim("module_overhang"), dk_left - DEVKIT.dim("module_overhang") + DEVKIT.dim("module_length"),
                          mod_y0, mod_y0 + DEVKIT.dim("module_width"), dk_z1, dk_z1 + DEVKIT.dim("module_height")))
devkit = devkit.union(box(dk_left, dk_right, dk_front, dk_front + DEVKIT.dim("pcb_width"), dk_z1, dk_z1 + DEVKIT.dim("top_height")))
for sy in (sy1, sy1 + DEVKIT.dim("header_row_spacing")):  # the DevKit's own header spacers, resting on the sockets
    devkit = devkit.union(box(grid_xy(DK_COL, 0)[0] - P / 2, grid_xy(DK_COL + 21, 0)[0] + P / 2,
                              sy - P / 2, sy + P / 2, dk_z0 - DEVKIT.dim("header_spacer_height"), dk_z0))
assert abs(grid_xy(DK_COL + 21, 0)[0] - (dk_right - DEVKIT.dim("header_last_pin_offset"))) < 0.1, "DevKit pin 22 off its drawing position"
antenna_left = dk_left - DEVKIT.dim("module_overhang")
assert antenna_left < 0, ("the antenna should overhang the board's left edge, clear of the copper", round(antenna_left, 2))

screw_heads = [cyl_z(mx, my, T, SCREW_HEAD[1], SCREW_HEAD[0]) for mx, my in MOUNTS]

# --- Enclosure -------------------------------------------------------------------------------
# Everything used in operation plugs in from outside with the lid on (docs/printing.md, "Enclosures
# for boards"): the fan headers face the front wall through plug-sized cutouts, the jack sits in a
# slot in the right wall, and only the probe lead stays attached, clamped by a lid tab.
top_parts = max(c.body.val().BoundingBox().zmax for c in COMPS)
top_parts = max(top_parts, devkit.val().BoundingBox().zmax)
inside_h = BOSS_H + top_parts + LID_GAP

# Front wall from the right-angle headers: its outer face flush with the lock walls' tips, unless the
# mated housing would then stand less than GRIP_MIN proud of it; then the headers come forward.
y_tail = grid_xy(0, HEADER_ROW)[1]
face_c = y_tail - HEADER.dim("tail_row_to_face")  # where the housing seats, board coordinates
tip = y_tail - HEADER.dim("tail_row_to_front")  # the lock wall's tip
assert face_c <= 0, "the board must stop at or behind the header's seating face, or the housing can't seat"
wafer_on_board = face_c + HEADER.dim("wafer_depth")
assert wafer_on_board >= HEADER.dim("wafer_depth") / 2, ("too little of the header wafer rests on the board", round(wafer_on_board, 2))
housing_len = HOUSING.dim("height")  # along the plug axis, mating face to wire end
protrude = max(0.0, GRIP_MIN - (housing_len - (face_c - tip)))
assert protrude <= PROTRUDE_MAX, ("fan headers would stand too far out of the wall", round(protrude, 2))
BY = -tip - protrude  # outer front face at Y = 0
MARGIN_Y_FRONT = BY - WALL
assert MARGIN_Y_FRONT >= 0.5, ("board too near the front wall", MARGIN_Y_FRONT)
grip = housing_len - (face_c - tip) + protrude  # mated housing proud of the outer face
IL, IW = BL + 2 * MARGIN_X, BW + MARGIN_Y_FRONT + MARGIN_Y_BACK  # inside length and width
OL, OW, OH = IL + 2 * WALL, IW + 2 * WALL, WALL + inside_h  # outer, without the lid
BX, BZ = WALL + MARGIN_X, WALL + BOSS_H  # board's front-left-bottom corner in the enclosure
BOARD_TOP = BZ + T
assert antenna_left + BX >= WALL + 1.0, "antenna against the left wall"


def at_board(shape: cq.Workplane) -> cq.Workplane:
    return shape.translate((BX, BY, BZ))


# Mated fan housings: along the plug axis from the seating face out through the wall; across the row,
# the ramp side toward the lock wall (up).
axis_z = BOARD_TOP + HEADER.dim("mating_axis_height")
house_z0 = axis_z - HOUSING.dim("axis_to_back_face")  # the back face runs below the board's top, in front of its edge
house_z1 = house_z0 + HOUSING.dim("width")  # over the polarizing ribs, which stand past the lock wall's ends
assert HOUSING.dim("axis_to_ramp_face") + HOUSING.dim("ramp_height") <= HEADER.dim("wall_inner_offset") + 0.05, \
    "the fan housing's ramp side doesn't fit under the header's lock wall"
FAN_CUTS = []  # (x centre, width, z bottom, z top) per header, enclosure coordinates
for f in fans:
    hb = f["header"].body.val().BoundingBox()
    xc = BX + (hb.xmin + hb.xmax) / 2
    w = max(HEADER.dim("length"), HOUSING.dim("length")) + 2 * CUTOUT_CLEAR
    z0 = min(house_z0, BOARD_TOP) - CUTOUT_CLEAR
    z1 = max(house_z1, BOARD_TOP + HEADER.dim("body_height")) + CUTOUT_CLEAR
    FAN_CUTS.append((xc, w, z0, z1))
Z_SPLIT = max(z1 for _, _, _, z1 in FAN_CUTS)  # the front wall's top between the corner posts; the lid's skirt above
SKIRT_X0, SKIRT_X1 = WALL + 2 * POST_R, OL - WALL - 2 * POST_R  # the full-height corner sections stay
assert all(SKIRT_X0 + 3.0 <= x - w / 2 and x + w / 2 <= SKIRT_X1 - 3.0 for x, w, _, _ in FAN_CUTS), "fan notch too near a corner section"
webs = [b[0] - b[1] / 2 - (a[0] + a[1] / 2) for a, b in zip(FAN_CUTS, FAN_CUTS[1:])]
assert min(webs) >= 4.0, ("wall between fan cutouts too thin", min(webs))

# Jack: a slot down from the right wall's top to the bushing, opposite the jack's pads. It drops in with
# the board; washer and nut clamp it to the wall outside; a lid tab fills the slot above the bushing.
jack_y = BY + (grid_xy(*PADS["jack"]["+"])[1] + grid_xy(*PADS["jack"]["-"])[1]) / 2
# As high as the lid's lip allows, so the lid tab above the bushing stays a short stub.
jack_z = OH - LIP[0] - JACK.dim("body_height") / 2 - 0.5
assert jack_z - JACK.dim("body_height") / 2 >= BOARD_TOP + 1.0, "jack body down on the board"
jack_body = box(OL - WALL - JACK.dim("depth_behind_panel"), OL - WALL, jack_y - JACK.dim("body_width") / 2,
                jack_y + JACK.dim("body_width") / 2, jack_z - JACK.dim("body_height") / 2, jack_z + JACK.dim("body_height") / 2)
hole_d = JACK.dim("panel_hole_diameter")
bushing_end = OL - WALL + JACK.dim("thread_length")
jack_bushing = (cq.Workplane("YZ").circle(JACK.dim("thread_major_diameter") / 2).extrude(JACK.dim("thread_length"))
                .translate((OL - WALL, jack_y, jack_z)))
jack_inner = jack_body
jack_body = jack_body.union(jack_bushing)
assert bushing_end >= OL + JACK.dim("washer_thickness") + JACK.dim("nut_thickness"), "thread too short for washer and nut"
assert WALL <= JACK.dim("panel_thickness_max"), "wall too thick for the jack's thread"
assert JACK.dim("washer_od") >= hole_d + 2.0, "the washer must bear on the wall beside the slot"

# Probe lead: a notch down from the left wall's top to just below the lid's lip; a short lid tab closes it
# above the lead, and a cable tie round the lead inside the wall takes any pull.
# Inside, the lead drops from the notch to its pads on the board.
probe_y = BY + grid_xy(*PADS["probe"]["DQ"])[1]
probe_z0 = OH - LIP[0] - PROBE.dim("cable_diameter") - 0.5  # notch floor; the lead's top stays under the lip
probe_r = PROBE_NOTCH_W / 2

POSTS = [(px, py) for px in (WALL + POST_R, OL - WALL - POST_R) for py in (WALL + POST_R, OW - WALL - POST_R)]
BOSS_PILOT_DEPTH = BOSS_H - 1.0  # stops 1 mm above the floor
# Screws: thread engagement, and at least 1 mm short of each pilot's bottom.
lid_engage = LID_SCREW - LID
board_engage = BOARD_SCREW - T - WASHER_T
assert lid_engage <= POST_PILOT_DEPTH - 1.0, ("lid screw bottoms out", lid_engage, POST_PILOT_DEPTH)
assert board_engage <= BOSS_PILOT_DEPTH - 1.0, ("board screw bottoms out", board_engage, BOSS_PILOT_DEPTH)
assert lid_engage >= 6.0 and board_engage >= 3.5, ("too little thread", lid_engage, board_engage)
# At least 4 mm of plastic around every pilot (docs/printing.md).
assert BOSS_R - PILOT / 2 >= 4.0 and POST_R - PILOT / 2 >= 4.0, "boss or post wall under 4 mm"
# Four ears at the floor corners, two each side of the centre of mass, for a wall in any orientation.
EAR_HOLES = [(x, y) for x in (-EAR[1] / 2, OL + EAR[1] / 2) for y in (EAR[0] / 2, OW - EAR[0] / 2)]


def pointed_window(xc, w, z0, z1, y0, y1) -> cq.Workplane:
    """Rectangular opening with a 45-degree pointed top, so it prints without a bridge."""
    pts = [(xc - w / 2, z0), (xc + w / 2, z0), (xc + w / 2, z1), (xc, z1 + w / 2), (xc - w / 2, z1)]
    return cq.Workplane("XZ").polyline(pts).close().extrude(-(y1 - y0)).translate((0, y0, 0))


def enclosure_base() -> cq.Workplane:
    """Tray in enclosure coordinates: floor at Z = 0, open top."""
    shell = box(0, OL, 0, OW, 0, OH).cut(box(WALL, OL - WALL, WALL, OW - WALL, WALL, OH + 1))
    # Lid posts in the inside corners: a square with its inner corner rounded, meeting both walls square-on.
    for px, py in POSTS:
        sx = 1 if px < OL / 2 else -1
        sy = 1 if py < OW / 2 else -1
        cx, cy = px - sx * POST_R, py - sy * POST_R  # the inside corner of the walls
        post = cyl_z(px, py, WALL, inside_h, 2 * POST_R)
        post = post.union(box(min(cx, px + sx * POST_R), max(cx, px + sx * POST_R), min(cy, py), max(cy, py), WALL, OH))
        post = post.union(box(min(cx, px), max(cx, px), min(cy, py + sy * POST_R), max(cy, py + sy * POST_R), WALL, OH))
        shell = shell.union(post).cut(cyl_z(px, py, OH - POST_PILOT_DEPTH, POST_PILOT_DEPTH + 0.01, PILOT))
    # Board bosses under the mounting holes. Up to the board's underside each fills its corner out to both
    # walls and past the lid post's rounded corner, so no crevice is left between them.
    for mx, my in MOUNTS:
        x, y = BX + mx, BY + my
        wall_x = WALL if x < OL / 2 else OL - WALL
        wall_y = WALL if y < OW / 2 else OW - WALL
        far_x = x if abs(x - wall_x) >= 2 * POST_R else wall_x + (1 if x < OL / 2 else -1) * 2 * POST_R
        far_y = y if abs(y - wall_y) >= 2 * POST_R else wall_y + (1 if y < OW / 2 else -1) * 2 * POST_R
        boss = cyl_z(x, y, WALL, BOSS_H, 2 * BOSS_R)
        boss = boss.union(box(x - BOSS_R, x + BOSS_R, min(y, wall_y), max(y, wall_y), WALL, BZ))
        boss = boss.union(box(min(far_x, wall_x), max(far_x, wall_x), min(far_y, wall_y), max(far_y, wall_y), WALL, BZ))
        shell = shell.union(boss).cut(cyl_z(x, y, BZ - BOSS_PILOT_DEPTH, BOSS_PILOT_DEPTH + 0.01, PILOT))
    # Fillet inside the jack wall at the floor, between the posts: stiffens the wall against plug forces.
    fillet = (cq.Workplane("XZ").polyline([(OL - WALL, WALL), (OL - WALL - WALL_FILLET, WALL), (OL - WALL, WALL + WALL_FILLET)])
              .close().extrude(-(OW - 2 * WALL - 4 * POST_R)).translate((0, WALL + 2 * POST_R, 0)))
    shell = shell.union(fillet)
    # Front wall: between the corner posts it stops at the top of the fan openings, which are notches
    # from there down, so the board drops in with its headers. The lid's skirt closes the wall above.
    shell = shell.cut(box(SKIRT_X0, SKIRT_X1, -1.0, WALL + 0.01, Z_SPLIT, OH + 1))
    for xc, w, z0, z1 in FAN_CUTS:
        shell = shell.cut(box(xc - w / 2, xc + w / 2, -1.0, WALL + 0.01, z0, Z_SPLIT + 1))
    # Probe notch in the left wall: flat floor with 45-degree chamfers on both floor edges, no fins.
    notch = box(-1, WALL + 1, probe_y - probe_r, probe_y + probe_r, probe_z0, OH + 1)
    for x_edge, sx in ((0.0, 1), (WALL, -1)):
        tri = [(x_edge, probe_z0 - NOTCH_CHAMFER), (x_edge + sx * NOTCH_CHAMFER, probe_z0), (x_edge, probe_z0)]
        notch = notch.union(cq.Workplane("XZ").polyline(tri).close().extrude(-PROBE_NOTCH_W).translate((0, probe_y - probe_r, 0)))
    shell = shell.cut(notch)
    # Jack slot in the right wall, open at the top.
    slot = box(OL - WALL - 1, OL + 1, jack_y - hole_d / 2, jack_y + hole_d / 2, jack_z, OH + 1)
    slot = slot.union(cq.Workplane("YZ").circle(hole_d / 2).extrude(WALL + 2).translate((OL - WALL - 1, jack_y, jack_z)))
    shell = shell.cut(slot)
    # Mounting ears at the four floor corners.
    for hx, hy in EAR_HOLES:
        x0 = -EAR[1] if hx < 0 else OL
        y0 = 0.0 if hy < OW / 2 else OW - EAR[0]
        shell = shell.union(box(x0, x0 + EAR[1], y0, y0 + EAR[0], 0, EAR[2])).cut(cyl_z(hx, hy, -1, EAR[2] + 2, EAR_HOLE))
    return shell


def enclosure_lid() -> cq.Workplane:
    """Lid in assembly position: plate on the wall tops, locating lip and slot tabs hanging below."""
    lid = box(0, OL, 0, OW, OH, OH + LID)
    lip_h, lip_t, lip_c = LIP
    outer = box(WALL + lip_c, OL - WALL - lip_c, WALL + lip_c, OW - WALL - lip_c, OH - lip_h, OH)
    inner = box(WALL + lip_c + lip_t, OL - WALL - lip_c - lip_t, WALL + lip_c + lip_t, OW - WALL - lip_c - lip_t, OH - lip_h - 1, OH + 1)
    lip = outer.cut(inner)
    for px, py in POSTS:  # the lip stops short of each corner post
        gap = POST_R + lip_c + 0.5
        x0, x1 = (0.0, px + gap) if px < OL / 2 else (px - gap, OL)
        y0, y1 = (0.0, py + gap) if py < OW / 2 else (py - gap, OW)
        lip = lip.cut(box(x0, x1, y0, y1, OH - lip_h - 1, OH + 1))
    lid = lid.union(lip)
    # Front skirt: the wall above the fan notches, between the corner sections, joined to the front lip
    # above the lip's bottom so no slit is left between them.
    lid = lid.union(box(SKIRT_X0 + TAB_CLEAR, SKIRT_X1 - TAB_CLEAR, 0.0, WALL, Z_SPLIT + SKIRT_GAP, OH))
    lid = lid.union(box(SKIRT_X0 + TAB_CLEAR, SKIRT_X1 - TAB_CLEAR, WALL - 0.01, WALL + lip_c + lip_t, OH - lip_h, OH))
    # Tabs closing the jack slot above the bushing and the probe notch above the lead, each joined to the
    # lip above the lip's bottom (clear of the jack's flange below it).
    jy0, jy1 = jack_y - hole_d / 2 + TAB_CLEAR, jack_y + hole_d / 2 - TAB_CLEAR
    lid = lid.union(box(OL - WALL + TAB_CLEAR, OL - TAB_CLEAR, jy0, jy1, jack_z + hole_d / 2 + TAB_CLEAR, OH))
    lid = lid.union(box(OL - WALL - lip_c - lip_t, OL - WALL + TAB_CLEAR + 0.01, jy0, jy1, OH - lip_h, OH))
    py0, py1 = probe_y - probe_r + TAB_CLEAR, probe_y + probe_r - TAB_CLEAR
    lid = lid.union(box(TAB_CLEAR, WALL - TAB_CLEAR, py0, py1, probe_z0 + PROBE.dim("cable_diameter") + 0.3, OH))
    lid = lid.union(box(WALL - TAB_CLEAR - 0.01, WALL + lip_c + lip_t, py0, py1, OH - lip_h, OH))
    for px, py in POSTS:
        lid = lid.cut(cyl_z(px, py, OH - 1, LID + 2, LID_HOLE))
    return lid


BASE = enclosure_base()
LID_ASM = enclosure_lid()
tab_lengths = {"jack": OH - (jack_z + hole_d / 2 + TAB_CLEAR), "probe": OH - (probe_z0 + PROBE.dim("cable_diameter") + 0.3)}
assert max(tab_lengths.values()) <= 6.0, ("lid tab too tall and thin to print well", tab_lengths)
for name, shape in (("base", BASE), ("lid", LID_ASM)):
    assert shape.val().isValid() and len(shape.solids().vals()) == 1, (name, "must be one valid solid")
# Edge distances: lid holes and ear holes at least 4 mm of material to a free edge (docs/printing.md).
lid_edge = WALL + POST_R - LID_HOLE / 2
ear_edge = min(EAR[1] / 2, EAR[0] / 2) - EAR_HOLE / 2
assert lid_edge >= 4.0, ("lid hole too near the edge", lid_edge)
assert ear_edge >= 4.0, ("ear hole too near the edge", ear_edge)

# --- Assembly and collisions -----------------------------------------------------------------
solids: dict[str, cq.Workplane] = {"enclosure_base": BASE, "enclosure_lid": LID_ASM}
board = box(0, BL, 0, BW, 0, T)
for mx, my in MOUNTS:
    board = board.cut(cyl_z(mx, my, -1, T + 2, BOARD.dim("mount_hole_diameter")))
solids["perfboard"] = at_board(board)
solids["devkit"] = at_board(devkit)
for comp in COMPS:
    solids[comp.ref] = at_board(comp.body)
solids["jack"] = jack_body
colors = {name: cq.Color(0.55, 0.6, 0.65, 0.35) for name in ("enclosure_base", "enclosure_lid")}
colors.update({"perfboard": cq.Color(0.15, 0.45, 0.2), "devkit": cq.Color(0.1, 0.2, 0.55)})

keepouts = {f"screw_head_{i}": at_board(s) for i, s in enumerate(screw_heads, start=1)}
keepouts["dc_plug"] = cq.Workplane("YZ").circle(DC_PLUG_D / 2).extrude(DC_PLUG_L).translate((bushing_end, jack_y, jack_z))
keepouts["probe_lead"] = box(-30.0, BX, probe_y - PROBE.dim("cable_diameter") / 2, probe_y + PROBE.dim("cable_diameter") / 2,
                             probe_z0, probe_z0 + PROBE.dim("cable_diameter"))
for i, (hx, hy) in enumerate(EAR_HOLES, start=1):  # straight driver path down to each ear screw
    keepouts[f"ear_driver_{i}"] = cyl_z(hx, hy, EAR[2], 80.0, 8.0)
for f, (xc, w, z0, z1) in zip(fans, FAN_CUTS):  # mated housing, and its cable leaving straight out
    hx = HOUSING.dim("length") / 2
    seat = BY + face_c
    keepouts[f"housing_{f['header'].ref}"] = box(xc - hx, xc + hx, seat - housing_len, seat, house_z0, house_z1)
    keepouts[f"cable_{f['header'].ref}"] = box(xc - hx, xc + hx, seat - housing_len - FAN_CABLE, seat - housing_len, house_z0, house_z1)
KEEP = ("screw_head", "dc_plug", "probe_lead", "ear_driver", "housing_", "cable_")
for name, shape in solids.items():
    assert shape.val().isValid(), name
for (a, sa), (b, sb) in itertools.combinations({**solids, **keepouts}.items(), 2):
    if a.startswith(KEEP) and b.startswith(KEEP) and not {a.split("_")[0], b.split("_")[0]} in ({"dc", "ear"}, {"cable", "ear"}):
        continue
    if a.startswith("housing_") and b == a[len("housing_"):] or b.startswith("housing_") and a == b[len("housing_"):]:
        continue  # a housing mates over its own header's pins, inside its lock wall
    if {a, b} == {"probe_lead", "enclosure_base"}:
        continue  # the lead rests on the notch's floor
    vol = sum(s.Volume() for s in sa.intersect(sb).solids().vals())
    assert vol < 1e-3, ("collision", a, b, round(vol, 3))
assert grip >= GRIP_MIN - 1e-6, ("fan housing too short to grip outside the wall", round(grip, 2))
# Drop-in: the soldered board, with its headers, jack and probe attached, lowers straight onto the bosses.
# Each part's footprint swept up to above the tray must miss the tray (docs/printing.md).
drop_group = {"perfboard": solids["perfboard"], "jack body": jack_inner, **{c.ref: solids[c.ref] for c in COMPS}}
r_thread = JACK.dim("thread_major_diameter") / 2
sweeps = {name: box(*(lambda bb: (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin + 0.01, OH + 1.0))(shape.val().BoundingBox()))
          for name, shape in drop_group.items()}
# The round bushing sweeps as itself plus a box of its width above its axis.
sweeps["jack bushing"] = jack_bushing.union(box(OL - WALL, bushing_end, jack_y - r_thread, jack_y + r_thread, jack_z, OH + 1.0))
for name, sweep in sweeps.items():
    vol = sum(x.Volume() for x in sweep.intersect(BASE).solids().vals())
    assert vol < 1e-3, (name, "can't be lowered straight into the tray", round(vol, 3))

assembly = cq.Assembly(name="fan_controller")
for name, shape in solids.items():
    assembly.add(shape, name=name, color=colors.get(name, cq.Color(0.75, 0.6, 0.3)))
assembly.save(str(paths.ASSEMBLY_STEP))
bom = classify_assembly(assembly)
assert not bom["errors"], bom["errors"]


def to_origin(shape: cq.Workplane) -> cq.Workplane:
    bb = shape.val().BoundingBox()
    return shape.translate((-bb.xmin, -bb.ymin, -bb.zmin))


lid_print = to_origin(LID_ASM.rotate((0, 0, 0), (1, 0, 0), 180))  # outer face on the bed, lip and tabs up
print_rows = [
    export_print("fanctl_enclosure_base", to_origin(BASE), 1,
                 "tray: four bosses, four lid posts, four fan cutouts, probe notch, jack slot, four corner ears; floor down"),
    export_print("fanctl_enclosure_lid", lid_print, 1, "lid with locating lip, jack and probe tabs, four M3 holes; outer face down"),
]


# --- Rack checks -----------------------------------------------------------------------------
# Intel 4-wire PWM fan specification rev 1.3: PWM 21-28 kHz (25 kHz target), two tach pulses
# per revolution. Used for fans whose own datasheet doesn't say.
INTEL_PWM = (21000.0, 28000.0)
INTEL_PULSES = 2


def site_value(site: str, key: str) -> str:
    text = (FIRMWARE / f"{site}.yaml").read_text()
    return re.search(rf'^\s+{key}: "?([^"\n]+)"?$', text, re.M).group(1)


def fan_figures(fan_id: str) -> dict:
    fan = LIBRARY[fan_id]
    dims = fan.dims
    amps = dims["current_max"].value
    lo = dims["pwm_freq_min"].value if "pwm_freq_min" in dims else INTEL_PWM[0]
    hi = dims["pwm_freq_max"].value if "pwm_freq_max" in dims else INTEL_PWM[1]
    ppr = dims["tach_pulses_per_rev"].value if "tach_pulses_per_rev" in dims else INTEL_PULSES
    return {"amps": amps, "pwm_range_hz": [lo, hi], "pulses_per_rev": ppr,
            "pwm_source": "datasheet" if "pwm_freq_min" in dims else "Intel 4-wire PWM spec (standard)"}


SITES = {
    "airack": {"fan": "thermaltake-ct200-pwm", "channels": {1: ("exhaust", 4), 2: ("intake", 4)},
               "connection": "re-pin each bank's first PWM cable plug into a KK 2695 housing (2759 terminals move across)"},
    "garage": {"fan": "orion-od254ap-12lb10a", "channels": {1: ("exhaust", 1), 2: ("intake", 1)},
               "connection": "crimp KK terminals on the Orion's bare leads into a KK 2695 housing"},
}
regulator_in_w = next(r["load"] for r in BUCK.requires if r["type"] == "dc-12v")
regulator_in_a = regulator_in_w / SUPPLY.dim("output_voltage")
report_sites = {}
for site, cfg in SITES.items():
    fig = fan_figures(cfg["fan"])
    per_channel = {ch: round(n * fig["amps"], 3) for ch, (_, n) in cfg["channels"].items()}
    total = sum(per_channel.values()) + regulator_in_a
    for ch, amps in per_channel.items():
        assert amps <= HEADER.dim("contact_current"), (site, ch, "channel current over the header's contact rating", amps)
    assert total <= SUPPLY.dim("output_current"), (site, "over the supply's current", total)
    assert total <= JACK.dim("current"), (site, "over the jack's rating", total)
    lo, hi = fig["pwm_range_hz"]
    assert lo <= fw_freq <= hi, (site, "firmware PWM frequency outside the fan's range", fw_freq, (lo, hi))
    assert int(site_value(site, "pulses_per_rev")) == fig["pulses_per_rev"], (site, "pulses_per_rev differs from the fan")
    for ch, (role, _) in cfg["channels"].items():
        assert site_value(site, f"ch{ch}_role") == role, (site, ch, "firmware channel role differs", role)
    pwm_sink = NPN.dim("ic_max")
    report_sites[site] = {
        "fan": cfg["fan"], "connection": cfg["connection"],
        "channels": {str(ch): {"role": role, "fans": n, "current_a": per_channel[ch]} for ch, (role, n) in cfg["channels"].items()},
        "total_12v_current_a": round(total, 2),
        "supply_current_a": SUPPLY.dim("output_current"), "jack_current_a": JACK.dim("current"),
        "header_contact_current_a": HEADER.dim("contact_current"),
        "pwm_hz": fw_freq, "fan_pwm_range_hz": [lo, hi], "fan_pwm_source": fig["pwm_source"],
        "tach_pulses_per_rev": fig["pulses_per_rev"],
        "curve": {key: float(site_value(site, key)) for key in ("temp_low", "temp_high", "duty_low", "duty_min", "intake_offset")},
        "npn_ic_max_a": pwm_sink,
    }

# --- Heat ----------------------------------------------------------------------------------
# Sealed-box rise, dT(C) ~ 0.21 Q/A + 0.6 (AutomationDirect's rule dT(F) = 4.08 Q/A(ft2) + 1.1 in metric),
# over the lid and four walls only: the floor is mounted against a wall or shelf. Q is the DevKit and its
# regulator plus the fan current's I2R in the jack, the KK contacts and the board's power wiring.
area = (OL * OW + 2 * (OL + OW) * (OH + LID)) / 1e6
module_max = DEVKIT.dim("module_ambient_max")
power_wire_m = sum(w["length_mm"] for w in WIRES if w["power"]) / 1000
heat = {}
for site, cfg in SITES.items():
    fan = LIBRARY[cfg["fan"]]
    amps = fan.dims["current"].value if "current" in fan.dims else fan.dim("current_max")  # running, not start-up
    ch = [n * amps for _, n in cfg["channels"].values()]
    total = sum(ch)
    q = {"devkit_and_regulator": DEVKIT_W / (BUCK.dim("efficiency_12v") / 100),
         "jack": 2 * total ** 2 * CONTACT_OHM,
         "kk_contacts": sum(2 * i ** 2 * CONTACT_OHM for i in ch),
         "power_wiring": total ** 2 * power_wire_m * WIRE_OHM_PER_M}  # as if every power wire carried it all
    q_w = sum(q.values())
    dt = 0.21 * q_w / area + 0.6
    assert AMBIENT_MAX + dt + 5.0 <= module_max, (site, "vents needed: inside within 5 C of the module's rating", round(dt, 1))
    q_max = (module_max - 5.0 - AMBIENT_MAX - 0.6) * area / 0.21  # inside power that uses up the margin
    devkit_max = (q_max - (q_w - q["devkit_and_regulator"])) * BUCK.dim("efficiency_12v") / 100
    heat[site] = {"inside_w": {k: round(v, 2) for k, v in q.items()}, "total_w": round(q_w, 2), "rise_c": round(dt, 1),
                  "inside_c_at_ambient_max": round(AMBIENT_MAX + dt, 1), "devkit_w_allowed": round(devkit_max, 2),
                  "devkit_ma_at_5v_allowed": round(devkit_max / 5.0 * 1000)}

# --- Drawings ------------------------------------------------------------------------------
NET_COLORS = {"+12V": "#dc2626", "GND": "#111827", "+5V": "#ea580c", "+3V3": "#d97706", "1-WIRE": "#7c3aed"}
for n in range(1, CHANNELS + 1):
    NET_COLORS.update({f"PWM{n}": "#2563eb", f"BASE{n}": "#0891b2", f"GPIO-PWM{n}": "#0d9488", f"TACH{n}": "#16a34a"})


def svg(path, mirror: bool):
    s = 6.0  # px per mm
    m = 30
    W, H = BL * s + 2 * m, BW * s + 2 * m + 70

    def X(x):
        return m + ((BL - x) if mirror else x) * s

    def Y(y):
        return m + (BW - y) * s

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" font-family="sans-serif">',
           f'<rect x="0" y="0" width="{W:.0f}" height="{H:.0f}" fill="#ffffff"/>',
           f'<rect x="{m}" y="{m}" width="{BL * s:.1f}" height="{BW * s:.1f}" fill="#f5f0e1" stroke="#555"/>']
    for c in range(COLS):
        x, _ = grid_xy(c, 0)
        if (c + 1) % 5 == 0 or c == 0:
            out.append(f'<text x="{X(x):.1f}" y="{m - 8}" font-size="9" text-anchor="middle">{c + 1}</text>')
    for r in range(ROWS):
        _, y = grid_xy(0, r)
        if (r + 1) % 5 == 0 or r == 0:
            out.append(f'<text x="{m - 6}" y="{Y(y) + 3:.1f}" font-size="9" text-anchor="end">{r + 1}</text>')
        for c in range(COLS):
            x, _ = grid_xy(c, r)
            out.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="1.6" fill="#c9b98f"/>')
    for mx, my in MOUNTS:
        out.append(f'<circle cx="{X(mx):.1f}" cy="{Y(my):.1f}" r="{BOARD.dim("mount_hole_diameter") / 2 * s:.1f}" fill="#fff" stroke="#555"/>')
    if not mirror:
        for comp, name in [(c, c.label) for c in COMPS] + [(None, "U1 DevKit (J1 front)")]:
            bb = (comp.body if comp else devkit).val().BoundingBox()
            x0, x1 = sorted((X(bb.xmin), X(bb.xmax)))
            y0, y1 = sorted((Y(bb.ymin), Y(bb.ymax)))
            out.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" fill="none" stroke="#333" stroke-width="1"/>')
            out.append(f'<text x="{(x0 + x1) / 2:.1f}" y="{(y0 + y1) / 2 + 3:.1f}" font-size="9" text-anchor="middle">{name}</text>')
    for w in WIRES:
        (xa, ya), (xb, yb) = grid_xy(*w["from"]), grid_xy(*w["to"])
        width = 3 if w["power"] else 1.6
        dash = '' if mirror else ' stroke-dasharray="4 3"'
        out.append(f'<line x1="{X(xa):.1f}" y1="{Y(ya):.1f}" x2="{X(xb):.1f}" y2="{Y(yb):.1f}" '
                   f'stroke="{NET_COLORS[w["net"]]}" stroke-width="{width}"{dash} stroke-linecap="round" opacity="0.8"/>')
    for (c, r), (ref, name) in holes.items():
        x, y = grid_xy(c, r)
        net = seen.get((ref, name))
        color = NET_COLORS.get(net, "#999")
        out.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="3" fill="{color}"/>')
    side = "solder side, seen from underneath (mirrored)" if mirror else "component side; the dashed wires run underneath"
    out.append(f'<text x="{m}" y="{H - 52}" font-size="12">fanctl perfboard, {side}.</text>')
    out.append(f'<text x="{m}" y="{H - 36}" font-size="12">Columns 1-{COLS}, rows 1-{ROWS} from the component side\'s front-left hole '
               f'(fan headers at the front). Thick: {POWER_GAUGE} AWG.</text>')
    lx = m
    for net in ["+12V", "GND", "+5V", "+3V3", "1-WIRE", "PWM1", "BASE1", "GPIO-PWM1", "TACH1"]:
        name = net.rstrip("1") + "n" if net[-1] == "1" and net not in ("+12V",) else net
        out.append(f'<rect x="{lx}" y="{H - 24}" width="10" height="10" fill="{NET_COLORS[net]}"/>')
        out.append(f'<text x="{lx + 13}" y="{H - 15}" font-size="11">{name}</text>')
        lx += 13 + 7 * len(name) + 14
    out.append("</svg>")
    path.write_text("\n".join(out) + "\n")


svg(OUT / "board-component-side.svg", mirror=False)
svg(OUT / "board-solder-side.svg", mirror=True)

lines = ["# Fan controller wire list", "",
         "<!-- Generated by cad/board.py. Edit the generator, not this file. -->", "",
         f"Holes are column-row on the {COLS} x {ROWS} grid, counted from the front-left hole on the component side "
         "(fan headers along the front). Each line is one insulated wire on the solder side, or a bent lead where "
         "the holes are next to each other. Power wires carry the fan current: use "
         f"{int(LIBRARY['fanctl-board-wiring'].dim('power_wire_gauge'))} AWG or heavier. See board-solder-side.svg.", "",
         "| Net | From | To | Length (mm) | Wire |", "| --- | --- | --- | ---: | --- |"]
for w in WIRES:
    gauge = f"{int(LIBRARY['fanctl-board-wiring'].dim('power_wire_gauge'))} AWG" if w["power"] else "signal"
    lines.append(f"| {w['net']} | {label(w['from'])} | {label(w['to'])} | {w['length_mm']} | {gauge} |")
lines += ["", "## Placement", "", "Component side. Pins in the order the footprint lists them.", "",
          "| Ref | Part | Pins (hole) |", "| --- | --- | --- |"]
for comp in COMPS:
    pins = ", ".join(f"{name} {label(h)}" for name, h in comp.pins.items()) if not comp.ref.startswith("socket_") else \
        f"1 {label(comp.pins['1'])} to 22 {label(comp.pins['22'])}"
    lines.append(f"| {comp.label} | {comp.part} | {pins} |")
for owner, pads in PADS.items():
    lines.append(f"| {owner} leads | {JACK.id if owner == 'jack' else PROBE.id} | "
                 + ", ".join(f"{name} {label(h)}" for name, h in pads.items()) + " |")
lines += ["", "## Pins", "", "| Hole | Part | Pin | Net |", "| --- | --- | --- | --- |"]
for (c, r), (ref, name) in sorted(holes.items(), key=lambda kv: (kv[0][1], kv[0][0])):
    if (ref, name) in seen:
        lines.append(f"| {label((c, r))} | {ref} | {name} | {seen[(ref, name)]} |")
(OUT / "board-wiring.md").write_text("\n".join(lines) + "\n")

# --- Report ----------------------------------------------------------------------------------
report = {
    "status": "design; nothing bought or built",
    "board": {"part": BOARD.id, "grid": [COLS, ROWS], "wires": len(WIRES),
              "power_wire_mm": round(sum(w["length_mm"] for w in WIRES if w["power"]), 1),
              "signal_wire_mm": round(sum(w["length_mm"] for w in WIRES if not w["power"]), 1),
              "solder_joints": sum(len(c.pins) for c in COMPS) + sum(len(p) for p in PADS.values())},
    "pins": {"pwm": PWM_GPIO, "tach": TACH_GPIO, "one_wire": ONEWIRE_GPIO, "pwm_hz": fw_freq,
             "checked_against": "firmware/common.yaml"},
    "enclosure_mm": {"outer": [round(OL, 1), round(OW, 1), round(OH + LID, 1)],
                     "inside_height": round(inside_h, 1), "with_ears_length": round(OL + 2 * EAR[1], 1),
                     "jack_slot_width": hole_d, "fan_cutouts": [[round(x, 1), round(w, 1), round(z0, 1), round(z1, 1)] for x, w, z0, z1 in FAN_CUTS],
                     "fan_housing_proud_of_wall": round(grip, 1), "header_proud_of_wall": round(protrude, 1)},
    "heat": {"cooling_area_m2": round(area, 4), "area": "lid and four walls; the floor is mounted",
             "ambient_max_c": AMBIENT_MAX, "module_limit_c": module_max, "margin_c": 5.0, "sites": heat,
             "vents": "none needed: every site stays 5 C or more under the module's rating"},
    "screws": {"board": f"4 x M3 x {BOARD_SCREW:g} pan head + washer, {board_engage:.1f} mm in a {BOSS_PILOT_DEPTH:g} mm pilot",
               "lid": f"4 x M3 x {LID_SCREW:g} pan head, {lid_engage:.1f} mm in a {POST_PILOT_DEPTH:g} mm pilot",
               "ears": "4 x M4 or #8 with 12 mm washers (ISO 7093), length to suit"},
    "sites": report_sites,
    "printed_parts": print_rows,
}
(OUT / "controller-report.json").write_text(json.dumps(report, indent=2) + "\n")
print(f"cad: fan controller, {len(solids)} instances, {len(WIRES)} wires, enclosure "
      f"{OL:.0f} x {OW:.0f} x {OH + LID:.0f} mm | " +
      ", ".join(f"{s}: {v['total_12v_current_a']} A" for s, v in report_sites.items()))
