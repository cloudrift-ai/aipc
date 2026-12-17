"""Lab rack: a Sysracks SRF 27.6.8 with its rear door off, sealed to the garage wall and cooled by outside air.

Run with ``hwkit cad`` (``make cad BUILD=labrack``). Builds the assembly, exports the
library models this build owns, and writes models/labrack-report.json: depth from the
wall, rack units, wall-opening positions, the seal's compression, the air path round
the shelf, the airflow and heat estimate, louver velocities and the electrical load.

The garage wall is the cabinet's back. A ring of closed-cell foam on the cabinet's rear
frame seals it to the wall, with hardwood stops in the corners setting the gap. Two
Orion OA280EC fans are embedded in the wall inside that ring, in 12 x 12 in openings:
the intake fan below the shelf, the exhaust fan above it. A horizontal baffle at shelf
height, from the rear rails to the wall, splits the space behind the rails into an
intake zone and an exhaust zone. Air comes in below the shelf, runs forward under the
deck, rises through the front and side gaps and the GPU lab node, and leaves high at
the back.

The GPU lab node is imported whole from the gpulab build's assembly STEP and placed on
the shelf; its parts belong to gpulab (a keepout here). The Hammond shelf envelope is
rebuilt at this cabinet's rail spacing.

Coordinates (mm): X across the cabinet from its left side seen from the front, Y from
the cabinet's outer front face toward the wall, Z up from the garage floor.
"""

from __future__ import annotations

import itertools
import json
import math
import re
import tomllib

import cadquery as cq

from hwkit import paths, spec
from hwkit.components import hammond_shelf
from hwkit.registry import classify_assembly

OUT = paths.MODELS
OUT.mkdir(parents=True, exist_ok=True)
GPULAB = paths.PROJECTS / "gpulab"

CAB = spec.get("sysracks-srf-27-6-8")
FAN = spec.get("orion-oa280ec-22-1tb24a")
SHELF = spec.get("hammond-rsus1931bk1")
SEAL = spec.get("labrack-rear-seal")
BAFFLE = spec.get("labrack-rear-baffle")
PLATE = spec.get("labrack-fan-plate")
MAINS = spec.get("mains-power")
UPS = spec.get("eaton-9px3000grt")
SWITCH = spec.get("ubiquiti-usw-pro-max-16")
SWITCH_KIT = spec.get("ubiquiti-uacc-pro-max-16-rm")
RECEPTACLE = spec.get("leviton-2320")
LOUVER = spec.get("byson-gable-vent-16x16")

U = 44.45  # EIA-310 rack unit
INCH = 25.4

# --- Owner's layout decisions and assumptions (not part dimensions) ---------------------------------
PLUG_ROOM = 50.0  # deck front to the inside of the glass door: right-angle C19 and slim Ethernet plugs
DECK_WALL_CLEAR_MIN = 10.0  # shelf deck's rear edge to the wall
WALL_OPENING = 12 * INCH  # 12 x 12 in fan openings
WALL_THICKNESS = 7.25 * INCH  # owner, 2026-12-13: at least 6.5 in from the drywall face to the stucco, plus its ~3/4 in
EDGE_MARGIN = 10.0  # fan plate to the foam ring, and plate to baffle
FANS_PER_SIDE = 1  # a 600 mm wide back covers one 12 x 12 in opening per zone
LOUVER_VELOCITY_MAX = 600.0  # fpm: above this a louver whistles and pulls in rain
DESIGN_TARGET_W = 10000.0  # owner's earlier long-term goal; this 600 mm cabinet's fans cool about half
CFM_PER_W_C = 1 / 1.76  # sea-level air: W = CFM x dT(C) / 1.76

# --- Site: the garage alcove the rack stands in (owner's measurements, 2026-12-12) ------------------
ALCOVE_DEPTH = 31.5 * INCH  # wall to the alcove's open front
ALCOVE_WIDTH = 34.5 * INCH
ALCOVE_HEIGHT = 60 * INCH
# Studs in the back wall (owner, 2026-12-13): 16 in on centre, the first one's centre 6.8-7 in from the
# alcove's left side. The cabinet goes where its fan openings sit centred in a stud bay for either value.
STUD_SPACING = 16 * INCH
STUD_WIDTH = 1.5 * INCH  # a 2x4 on edge (standard)
FIRST_STUD_FROM_LEFT = (6.8 * INCH, 7.0 * INCH)  # owner's measurement, as a range
STUD_DEPTH = 5.5 * INCH  # a 2x6: inferred from the 6.5 in to the stucco (a 2x4 wall is about 4.5 in)
STUD_NOTCH_MAX = 0.25  # IRC R602.6: notch in an exterior or bearing wall stud, fraction of its depth
RECEPTACLE_BOX_WIDTH = 2.3 * INCH  # single-gang old-work box, outside width (allowance)

# --- Receptacles: one NEMA L6-20R per circuit on the wall beside the cabinet (allowances) ------------
RECEPTACLE_PROUD = 6.0  # plate and receptacle face in front of the wall
PLUG_DIAMETER = 60.0  # L6-20P plug body and cord
PLUG_REACH = 120.0  # wall face to the cord's bend behind the plug
RECEPTACLE_PITCH = 150.0  # centre to centre, one above the other
GRIP_ROOM = 40.0  # free space on each side of a plug to grip it

# --- Rack units under the GPU lab, top to bottom (owner's decision, 2026-12-12) ---------------------
SWITCH_U = 1  # UniFi Pro Max 16 in its rack kit (owner, 2026-12-16)
UPS_U = 2  # each Eaton 9PX3000GRT: UPS A for the GPU lab, UPS B under it for the future server
# Everything below the UPSs is reserved for another server.
PSU_EFFICIENCY_FULL = 0.92  # WS3000 at 3 kW out (its library load note); used for the capped wall draw


def box(w, d, h, x, y, z):
    return cq.Workplane("XY").box(w, d, h, centered=(False, False, False)).translate((x, y, z))


