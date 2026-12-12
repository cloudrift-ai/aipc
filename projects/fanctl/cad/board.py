"""ESP32 fan controller: board placement, netlist, enclosure and rack checks.

Run with ``hwkit cad`` (``make cad BUILD=fanctl``). Places every component on the
PCB's 2.54 mm placement grid, checks the netlist and the firmware's pins against each
other, writes the PCB input and the placement table, builds the printed enclosure
around the board, and checks the board against the fans of each rack that uses it
(airack's Thermaltake CT200 banks and the garage rack's Orion OD254AP fans).

Circuit, per fan channel k (1-4): the fan header's pin 4 (PWM) goes to an NPN
collector; the emitter to ground; the base through 1 kOhm to a GPIO. GPIO high pulls
the PWM line low, so the firmware inverts its output. With the GPIO idle or the
ESP32 unpowered the transistor is off, the fan's own pull-up holds PWM high and the
fan runs at full speed. Pin 3 (tach) is pulled up to 3.3 V by 10 kOhm and goes to a
pulse-counter GPIO. Pins 1 and 2 are ground and the protected +12 V rail.
Power entry: the jack's + lead goes through a TR5 time-lag fuse, then a P-channel MOSFET
(drain toward the fuse, source on the rail, gate to ground through 10 kOhm). With the
supply the right way round, its body diode conducts, the gate sits 12 V below the source and
it turns fully on; reversed, it stays off and the body diode blocks. The fuse protects the
board and fan wiring if a larger supply is ever used.
Temperature: three DS18B20s, each on its own 1-Wire GPIO with a 4.7 kOhm pull-up to 3.3 V:
one soldered on the board, and two probes that plug into 3-pin right-angle KK headers on
the back edge (pin 1 GND, 2 DQ, 3 VDD). The firmware picks which one the fan curve follows.

Coordinates (mm): X along the board from its left edge, Y across from its front edge
(the fan header side), Z up from the board's underside; the enclosure moves the
board onto its bosses. Grid holes are (column, row) from the front-left hole,
counted from 0 here and from 1 in the drawings and the wire list.

Outputs in models/: the assembly STEP, assembly-bom.json, pcb-input.json (placement and
netlist for pcb/make_pcb.py, which builds and routes the KiCad board), board-placement.md
and controller-report.json.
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

BOARD = spec.get("fanctl-pcb")  # custom 2-layer PCB on the PAD2 layout it replaced
DEVKIT = spec.get("espressif-esp32-s3-devkitc-1")
SOCKET = spec.get("sullins-pptc221lfbn-rc")
BUCK = spec.get("recom-r-78e5-0-1-0")  # 5 V, 1 A switching regulator in a 3-pin SIP
DIODE = spec.get(DIODE_ID := "onsemi-1n5817")  # Schottky in the 5 V path: USB on the DevKit can't feed back into the regulator
HEADER = spec.get("molex-22-05-7048")  # right-angle KK 254 header with friction lock
HOUSING = spec.get("molex-22-01-3047")  # KK 2695 housing the fan cables are re-pinned into
HEADER3 = spec.get("molex-22-05-7038")  # its 3-pin version, for the temperature probes
HOUSING3 = spec.get("molex-22-01-3037")  # the probes' leads are crimped into these
SENSOR = spec.get("analog-devices-ds18b20")  # the board's own temperature sensor
FET = spec.get(FET_ID := "infineon-irf4905pbf")  # reverse-polarity protection, P-channel, TO-220
FUSE = spec.get(FUSE_ID := "littelfuse-37215000411")  # TR5 time-lag, 5 A (372 series)
FUSE_SOCKET = spec.get(FUSE_SOCKET_ID := "littelfuse-56000001009")  # its PCB socket (560 series)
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
LID_HOLE = 3.4  # M3 clearance
LID_SCREW = 10.0  # M3 x 10 pan head into the posts
BOARD_SCREW = 6.0  # M3 x 6 pan head with a 0.5 mm washer into the bosses
WASHER_T = 0.5
WALL_FILLET = 5.0  # 45-degree fillet inside the jack wall at the floor
MARGIN_X = 2 * POST_R + 1.0  # board ends clear the corner posts
CUTOUT_CLEAR = 0.5  # per side around a rectangular plug (docs/printing.md)
GRIP_MIN = 3.0  # mated fan housing standing proud of the wall, to pull it by
PROTRUDE_MAX = 3.0  # most the header's lock wall may stand proud of the wall
LIP = (3.0, 1.6, 0.3)  # lid locating lip: height, thickness, clearance to the walls per side
TAB_CLEAR = 0.25  # lid tab or skirt in its wall opening, per side (docs/printing.md snug fit)
SKIRT_GAP = 0.4  # lid skirt above a lowered wall: two 0.2 mm layers, so rounding to layers can't close it
RAIL_W = 2.0  # support rails under the board's front and back edges, behind the plugged headers
LEAD_TOL = 0.05  # added to a nominal lead size where the datasheet gives no tolerance (IPC-2222: largest lead + 0.25)
EAR = (14.0, 14.0, 4.0)  # four mounting ears at the floor corners: width (Y), reach (X), thickness
EAR_HOLE = 4.5  # M4 or #8 screw
LID_GAP = 2.0  # clearance from the tallest part to the lid's underside
FET_BEND = 4.6  # TO-220 lying flat: pin row to the plastic. Its leads stay 1.78 mm wide up to 4.06 mm from the
# plastic (datasheet L1), so they bend just past that, not at the 3.7 mm KiCad's TO-220-3_Horizontal_TabUp draws
KICAD_TO220_BEND = 3.7
# Q5's pads: long ovals on 1.40 mm holes, so 0.54 mm of mask stays between them at the 2.54 mm pitch (a gate-drain
# bridge would leave the load on the body diode). The hole is 0.08 mm under the lead + 0.25 mm rule; it still
# clears the 1.01 x 0.61 mm lead's 1.18 mm diagonal by 0.22 mm.
FET_HOLE, FET_PAD = 1.40, (2.0, 3.0)
MASK_WEB_MIN, RING_MIN_X = 0.5, 0.3
FET_TJ_FACTOR = "rds_on_factor_75c"  # on-resistance at about 75 C junction: the box's hottest air plus its own small rise
FUSE_AIR_MAX = 60.0  # C: the fuse's rerating is read at 60 C, above the box's hottest inside air
DC_PLUG_D, DC_PLUG_L = 12.0, 45.0  # plug overmould and strain relief outside the wall, until measured
CABLE_OUT = 20.0  # fan or probe cable leaving its plug straight out, before it bends
# A Micro-B plug in the DevKit's UART port, flashing or logging with the lid off: overmould width, height and
# length from the receptacle's face, and its axis above the DevKit's PCB. Allowances until measured.
USB_PLUG = (11.0, 8.5, 24.0)
USB_AXIS = 1.5
DEVKIT_W = 0.8  # DevKit running continuously: ESP32-S3 receiving on Wi-Fi (about 0.1 A at 3.3 V), the LDO's drop, CP2102N, LEDs
CONTACT_OHM = 0.02  # per power contact (jack, KK pin), until measured; neither datasheet gives one
PCB_LOOP_OHM = 0.04  # +12 V and ground copper from the jack pads to the fan headers; pcb/make_pcb.py checks the routed board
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


RAIL_Y = [(0.5, 0.5 + RAIL_W), (BW - 0.5 - RAIL_W, BW - 0.5)]  # board Y of the support rails' tops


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
    facing: int = 0  # right-angle header: -1 mates toward the front edge, +1 toward the back


COMPS: list[Comp] = []


def add(comp: Comp) -> Comp:
    COMPS.append(comp)
    return comp


# --- Footprints ------------------------------------------------------------------------------
def axial(ref, part, c, r, axis, label, pitch=None, names=("1", "2")):
    """Axial part flat on the board, leads bent to its lead pitch (or `pitch`); pin names[0] at (c, r)."""
    pitch = pitch or part.dim("lead_pitch")
    span = round(pitch / P)
    assert abs(span * P - pitch) < 0.05, (ref, "lead pitch off the grid")
    assert pitch >= part.dim("body_length") + 2 * 1.5, (ref, "leads bent too close to the body")
    c2, r2 = (c + span, r) if axis == "x" else (c, r + span)
    (x1, y1), (x2, y2) = grid_xy(c, r), grid_xy(c2, r2)
    d, length = part.dim("body_diameter"), part.dim("body_length")
    mid = ((x1 + x2) / 2, (y1 + y2) / 2)
    if axis == "x":
        body = cyl_axis(mid[0] - length / 2, mid[1], T + d / 2, length, d, "x")
    else:
        body = cyl_axis(mid[0], mid[1] - length / 2, T + d / 2, length, d, "y")
    return add(Comp(ref, part.id, {names[0]: (c, r), names[1]: (c2, r2)}, body, part.dim("lead_diameter"), label))


def to92(ref, part, c, r, label, names, flat):
    """TO-92, leads spread to 2.54 mm in a row along X from column c, flat face toward the back
    (flat = +1) or the front (flat = -1). names: the leads left to right seen from the flat face.

    Seen from the back, left is the highest X; seen from the front, the lowest.
    """
    x, y = grid_xy(c + 1, r)
    w, t, h = part.dim("body_width"), part.dim("body_thickness"), part.dim("body_height")
    body = box(x - w / 2, x + w / 2, y - t / 2, y + t / 2, T + LEAD_STANDOFF, T + LEAD_STANDOFF + h)
    if "lead_pitch_formed_min" in part.dims:
        assert part.dim("lead_pitch_formed_min") <= P <= part.dim("lead_pitch_formed_max"), (ref, "TO-92 leads cannot be formed to the grid")
    lead = math.hypot(part.dim("lead_width"), part.dim("lead_thickness"))
    cols = [c + 2, c + 1, c] if flat > 0 else [c, c + 1, c + 2]
    return add(Comp(ref, part.id, {n: (cc, r) for n, cc in zip(names, cols)}, body, lead, label))


def kk_header(ref, part, c, r, label, facing):
    """Right-angle KK header, tails in row r along X from column c, mating face toward the front
    edge (facing = -1, -Y) or the back edge (facing = +1, +Y). Lock wall on top.

    Seen from the mating side with the wall up, pin 1 is the right-hand pin (the KK 2695
    housing's cavity order with its ramp up): from the front that is the highest X, from the
    back the lowest.
    """
    n, s = int(part.dim("pin_count")), facing
    xs = [grid_xy(c + i, r)[0] for i in range(n)]
    _, y_tail = grid_xy(c, r)
    xm, length = (xs[0] + xs[-1]) / 2, part.dim("length")

    def span(a, b):
        return min(a, b), max(a, b)

    face = y_tail + s * part.dim("tail_row_to_face")  # datum C, where the housing seats
    top = T + part.dim("body_height")
    axis = T + part.dim("mating_axis_height")
    wafer = box(xm - length / 2, xm + length / 2, *span(face, face - s * part.dim("wafer_depth")), T, top)
    wall = box(xm - length / 2, xm + length / 2, *span(face, face + s * part.dim("wall_length")), top - part.dim("wall_thickness"), top)
    pins = box(xs[0] - 0.4, xs[-1] + 0.4, *span(face, face + s * part.dim("pin_length_mating")), axis - 0.4, axis + 0.4)
    tails = box(xs[0] - 0.4, xs[-1] + 0.4, *span(face - s * part.dim("wafer_depth"), y_tail - s * 0.4), T, axis + 0.4)
    body = wafer.union(wall).union(pins).union(tails)
    cols = [c + n - 1 - i for i in range(n)] if s < 0 else [c + i for i in range(n)]
    return add(Comp(ref, part.id, {str(i + 1): (cc, r) for i, cc in enumerate(cols)}, body, part.dim("pin_diagonal"), label, facing=s))


def to220_flat(ref, part, c, r, label, names=("G", "D", "S")):
    """TO-220 lying flat, tab up, its leads bent down into row r from column c (pin 1 at c), body toward the
    front (-Y). The metal tab reaches past the plastic at the top of the body, clear of the board."""
    assert abs(part.dim("lead_pitch") - P) < 0.05, (ref, "TO-220 lead pitch off the grid")
    assert FET_BEND >= part.dim("lead_shoulder_length") + 0.5, (ref, "bend on the leads' wide shoulder")
    xs = [grid_xy(c + i, r)[0] for i in range(3)]
    _, y = grid_xy(c, r)
    xm, w, t = xs[1], part.dim("body_width"), part.dim("body_thickness")
    y0 = y - FET_BEND  # the plastic's edge nearest the pins
    y1 = y0 - part.dim("body_length")
    y2 = y1 - part.dim("tab_length")
    plastic = box(xm - w / 2, xm + w / 2, y1, y0, T, T + t)
    tab = box(xm - w / 2, xm + w / 2, y2, y1 + 0.01, T + t - part.dim("tab_thickness"), T + t)
    tab = tab.cut(cyl_z(xm, y2 + part.dim("tab_hole_to_tab_end"), T, t + 1, part.dim("tab_hole_diameter")))
    legs = box(xs[0] - 0.4, xs[-1] + 0.4, y0 - 0.01, y + 0.4, T, T + t / 2)
    lead = math.hypot(part.dim("lead_width"), part.dim("lead_thickness"))
    return add(Comp(ref, part.id, {n: (c + i, r) for i, n in enumerate(names)}, plastic.union(tab).union(legs), lead, label))


def fuse_socket(ref, c, r, label):
    """TR5 socket with its fuse, pins along Y: "1" at (c, r), "2" toward the back."""
    span = round(FUSE_SOCKET.dim("pin_pitch") / P)
    assert abs(span * P - FUSE_SOCKET.dim("pin_pitch")) < 0.05, (ref, "fuse socket pitch off the grid")
    assert FUSE_SOCKET.dim("pin_pitch") == FUSE.dim("lead_pitch"), "fuse and socket pitches differ"
    (x, y1), (_, y2) = grid_xy(c, r), grid_xy(c, r + span)
    ym, length, width = (y1 + y2) / 2, FUSE_SOCKET.dim("body_length"), FUSE_SOCKET.dim("body_width")
    assert length == width, "the TR5 socket is round"
    body = cyl_z(x, ym, T, FUSE_SOCKET.dim("body_height"), length)  # round socket, the fuse standing in it
    body = body.union(cyl_z(x, ym, T + FUSE_SOCKET.dim("body_height") - 0.01,
                            FUSE_SOCKET.dim("height_with_fuse") - FUSE_SOCKET.dim("body_height") + 0.01, FUSE.dim("body_diameter")))
    return add(Comp(ref, FUSE_SOCKET.id, {"1": (c, r), "2": (c, r + span)}, body, FUSE_SOCKET.dim("pin_diameter"), label))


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
    """3-pin SIP regulator standing on the board, pins in row r from column c, its deeper side toward the front.

    Seen from its marked face, the pins are 1, 2, 3 left to right (+Vin, GND, +Vout). The marked face points
    toward the back or the front, whichever leaves the deeper side of the body in front of the pins: from the
    back, left is the highest X, so pin 1 sits at column c + 2; from the front, at column c.
    """
    assert int(BUCK.dim("pin_count")) == 3 and abs(BUCK.dim("pin_pitch") - P) < 0.05, "regulator pins off the grid"
    front_face, back_face = BUCK.dim("pin_row_to_front_face"), BUCK.dim("pin_row_to_back_face")
    mark_back = back_face > front_face  # marked face toward the board's back, so the deep side faces the front
    d_minus, d_plus = (back_face, front_face) if mark_back else (front_face, back_face)  # body below / above the pin row in Y
    cols = [c + 2, c + 1, c] if mark_back else [c, c + 1, c + 2]
    pins = dict(zip(["VIN", "GND", "VOUT"], ((cc, r) for cc in cols)))
    xm, y = grid_xy(c + 1, r)
    w, z0 = BUCK.dim("body_width"), T + BUCK.dim("standoff")
    body = box(xm - w / 2, xm + w / 2, y - d_minus, y + d_plus, z0, z0 + BUCK.dim("body_height"))
    legs = box(grid_xy(c, r)[0] - 0.4, grid_xy(c + 2, r)[0] + 0.4, y - 0.4, y + 0.4, T, z0 + 0.01)
    lead = math.hypot(BUCK.dim("pin_width"), BUCK.dim("pin_thickness"))
    return add(Comp(ref, BUCK.id, pins, body.union(legs), lead, label))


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
        "header": kk_header(f"fan_header_{n}", HEADER, b, HEADER_ROW, f"FAN{n}", -1),
        "npn": to92(f"npn_{n}", NPN, b, Q_ROW, f"Q{n}", ["E", "B", "C"], +1),  # collector under the PWM pin
        # Base resistor: pin 2 to the base, pin 1 toward the GPIO.
        "r_base": axial(f"r_base_{n}", R_BASE, b + 1, R_ROW0, "y", f"R{n}"),
        # Tach pull-up: pin 1 to the tach line, pin 2 to 3.3 V.
        "r_tach": axial(f"r_tach_{n}", R_PULL, b + 3, R_ROW0, "y", f"R{n + 4}"),
    })
sock_j1 = socket("socket_j1", DK_COL, J1_ROW, "J1 socket")
sock_j3 = socket("socket_j3", DK_COL, J3_ROW, "J3 socket")
# U2 in front of the DevKit's UART port, so a USB plug there passes over nothing taller than D1 (asserted below).
reg = regulator("regulator", 29, 15, "U2 5 V")
# D1 between U2's output and the DevKit's 5V pin, just left of U2 and clear of the DevKit's end: anode toward U2.
d_5v = axial("diode_5v", DIODE, 26, 16, "y", "D1", pitch=10.16, names=("A", "K"))  # 2 mm clear of U2
cap = radial_cap("cap_bulk", 32, 23, "C1")  # 2 mm clear of R11 and the jack's pads, and of the jack turning in its slot
# Temperature: the onboard sensor at the front left, away from the regulator and the ESP32 module,
# flat face toward the front; its pull-up one row clear of the J1 socket's courtyard. The two probe
# headers on the back edge, mirroring the fan headers (tails in the second row from the edge), each
# with its pull-up in front of it, starting a column right of the DevKit's USB end.
PROBE_ROW = ROWS - 2
sensor = to92("onboard_sensor", SENSOR, 1, 9, "U3 onboard", ["GND", "DQ", "VDD"], -1)  # a column in from the edge
r_wire = axial("r_onewire", R_WIRE, 4, 11, "y", "R9")
probes = [{"header": kk_header(f"probe_header_{n}", HEADER3, c, PROBE_ROW, f"PROBE{n}", +1),
           "r_pull": axial(f"r_probe_{n}", R_WIRE, c + 2, PROBE_ROW - 2, "x", f"R{9 + n}")}
          for n, c in ((1, 23), (2, 29))]
# Power entry at the right edge: the reverse-polarity MOSFET lying flat in front of the regulator, its body
# toward the front and its gate resistor ahead of it; the fuse behind it; the jack's pads behind the fuse.
fet = to220_flat("reverse_fet", FET, 35, 13, "Q5")
# R12, Q5's gate pull-down, carries no current: it sits in open board left of U2, its gate end toward Q5.
r_gate = axial("r_gate", R_PULL, 22, 13, "x", "R12", names=("2", "1"))
fuse = fuse_socket("fuse_socket", 36, 15, "F1")
# Leads from outside the board: the jack in the right wall.
# They sit where the jack body, even turned in its slot, clears both the fuse and C1 (asserted below).
PADS = {"jack": {"+": (37, 20), "-": (37, 22)}}

# --- Netlist ---------------------------------------------------------------------------------
# DevKit pins by header and number: (socket, pin) -> signal, from the J1/J3 tables in its spec.
J1 = {1: "3V3", 2: "3V3", 4: "GPIO4", 5: "GPIO5", 6: "GPIO6", 7: "GPIO7", 8: "GPIO15", 9: "GPIO16",
      10: "GPIO17", 11: "GPIO18", 12: "GPIO8", 15: "GPIO9", 16: "GPIO10", 21: "5V", 22: "GND"}
J3_GND = (1, 21, 22)  # J3's ground pins, tied in too for more ground contacts to the DevKit
PWM_GPIO = ["GPIO4", "GPIO5", "GPIO6", "GPIO7"]
TACH_GPIO = ["GPIO15", "GPIO16", "GPIO17", "GPIO18"]
ONEWIRE_GPIO = {"onboard": "GPIO8", "probe1": "GPIO9", "probe2": "GPIO10"}  # one bus per sensor
j1_pin = {sig: n for n, sig in J1.items() if sig not in ("3V3",)}
j1_pin["3V3"] = 1


def pin(comp: Comp, name: str) -> tuple[str, str]:
    return comp.ref, name


NETS: dict[str, list[tuple[str, str]]] = {
    "+12V-IN": [("jack", "+"), pin(fuse, "2")],
    "+12V-F": [pin(fuse, "1"), pin(fet, "D")],
    "GATE": [pin(fet, "G"), pin(r_gate, "1")],
    "+12V": [pin(fet, "S"), pin(cap, "+"), pin(reg, "VIN")],
    "GND": [("jack", "-"), pin(cap, "-"), pin(reg, "GND"), pin(sock_j1, str(j1_pin["GND"])), pin(sensor, "GND"), pin(r_gate, "2"),
            *[pin(sock_j3, str(n)) for n in J3_GND]],
    "+5V-REG": [pin(reg, "VOUT"), pin(d_5v, "A")],
    "+5V": [pin(d_5v, "K"), pin(sock_j1, str(j1_pin["5V"]))],
    "+3V3": [pin(sock_j1, str(j1_pin["3V3"])), pin(r_wire, "2"), pin(sensor, "VDD")],
    "OW-BOARD": [pin(sock_j1, str(j1_pin[ONEWIRE_GPIO["onboard"]])), pin(r_wire, "1"), pin(sensor, "DQ")],
}
for k, pr in enumerate(probes):  # header pin 1 GND, 2 DQ, 3 VDD
    n = k + 1
    NETS["GND"].append(pin(pr["header"], "1"))
    NETS["+3V3"] += [pin(pr["header"], "3"), pin(pr["r_pull"], "2")]
    NETS[f"OW-PROBE{n}"] = [pin(sock_j1, str(j1_pin[ONEWIRE_GPIO[f"probe{n}"]])), pin(pr["r_pull"], "1"), pin(pr["header"], "2")]
for k, f in enumerate(fans):
    n = k + 1
    NETS["+12V"].append(pin(f["header"], "2"))
    NETS["GND"] += [pin(f["header"], "1"), pin(f["npn"], "E")]
    NETS["+3V3"].append(pin(f["r_tach"], "2"))
    NETS[f"PWM{n}"] = [pin(f["header"], "4"), pin(f["npn"], "C")]
    NETS[f"BASE{n}"] = [pin(f["npn"], "B"), pin(f["r_base"], "2")]
    NETS[f"GPIO-PWM{n}"] = [pin(f["r_base"], "1"), pin(sock_j1, str(j1_pin[PWM_GPIO[k]]))]
    NETS[f"TACH{n}"] = [pin(f["header"], "3"), pin(f["r_tach"], "1"), pin(sock_j1, str(j1_pin[TACH_GPIO[k]]))]
POWER_NETS = {"+12V-IN", "+12V-F", "+12V", "GND"}
# The 12 V supply's path in order, for the PCB's copper-resistance check: jack, fuse, MOSFET, rail.
POWER_CHAIN = [("+12V-IN", ("jack", "+"), [pin(fuse, "2")]), ("+12V-F", pin(fuse, "1"), [pin(fet, "D")]),
               ("+12V", pin(fet, "S"), [pin(f["header"], "2") for f in fans])]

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
for owner, pads in PADS.items():
    for name, (c, r) in pads.items():
        assert (c, r) not in holes, (owner, name, "pad on a component pin")
        holes[(c, r)] = (owner, name)
for (c, r), who in holes.items():  # the support rails touch the underside clear of every solder joint
    y = grid_xy(c, r)[1]
    assert all(y + PAD_R <= y0 or y - PAD_R >= y1 for y0, y1 in RAIL_Y), (who, "solder joint over a support rail")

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
fw_wire = dict(re.findall(r"id: bus_(\w+)\n\s+pin: (GPIO\d+)", common))
assert fw_pwm == {str(k + 1): g for k, g in enumerate(PWM_GPIO)}, ("firmware PWM pins differ from the board", fw_pwm)
assert fw_tach == {str(k + 1): g for k, g in enumerate(TACH_GPIO)}, ("firmware tach pins differ from the board", fw_tach)
assert fw_wire == ONEWIRE_GPIO, ("firmware 1-Wire pins differ from the board", fw_wire)
fw_freq = float(re.search(r"frequency: (\d+) Hz", common).group(1))
assert all(f"frequency: {int(fw_freq)} Hz" in block for block in common.split("- platform: ledc")[1:]), "PWM outputs differ in frequency"
assert "inverted: true" in common, "the NPN stage inverts: the firmware outputs must be inverted"
assert PROBE.dim("pullup") == SENSOR.dim("pullup") == R_WIRE.dim("resistance"), "1-Wire pull-up differs from the datasheets'"
assert SENSOR.dim("supply_min") <= 3.3 <= SENSOR.dim("supply_max"), "DS18B20 not rated for 3.3 V"


def label(h: tuple[int, int]) -> str:
    return f"C{h[0] + 1}-R{h[1] + 1}"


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
# for boards"): the fan headers face the front wall and the probe headers the back wall through
# plug-sized notches, and the jack sits in a slot in the right wall.
top_parts = max(c.body.val().BoundingBox().zmax for c in COMPS)
top_parts = max(top_parts, devkit.val().BoundingBox().zmax)
inside_h = BOSS_H + top_parts + LID_GAP

# Front and back walls from the right-angle headers: each outer face flush with the lock walls' tips,
# unless the mated housing would then stand less than GRIP_MIN proud of it; then the wall moves in.


def header_edge(header, housing, row, s):
    """Seating face, lock-wall tip, how far the tip stands proud of the wall and how far the mated
    housing does, in board Y, for headers facing s (-1 front, +1 back) with tails in row."""
    y_t = grid_xy(0, row)[1]
    face = y_t + s * header.dim("tail_row_to_face")
    tip_y = y_t + s * header.dim("tail_row_to_front")
    edge = 0.0 if s < 0 else BW
    assert s * (face - edge) >= 0, (header.id, "the board must stop at or behind the seating face, or the housing can't seat")
    assert abs(abs(y_t - edge) - header.dim("tail_row_to_board_edge")) < 0.05, (header.id, "tail row off Molex's edge distance")
    on_board = header.dim("wafer_depth") - s * (face - edge)
    assert on_board >= header.dim("wafer_depth") / 2, (header.id, "too little of the wafer rests on the board", round(on_board, 2))
    proud = housing.dim("height") - abs(tip_y - face)  # housing along the plug axis, mating face to wire end
    out = max(0.0, GRIP_MIN - proud)
    assert out <= PROTRUDE_MAX, (header.id, "headers would stand too far out of the wall", round(out, 2))
    return face, tip_y, out, proud + out


face_c, tip, protrude, grip = header_edge(HEADER, HOUSING, HEADER_ROW, -1)
face_b, tip_b, protrude_b, grip_b = header_edge(HEADER3, HOUSING3, PROBE_ROW, +1)
BY = -tip - protrude  # outer front face at Y = 0
MARGIN_Y_FRONT = BY - WALL
MARGIN_Y_BACK = tip_b + protrude_b - WALL - BW
assert min(MARGIN_Y_FRONT, MARGIN_Y_BACK) >= 0.5, ("board too near the front or back wall", MARGIN_Y_FRONT, MARGIN_Y_BACK)
IL, IW = BL + 2 * MARGIN_X, BW + MARGIN_Y_FRONT + MARGIN_Y_BACK  # inside length and width
OL, OW, OH = IL + 2 * WALL, IW + 2 * WALL, WALL + inside_h  # outer, without the lid
BX, BZ = WALL + MARGIN_X, WALL + BOSS_H  # board's front-left-bottom corner in the enclosure
BOARD_TOP = BZ + T
assert antenna_left + BX >= WALL + 1.0, "antenna against the left wall"


def at_board(shape: cq.Workplane) -> cq.Workplane:
    return shape.translate((BX, BY, BZ))


# Mated housings: along the plug axis from the seating face out through the wall; across the row,
# the ramp side toward the lock wall (up).
axis_z = BOARD_TOP + HEADER.dim("mating_axis_height")
assert HEADER3.dim("mating_axis_height") == HEADER.dim("mating_axis_height"), "fan and probe headers differ in height"


def housing_z(housing):
    z0 = axis_z - housing.dim("axis_to_back_face")  # the back face runs below the board's top, past its edge
    return z0, z0 + housing.dim("width")  # over the polarizing ribs, which stand past the lock wall's ends


house_z0, house_z1 = housing_z(HOUSING)
for header, housing in ((HEADER, HOUSING), (HEADER3, HOUSING3)):
    assert housing.dim("axis_to_ramp_face") + housing.dim("ramp_height") <= header.dim("wall_inner_offset") + 0.05, \
        (housing.id, "the housing's ramp side doesn't fit under the header's lock wall")


def header_cut(comp, header, housing):
    """Notch for one header and its mated housing: (x centre, width, z bottom, z top), enclosure coordinates."""
    hb = comp.body.val().BoundingBox()
    hz0, hz1 = housing_z(housing)
    return (BX + (hb.xmin + hb.xmax) / 2, max(header.dim("length"), housing.dim("length")) + 2 * CUTOUT_CLEAR,
            min(hz0, BOARD_TOP) - CUTOUT_CLEAR, max(hz1, BOARD_TOP + header.dim("body_height")) + CUTOUT_CLEAR)


FAN_CUTS = [header_cut(f["header"], HEADER, HOUSING) for f in fans]
PROBE_CUTS = [header_cut(pr["header"], HEADER3, HOUSING3) for pr in probes]
# Each wall is lowered across its notches only, from the first notch's outer edge to the last's; the lid's
# skirt fills it above. Outside that span the wall stays full height.
Z_SPLIT = max(z1 for _, _, _, z1 in FAN_CUTS)  # the front wall's lowered top; the lid's front skirt above
Z_SPLIT_B = max(z1 for _, _, _, z1 in PROBE_CUTS)  # the same for the back wall
SKIRT_X0 = min(x - w / 2 for x, w, _, _ in FAN_CUTS)
SKIRT_X1 = max(x + w / 2 for x, w, _, _ in FAN_CUTS)
BSKIRT_X0 = min(x - w / 2 for x, w, _, _ in PROBE_CUTS)
BSKIRT_X1 = max(x + w / 2 for x, w, _, _ in PROBE_CUTS)
CORNER_X0, CORNER_X1 = WALL + 2 * POST_R, OL - WALL - 2 * POST_R  # the corner posts' full-height wall sections
assert CORNER_X0 + 3.0 <= min(SKIRT_X0, BSKIRT_X0) and max(SKIRT_X1, BSKIRT_X1) <= CORNER_X1 - 3.0, "notch too near a corner section"
webs = [b[0] - b[1] / 2 - (a[0] + a[1] / 2) for cuts in (FAN_CUTS, PROBE_CUTS) for a, b in zip(cuts, cuts[1:])]
assert min(webs) >= 4.0, ("wall between notches too thin", min(webs))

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
    shell = shell.cut(box(SKIRT_X0, SKIRT_X1, -1.0, WALL + 0.01, Z_SPLIT, OH + 1))  # lowered across the fan notches
    for xc, w, z0, z1 in FAN_CUTS:
        shell = shell.cut(box(xc - w / 2, xc + w / 2, -1.0, WALL + 0.01, z0, Z_SPLIT + 1))
    # Back wall: lowered the same way across the probe notches only.
    shell = shell.cut(box(BSKIRT_X0, BSKIRT_X1, OW - WALL - 0.01, OW + 1.0, Z_SPLIT_B, OH + 1))
    for xc, w, z0, z1 in PROBE_CUTS:
        shell = shell.cut(box(xc - w / 2, xc + w / 2, OW - WALL - 0.01, OW + 1.0, z0, Z_SPLIT_B + 1))
    # Jack slot in the right wall, open at the top.
    slot = box(OL - WALL - 1, OL + 1, jack_y - hole_d / 2, jack_y + hole_d / 2, jack_z, OH + 1)
    slot = slot.union(cq.Workplane("YZ").circle(hole_d / 2).extrude(WALL + 2).translate((OL - WALL - 1, jack_y, jack_z)))
    shell = shell.cut(slot)
    # Rails under the board's front and back edges, boss to boss, behind the plugged headers: they carry a push
    # down on a plug, clear of every solder joint (asserted below).
    for y0 in (BY + RAIL_Y[0][0], BY + RAIL_Y[1][0]):
        shell = shell.union(box(BX + MOUNTS[0][0], BX + MOUNTS[2][0], y0, y0 + RAIL_W, WALL - 0.01, BZ))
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
    # Back skirt over the probe notches, joined to the back lip the same way.
    lid = lid.union(box(BSKIRT_X0 + TAB_CLEAR, BSKIRT_X1 - TAB_CLEAR, OW - WALL, OW, Z_SPLIT_B + SKIRT_GAP, OH))
    lid = lid.union(box(BSKIRT_X0 + TAB_CLEAR, BSKIRT_X1 - TAB_CLEAR, OW - WALL - lip_c - lip_t, OW - WALL + 0.01, OH - lip_h, OH))
    # Tab closing the jack slot above the bushing, joined to the lip above the lip's bottom (clear of the
    # jack's flange below it).
    jy0, jy1 = jack_y - hole_d / 2 + TAB_CLEAR, jack_y + hole_d / 2 - TAB_CLEAR
    lid = lid.union(box(OL - WALL + TAB_CLEAR, OL - TAB_CLEAR, jy0, jy1, jack_z + hole_d / 2 + TAB_CLEAR, OH))
    lid = lid.union(box(OL - WALL - lip_c - lip_t, OL - WALL + TAB_CLEAR + 0.01, jy0, jy1, OH - lip_h, OH))
    for px, py in POSTS:
        lid = lid.cut(cyl_z(px, py, OH - 1, LID + 2, LID_HOLE))
    return lid


BASE = enclosure_base()
LID_ASM = enclosure_lid()
tab_lengths = {"jack": OH - (jack_z + hole_d / 2 + TAB_CLEAR)}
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
solids["pcb"] = at_board(board)
solids["devkit"] = at_board(devkit)
for comp in COMPS:
    solids[comp.ref] = at_board(comp.body)
solids["jack"] = jack_body
colors = {name: cq.Color(0.55, 0.6, 0.65, 0.35) for name in ("enclosure_base", "enclosure_lid")}
colors.update({"pcb": cq.Color(0.15, 0.45, 0.2), "devkit": cq.Color(0.1, 0.2, 0.55)})

keepouts = {f"screw_head_{i}": at_board(s) for i, s in enumerate(screw_heads, start=1)}
keepouts["dc_plug"] = cq.Workplane("YZ").circle(DC_PLUG_D / 2).extrude(DC_PLUG_L).translate((bushing_end, jack_y, jack_z))
# The UART port's USB plug, straight out of the DevKit's USB end (the lid is off while it's plugged in).
usb_x0 = dk_right + DEVKIT.dim("usb_overhang")
usb_y, usb_z = dk_front + DEVKIT.dim("usb_port_1_offset"), dk_z1 + USB_AXIS
keepouts["usb_plug_uart"] = at_board(box(usb_x0, usb_x0 + USB_PLUG[2], usb_y - USB_PLUG[0] / 2, usb_y + USB_PLUG[0] / 2,
                                         usb_z - USB_PLUG[1] / 2, usb_z + USB_PLUG[1] / 2))
for i, (hx, hy) in enumerate(EAR_HOLES, start=1):  # straight driver path down to each ear screw
    keepouts[f"ear_driver_{i}"] = cyl_z(hx, hy, EAR[2], 80.0, 8.0)
# Mated housings, and their cables leaving straight out: the fans through the front, the probes through the back.
for group, housing, seat, s, cuts in ((fans, HOUSING, BY + face_c, -1, FAN_CUTS), (probes, HOUSING3, BY + face_b, +1, PROBE_CUTS)):
    hx, hl = housing.dim("length") / 2, housing.dim("height")
    hz0, hz1 = housing_z(housing)
    for g, (xc, *_) in zip(group, cuts):
        ref = g["header"].ref
        keepouts[f"housing_{ref}"] = box(xc - hx, xc + hx, *sorted((seat, seat + s * hl)), hz0, hz1)
        keepouts[f"cable_{ref}"] = box(xc - hx, xc + hx, *sorted((seat + s * hl, seat + s * (hl + CABLE_OUT))), hz0, hz1)
KEEP = ("screw_head", "dc_plug", "ear_driver", "housing_", "cable_", "usb_plug")
for name, shape in solids.items():
    assert shape.val().isValid(), name
# The jack has no flat, so only its nut stops it turning: its body, swept round its axis, must clear F1 and C1
# by the bushing's play in its slot plus 0.5 mm.
jack_r = math.hypot(JACK.dim("body_width"), JACK.dim("body_height")) / 2
jack_sweep = cq.Workplane("YZ").circle(jack_r).extrude(JACK.dim("depth_behind_panel")).translate((OL - WALL - JACK.dim("depth_behind_panel"), jack_y, jack_z))
slot_play = (hole_d - JACK.dim("thread_major_diameter")) / 2
for name in ("fuse_socket", "cap_bulk"):
    gap = jack_sweep.val().distance(solids[name].val())
    assert gap >= slot_play + 0.5, ("jack, turned in its slot, too near", name, round(gap, 2))
for (a, sa), (b, sb) in itertools.combinations({**solids, **keepouts}.items(), 2):
    if a.startswith(KEEP) and b.startswith(KEEP) and not {a.split("_")[0], b.split("_")[0]} in ({"dc", "ear"}, {"cable", "ear"}):
        continue
    if a.startswith("housing_") and b == a[len("housing_"):] or b.startswith("housing_") and a == b[len("housing_"):]:
        continue  # a housing mates over its own header's pins, inside its lock wall
    if {a, b} & {"usb_plug_uart"} and {a, b} & {"enclosure_lid"}:
        continue  # the lid is off while USB is plugged in
    vol = sum(s.Volume() for s in sa.intersect(sb).solids().vals())
    assert vol < 1e-3, ("collision", a, b, round(vol, 3))
assert min(grip, grip_b) >= GRIP_MIN - 1e-6, ("housing too short to grip outside the wall", round(grip, 2), round(grip_b, 2))
# Drop-in: the soldered board, with its headers and jack attached, lowers straight onto the bosses.
# Each part's footprint swept up to above the tray must miss the tray (docs/printing.md).
drop_group = {"pcb": solids["pcb"], "jack body": jack_inner, **{c.ref: solids[c.ref] for c in COMPS}}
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
# Test pieces (docs/printing.md, "Test pieces first"), small strips cut from the parts:
# - the tray's front-right corner: FAN4's notch and the web beside it, the corner post, the board boss and an ear;
# - the tray's back-right corner, an L: both probe notches along the back wall, and the right wall with the
#   jack slot and fillet, the corner post and the board boss;
# - the lid's right-hand edge, a C: both skirts from over a web to their ends, the jack tab, the lip and both
#   right-hand screw holes.
# Each fits against the real parts and against the others before the full tray and lid are printed.
fx0 = FAN_CUTS[-1][0] - FAN_CUTS[-1][1] / 2 - 6.0
leg_x0 = BX + MOUNTS[3][0] - BOSS_R - 1.0  # the whole back-right boss and post, so the board screws down at both right bosses
bx0 = BSKIRT_X0 - 10.0  # far enough past PROBE1's notch that its side isn't a free-standing column
COUPONS = {
    "fanctl_test_front": BASE.intersect(box(fx0, OL + EAR[1] + 1, -1, BY + MOUNTS[0][1] + BOSS_R + 3.0, -1, OH + 1)),
    "fanctl_test_back": BASE.intersect(box(bx0, OL, OW - 8.0, OW + 1, -1, OH + 1)
                                       .union(box(leg_x0, OL, jack_y - 15.0, OW + 1, -1, OH + 1))),
    # The lid piece's skirts start over the tray pieces' webs, so the 0.4 mm gaps can be seen.
    "fanctl_test_lid": LID_ASM.intersect(box(fx0, OL + 1, -1, 22.0, OH - 20, OH + LID + 1)
                                         .union(box(OL - 16.0, OL + 1, -1, OW + 1, OH - 20, OH + LID + 1))
                                         .union(box(bx0, OL + 1, OW - 12.0, OW + 1, OH - 20, OH + LID + 1))),
}
for name, shape in COUPONS.items():
    assert shape.val().isValid() and len(shape.solids().vals()) == 1, (name, "must be one valid solid")
print_rows = [
    export_print("fanctl_enclosure_base", to_origin(BASE), 1,
                 "tray: four bosses, four lid posts, four fan notches, two probe notches, jack slot, four corner ears; floor down"),
    export_print("fanctl_enclosure_lid", lid_print, 1, "lid with locating lip, front and back skirts, jack tab, four M3 holes; outer face down"),
    export_print("fanctl_test_front", to_origin(COUPONS["fanctl_test_front"]), 1,
                 "test piece: tray front-right corner with FAN4's notch, post, boss and ear; floor down"),
    export_print("fanctl_test_back", to_origin(COUPONS["fanctl_test_back"]), 1,
                 "test piece: tray back-right corner with both probe notches, the jack slot, post and boss; floor down"),
    export_print("fanctl_test_lid", to_origin(COUPONS["fanctl_test_lid"].rotate((0, 0, 0), (1, 0, 0), 180)), 1,
                 "test piece: lid right-hand edge with both skirt ends, the jack tab, lip and two screw holes; outer face down"),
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
# regulator plus I2R in the jack, the fuse and the reverse-polarity MOSFET (all the input current), and the fan
# current's I2R in the KK contacts and the board's power copper.
area = (OL * OW + 2 * (OL + OW) * (OH + LID)) / 1e6
# The regulator runs at the DevKit's light load, where a switcher is least efficient: use its 12 V figure there.
REG_EFF = BUCK.dim("efficiency_12v_light")
REG_EFF = REG_EFF / 100 if REG_EFF > 1 else REG_EFF
# D1 drops Vf between the regulator and the DevKit: the regulator delivers K times the DevKit's power.
V5 = BUCK.dim("output_voltage")
D_K = V5 / (V5 - DIODE.dim("vf_light"))
REG_EFF /= D_K  # from here on, "efficiency" is 12 V in to the DevKit's 5V pin, D1's loss included
assert 0.5 < REG_EFF < 1.0, ("regulator efficiency out of range", REG_EFF)
assert BUCK.dim("input_min") <= SUPPLY.dim("output_voltage") and SUPPLY.dim("overvoltage_trip_max") <= BUCK.dim("input_max"), \
    "regulator input range doesn't cover the supply, its over-voltage trip included"
module_max = DEVKIT.dim("module_ambient_max")
heat = {}
for site, cfg in SITES.items():
    fan = LIBRARY[cfg["fan"]]
    amps = fan.dims["current"].value if "current" in fan.dims else fan.dim("current_max")  # running, not start-up
    ch = [n * amps for _, n in cfg["channels"].values()]
    total = sum(ch)
    controller_w = DEVKIT_W / REG_EFF
    total_in = total + controller_w / SUPPLY.dim("output_voltage")
    q = {"devkit_and_regulator": controller_w,
         "jack": 2 * total_in ** 2 * CONTACT_OHM,
         "fuse": total_in ** 2 * FUSE.dim("cold_resistance"),
         "reverse_fet": total_in ** 2 * FET.dim("rds_on_max") * FET.dim(FET_TJ_FACTOR),
         "kk_contacts": sum(2 * i ** 2 * CONTACT_OHM for i in ch),
         "pcb_copper": total ** 2 * PCB_LOOP_OHM}
    q_w = sum(q.values())
    dt = 0.21 * q_w / area + 0.6
    assert AMBIENT_MAX + dt + 5.0 <= module_max, (site, "vents needed: inside within 5 C of the module's rating", round(dt, 1))
    q_max = (module_max - 5.0 - AMBIENT_MAX - 0.6) * area / 0.21  # inside power that uses up the margin
    devkit_max = (q_max - (q_w - q["devkit_and_regulator"])) * REG_EFF
    heat[site] = {"inside_w": {k: round(v, 2) for k, v in q.items()}, "total_w": round(q_w, 2), "rise_c": round(dt, 1),
                  "inside_c_at_ambient_max": round(AMBIENT_MAX + dt, 1), "devkit_w_allowed": round(devkit_max, 2),
                  "devkit_ma_at_5v_allowed": round(devkit_max / 5.0 * 1000)}

# --- Power-entry protection ------------------------------------------------------------------
# The fuse carries the largest continuous load within its datasheet's continuous derating and its rerating at
# 60 C (above the box's hottest air). The largest continuous load is every fan at its maximum rated current
# plus the most the DevKit may draw under the heat budget. The MOSFET takes the supply's over-voltage trip on
# its drain and gate, so the gate needs no zener clamp.
load_cont = max(sum(n * fan_figures(cfg["fan"])["amps"] for _, n in cfg["channels"].values())
                + heat[site]["devkit_w_allowed"] / REG_EFF / SUPPLY.dim("output_voltage")
                for site, cfg in SITES.items())
load_max = max(v["total_12v_current_a"] for v in report_sites.values())  # with the regulator at its full 6 W
fuse_hot = FUSE.dim("current_rating") * FUSE.dim("rerating_60c")
fuse_cont = fuse_hot * FUSE.dim("continuous_derating")
assert max(h["inside_c_at_ambient_max"] for h in heat.values()) <= FUSE_AIR_MAX, "fuse rerating taken at 60 C: the box runs hotter"
assert load_cont <= fuse_cont, ("fuse too small for the largest continuous load in the hot box", round(load_cont, 2), round(fuse_cont, 2))
assert load_max <= fuse_hot, ("fuse would open on the largest load", load_max, round(fuse_hot, 2))
assert FUSE_SOCKET.dim("current_rating") >= FUSE.dim("current_rating"), "fuse socket rated under its fuse"
assert abs(FET.dim("id_max")) >= FUSE.dim("current_rating"), "MOSFET rated under the fuse"
assert abs(FET.dim("vds_max")) >= SUPPLY.dim("overvoltage_trip_max"), "MOSFET drain rating under the supply's over-voltage trip"
assert abs(FET.dim("vgs_max")) > SUPPLY.dim("overvoltage_trip_max"), "the gate would need a zener clamp"
fuse_dc = FUSE.dims.get("voltage_rating_dc")
fuse_dc_v = fuse_dc.value if fuse_dc is not None and fuse_dc.value != "" else None
if fuse_dc_v is not None:
    assert fuse_dc_v >= SUPPLY.dim("overvoltage_trip_max"), "fuse's DC rating under the supply's over-voltage trip"
# The DevKit's 5V pin at the worst: the regulator at its low tolerance, less D1's maximum drop (its 1 A figure, for
# any load up to the DevKit's 0.5 A). Its LDO needs 3.3 V plus its dropout at 0.5 A.
acc = BUCK.dim("output_accuracy")
v5_pin_min = V5 * (1 - (acc / 100 if acc > 1 else acc)) - DIODE.dim("vf_max_1a")
assert v5_pin_min >= 3.3 + DEVKIT.dim("ldo_dropout_500ma"), ("DevKit's 5V pin too low for its LDO", round(v5_pin_min, 2))
protection = {
    "fuse": {"part": FUSE.id, "socket": FUSE_SOCKET.id, "rating_a": FUSE.dim("current_rating"),
             "rating_at_60c_a": round(fuse_hot, 2), "continuous_at_60c_a": round(fuse_cont, 2),
             "largest_continuous_load_a": round(load_cont, 2), "largest_load_a": load_max,
             "dc_rating_v": fuse_dc_v if fuse_dc_v is not None else "not rated for DC by the maker"},
    "devkit_5v": {"diode": DIODE.id, "vf_at_light_load_v": DIODE.dim("vf_light"), "pin_min_v": round(v5_pin_min, 2), "ldo_needs_v": round(3.3 + DEVKIT.dim("ldo_dropout_500ma"), 2),
                  "why": "D1 blocks USB on the DevKit from feeding back into the regulator; with USB and 12 V both on, the "
                         "DevKit's own USB Schottkys and D1 share the 5V net as a diode-OR"},
    "reverse_fet": {"part": FET.id, "rds_on_hot_ohm": round(FET.dim("rds_on_max") * FET.dim(FET_TJ_FACTOR), 4),
                    "vgs_max_v": abs(FET.dim("vgs_max")), "supply_overvoltage_trip_max_v": SUPPLY.dim("overvoltage_trip_max"),
                    "gate": "to ground through 10 kOhm; no zener: the gate never sees more than the supply's over-voltage trip"},
}

# --- PCB input and placement table ----------------------------------------------------------
# pcb/make_pcb.py reads this, builds the KiCad board from KiCad's footprints (custom ones for the
# right-angle headers and the lead pads), assigns each pad the net of the pin at its hole, routes it
# and runs DRC. Pad numbers map to pins as each footprint numbers them.
PAD_MAPS = {
    SOCKET.id: lambda pins: {k: k for k in pins},
    NPN.id: lambda pins: {"1": "E", "2": "B", "3": "C"},  # KiCad TO-92 with 2N3904's E-B-C
    CAP.id: lambda pins: {"1": "+", "2": "-"},
    BUCK.id: lambda pins: {"1": "VIN", "2": "GND", "3": "VOUT"},
    DIODE.id: lambda pins: {"1": "K", "2": "A"},  # KiCad's diode footprints: pad 1 is the cathode
    HEADER.id: lambda pins: {k: k for k in pins},
    HEADER3.id: lambda pins: {k: k for k in pins},
    SENSOR.id: lambda pins: {"1": "GND", "2": "DQ", "3": "VDD"},  # KiCad TO-92 pad 1 is the left lead seen from the flat face
    R_BASE.id: lambda pins: {"1": "1", "2": "2"},
    R_PULL.id: lambda pins: {"1": "1", "2": "2"},
    R_WIRE.id: lambda pins: {"1": "1", "2": "2"},
    FET.id: lambda pins: {"1": "G", "2": "D", "3": "S"},
    FUSE_SOCKET.id: lambda pins: {"1": "1", "2": "2"},
}
FOOTPRINTS = {
    SOCKET.id: "Connector_PinSocket_2.54mm:PinSocket_1x22_P2.54mm_Vertical",
    NPN.id: "Package_TO_SOT_THT:TO-92_Inline_Wide",
    CAP.id: "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm",
    BUCK.id: "Converter_DCDC:Converter_DCDC_RECOM_R-78E-0.5_THT",  # the same 11.6 x 8.5 x 10.4 mm SIP-3
    DIODE.id: "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal",
    HEADER.id: "custom:kk254_right_angle_1x04",
    HEADER3.id: "custom:kk254_right_angle_1x03",
    SENSOR.id: "Package_TO_SOT_THT:TO-92_Inline_Wide",
    R_BASE.id: "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
    R_PULL.id: "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
    R_WIRE.id: "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
    FET.id: "Package_TO_SOT_THT:TO-220-3_Horizontal_TabUp",
    FUSE_SOCKET.id: "Fuse:Fuseholder_TR5_Littelfuse_No560_No460",
}
SYMMETRIC = {HEADER.id, HEADER3.id, R_BASE.id, R_PULL.id, R_WIRE.id, FUSE_SOCKET.id}  # either pad order fits; nets follow the holes
pcb_components = []
for comp in COMPS:
    pin_map = PAD_MAPS[comp.part](comp.pins)
    pads = {pad: {"pin": pin, "xy": [round(v, 4) for v in grid_xy(*comp.pins[pin])], "net": seen.get((comp.ref, pin))}
            for pad, pin in pin_map.items()}
    bb = comp.body.val().BoundingBox()
    entry = {"ref": comp.label.split()[0], "name": comp.ref, "part": comp.part, "footprint": FOOTPRINTS[comp.part],
             "height": round(bb.zmax - T, 2),  # above the board's top, for the tall-part spacing rule
             # Edge connectors and the DevKit's sockets sit at the board edge by design.
             "edge_exempt": bool(comp.facing) or comp.part == SOCKET.id,
             "symmetric": comp.part in SYMMETRIC, "min_drill": round(comp.lead + LEAD_TOL + 0.25, 2), "pads": pads}
    maker_hole = LIBRARY[comp.part].dims.get("pcb_hole_diameter")
    if maker_hole is not None and maker_hole.value not in ("", None):  # the maker's recommended hole wins (docs/pcb.md)
        entry["hole"] = maker_hole.value
    if comp.facing:  # right-angle header: body toward its board edge, seating face past it
        hp = spec.get(comp.part)
        y_t = grid_xy(*comp.pins["1"])[1]
        entry["facing"] = "front" if comp.facing < 0 else "back"
        entry["face_y"] = round(y_t + comp.facing * hp.dim("tail_row_to_face"), 3)
        entry["tip_y"] = round(y_t + comp.facing * hp.dim("tail_row_to_front"), 3)
        entry["pin_labels"] = ({"1": "GND", "2": "12V", "3": "TACH", "4": "PWM"} if comp.part == HEADER.id
                               else {"1": "GND", "2": "DQ", "3": "3V3"})
    if comp is cap:  # its label to its left, clear of R11 behind it
        cx = (grid_xy(*comp.pins["+"])[0] + grid_xy(*comp.pins["-"])[0]) / 2
        entry["ref_at"] = [round(cx - CAP.dim("diameter") / 2 - 1.8, 3), round(grid_xy(*comp.pins["+"])[1], 3)]
    if comp.part == FET.id:  # KiCad's outline and courtyard follow the body out to the real bend
        entry["body_shift"] = [0.0, round(-(FET_BEND - KICAD_TO220_BEND), 3)]
        assert P - FET_PAD[0] >= MASK_WEB_MIN and (FET_PAD[0] - FET_HOLE) / 2 >= RING_MIN_X, "Q5 pads: mask web or ring too small"
        assert FET_HOLE >= comp.lead + 0.15, "Q5 hole too tight for its lead"
        entry["hole"], entry["pad_size"] = FET_HOLE, list(FET_PAD)
        entry["no_mount_hole"] = True  # no tab screw: the three soldered leads hold it, and a screw would sit at drain voltage
        entry["silk_letters"] = {"G": "G", "D": "D", "S": "S"}
        gx, gy = grid_xy(*comp.pins["G"])
        entry["ref_at"] = [round(gx - 3.0, 3), round(gy, 3)]  # beside the gate pin, clear of the long pads
    if comp.part == BUCK.id:  # pin names on its shallow side, readable once it's fitted
        bb = comp.body.val().BoundingBox()
        y_pin = grid_xy(*comp.pins["VIN"])[1]
        y_text = bb.ymax + 1.2 if bb.ymax - y_pin < y_pin - bb.ymin else bb.ymin - 1.2
        entry["pin_text"] = {name: [round(grid_xy(*h)[0], 3), round(y_text, 3)] for name, h in
                             zip(("IN", "G", "5V"), (comp.pins["VIN"], comp.pins["GND"], comp.pins["VOUT"]))}
    pcb_components.append(entry)
lead_pads = {
    # Labels in front of the + pad and behind the - pad: to their left is C1.
    "jack": {"drill": 1.3, "pad": 2.6, "labels": {"+": "+12V red", "-": "GND blk"}, "label_at": {"+": [0.0, -2.5], "-": [0.0, 2.5]},
             "note": "20 AWG leads to the panel jack: centre pin +, sleeve -"},
}
pcb_input = {
    "generated_by": "projects/fanctl/cad/board.py",
    "board": {"length": BL, "width": BW, "thickness": T, "mount_holes": [[round(x, 3), round(y, 3)] for x, y in MOUNTS],
              "mount_hole_diameter": BOARD.dim("mount_hole_diameter"), "mount_keepout": MOUNT_KEEPOUT,
              "copper_oz": BOARD.dim("copper_oz")},
    "coordinates": "mm from the board's front-left corner, X right, Y toward the back; KiCad flips Y",
    "nets": sorted(NETS),
    "power_nets": sorted(POWER_NETS),
    "power_current_a": max(v["total_12v_current_a"] for v in report_sites.values()),
    "pcb_loop_ohm_max": PCB_LOOP_OHM,
    "power_chain": [{"net": net, "from": [round(v, 4) for v in grid_xy(*hole_of(*a))],
                     "to": [[round(v, 4) for v in grid_xy(*hole_of(*b))] for b in bs]} for net, a, bs in POWER_CHAIN],
    "components": pcb_components,
    "lead_pads": {owner: {**lead_pads[owner], "pads": {name: {"xy": [round(v, 4) for v in grid_xy(*h)], "net": seen[(owner, name)]}
                                                      for name, h in pads.items()}}
                  for owner, pads in PADS.items()},
    "devkit": {"outline": [round(v, 3) for v in (dk_left, dk_front, dk_right, dk_front + DEVKIT.dim("pcb_width"))],
               "antenna_left": round(antenna_left, 3), "usb_end": "right"},
}
(OUT / "pcb-input.json").write_text(json.dumps(pcb_input, indent=1) + "\n")

lines = ["# Fan controller board placement", "",
         "<!-- Generated by cad/board.py. Edit the generator, not this file. -->", "",
         f"Where each part goes on the PCB. Positions are column-row on the {COLS} x {ROWS} placement grid, counted "
         "from the front-left on the component side, with the fan headers along the front. The PCB's silkscreen shows "
         "the same parts; this table and the pin table are for checking it.", "",
         "## Placement", "", "| Ref | Part | Pins (hole) |", "| --- | --- | --- |"]
for comp in COMPS:
    pins = ", ".join(f"{name} {label(h)}" for name, h in comp.pins.items()) if not comp.ref.startswith("socket_") else \
        f"1 {label(comp.pins['1'])} to 22 {label(comp.pins['22'])}"
    lines.append(f"| {comp.label} | {comp.part} | {pins} |")
for owner, pads in PADS.items():
    lines.append(f"| {owner} leads | {JACK.id} | "
                 + ", ".join(f"{name} {label(h)}" for name, h in pads.items()) + " |")
lines += ["", "## Pins", "", "| Hole | Part | Pin | Net |", "| --- | --- | --- | --- |"]
for (c, r), (ref, name) in sorted(holes.items(), key=lambda kv: (kv[0][1], kv[0][0])):
    if (ref, name) in seen:
        lines.append(f"| {label((c, r))} | {ref} | {name} | {seen[(ref, name)]} |")
(OUT / "board-placement.md").write_text("\n".join(lines) + "\n")
for stale in ("board-wiring.md", "board-component-side.svg", "board-solder-side.svg"):
    (OUT / stale).unlink(missing_ok=True)

# --- Report ----------------------------------------------------------------------------------
report = {
    "status": "design; nothing bought or built",
    "board": {"part": BOARD.id, "grid": [COLS, ROWS], "nets": len(NETS),
              "solder_joints": sum(len(c.pins) for c in COMPS) + sum(len(p) for p in PADS.values())},
    "pins": {"pwm": PWM_GPIO, "tach": TACH_GPIO, "one_wire": ONEWIRE_GPIO, "pwm_hz": fw_freq,
             "checked_against": "firmware/common.yaml"},
    "enclosure_mm": {"outer": [round(OL, 1), round(OW, 1), round(OH + LID, 1)],
                     "inside_height": round(inside_h, 1), "with_ears_length": round(OL + 2 * EAR[1], 1),
                     "jack_slot_width": hole_d,
                     "fan_cutouts": [[round(x, 1), round(w, 1), round(z0, 1), round(z1, 1)] for x, w, z0, z1 in FAN_CUTS],
                     "probe_cutouts": [[round(x, 1), round(w, 1), round(z0, 1), round(z1, 1)] for x, w, z0, z1 in PROBE_CUTS],
                     "fan_housing_proud_of_wall": round(grip, 1), "probe_housing_proud_of_wall": round(grip_b, 1),
                     "header_proud_of_wall": [round(protrude, 1), round(protrude_b, 1)]},
    "heat": {"cooling_area_m2": round(area, 4), "area": "lid and four walls; the floor is mounted",
             "ambient_max_c": AMBIENT_MAX, "module_limit_c": module_max, "margin_c": 5.0, "sites": heat,
             "vents": "none needed: every site stays 5 C or more under the module's rating"},
    "screws": {"board": f"4 x M3 x {BOARD_SCREW:g} pan head + washer, {board_engage:.1f} mm in a {BOSS_PILOT_DEPTH:g} mm pilot",
               "lid": f"4 x M3 x {LID_SCREW:g} pan head, {lid_engage:.1f} mm in a {POST_PILOT_DEPTH:g} mm pilot",
               "ears": "4 x M4 or #8 with 12 mm washers (ISO 7093), length to suit"},
    "sites": report_sites,
    "protection": protection,
    "printed_parts": print_rows,
}
(OUT / "controller-report.json").write_text(json.dumps(report, indent=2) + "\n")
print(f"cad: fan controller, {len(solids)} instances, {len(NETS)} nets, enclosure "
      f"{OL:.0f} x {OW:.0f} x {OH + LID:.0f} mm | " +
      ", ".join(f"{s}: {v['total_12v_current_a']} A" for s, v in report_sites.items()))