def y_cylinder(diameter, length, x, y, z):
    """Cylinder along +Y from (x, y, z), its axis through x, z."""
    return cq.Workplane("XZ", origin=(x, y, z)).circle(diameter / 2).extrude(-length)


solids: dict[str, cq.Workplane] = {}
colors: dict[str, cq.Color] = {}
STEEL = cq.Color(0.30, 0.31, 0.34, 0.25)

# --- Cabinet ----------------------------------------------------------------------------------------
CW, CD, CH = CAB.dim("outer_width"), CAB.dim("outer_depth"), CAB.dim("outer_height")
T = CAB.dim("panel_thickness")
FDOOR = CAB.dim("front_door_depth")
RFW = CAB.dim("rear_frame_width")
Z0 = CAB.dim("underside_height")
RAIL_Z0 = Z0 + CAB.dim("rail_bottom_height")
RAIL_H = CAB.dim("rail_height")
RAIL_OPEN = CAB.dim("rail_opening")
RAIL_FLANGE = CAB.dim("rail_flange_width")
RS = CAB.dim("rail_sheet_thickness")
POST = next(p for p in CAB.provides if p["type"] == "rack-post-depth")["value"]
U_COUNT = int(CAB.dim("rack_units"))
assert abs(U_COUNT * U - RAIL_H) < 0.5, ("rail height is not the cabinet's rack units", U_COUNT, RAIL_H)
assert POST <= CAB.dim("rail_depth_max"), ("rails set deeper than the cabinet allows", POST)
assert abs(Z0 + CH - CAB.dim("height_on_casters")) < 0.5, ("underside height plus body differs from the catalog height", Z0 + CH)
lo, hi = hammond_shelf.MOUNT_DEPTH_RANGE
assert lo <= POST <= hi, ("rail spacing outside the shelf's range", POST, (lo, hi))

YF = FDOOR + PLUG_ROOM  # front rail plane = shelf deck front
y_rear_rail = YF + POST + 2  # behind the shelf's 2 mm rear bracket
assert y_rear_rail + RS < CD - RS, "rear rails outside the cabinet"

body_d = CD - RS  # side panels, roof and floor stop at the rear frame
solids["cabinet_side_left"] = box(T, body_d, CH, 0, 0, Z0)
solids["cabinet_side_right"] = box(T, body_d, CH, CW - T, 0, Z0)
solids["cabinet_roof"] = box(CW - 2 * T, body_d, T, T, 0, Z0 + CH - T)
solids["cabinet_floor"] = box(CW - 2 * T, body_d, T, T, 0, Z0)
solids["cabinet_front_door"] = box(CW - 2 * T, FDOOR, CH - 2 * T, T, 0, Z0 + T)
solids["cabinet_rear_frame"] = box(CW, RS, CH, 0, body_d, Z0).cut(box(CW - 2 * RFW, RS, CH - 2 * RFW, RFW, body_d, Z0 + RFW))
for n in ("side_left", "side_right", "roof", "floor", "front_door", "rear_frame"):
    colors[f"cabinet_{n}"] = STEEL
for side, x in (("left", CW / 2 - RAIL_OPEN / 2 - RAIL_FLANGE), ("right", CW / 2 + RAIL_OPEN / 2)):
    for end, y in (("front", YF - RS), ("rear", y_rear_rail)):
        solids[f"cabinet_rail_{end}_{side}"] = box(RAIL_FLANGE, RS, RAIL_H, x, y, RAIL_Z0)
        colors[f"cabinet_rail_{end}_{side}"] = cq.Color(0.55, 0.55, 0.58)

# --- Heights: intake zone, baffle, shelf, exhaust zone ----------------------------------------------
FW = SEAL.dim("foam_width")
assert FW >= RFW - 1, "foam narrower than the rear frame it seals"
ring_lo, ring_hi = Z0 + FW, Z0 + CH - FW  # inside of the foam ring
pt, pm = PLATE.dim("thickness"), PLATE.dim("margin")
plate_side = WALL_OPENING + 2 * pm
x_mid = CW / 2
assert x_mid - plate_side / 2 >= FW + EDGE_MARGIN, "fan plate wider than the foam ring"

intake_plate_z0 = ring_lo + EDGE_MARGIN
z_intake = intake_plate_z0 + plate_side / 2  # opening centre
baffle_t, baffle_gap = BAFFLE.dim("thickness"), BAFFLE.dim("deck_clearance")
fold = hammond_shelf.SIDE_HEIGHT
min_deck = intake_plate_z0 + plate_side + EDGE_MARGIN + baffle_t + baffle_gap + fold
deck_t = SHELF.dim("sheet_thickness")
deck_w, deck_d = SHELF.dim("deck_width"), SHELF.dim("deck_depth")
shelf_local = hammond_shelf.envelope_parts(deck_w, deck_d, deck_t, rail_spacing=POST)
bracket_below = -min(s.val().BoundingBox().zmin for s in shelf_local.values())  # bracket bottom below the deck top
exhaust_plate_z1 = ring_hi - EDGE_MARGIN
z_exhaust = exhaust_plate_z1 - plate_side / 2
# Owner's decisions: the GPU lab goes above the switch, the UPSs and room for another server, which sit
# in the intake zone's outside air (2026-12-12); the 27U cabinet lets the exhaust fan sit wholly above the
# GPU lab (2026-12-13), so its hot air rises straight into the fan and no card shades the opening. The
# shelf goes at the highest unit that keeps the node under the exhaust fan's plate.
fit = json.loads((GPULAB / "models" / "gpulab-fit-report.json").read_text())
node_h = fit["max_component_z_mm"]  # deck top to the node's highest point
max_deck = exhaust_plate_z1 - plate_side - EDGE_MARGIN - node_h
shelf_u = math.floor((max_deck - bracket_below - RAIL_Z0) / U) + 1
z_deck = RAIL_Z0 + (shelf_u - 1) * U + bracket_below
assert z_deck >= min_deck - 1e-6, ("no room for the intake fan plate and baffle under the shelf", z_deck, min_deck)
assert exhaust_plate_z1 - plate_side >= z_deck + node_h + EDGE_MARGIN - 1e-6, ("exhaust fan plate reaches down to the GPU lab", z_exhaust)
baffle_z0 = z_deck - fold - baffle_gap - baffle_t
assert baffle_z0 >= intake_plate_z0 + plate_side + EDGE_MARGIN - 1e-6, "baffle below the intake fan plate"

# --- Seal and wall --------------------------------------------------------------------------------
deck_rear = YF + deck_d
overhang = deck_rear - CD
gap = 5 * math.ceil((overhang + DECK_WALL_CLEAR_MIN) / 5)  # cabinet back to wall, on 5 mm steps
compression = 1 - gap / SEAL.dim("foam_free_thickness")
assert SEAL.dim("compression_min") <= compression <= SEAL.dim("compression_max"), ("foam compression out of range", compression)
y_wall = CD + gap
stop = SEAL.dim("stop_size")
assert abs(stop - FW) < 1e-6, "stop blocks must fill the foam ring's corners"
solids["seal_foam_top"] = box(CW - 2 * stop, gap, FW, stop, CD, Z0 + CH - FW)
solids["seal_foam_bottom"] = box(CW - 2 * stop, gap, FW, stop, CD, Z0)
solids["seal_foam_left"] = box(FW, gap, CH - 2 * stop, 0, CD, Z0 + stop)
solids["seal_foam_right"] = box(FW, gap, CH - 2 * stop, CW - FW, CD, Z0 + stop)
for n in ("top", "bottom", "left", "right"):
    colors[f"seal_foam_{n}"] = cq.Color(0.12, 0.12, 0.12)
for n, (x, z) in enumerate(((0, Z0), (CW - stop, Z0), (0, Z0 + CH - stop), (CW - stop, Z0 + CH - stop)), start=1):
    solids[f"seal_stop_{n}"] = box(stop, gap, stop, x, CD, z)
    colors[f"seal_stop_{n}"] = cq.Color(0.70, 0.55, 0.35)

# Baffle: rear rails to the wall at shelf height, inside the side panels, then inside the rear frame and foam.
baffle_front = y_rear_rail + RS
solids["baffle"] = box(CW - 2 * T, body_d - baffle_front, baffle_t, T, baffle_front, baffle_z0).union(
    box(CW - 2 * max(RFW, FW), y_wall - body_d, baffle_t, max(RFW, FW), body_d, baffle_z0)
)
colors["baffle"] = cq.Color(0.85, 0.80, 0.55)


# Cabinet across the alcove: the fan openings (centred behind the cabinet) centred in the stud bay that
# holds them for either measured first-stud position; the free width right of the cabinet takes the receptacles.
def studs(first):
    """(left, right) edges of each stud across the alcove, in alcove coordinates (0 = its left side)."""
    n = math.ceil((ALCOVE_WIDTH - first) / STUD_SPACING) + 1
    return [(c - STUD_WIDTH / 2, c + STUD_WIDTH / 2) for c in (first + k * STUD_SPACING for k in range(-1, n))]


bay_lo = max(FIRST_STUD_FROM_LEFT) + STUD_WIDTH / 2  # the bay right of the first stud, narrowed to both readings
bay_hi = min(FIRST_STUD_FROM_LEFT) + STUD_SPACING - STUD_WIDTH / 2
assert bay_hi - bay_lo >= WALL_OPENING, ("wall opening wider than the stud bay", bay_hi - bay_lo, WALL_OPENING)
ALCOVE_LEFT_CLEAR = (bay_lo + bay_hi) / 2 - x_mid  # cabinet's left side to the alcove's left side
assert ALCOVE_LEFT_CLEAR >= 0, ("cabinet would stand past the alcove's left side", ALCOVE_LEFT_CLEAR)
opening_x0, opening_x1 = ALCOVE_LEFT_CLEAR + x_mid - WALL_OPENING / 2, ALCOVE_LEFT_CLEAR + x_mid + WALL_OPENING / 2
stud_clear = min(
    min(opening_x0 - b if b <= opening_x0 else a - opening_x1 for a, b in studs(first) if b <= opening_x0 or a >= opening_x1)
    for first in FIRST_STUD_FROM_LEFT
)
for first in FIRST_STUD_FROM_LEFT:
    for a, b in studs(first):
        assert b <= opening_x0 or a >= opening_x1, ("a stud crosses the fan openings", first / INCH, (a, b))
wall_x0, wall_x1 = -ALCOVE_LEFT_CLEAR, ALCOVE_WIDTH - ALCOVE_LEFT_CLEAR  # the alcove's sides
y_alcove_front = y_wall - ALCOVE_DEPTH
wall = box(wall_x1 - wall_x0, WALL_THICKNESS, ALCOVE_HEIGHT, wall_x0, y_wall, 0)
fan_w, fan_h, fan_d = FAN.dim("width"), FAN.dim("height"), FAN.dim("depth")
assert fan_w <= WALL_OPENING and fan_h <= WALL_OPENING, ("fan larger than the wall opening", fan_w, WALL_OPENING)
assert fan_d <= WALL_THICKNESS, ("fan deeper than the wall", fan_d, WALL_THICKNESS)
assert FAN.dim("mount_hole_circle") / 2 < WALL_OPENING / 2, "mounting circle outside the opening: bolt to framing instead"
assert PLATE.dim("fan_hole_diameter") / 2 + FAN.dim("mount_hole_thread") < FAN.dim("mount_hole_circle") / 2, (
    "plate fan hole cuts the M6 holes"
)
for side, z in (("intake", z_intake), ("exhaust", z_exhaust)):
    wall = wall.cut(box(WALL_OPENING, WALL_THICKNESS, WALL_OPENING, x_mid - WALL_OPENING / 2, y_wall, z - WALL_OPENING / 2))
    solids[f"orion_{side}"] = box(fan_w, fan_d, fan_h, x_mid - fan_w / 2, y_wall, z - fan_h / 2)
    colors[f"orion_{side}"] = cq.Color(0.35, 0.55, 0.85) if side == "intake" else cq.Color(0.85, 0.45, 0.25)
    plate = box(plate_side, pt, plate_side, x_mid - plate_side / 2, y_wall - pt, z - plate_side / 2)
    solids[f"fan_plate_{side}"] = plate.cut(y_cylinder(PLATE.dim("fan_hole_diameter"), pt, x_mid, y_wall - pt, z))
    colors[f"fan_plate_{side}"] = cq.Color(0.62, 0.52, 0.38)
solids["garage_wall"] = wall

# --- Louvers: each set into the wall from outside (owner, 2026-12-13), no damper ---------------------
# The neck goes into a 16 in recess cut round the 12 in fan opening, as deep as the neck; the flange lies on
# the siding. The recess is wider than the stud bay, so it notches the studs either side (reported below).
y_out = y_wall + WALL_THICKNESS
nw, nh, nd = LOUVER.dim("neck_width"), LOUVER.dim("neck_height"), LOUVER.dim("depth")
lo, lf, lfd = LOUVER.dim("wall_opening"), LOUVER.dim("flange_width"), LOUVER.dim("face_depth")
assert nw <= lo and nh <= lo, ("louver neck larger than its wall opening", (nw, nh), lo)
assert lo >= WALL_OPENING, ("louver opening smaller than the fan opening", lo)
spread = WALL_THICKNESS - fan_d  # fan face to the louver's outside face, where the air spreads to the neck
assert spread - nd >= 0, ("louver neck runs into the fan", spread, nd)
assert z_exhaust - z_intake >= lf, ("louver flanges overlap", z_exhaust - z_intake, lf)
assert z_intake - lf / 2 >= 0, ("intake louver below the floor", z_intake - lf / 2)
for side, z in (("intake", z_intake), ("exhaust", z_exhaust)):
    wall = wall.cut(box(lo, nd, lo, x_mid - lo / 2, y_out - nd, z - lo / 2))
    neck = box(nw, nd, nh, x_mid - nw / 2, y_out - nd, z - nh / 2)
    solids[f"louver_{side}"] = neck.union(box(lf, lfd, lf, x_mid - lf / 2, y_out, z - lf / 2))
    colors[f"louver_{side}"] = cq.Color(0.78, 0.80, 0.82)
solids["garage_wall"] = wall
recess = (ALCOVE_LEFT_CLEAR + x_mid - lo / 2, ALCOVE_LEFT_CLEAR + x_mid + lo / 2)
notch_w = max(
    min(b, recess[1]) - max(a, recess[0]) for first in FIRST_STUD_FROM_LEFT for a, b in studs(first) if a < recess[1] and b > recess[0]
)
colors["garage_wall"] = cq.Color(0.85, 0.83, 0.78, 0.35)
solids["garage_floor"] = box(wall_x1 - wall_x0, ALCOVE_DEPTH + WALL_THICKNESS, 100, wall_x0, y_alcove_front, -100)
colors["garage_floor"] = cq.Color(0.70, 0.70, 0.68, 0.5)

# --- Shelf and the GPU lab node ---------------------------------------------------------------------
x_deck = x_mid - deck_w / 2
place = cq.Location(cq.Vector(x_deck, YF, z_deck))
for name, s in shelf_local.items():
    solids[name] = s.translate((x_deck, YF, z_deck))
    colors[name] = cq.Color(0.24, 0.27, 0.30)

step = GPULAB / "models" / "gpulab-assembly.step"
assert step.is_file(), f"{step} missing: run make all BUILD=gpulab first"
assert [round(v, 3) for v in fit["deck_mm"]] == [round(deck_w, 3), round(deck_d, 3)], "gpulab deck differs from the shelf spec"
node: dict[str, tuple[cq.Shape, cq.Color | None]] = {}
for shape, name, loc, color in cq.Assembly.importStep(str(step)):
    leaf = name.split("/")[-1]
    moved = shape.moved(loc).moved(place)
    if leaf.startswith("Hammond_"):
        continue  # rebuilt above at this cabinet's rail spacing
    if leaf.startswith("RSUS1931BK1_drill_plan_deck"):
        solids["Hammond_deck_drill_plan"] = cq.Workplane().add(moved)
        colors["Hammond_deck_drill_plan"] = cq.Color(0.24, 0.27, 0.30)
        continue
    node[f"gpulab_{leaf}"] = (moved, color)
assert "Hammond_deck_drill_plan" in solids, "gpulab STEP has no drilled deck"
node_bb = cq.Compound.makeCompound([s for s, _ in node.values()]).BoundingBox()
node_top = node_bb.zmax
assert abs(node_top - z_deck - fit["max_component_z_mm"]) < 0.5, "gpulab STEP height differs from its fit report"
top_u = math.ceil((node_top - RAIL_Z0) / U)
assert top_u <= U_COUNT, ("GPU lab node above the top rack unit", top_u)
assert node_bb.ymin >= YF - 1e-6 and node_bb.ymax <= deck_rear + 1e-6, "GPU lab node beyond the deck"
assert y_wall - pt > deck_rear, "fan plates reach the shelf deck"

# --- Receptacles beside the cabinet ---------------------------------------------------------------
# On the wall to the cabinet's right, outside the foam ring: reachable without moving the cabinet and
# clear of the air path. Centred on the two UPSs: circuit A feeds UPS A, circuit B UPS B; their cords leave
# through a brush grommet in the right side panel near the back.
x_rec = (CW + wall_x1) / 2
assert x_rec - PLUG_DIAMETER / 2 - CW >= GRIP_ROOM, ("no room to grip the plugs beside the cabinet", x_rec)
assert wall_x1 - (x_rec + PLUG_DIAMETER / 2) >= GRIP_ROOM, ("no room to grip the plugs at the alcove side", x_rec)
rec_box = (ALCOVE_LEFT_CLEAR + x_rec - RECEPTACLE_BOX_WIDTH / 2, ALCOVE_LEFT_CLEAR + x_rec + RECEPTACLE_BOX_WIDTH / 2)
for first in FIRST_STUD_FROM_LEFT:
    for a, b in studs(first):
        assert b <= rec_box[0] or a >= rec_box[1], ("a stud behind the receptacle boxes", first / INCH, (a, b))


def u_z(first, count=1):
    """Bottom and top above the floor of rack units first .. first + count - 1."""
    return RAIL_Z0 + (first - 1) * U, RAIL_Z0 + (first - 1 + count) * U


bays = {"switch": (shelf_u - SWITCH_U, SWITCH_U)}
bays["ups_a"] = (bays["switch"][0] - UPS_U, UPS_U)
bays["ups_b"] = (bays["ups_a"][0] - UPS_U, UPS_U)
bays["future"] = (1, bays["ups_b"][0] - 1)
assert bays["future"][1] >= 1, ("no rack units left under the UPSs", bays)
for name, bay in (("switch_cords", "switch"), ("future", "future")):
    z0, z1 = u_z(*bays[bay])
    solids[f"reserve_{name}"] = box(RAIL_OPEN, y_rear_rail - YF, z1 - z0, x_mid - RAIL_OPEN / 2, YF, z0)
    colors[f"reserve_{name}"] = cq.Color(0.55, 0.75, 0.95, 0.25)
# The switch in its rack kit, as the kit's installation guide draws it: ports to the front, flush with the
# ears, and the adapter's storage box on its right. Held by the front rails only. The rest of the unit stays
# reserved for its cords.
sw_w, sw_d, sw_h = SWITCH.dim("length"), SWITCH.dim("width"), SWITCH.dim("height")
kit_w, kit_d, kit_h = SWITCH_KIT.dim("box_width"), SWITCH_KIT.dim("box_depth"), SWITCH_KIT.dim("box_height")
assert sw_w + kit_w <= RAIL_OPEN, ("switch and its kit's storage box wider than the rail opening", sw_w + kit_w)
assert max(sw_h, kit_h) <= SWITCH_U * U, ("switch taller than its rack unit", sw_h, kit_h)
switch_rear_room = y_rear_rail - (YF + max(sw_d, kit_d))  # storage box to the rear rails, for the mains cord
assert switch_rear_room >= PLUG_ROOM, ("no room for the switch's cords behind it", switch_rear_room)
x_sw = x_mid - (sw_w + kit_w) / 2
z0, z1 = u_z(*bays["switch"])
solids["switch"] = box(sw_w, sw_d, sw_h, x_sw, YF, (z0 + z1 - sw_h) / 2)
colors["switch"] = cq.Color(0.82, 0.84, 0.86)
solids["switch_kit_box"] = box(kit_w, kit_d, kit_h, x_sw + sw_w, YF, (z0 + z1 - kit_h) / 2)
colors["switch_kit_box"] = cq.Color(0.28, 0.29, 0.31)
solids["reserve_switch_cords"] = solids["reserve_switch_cords"].cut(solids["switch"]).cut(solids["switch_kit_box"])
ups_w, ups_d, ups_h = UPS.dim("width"), UPS.dim("depth"), UPS.dim("height")
assert ups_w <= RAIL_OPEN, ("UPS wider than the rail opening", ups_w)
assert ups_h <= UPS_U * U, ("UPS taller than its rack units", ups_h)
ups_rear_room = y_rear_rail - (YF + ups_d)  # UPS rear panel to the rear rails, for its input and output plugs
assert ups_rear_room >= PLUG_ROOM, ("UPS rear plugs reach past the rear rails", ups_rear_room)
for side in ("a", "b"):
    z0, z1 = u_z(*bays[f"ups_{side}"])
    solids[f"ups_{side}"] = box(ups_w, ups_d, ups_h, x_mid - ups_w / 2, YF, (z0 + z1 - ups_h) / 2)
    colors[f"ups_{side}"] = cq.Color(0.18, 0.18, 0.20)
z_rec_mid = (u_z(*bays["ups_b"])[0] + u_z(*bays["ups_a"])[1]) / 2
# A second full-depth shelf would reach the wall too: its deck must clear the intake fan's plate and leave
# room for a baffle, which puts it at U{lowest_full_shelf_u} or higher, above the future bay. So the future bay
# takes a rack-mount chassis or a shelf that stops at the rear rails.
lowest_full_shelf_u = math.ceil((min_deck - bracket_below - RAIL_Z0) / U) + 1
rec_w, rec_h = RECEPTACLE.dim("plate_width"), RECEPTACLE.dim("plate_height")
assert RECEPTACLE_PITCH >= rec_h, "receptacle plates overlap"
receptacle_z = {"a": z_rec_mid + RECEPTACLE_PITCH / 2, "b": z_rec_mid - RECEPTACLE_PITCH / 2}  # A above, like UPS A
for circuit, z in receptacle_z.items():
    solids[f"receptacle_{circuit}"] = box(rec_w, RECEPTACLE_PROUD, rec_h, x_rec - rec_w / 2, y_wall - RECEPTACLE_PROUD, z - rec_h / 2)
    colors[f"receptacle_{circuit}"] = cq.Color(0.80, 0.81, 0.82)
    plug_len = PLUG_REACH - RECEPTACLE_PROUD
    solids[f"ups_{circuit}_plug"] = y_cylinder(PLUG_DIAMETER, plug_len, x_rec, y_wall - PLUG_REACH, z)
    colors[f"ups_{circuit}_plug"] = cq.Color(0.15, 0.15, 0.15)

# --- Alcove -----------------------------------------------------------------------------------------
site = ("garage_wall", "garage_floor")
placed = cq.Compound.makeCompound([s.val() for n, s in solids.items() if n not in site]).BoundingBox()
assert placed.xmin >= wall_x0 - 1e-6 and placed.xmax <= wall_x1 + 1e-6, ("rack wider than the alcove", placed.xmin, placed.xmax)
assert placed.zmax <= ALCOVE_HEIGHT + 1e-6, ("rack taller than the alcove", placed.zmax, ALCOVE_HEIGHT)
# Depth is an open finding the owner will solve later (2026-12-12): reported, not asserted.
depth_over = y_alcove_front - placed.ymin

# --- Checks ---------------------------------------------------------------------------------------
for name, shape in solids.items():
    assert shape.val().isValid(), name


def collide(a: cq.Shape, b: cq.Shape) -> float:
    ba, bb = a.BoundingBox(), b.BoundingBox()
    if any(
        getattr(ba, k + "min") >= getattr(bb, k + "max") - 1e-6 or getattr(ba, k + "max") <= getattr(bb, k + "min") + 1e-6 for k in "xyz"
    ):
        return 0.0
    return sum(s.Volume() for s in a.intersect(b).Solids())


pairs = 0
for (a, sa), (b, sb) in itertools.combinations(solids.items(), 2):
    vol = collide(sa.val(), sb.val())
    assert vol < 1e-3, ("collision", a, b, round(vol, 3))
    pairs += 1
node_pairs = 0
for name, sa in solids.items():
    if name == "Hammond_deck_drill_plan":
        continue  # the node stands on and screws through the deck; gpulab checks those stacks
    for leaf, (sb, _) in node.items():
        vol = collide(sa.val(), sb)
        assert vol < 1e-3, ("collision with the GPU lab", name, leaf, round(vol, 3))
        node_pairs += 1

assembly = cq.Assembly(name="labrack")
for name, shape in solids.items():
    assembly.add(shape, name=name, color=colors[name])
for name, (shape, color) in node.items():
    assembly.add(shape, name=name, color=color or cq.Color(0.2, 0.65, 0.35))
assembly.save(str(paths.ASSEMBLY_STEP))
bom = classify_assembly(assembly)
assert not bom["errors"], bom["errors"]

# --- System load checks against the equipment specs ----------------------------------------------
gpulab_psu = spec.load_library()["corsair-ws3000"]
psu_w = next(r["load"] for r in gpulab_psu.requires if r["type"] == "ac-power")
ups_heat = UPS.quantity * UPS.dim("heat_online")  # full-load figure for both: an upper bound
switch_w = SWITCH.dim("power_max")
heat_w = psu_w + ups_heat + switch_w
system = spec.system_spec()
for typ, expect in (("ac-power", psu_w), ("cabinet-heat-removal", heat_w)):
    declared = next(r["load"] for r in system["requires"] if r["type"] == typ)
    assert abs(declared - expect) < 0.5, (
        f"system.toml {typ} load {declared} != {expect:.1f} (WS3000, UPS heat and the switch); update system.toml"
    )
gpulab_psu_use = tomllib.loads((GPULAB / "parts" / "corsair-ws3000.toml").read_text())
assert gpulab_psu_use["part"] == "purchased/corsair-ws3000", "gpulab changed its PSU; update system.toml"

# --- Report ---------------------------------------------------------------------------------------
derate = next(p for p in FAN.provides if p["type"] == "cabinet-heat-removal")["derate"]
est_cfm = FANS_PER_SIDE * FAN.dim("airflow") * derate  # intake and exhaust in series count once
louver_free_ft2 = FANS_PER_SIDE * LOUVER.dim("net_free_area") / 144
fan_hole_ft2 = FANS_PER_SIDE * math.pi / 4 * (PLATE.dim("fan_hole_diameter") / INCH / 12) ** 2
FT2 = (INCH * 12) ** 2


def cfm_for(watts, rise):
    return watts / rise / CFM_PER_W_C


inner_w = CW - 2 * T
path_mm2 = {"front_gap": inner_w * PLUG_ROOM, "side_gaps": (inner_w - hammond_shelf.OVERALL_WIDTH) * deck_d}
path_ft2 = sum(path_mm2.values()) / FT2
assert path_ft2 >= fan_hole_ft2, ("air path round the shelf smaller than the fan", round(path_ft2, 3), round(fan_hole_ft2, 3))
load_cfm_15 = cfm_for(heat_w, 15)
fans_w = FAN.quantity * FAN.dim("power")
# UPS A: the GPU lab at its card power caps (gpulab's DC budget), the switch and one wall fan. Uncapped it can't run on UPS A.
gpulab_check = json.loads((GPULAB / "models" / "compatibility-report.json").read_text())
dc = next(c for c in gpulab_check["checks"] if c["type"] == "dc-power" and "corsair-ws3000" in c["providers"])
dc_load = float(re.match(r"load ([\d.]+) W", dc["detail"]).group(1))
gpulab_capped_w = dc_load / PSU_EFFICIENCY_FULL
ups_rating = UPS.dim("rated_power")
ups_a_w = gpulab_capped_w + switch_w + FAN.dim("power")
assert ups_a_w <= ups_rating, ("UPS A overloaded with the GPU lab at its caps", round(ups_a_w), ups_rating)
assert psu_w > ups_rating, "the WS3000 at full load now fits UPS A: revisit the cap note"
circuit_w = MAINS.dim("circuit_voltage") * MAINS.dim("circuit_current")
circuit_cont_w = 0.8 * circuit_w  # NEC continuous load
ups_input_max = ups_rating / UPS.dim("efficiency")  # full UPS load, before battery charging
circuit_a_w = ups_a_w / UPS.dim("efficiency")
circuit_a_bypass_w = psu_w + switch_w + FAN.dim("power")  # caps off: the UPS overloads to bypass and the circuit feeds it all

report = {
    "status": "preliminary design; nothing bought, cut or measured. Door, frame, rail, caster and wall values are allowances",
    "depth": {
        "wall_to_front_face_mm": round(y_wall, 1),
        "cabinet_mm": CD,
        "cabinet_to_wall_gap_mm": gap,
        "deck_past_cabinet_back_mm": round(overhang, 1),
        "deck_to_wall_mm": round(y_wall - deck_rear, 1),
        "plug_room_in_front_of_deck_mm": PLUG_ROOM,
    },
    "alcove": {
        "size_mm": [round(ALCOVE_WIDTH, 1), round(ALCOVE_DEPTH, 1), round(ALCOVE_HEIGHT, 1)],
        "size_basis": "owner's measurement 2026-12-12: 34.5 in wide, 31.5 in deep, 60 in tall",
        "cabinet_from_left_side_mm": round(ALCOVE_LEFT_CLEAR, 1),
        "studs": {
            "spacing_mm": round(STUD_SPACING, 1),
            "first_centre_from_left_side_mm": [round(v, 1) for v in FIRST_STUD_FROM_LEFT],
            "basis": "owner, 2026-12-13: 16 in on centre, first stud 6.8-7 in from the left side",
            "fan_bay_mm": [round(bay_lo, 1), round(bay_hi, 1)],
            "openings_from_left_side_mm": [round(opening_x0, 1), round(opening_x1, 1)],
            "opening_to_nearest_stud_mm": round(stud_clear, 1),
        },
        "free_width_right_of_cabinet_mm": round(wall_x1 - CW, 1),
        "headroom_above_cabinet_mm": round(ALCOVE_HEIGHT - placed.zmax, 1),
        "front_past_alcove_mm": round(depth_over, 1),
        "depth_status": "OPEN: the cabinet stands out of the alcove by this much; owner will solve later" if depth_over > 0 else "fits",
    },
    "cabinet": {
        "model": CAB.name,
        "outer_mm": [CW, CD, CH],
        "underside_above_floor_mm": Z0,
        "rail_spacing_mm": POST,
        "front_rail_from_front_mm": YF,
        "rear_door": "removed; the wall is the back",
    },
    "rack_units": {
        "gpulab": f"U{shelf_u}-U{top_u} (shelf brackets U{shelf_u}-U{shelf_u + 1}), the highest that keeps it under the exhaust fan",
        "free_above": f"U{top_u + 1}-U{U_COUNT}, in the exhaust zone" if top_u < U_COUNT else "none",
        **{bay: f"U{first}-U{first + count - 1}" if count > 1 else f"U{first}" for bay, (first, count) in bays.items()},
        "below_shelf": "intake zone: outside air runs forward from the intake fan through these units and up to the shelf",
        "deck_to_exhaust_plate_mm": round(exhaust_plate_z1 - plate_side - z_deck, 1),
        "node_top_to_exhaust_plate_mm": round(exhaust_plate_z1 - plate_side - z_deck - node_h, 1),
        "future_limits": (
            f"a rack-mount chassis, or a shelf that stops at the rear rails: a deck reaching the wall below U{lowest_full_shelf_u} "
            f"would cover the intake fan (plate {intake_plate_z0:.0f}-{intake_plate_z0 + plate_side:.0f} mm above the floor)"
        ),
        "deck_top_above_floor_mm": round(z_deck, 1),
        "node_top_above_floor_mm": round(node_top, 1),
    },
    "switch": {
        "model": SWITCH.name,
        "unit": f"U{bays['switch'][0]}",
        "width_with_kit_box_mm": round(sw_w + kit_w, 1),
        "rail_opening_mm": RAIL_OPEN,
        "ports_to_glass_door_mm": PLUG_ROOM,
        "kit_box_to_rear_rails_mm": round(switch_rear_room, 1),
        "basis": "case and storage box from the tech specs, axes and arrangement from the rack kit's installation guide drawings; "
        "front flush with the rail plane (assumed)",
    },
    "seal": {
        "foam_mm": [FW, SEAL.dim("foam_free_thickness")],
        "compressed_to_mm": gap,
        "compression": round(compression, 3),
        "foam_length_m": round(2 * 2 * ((CW - 2 * stop) + (CH - 2 * stop)) / 1000, 2),
        "foam_length_basis": "ring length x 2 layers",
        "stop_blocks_mm": [stop, gap, stop],
    },
    "baffle": {
        "size_mm": [round(inner_w, 1), round(y_wall - baffle_front, 1), baffle_t],
        "top_above_floor_mm": round(baffle_z0 + baffle_t, 1),
        "below_deck_folds_mm": baffle_gap,
    },
    "wall_openings": {
        "size_mm": round(WALL_OPENING, 1),
        "centre_from_cabinet_left_mm": round(x_mid, 1),
        "intake_centre_above_floor_mm": round(z_intake, 1),
        "exhaust_centre_above_floor_mm": round(z_exhaust, 1),
        "vertical_separation_mm": round(z_exhaust - z_intake, 1),
        "basis": "centred behind the cabinet, inside the foam ring; the cabinet stands where they are centred in the stud bay",
    },
    "air_path_round_shelf": {
        "front_gap_ft2": round(path_mm2["front_gap"] / FT2, 3),
        "side_gaps_ft2": round(path_mm2["side_gaps"] / FT2, 3),
        "total_ft2": round(path_ft2, 3),
        "fan_hole_ft2": round(fan_hole_ft2, 3),
        "basis": "gross gaps; rails, slides and cables block part of them",
    },
    "airflow": {
        "fans_per_side": FANS_PER_SIDE,
        "free_air_cfm": FANS_PER_SIDE * FAN.dim("airflow"),
        "derate": derate,
        "estimated_cfm": est_cfm,
        "evidence": "allowance: free-air rating, intake and exhaust in series count once, derated for louvers, filter and the shelf",
        "heat_removal_w": {f"{dt}C_rise": round(est_cfm * dt * CFM_PER_W_C) for dt in (10, 15, 20)},
        "current_load_w": round(heat_w, 1),
        "current_load_basis": "GPU lab WS3000 at full load, both UPSs' full-load heat and the switch (upper bounds)",
        "cfm_needed_current_load": {f"{dt}C_rise": round(cfm_for(heat_w, dt)) for dt in (10, 15, 20)},
        "cfm_needed_design_target": {f"{dt}C_rise": round(cfm_for(DESIGN_TARGET_W, dt)) for dt in (10, 15, 20)},
        "design_target_w": DESIGN_TARGET_W,
        "headroom_w_15C_rise": round(est_cfm * 15 * CFM_PER_W_C - heat_w),
    },
    "louver_velocity_fpm": {
        "free_area_ft2_per_side": round(louver_free_ft2, 2),
        "at_estimated_cfm": round(est_cfm / louver_free_ft2),
        "at_current_load_15C": round(load_cfm_15 / louver_free_ft2),
        "limit": LOUVER_VELOCITY_MAX,
        "free_area_needed_ft2_current_load_15C": round(load_cfm_15 / LOUVER_VELOCITY_MAX, 2),
        "free_area_needed_ft2_full_speed": round(est_cfm / LOUVER_VELOCITY_MAX, 2),
        "basis": f"{LOUVER.name}, {LOUVER.dim('net_free_area'):.0f} sq in net free area (allowance: not published)",
        "mount": "set into the wall from outside, neck in a 16 in recess, flange on the siding",
        "fan_face_to_louver_face_mm": round(spread, 1),
        "stud_notch_mm": {
            "width_per_side_max": round(notch_w, 1),
            "depth": f"the neck's {nd:.1f} mm minus the siding and sheathing (not measured)",
            "depth_limit": round(STUD_NOTCH_MAX * STUD_DEPTH, 1),
            "skin_needed_min": round(nd - STUD_NOTCH_MAX * STUD_DEPTH, 1),
            "basis": "IRC R602.6: a stud in an exterior wall may be notched to 25 % of its depth",
        },
    },
    "electrical": {
        "fans_w": fans_w,
        "fans_a_at_240v": round(fans_w / 240, 2),
        "gpulab_full_load_w": psu_w,
        "switch_w": switch_w,
        "gpulab_capped_w": round(gpulab_capped_w),
        "gpulab_capped_basis": f"gpulab's capped DC budget {dc_load:.0f} W / {PSU_EFFICIENCY_FULL} WS3000 efficiency",
        "ups": {
            "model": UPS.name,
            "rating_w": ups_rating,
            "ups_a_load_w": round(ups_a_w),
            "ups_a_fraction": round(ups_a_w / ups_rating, 3),
            "ups_a_basis": "GPU lab at its card caps, the switch and the intake fan; over the usual 80% margin, accepted by the owner",
            "ups_b_load_w": FAN.dim("power"),
            "ups_b_basis": "the exhaust fan until the future server is chosen",
            "rear_plug_room_mm": round(ups_rear_room, 1),
            "runtime_full_load_min": UPS.dim("runtime_full_load"),
        },
        "circuit_capacity_w": circuit_w,
        "circuit_continuous_w": circuit_cont_w,
        "circuit_a_w": round(circuit_a_w),
        "circuit_a_bypass_w": circuit_a_bypass_w,
        "ups_input_at_full_load_w": round(ups_input_max),
        "receptacles": {
            "type": "NEMA L6-20R, one per circuit, single-gang",
            "centre_from_cabinet_left_mm": round(x_rec, 1),
            "centre_right_of_cabinet_mm": round(x_rec - CW, 1),
            "centre_from_alcove_left_mm": round(ALCOVE_LEFT_CLEAR + x_rec, 1),
            "centres_above_floor_mm": {k: round(z, 1) for k, z in receptacle_z.items()},
            "basis": "wall beside the cabinet, outside the foam ring, level with the two UPSs (A above B); "
            "UPS cords through a brush grommet in the right side panel near the back",
        },
    },
    "mass_kg": {
        "cabinet": CAB.dim("mass"),
        "gpulab_shelf_and_node": fit["shelf_mass_kg"],
        "ups": round(UPS.quantity * UPS.dim("mass"), 1),
        "switch_and_kit": round(SWITCH.dim("mass") + SWITCH_KIT.dim("mass"), 1),
        "total": round(
            CAB.dim("mass") + fit["shelf_mass_kg"] + UPS.quantity * UPS.dim("mass") + SWITCH.dim("mass") + SWITCH_KIT.dim("mass"), 1
        ),
        "cabinet_rating": CAB.dim("load_rating"),
    },
    "gpulab_instances": len(node),
    "collision_pairs_checked": {"labrack": pairs, "against_gpulab": node_pairs},
}
assert load_cfm_15 / louver_free_ft2 <= LOUVER_VELOCITY_MAX, ("louver too small for the current load", round(load_cfm_15 / louver_free_ft2))
need_sq_in = math.ceil(load_cfm_15 / LOUVER_VELOCITY_MAX * 144)
declared_louver = next(r for r in system["requires"] if r["type"] == "exterior-louver")
assert declared_louver["min"] == need_sq_in, f"system.toml exterior-louver min {declared_louver['min']} != {need_sq_in} sq in; update it"
assert ups_input_max <= circuit_cont_w, ("a fully loaded UPS over its circuit's continuous rating", ups_input_max, circuit_cont_w)
assert circuit_a_bypass_w <= circuit_cont_w, ("circuit A over its continuous rating with UPS A on bypass", circuit_a_bypass_w)
(OUT / "labrack-report.json").write_text(json.dumps(report, indent=2) + "\n")
print(
    f"cad: lab rack, {len(solids)} + {len(node)} gpulab instances; wall to front {y_wall:.0f} mm; shelf at U{shelf_u};",
    f"seal {gap} mm ({compression:.0%}); est. {est_cfm:.0f} CFM, {report['airflow']['heat_removal_w']}",
)
if depth_over > 0:
    print(f"cad: OPEN: cabinet front {depth_over:.0f} mm past the {ALCOVE_DEPTH / INCH:.1f} in alcove (owner: solve later)")
