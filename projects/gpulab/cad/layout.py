"""GPU lab node on a Hammond RSUS1931BK1 shelf.

Run with ``hwkit cad`` (``make cad BUILD=gpulab``). Builds the assembly, the
deck drill plan and the fit report; asserts on collisions, card spacing,
deck depth, screw stacks and cable reach.

Coordinates (mm): X across the deck from the left edge, Y from the deck front
toward the rear, Z up from the deck top. The H12D-8D sits at the front left
with its I/O edge facing the rack front, on eight #6-32 standoffs screwed from
below through the steel deck; its four x16 slots hold MCIO host adapters,
each split x8x8 for two riser cards. The PSU lies on its side at the
front right, held by AIPC's printed PSU bracket
(hwkit.components.atx_psu_bracket) on its AC face; its modular face points to
the rear. The GPU and riser leads drop through a slot in the deck behind it,
run back under the deck (the shelf is an upside-down tray, open below) and come
up through one hole beside each card's tail; the board's leads stay on top
(hwkit.components.deck_openings). The bracket is an AIPC library part: this script builds the same
geometry, asserts it matches the library model and never exports it.

Behind the board the eight riser cards stand upright across the width at free
spacing (each its thickness plus one common air gap in front of its cooler; the
first card's gap is longer where the MCIO ribbons need it), turned round: bracket
on the left (low X) on two metal posts, tail to the right, cooler side toward
the front, PCB planes normal to Y. The 2-slot blowers stand between the bigger
cards; a riser too close to the one in front for its MCIO plug moves to a
second lane, LANE_SHIFT to the right, where the plug clears the riser in front. Each C-Payne CP-0231 riser lies under its own
card on four M3 standoffs, so its MCIO input opens toward the host; the flat
MCIO cables come down behind the board through slots in the deck, run in the
tray under it and come back up through a slot in front of each riser's plug.

Values below that are not part dimensions are layout allowances or come from
the PCIe CEM drawing and the AIPC survey; see the fit report for evidence.
"""

from __future__ import annotations

import itertools
import json
import math

import cadquery as cq

from hwkit import paths, spec
from hwkit.components import atx_mobo_mount as mobo_mount
from hwkit.components import atx_psu_bracket as psu_bracket
from hwkit.components import deck_openings
from hwkit.components import hammond_shelf
from hwkit.components import pcie_post as post_hw
from hwkit.registry import classify_assembly

OUT = paths.MODELS
OUT.mkdir(parents=True, exist_ok=True)

# Shelf deck.
SHELF = spec.get("hammond-rsus1931bk1")
W, D, T = SHELF.dim("deck_width"), SHELF.dim("deck_depth"), SHELF.dim("sheet_thickness")

# Layout allowances.
EDGE = 10.0  # PSU and post line inset from the deck edges
REAR_MARGIN = 0.5  # least deck behind the rearmost card body
PSU_BRACKET_MARGIN = 1.0  # PSU bracket foot behind the deck front edge
HOLE_EDGE_MIN = 6.0  # least distance from a deck hole to the deck edge
COOLERS = ("open-air", "flow-through", "blower")
AIR_GAP_MIN = 10.0  # least free space in front of any card's cooler side; every gap between cards is the same (allowance)
CARD_EDGE_ABOVE_RISER = 4.0  # a card's edge-finger bottom above the riser or board PCB top (connector seat allowance)
# A card's cooler and backplate start this far above the riser or board PCB top. The card PCB's main edge rests on
# the x16 slot top (11.0 mm, C-Payne's model); the CP-0231's 11.4 mm power header sits under the cooler, so coolers
# are assumed to clear 12 mm. Allowance: check each card.
COOLER_ABOVE_RISER = 12.0
CPU_COOLER_ENVELOPE = (90.0, 90.0, 100.0)  # no cooler chosen yet
BACKER_OD = 12.0  # post backing washers under the deck (hwkit.components.pcie_post)
CABLE_SLACK = 60.0  # bend and service loop allowance per MCIO route
# Standoff screws, all inserted from below through the steel (ASME B18.6.3 / ISO 7045 pan heads, nominal).
BOARD_SCREW_BELOW = 0.1875 * 25.4  # #6-32 x 3/16 in pan head into each board standoff
BOARD_SCREW_ABOVE = 0.25 * 25.4  # #6-32 x 1/4 in board screw
BOARD_SCREW_HEAD = (6.9, 2.3)  # #6 pan head diameter, height
RISER_SCREW = 6.0  # M3 x 6 pan head, below and above
RISER_SCREW_HEAD = (5.6, 1.8)  # M3 pan head diameter, height
RISER_WASHER = (7.0, 0.5)  # M3 washer under the lower screw head: OD, thickness
MIN_ENGAGEMENT, MIN_TIP_GAP = 3.0, 1.0  # thread engagement per screw; space between opposed screw tips
DRILL = {"#6-32": 3.7, "M3": 3.5, "M4": 5.0}  # clearance holes in the deck
RISER_LEAD_LIFT = 5.7  # riser leads run under the coolers at the 6-pin header's mid height above the riser PCB
RISER_PLUG_LENGTH = 20.0  # 6-pin plug body in front of the riser's header before the lead (allowance)
IO_EDGE_SETBACK = 4.0  # board I/O edge behind the deck front: the adapter brackets' faces stay 2 mm inside the deck (allowance)
LANE_SHIFT = 30.0  # a second-lane riser card moves this far right: its MCIO plug clears the socket of the riser in front
LANE_CLEAR = 1.0  # least gap between a riser's MCIO ribbon and the socket of a riser in the same lane in front of it
CABLE_D = {"12v-2x6": 10.0, "pcie-8pin": 9.0, "riser": 8.0, "atx-24pin": 15.0, "eps-8pin-cpu": 9.0}  # bundle diameters (allowance)
# Under-deck leads (allowances): bundle centres in the pan, the riser holes beside the card tails and the feed slot behind
# the PSU. Holes are 1-1/8 in (step drill); the slot is two such holes joined by straight cuts.
FEED_HOLE_D = 1.125 * 25.4
FEED_SLOT_D = 1.375 * 25.4  # the feed slot is wider (1-3/8 in ends), so it stays short enough to clear the first lead hole
PAN_Z = -20.0  # bundle centre below the deck top: clear of the screw heads and washers under it
RISE_X = 382.0  # X of the riser holes and the run under the deck: past every card tail, 6 mm of steel to the right edge
DROP_Z = 15.0  # leads come down to this height above the slot before they go through it
HOST_BAND_OFFSET = 15.0  # MCIO ribbon centre beside its host adapter's component side once it runs back over the board
HOST_RUN_Z = 82.0  # MCIO ribbons run back over the board at this height (the plug exits at about 72 mm)
DROP_SETBACK = 9.0  # MCIO ribbons come down to the deck this far behind the board's far edge (clear of its standoffs)
MCIO_PAN_Z = PAN_Z  # MCIO ribbon centre where it runs flat in the tray under the deck
TRAY_STRAIGHT = 10.0  # straight ribbon in the tray before and after each bend, so the folds clear the bends (allowance)
TRAY_CLEAR = 1.0  # least straight between the first riser's two tray straights
MCIO_SLOT_WIDTH = 0.5 * 25.4  # MCIO slots: two 1/2 in holes joined by straight cuts; pass a plug and its ribbons
MCIO_SLOT_LENGTH = 36.0
TOP_BEND = 40.0  # straight lead above a top-edge connector before it bends (12V-2x6 guidance is about 35 mm)
CABLE_SLACK_FACTOR = 1.1  # buy leads 10% longer than the modeled route

# PCIe CEM 2.0 and the AIPC survey (projects/aipc/cad/atx_shelf_mounts.py, projects/aipc/cad/shelf_layout.py).
PITCH = spec.dim("huananzhi-h12d-8d", "slot_pitch") / 2  # 20.32 mm single-slot pitch
KEY_FROM_FACE = 59.05  # CEM Fig. 6-2: bracket outside face to connector key
POST_BEYOND_FACE = 4.05  # AIPC: posts at PCB edge +6, bracket face at +1.95
FACE_BEYOND_IO_EDGE = 1.95  # AIPC survey: a slot card's bracket face 1.95 mm past the board's I/O edge
POST_FROM_PLANE = 9.0  # AIPC survey: bracket tab hole 9 mm from the card PCB plane, cooler side
BACK_SIDE = 4.0  # card back side beyond its PCB plane (AIPC V100 allowance)
# AIPC H12D survey: flange Z141 over Berserk's board on the 6 mm rail and keystone-1451b standoffs (a library part
# gpulab no longer uses, so it is read from the library).
FLANGE_ABOVE_PCB = 141.0 - (mobo_mount.THICKNESS + spec.load_library()["keystone-1451b"].dim("length") + 1.6)
FLANGE_BELOW_ROD_TOP = 4.0  # AIPC: flange Z141, rod top Z145
ATX_SITES = {"A": (0.65, 0.4), "C": (5.55, 0.4), "F": (11.75, 1.3), "G": (0.65, 6.5), "H": (5.55, 6.5),
             "K": (0.65, 9.35), "L": (5.55, 9.35), "M": (11.75, 9.35)}  # ATX 2.2 datums (inches), H12D populated sites

# Host adapters in all four H12D x16 slots, each split x8x8 for two riser cards.
ADAPTER_SLOTS = (1, 2, 3, 4)
# Riser cards from the board toward the rear: the big cards (3.5 and 3 slots, open-air or flow-through) by capped
# power, so the heaviest leads stay shortest (5090 400 W, 4090 320, 7900 XTX 320, 3090 250), each followed by a
# 2-slot blower (R9700 270, B70 190, B60 160, B50 70). Every gap between cards is the same. Every value comes from
# its part.toml.
CARDS = ["zotac-rtx-5090-solid", "amd-radeon-ai-pro-r9700", "nvidia-rtx-4090-fe", "intel-arc-pro-b70",
         "amd-rx-7900-xtx-reference", "asrock-arc-pro-b60-creator", "nvidia-rtx-3090-fe", "intel-arc-pro-b50"]


def box(x0, y0, z0, dx, dy, dz):
    return cq.Workplane("XY").box(dx, dy, dz, centered=False).translate((x0, y0, z0))


def cooler_type(part):
    role = part.role
    return next(kind for kind in COOLERS if f"({kind} cooler)" in role)


solids: dict[str, cq.Workplane] = {}
colors: dict[str, cq.Color] = {}


def add(name, shape, color):
    assert name not in solids, name
    solids[name] = shape
    colors[name] = color


def hex_standoff(x, y, across_flats, bore, height):
    return cq.Workplane("XY").center(x, y).polygon(6, across_flats * 2 / math.sqrt(3)).circle(bore / 2).extrude(height)


def screw_from_below(x, y, length, shank_d, head, washer=None):
    """Pan head screw under the deck (with an optional washer), shank up through the steel; Z of the tip is returned."""
    head_d, head_h = head
    washer_od, washer_t = washer or (0.0, 0.0)
    seat = -T - washer_t  # underside of the washer stack: the head bears here
    shape = (cq.Workplane("XY").center(x, y).circle(head_d / 2).extrude(head_h).translate((0, 0, seat - head_h))
             .union(cq.Workplane("XY").center(x, y).circle(shank_d / 2).extrude(length).translate((0, 0, seat))))
    if washer:
        shape = shape.union(cq.Workplane("XY").center(x, y).circle(washer_od / 2).circle(shank_d / 2 + 0.2).extrude(washer_t)
                            .translate((0, 0, seat)))
    return shape, seat + length


def screw_stack(standoff, length, below, above, pcb_t, washer_t=0.0):
    """Opposed screws in one female/female standoff: thread engagement each side and the gap between the tips."""
    lower = below - T - washer_t
    upper = above - pcb_t
    gap = length - lower - upper
    assert lower >= MIN_ENGAGEMENT and upper >= MIN_ENGAGEMENT, (standoff, "thread engagement", round(lower, 2), round(upper, 2))
    assert gap >= MIN_TIP_GAP, (standoff, "screw tips too close", round(gap, 2))
    return {"standoff": standoff, "standoff_length_mm": length, "screw_from_below_mm": round(below, 3),
            "screw_from_above_mm": round(above, 3), "deck_mm": T, "washer_below_mm": washer_t, "pcb_mm": pcb_t,
            "engagement_below_mm": round(lower, 2), "engagement_above_mm": round(upper, 2), "tip_gap_mm": round(gap, 2),
            "basis": "nominal lengths; standoff threaded through; physical fit not verified"}


# --- Board on standoffs, CPU envelope, PSU and bracket, host adapters ----------------------------
BOARD = spec.get("huananzhi-h12d-8d")
BW, BD, BT = BOARD.dim("pcb_width"), BOARD.dim("pcb_depth"), BOARD.dim("pcb_thickness")
BOARD_STANDOFF = spec.get("keystone-1451d")
STANDOFF_L, STANDOFF_AF = BOARD_STANDOFF.dim("length"), BOARD_STANDOFF.dim("across_flats")
# Front left, I/O edge at Y = BY facing the rack front, just behind the deck front: no card stands in a board slot,
# so no bracket posts stand in front of it.
BX = EDGE  # front left
BY = IO_EDGE_SETBACK
assert BY - FACE_BEYOND_IO_EDGE >= 2.0 - 1e-9, "adapter bracket faces past the deck front"
BZ = STANDOFF_L  # standoffs straight on the steel
BOARD_TOP = BZ + BT
board_stack = screw_stack(BOARD_STANDOFF.id, STANDOFF_L, BOARD_SCREW_BELOW, BOARD_SCREW_ABOVE, BT)


def board_xy(x_local, from_io_edge):
    """Board-local x (from the low-X PCB edge with the I/O edge toward +Y, as in AIPC) to shelf XY.

    The board is turned 180 degrees from Berserk's orientation, so the I/O edge faces the deck front.
    """
    return BX + BW - x_local, BY + from_io_edge


def library_match(part_id, print_shape):
    """The same printed part: this build's copy and the library model differ by less than 0.5 mm3."""
    model = cq.importers.importStep(str(spec.get(part_id).model_step)).val()
    ours = print_shape.val()
    diff = ours.cut(model).Volume() + model.cut(ours).Volume()
    assert diff < 0.5, (part_id, "differs from the library model", round(diff, 3))


add("H12D_8D_board", box(BX, BY, BZ, BW, BD, BT), cq.Color(0.1, 0.35, 0.15))
standoff_sites = {}
for site, (u, v) in ATX_SITES.items():
    x, y = board_xy(u * 25.4, v * 25.4)
    standoff_sites[site] = (x, y)
    add(f"H12D_6_32_standoff_{site}", hex_standoff(x, y, STANDOFF_AF, 3.6, STANDOFF_L), cq.Color(0.85, 0.75, 0.4))
    screw, _ = screw_from_below(x, y, BOARD_SCREW_BELOW, 3.5, BOARD_SCREW_HEAD)
    add(f"H12D_6_32_screw_{site}", screw, cq.Color(0.65, 0.65, 0.68))
cpu_x, cpu_y = board_xy(BOARD.dim("cpu_center_x"), BOARD.dim("cpu_center_from_io_edge"))
cw, cd, ch = CPU_COOLER_ENVELOPE
add("H12D_SP3_CPU_and_cooler_envelope", box(cpu_x - cw / 2, cpu_y - cd / 2, BOARD_TOP, cw, cd, ch), cq.Color(0.55, 0.55, 0.6))

PSU = spec.get("corsair-ws3000")
PSU_X = W - EDGE - PSU.dim("height")  # front right, on its side: the 86 mm face is the footprint width; modular face toward the rear
PSU_Y = PSU_BRACKET_MARGIN + psu_bracket.FOOT_REACH  # AC face; the bracket and its foot sit in front of it
PSU_FACE_Y = PSU_Y + PSU.dim("depth")
add("PSU_Corsair_WS3000", box(PSU_X, PSU_Y, 0.0, PSU.dim("height"), PSU.dim("depth"), PSU.dim("width")), cq.Color(0.15, 0.15, 0.17))
# AIPC's bracket, turned 180 degrees: its 86 mm frame spans the PSU face from PSU_X; the LED bypass overhangs the low-X side.
BRACKET_FACE_W = 86.0
bracket_print = psu_bracket.bracket(berserk=True)
library_match("psu_bracket", bracket_print)


def psu_local(x, depth):
    """Bracket-local x and depth in front of the AC face to shelf XY."""
    return PSU_X + BRACKET_FACE_W - x, PSU_Y - depth


bracket = psu_bracket.installed(bracket_print, 0.0, 0.0).rotate((0, 0, 0), (0, 0, 1), 180).translate((PSU_X + BRACKET_FACE_W, PSU_Y, 0))
assert bracket.val().BoundingBox().ymin >= PSU_BRACKET_MARGIN - 1e-6 and bracket.val().BoundingBox().xmin >= 0
add("printed_PSU_bracket", bracket, cq.Color(0.68, 0.58, 0.77))
psu_anchors = [psu_local(x, depth) for x, depth in psu_bracket.SHELF_ANCHORS]
for i, (x, y) in enumerate(psu_anchors, 1):
    add(f"PSU_bracket_M4_anchor_{i}", cq.Workplane("XY").center(x, y).circle(2.0).extrude(6.0 + T + 4).translate((0, 0, -T - 4))
        .union(cq.Workplane("XY").center(x, y).circle(4.5).extrude(2.5).translate((0, 0, 6.0))), cq.Color(0.65, 0.65, 0.68))

def slot_plane_x(slot):
    """Shelf X of an H12D slot's card plane. Turned board: the component side faces +X, the card runs +Y."""
    return board_xy(BOARD.dim("slot1_plane_x") - (slot - 1) * BOARD.dim("slot_pitch"), 0)[0]


SLOT_EDGE_Z = BOARD_TOP + CARD_EDGE_ABOVE_RISER  # bottom of a slot card's edge finger (connector seat allowance)

# Host adapters: PCB, the two right-angle MCIO sockets on the component side and the cable plugs in them.
# The sockets open toward the card's top edge, so each plug goes in from above and its ribbon leaves upward.
HOST = spec.get("cpayne-cp0120-mcio-host-adapter")
# MCIO cables, shortest first, with the instance-name prefix each one's assembly match expects. Each riser gets the
# shortest cable that reaches it. They share one plug and ribbon envelope (all allowances), so one route fits both.
MCIO_CABLES = [(spec.get("cpayne-mcio-8i-cable-0p75m"), "mcio_cable_"), (spec.get("generic-mcio-8i-cable-1m"), "mcio_cable_1m_")]
MCIO_CABLES.sort(key=lambda c: c[0].dim("length"))
CABLE = MCIO_CABLES[0][0]
ENVELOPE = ("plug_width", "plug_thickness", "plug_length", "ribbon_width", "ribbon_thickness")
assert all(c.dim(k) == CABLE.dim(k) for c, _ in MCIO_CABLES for k in ENVELOPE), "MCIO cables differ in plug or ribbon size"
PLUG_W, PLUG_T, PLUG_L = CABLE.dim("plug_width"), CABLE.dim("plug_thickness"), CABLE.dim("plug_length")
RIB_W, RIB_T = CABLE.dim("ribbon_width"), CABLE.dim("ribbon_thickness")
PLUG_LIFT = 0.2  # plug overmold underside above the board face it lies on (allowance)
host_ports = []
for slot in ADAPTER_SLOTS:
    plane_x = slot_plane_x(slot)
    ht = HOST.dim("pcb_thickness")
    face = plane_x + ht / 2  # component side
    adapter = box(plane_x - ht / 2, BY, SLOT_EDGE_Z, ht, HOST.dim("pcb_length"), HOST.dim("pcb_height"))
    mate_z = SLOT_EDGE_Z + HOST.dim("mcio_mating_above_edge")
    for port in (1, 2):
        yc = BY + HOST.dim(f"mcio_{port}_center")
        sw, sd, sh = HOST.dim("mcio_socket_width"), HOST.dim("mcio_socket_depth"), HOST.dim("mcio_socket_height")
        adapter = adapter.union(box(face, yc - sw / 2, mate_z - sd, sh, sw, sd))
        host_ports.append({"slot": slot, "port": port, "plane_x": plane_x,
                           "plug": box(face + PLUG_LIFT, yc - PLUG_W / 2, mate_z, PLUG_T, PLUG_W, PLUG_L),
                           "exit": (face + PLUG_LIFT + PLUG_T / 2, yc, mate_z + PLUG_L)})
    add(f"host_adapter_slot{slot}_CP0120", adapter, cq.Color(0.1, 0.1, 0.12))
HOST_TOP_Z = SLOT_EDGE_Z + HOST.dim("pcb_height")

# --- Riser cards on the deck ----------------------------------------------------------------------
# The riser cards are turned round: bracket on the left (low X) on posts, tail to the right, cooler side toward the
# front (-Y). The CP-0231 lies under its own card's cooler, so its MCIO input, which opens toward the riser's edge
# away from the slot, then faces the host at the front.
POST_X = EDGE
FACE_X = POST_X + POST_BEYOND_FACE
KEY_X = FACE_X + KEY_FROM_FACE

RISER = spec.get("cpayne-cp0231-mcio-device-adapter")
RL, RW, RT = RISER.dim("pcb_length"), RISER.dim("pcb_width"), RISER.dim("pcb_thickness")
RISER_STANDOFF = spec.get("wurth-970160321")
STANDOFF_H, RISER_STANDOFF_AF = RISER_STANDOFF.dim("height"), RISER_STANDOFF.dim("across_flats")
assert RISER_STANDOFF.dim("thread_length") >= STANDOFF_H, "riser standoff must be threaded through"
RISER_Z = STANDOFF_H  # standoffs straight on the steel
RISER_TOP = RISER_Z + RT
riser_stack = screw_stack("wurth-970160321", STANDOFF_H, RISER_SCREW, RISER_SCREW, RT, RISER_WASHER[1])
assert RISER.dim("power_height") <= COOLER_ABOVE_RISER - 0.5, "the riser's power header reaches the cooler allowance"


def riser_xy(x, y, py, dx=0.0):
    """C-Payne model frame (x along the slot from the tail-side end, y from the slot-side edge) to shelf XY.

    Turned so the bracket end points to low X and the model's +y (the card's cooler side) to -Y; the slot centre
    lies on the card plane py. dx is the card's lane shift to the right.
    """
    return KEY_X + dx + RISER.dim("key_x") - x, py + RISER.dim("slot_center_y") - y


def riser_box(x0, x1, y0, y1, z0, z1, py, dx=0.0):
    (ax, ay), (bx, by) = riser_xy(x0, y0, py, dx), riser_xy(x1, y1, py, dx)
    return box(min(ax, bx), min(ay, by), z0, abs(bx - ax), abs(by - ay), z1 - z0)


MCIO_X = riser_xy((RISER.dim("mcio_x0") + RISER.dim("mcio_x1")) / 2, 0, 0)[0]  # the riser input used at x8, lane 1
MCIO_AXIS_Z = RISER_Z - RISER.dim("mcio_axis_below")
assert MCIO_AXIS_Z + PLUG_T / 2 <= RISER_Z + 1e-6, "riser-end plug would push into the riser PCB"
POWER_FACE_X = riser_xy(RISER.dim("power_x0"), 0, 0)[0]  # right-angle header, plug goes in from +X
POWER_Z = RISER_TOP + RISER.dim("power_height") / 2
# MCIO ribbon bends (see the MCIO section): centreline radius, and where the bend above a riser's deck slot starts.
MCIO_R = CABLE.dim("bend_radius") + RIB_T / 2
UPPER_BEND_START_Z = MCIO_AXIS_Z - MCIO_R
# Least spacing between two risers in one lane. The rear riser's ribbon, bending up out of its deck slot into its
# plug, reaches the height of a socket's underside ro*cos(theta) in front of the plug's ribbon exit; the socket of
# the riser in front must end LANE_CLEAR before that. Closer risers go to alternate lanes.
_ro = MCIO_R + RIB_T / 2
_rise = (RISER_Z - RISER.dim("mcio_below") - UPPER_BEND_START_Z) / _ro
_reach = _ro * math.cos(math.asin(_rise)) if _rise < 1.0 else 0.0
LANE_SPACING_MIN = (RISER.dim("mcio_y1") - RISER.dim("mcio_y0")) + PLUG_L + _reach + LANE_CLEAR
# A second-lane plug must clear the first-lane socket beside it.
assert LANE_SHIFT >= (PLUG_W + (RISER.dim("mcio_x1") - RISER.dim("mcio_x0"))) / 2 + 2.0, "lane shift too small for the MCIO plugs"

# --- Cards, risers and posts ----------------------------------------------------------------------
rod_length = spec.dim("obt-pcie-support", "rod_length")
rod_top = post_hw.BASE_HEIGHT + rod_length
post_seat_z = rod_top - FLANGE_BELOW_ROD_TOP
card_flange_z = RISER_TOP + FLANGE_ABOVE_PCB
# The bracket flange may rest a little above the post seat (the screw pulls it down), never below it.
assert 0.0 <= card_flange_z - post_seat_z <= 1.0, ("card flange against the post seat", round(card_flange_z - post_seat_z, 3))


def add_posts(card_id, xys):
    """A card's bracket posts: Wurth hex base on the steel, OBT rod and stud, screw and washers from below."""
    tag = card_id.replace("-", "_")
    for j, (x, y) in enumerate(xys, 1):
        assert y + BACKER_OD / 2 <= D - T, (card_id, "post backing washer on the shelf's rear fold", round(y, 2))
        base = (cq.Workplane("XY").polygon(6, post_hw.BASE_AF * 2 / math.sqrt(3)).extrude(post_hw.BASE_HEIGHT)
                .cut(cq.Workplane("XY").circle(1.5).extrude(post_hw.BASE_HEIGHT)).translate((x, y, 0)))
        add(f"{tag}_M3_SW5p5_14mm_standoff_{j}", base, cq.Color(0.8, 0.7, 0.4))
        add(f"{tag}_metal_OBT_PCIe_post_{j}_survey",
            cq.Workplane("XY").center(x, y).circle(3.0).extrude(rod_length).translate((0, 0, post_hw.BASE_HEIGHT)),
            cq.Color(0.62, 0.62, 0.64))
        add(f"{tag}_OBT_9mm_stud_{j}", cq.Workplane("XY").center(x, y).circle(1.5).extrude(post_hw.OBT_STUD_LENGTH)
            .translate((0, 0, post_hw.BASE_HEIGHT - post_hw.OBT_STUD_LENGTH)), cq.Color(0.62, 0.62, 0.64))
        add(f"{tag}_M3x8_post_screw_{j}", cq.Workplane("XY").center(x, y).circle(1.5).extrude(post_hw.BOTTOM_SCREW_LENGTH)
            .translate((0, 0, -T - post_hw.BACKER_T - post_hw.SMALL_WASHER_T)), cq.Color(0.65, 0.65, 0.68))
        add(f"{tag}_post_backing_washer_{j}", cq.Workplane("XY").center(x, y).circle(6).circle(2.2).extrude(post_hw.BACKER_T)
            .translate((0, 0, -T - post_hw.BACKER_T)), cq.Color(0.5, 0.5, 0.55))


placements = []
riser_holes = {}
# Behind the board: the MCIO ribbons come down through their drop slots, then the board's leads cross toward it in a
# lane behind them; the first card's air gap starts behind that strip.
LEAD_D_MAX = max(CABLE_D.values())
cross_y = BY + BD + DROP_SETBACK + (RIB_T + 1.0) + RIB_T / 2 + 1.0 + LEAD_D_MAX / 2
front_zone_end = cross_y + LEAD_D_MAX / 2
# The rearmost card: its riser's rear standoff hole keeps HOLE_EDGE_MIN to the deck's rear edge.
rear_hole = max(RISER.dim("slot_center_y") - RISER.dim(k) for k in ("hole_y0", "hole_y1"))
rear_body_limit = min(D - REAR_MARGIN, D - HOLE_EDGE_MIN - rear_hole + BACK_SIDE)
deck_depth_available = rear_body_limit - front_zone_end
provided_depth = next(p["capacity"] for p in SHELF.provides if p["type"] == "gpu-deck-depth")
assert abs(provided_depth - math.floor(deck_depth_available * 10) / 10) < 0.05, \
    ("gpu-deck-depth capacity in parts/hammond-rsus1931bk1.toml", provided_depth, "layout has", round(deck_depth_available, 2))


def deck_depth(part):
    """Depth one card takes: thickness plus the least air gap in front of its cooler (its part.toml says the same)."""
    need = part.dim("thickness") + AIR_GAP_MIN
    declared = next(r["load"] for r in part.requires if r["type"] == "gpu-deck-depth")
    assert abs(declared - need) < 0.05, (part.id, "gpu-deck-depth in parts/<id>.toml", declared, "layout needs", round(need, 2))
    return need


card_parts = [spec.get(c) for c in CARDS]
depth_needed = sum(deck_depth(p) for p in card_parts)
depth_spare = deck_depth_available - depth_needed
assert depth_spare >= 0, ("the cards need more deck depth than there is", round(depth_needed, 1), round(deck_depth_available, 1))
# The first card's gap also has to let its MCIO ribbon turn in the tray: from the front drop behind the board (a port-1
# drop; the port assignment takes no drop that doesn't fit) a bend and a straight back, then a straight and a bend up
# into its riser slot (see mcio_route), TRAY_CLEAR apart.
first_part = card_parts[0]
drop_y_front = BY + BD + DROP_SETBACK
slot_from_plane = RISER.dim("slot_center_y") - RISER.dim("mcio_y1") - PLUG_L - MCIO_R  # riser slot Y minus card plane Y
first_gap_min = (drop_y_front + 2 * (MCIO_R + TRAY_STRAIGHT) + TRAY_CLEAR
                 - (front_zone_end + first_part.dim("thickness") - BACK_SIDE + slot_from_plane))
least_gap = [max(AIR_GAP_MIN, first_gap_min if n == 0 else 0.0) for n in range(len(card_parts))]
gap_total = deck_depth_available - sum(p.dim("thickness") for p in card_parts)


def plan_cards(least_gap):
    """Gaps, card bodies, riser planes and lanes for the cards in order.

    The spare depth raises the smallest gaps first: every gap is its own least gap or a common level, whichever is
    larger, with the level set so the cards fill the depth. A riser closer than LANE_SPACING_MIN to the one in front
    takes the other lane.
    """
    least = sorted(least_gap)
    for i in range(len(least)):
        level = (gap_total - sum(least[i + 1:])) / (i + 1)
        if i + 1 == len(least) or level <= least[i + 1]:
            break
    assert level >= least[0] - 1e-9, ("the cards' least gaps need more depth than there is", round(level, 2))
    plan, y_free = [], front_zone_end
    for part, low in zip(card_parts, least_gap, strict=True):
        gap = max(low, level)
        body_y = (y_free + gap, y_free + gap + part.dim("thickness"))
        y_free = body_y[1]
        py = body_y[1] - BACK_SIDE
        spacing = py - plan[-1]["py"] if plan else math.inf
        lane = (1 - plan[-1]["lane"]) if spacing < LANE_SPACING_MIN else 0
        plan.append({"gap": gap, "body_y": body_y, "py": py, "spacing": spacing, "lane": lane})
    return plan, level


def slot_web_shortfall(plan):
    """Per card, how much its riser slot (in front of its plug) lacks of the 3 mm web to an earlier riser's holes."""
    short = [0.0] * len(plan)
    r = MCIO_SLOT_WIDTH / 2
    for n, c in enumerate(plan):
        dx = c["lane"] * LANE_SHIFT
        sy = c["py"] + slot_from_plane
        sx = MCIO_X + dx
        for prev in plan[:n]:
            for hx, hy in (riser_xy(x, y, prev["py"], prev["lane"] * LANE_SHIFT)
                           for x in (RISER.dim("hole_x0"), RISER.dim("hole_x1")) for y in (RISER.dim("hole_y0"), RISER.dim("hole_y1"))):
                ex = max(0.0, abs(hx - sx) - (MCIO_SLOT_LENGTH / 2 - r))
                if ex >= r + DRILL["M3"] / 2 + 3.0:
                    continue
                need_dy = math.sqrt((r + DRILL["M3"] / 2 + 3.0) ** 2 - ex ** 2)
                if hy < sy:  # the hole lies in front of the slot: move this card back
                    short[n] = max(short[n], need_dy - (sy - hy))
    return short


# A riser slot must keep 3 mm of steel to the standoff holes of the risers in front (the other lane's, when the
# lanes interleave): a card whose slot falls short takes the shortfall as extra least gap, and the gaps are refilled.
for _ in range(20):
    card_plan, gap_level = plan_cards(least_gap)
    short = slot_web_shortfall(card_plan)
    if max(short) <= 1e-6:
        break
    least_gap = [low + (ds + 0.01 if ds > 1e-6 else 0.0) for low, ds in zip(least_gap, short, strict=True)]
else:
    raise AssertionError(("riser slots and standoff holes do not settle", short))
between = [c["gap"] for c in card_plan[1:]]
assert max(between) - min(between) < 0.01, ("the gaps between cards are not equal", [round(g, 2) for g in between])
plane_by_lane = {}
for n, part in enumerate(card_parts, 1):
    card_id = part.id
    kind = cooler_type(part)
    thick, height, length = part.dim("thickness"), part.dim("height"), part.dim("length")
    cp = card_plan[n - 1]
    gap, body_y, py, spacing, lane = cp["gap"], cp["body_y"], cp["py"], cp["spacing"], cp["lane"]
    if lane in plane_by_lane:
        assert py - plane_by_lane[lane] >= LANE_SPACING_MIN - 1e-6, (card_id, "riser too close to the one in front in its lane")
    plane_by_lane[lane] = py
    dx = lane * LANE_SHIFT
    face_x = FACE_X + dx
    tail_x = face_x + length
    assert tail_x <= RISE_X - FEED_HOLE_D / 2, (card_id, "card tail over the lead holes", tail_x)
    if n == len(CARDS):
        rear_free = D - body_y[1]
        assert rear_free >= REAR_MARGIN - 1e-6, (card_id, "card past the deck rear", rear_free)
    add(f"GPU_{card_id.replace('-', '_')}",
        box(face_x, body_y[0], RISER_TOP + COOLER_ABOVE_RISER, length, thick, CARD_EDGE_ABOVE_RISER + height - COOLER_ABOVE_RISER),
        cq.Color(0.35, 0.35, 0.38))
    # Riser from C-Payne's model: PCB, x16 slot, the MCIO input used at x8 (under the PCB) and the 6-pin header.
    riser = riser_box(0, RL, 0, RW, RISER_Z, RISER_TOP, py, dx)
    sw = RISER.dim("slot_width")
    riser = riser.union(riser_box(RISER.dim("slot_x0"), RISER.dim("slot_x1"), RISER.dim("slot_center_y") - sw / 2,
                                  RISER.dim("slot_center_y") + sw / 2, RISER_TOP, RISER_TOP + RISER.dim("slot_height"), py, dx))
    riser = riser.union(riser_box(RISER.dim("mcio_x0"), RISER.dim("mcio_x1"), RISER.dim("mcio_y0"), RISER.dim("mcio_y1"),
                                  RISER_Z - RISER.dim("mcio_below"), RISER_Z, py, dx))
    riser = riser.union(riser_box(RISER.dim("power_x0"), RISER.dim("power_x1"), RISER.dim("power_y0"), RISER.dim("power_y1"),
                                  RISER_TOP, RISER_TOP + RISER.dim("power_height"), py, dx))
    add(f"riser_{n}_CP0231", riser, cq.Color(0.08, 0.08, 0.1))
    holes = [riser_xy(x, y, py, dx) for x in (RISER.dim("hole_x0"), RISER.dim("hole_x1"))
             for y in (RISER.dim("hole_y0"), RISER.dim("hole_y1"))]
    riser_holes[n] = holes
    for k, (hx, hy) in enumerate(holes, 1):
        add(f"riser_{n}_riser_standoff_{k}", hex_standoff(hx, hy, RISER_STANDOFF_AF, 3.2, STANDOFF_H), cq.Color(0.85, 0.75, 0.4))
        screw, _ = screw_from_below(hx, hy, RISER_SCREW, 3.0, RISER_SCREW_HEAD, RISER_WASHER)
        add(f"riser_{n}_riser_M3_screw_{k}", screw, cq.Color(0.65, 0.65, 0.68))
    # Bracket posts on the cooler side of the plane, under the bracket's first two tabs (one slot pitch apart).
    posts = [py - POST_FROM_PLANE, py - POST_FROM_PLANE - PITCH]
    add_posts(card_id, [(POST_X + dx, y) for y in posts])
    mate_y = riser_xy(0, RISER.dim("mcio_y1"), py)[1]
    power = [(r["type"], r["count"]) for r in part.requires if r["type"] in ("12v-2x6", "pcie-8pin")]
    placements.append({"card": card_id, "cooler": kind, "lane": lane, "lane_shift_mm": dx,
                       "pcb_plane_y_mm": round(py, 2), "pcb_plane_y_mm_exact": py,
                       "riser_spacing_mm": None if spacing == math.inf else round(spacing, 2),
                       "post_xy_mm": [[POST_X + dx, round(y, 2)] for y in posts],
                       "body_y_mm": [round(body_y[0], 2), round(body_y[1], 2)],
                       "body_x_mm": [round(face_x, 2), round(tail_x, 2)],
                       "air_gap_mm": round(gap, 2), "riser": n,
                       "riser_mcio_mate": (MCIO_X + dx, mate_y, MCIO_AXIS_Z),
                       "riser_power_face": (POWER_FACE_X + dx, riser_xy(0, (RISER.dim("power_y0") + RISER.dim("power_y1")) / 2, py)[1],
                                            POWER_Z),
                       "riser_standoff_y": sorted({round(y, 2) for _, y in holes}),
                       "card_top_z": RISER_TOP + CARD_EDGE_ABOVE_RISER + height, "tail_x": tail_x,
                       "body_center_y": (body_y[0] + body_y[1]) / 2, "power": power,
                       "connector_from_tail": part.dim("power_connector_from_tail") if power else None})


# --- Power cables (approximate) --------------------------------------------------------------------
tube = deck_openings.tube
path_length = deck_openings.path_length


face_slots = [(PSU_X + 12 + 18 * c, z) for z in (25.0, 55.0, 85.0, 115.0, 140.0) for c in range(4)]
cables, cable_targets = [], {}
# Stock reach per lead kind: GPU 8-pin inputs take the first connector of a dual cable, risers may take the second.
STOCK_REACH = {"12v-2x6": PSU.dim("cable_12v_2x6_length"), "pcie-8pin": PSU.dim("cable_pcie_first_connector"),
               "riser": PSU.dim("cable_pcie_length"), "atx-24pin": PSU.dim("cable_atx24_length"),
               "eps-8pin-cpu": PSU.dim("cable_eps_length")}


def cables_names():
    return [c["cable"] for c in cables]


def add_cable(name, points, kind, target):
    d = CABLE_D[kind]
    length = path_length(points)
    add(name, tube(points, d), cq.Color(0.9, 0.75, 0.1) if kind == "riser" else cq.Color(0.95, 0.55, 0.1))
    cable_targets[name] = {target, "PSU_Corsair_WS3000"}
    need = length * CABLE_SLACK_FACTOR
    cables.append({"cable": name, "kind": kind, "to": target, "route_mm": round(length), "buy_at_least_mm": round(need),
                   "stock_mm": STOCK_REACH[kind], "extension_needed": need > STOCK_REACH[kind]})


def from_psu(k):
    x, z = face_slots[k]
    return (x, PSU_FACE_Y, z), (x, PSU_FACE_Y + 12, z)


# The GPU and riser leads leave the PSU's rear face, come down over the feed slot behind it, go under the deck and run
# back at RISE_X to a hole beside each card's tail, where they come up. The board's leads stay on top and cross the
# strip in front of the first card, behind the MCIO drop slots.
LEADS = spec.get("psu-modular-cables")
PLUG = {kind: (LEADS.dim(f"plug_{key}_width"), LEADS.dim(f"plug_{key}_thickness"))
        for kind, key in (("12v-2x6", "12v_2x6"), ("pcie-8pin", "pcie_8pin"), ("riser", "pcie_6pin"))}
FOLD_H = hammond_shelf.SIDE_HEIGHT


def biggest_plug(kinds):
    return max((PLUG[k] for k in kinds), key=lambda wt: math.hypot(*wt))


def spread(n, radius):
    """Bundle centres inside a round hole: one in the middle, or n on a circle."""
    if n == 1:
        return [(0.0, 0.0)]
    return [(radius * math.cos(2 * math.pi * i / n), radius * math.sin(2 * math.pi * i / n)) for i in range(n)]


card_leads = []  # per card: [(kind, j, count)] with the riser lead last
for place in placements:
    leads = [kind for kind, count in place["power"] for _ in range(count)]
    card_leads.append([(kind, j, len(leads)) for j, kind in enumerate(leads)] + [("riser", None, None)])
riser_openings = []
for place, leads in zip(placements, card_leads, strict=True):
    kinds = [kind for kind, _, _ in leads]
    riser_openings.append(deck_openings.Opening(
        f"riser hole {place['riser']} ({place['card']})", "deck", RISE_X, place["body_center_y"], FEED_HOLE_D, FEED_HOLE_D,
        cables=tuple(CABLE_D[k] for k in kinds), plug=biggest_plug(kinds), tool="1-1/8 in step drill"))
under_kinds = [kind for leads in card_leads for kind, _, _ in leads]
# Feed slot: as long as the 40 % fill rule needs, starting just behind the leads' exit from the modular face.
fw = FEED_SLOT_D - 2 * deck_openings.EDGE_TRIM
need = sum(math.pi * CABLE_D[k] ** 2 / 4 for k in under_kinds) / deck_openings.FILL_MAX
slot_len = math.ceil(((need - math.pi * fw**2 / 4) / fw + fw + 2 * deck_openings.EDGE_TRIM) / 5.0) * 5.0
slot_y0 = PSU_FACE_Y + 14.0
feed_slot = deck_openings.Opening(
    "feed slot behind the PSU", "deck", RISE_X, slot_y0 + slot_len / 2, slot_len, FEED_SLOT_D, axis="y",
    cables=tuple(CABLE_D[k] for k in under_kinds), plug=biggest_plug(under_kinds),
    tool="two 1-3/8 in step-drill holes, joined by two straight cuts (jigsaw or cut-off wheel), filed smooth")
cable_openings = [feed_slot, *riser_openings]
# Bundles through the slot: two columns along its straight part.
slot_pts = []
straight = slot_len - FEED_SLOT_D
rows = math.ceil(len(under_kinds) / 2)
for i in range(len(under_kinds)):
    col, row = i % 2, i // 2
    slot_pts.append((RISE_X + (-6.0 if col == 0 else 6.0), slot_y0 + FEED_SLOT_D / 2 + (straight * row / max(rows - 1, 1))))

# The lowest face sockets go to the rearmost cards' leads: every under-deck lead drops to the deck first, and theirs
# are the longest runs.
face_k = {}
for n in reversed(range(len(placements))):
    for i in range(len(card_leads[n])):
        face_k[(n, i)] = len(face_k)
k = len(face_k)
under_i = 0
for n, (place, leads, hole) in enumerate(zip(placements, card_leads, riser_openings, strict=True)):
    tag = place["card"].replace("-", "_")
    ztop = place["card_top_z"]
    for i, ((kind, j, count), (dx, dy)) in enumerate(zip(leads, spread(len(leads), 6.0), strict=True)):
        assert math.hypot(dx, dy) + CABLE_D[kind] / 2 <= hole.free()[1] / 2, (hole.name, "bundle outside the hole")
        start, out = from_psu(face_k[(n, i)])
        sx, sy = slot_pts[under_i]
        under_i += 1
        hx_i, hy_i = RISE_X + dx, place["body_center_y"] + dy
        head = [start, out, (sx, sy, DROP_Z), (sx, sy, PAN_Z), (hx_i, hy_i, PAN_Z)]
        if kind == "riser":
            hx, hy, hz = place["riser_power_face"]
            low = RISER_TOP + RISER_LEAD_LIFT  # under the coolers, over the riser PCBs
            assert low + CABLE_D["riser"] / 2 <= RISER_TOP + COOLER_ABOVE_RISER, "riser lead does not fit under the coolers"
            pts = [*head, (hx_i, hy_i, low), (hx_i, hy, low), (hx + RISER_PLUG_LENGTH, hy, low),
                   (hx + RISER_PLUG_LENGTH, hy, hz), (hx, hy, hz)]
            add_cable(f"cable_riser_{place['riser']}_pcie_6pin", pts, "riser", f"riser_{place['riser']}_CP0231")
            continue
        y = place["body_center_y"] + (j - (count - 1) / 2) * 12.0
        if place["connector_from_tail"] == 0:
            zc = ztop - 20.0
            pts = [*head, (hx_i, hy_i, zc), (hx_i, y, zc), (place["tail_x"], y, zc)]
        else:
            xc = place["tail_x"] - place["connector_from_tail"] - 25.0 * j
            pts = [*head, (hx_i, hy_i, ztop + TOP_BEND), (xc, y, ztop + TOP_BEND), (xc, y, ztop)]
        add_cable(f"cable_{tag}_{kind.replace('-', '_')}_{j + 1}", pts, kind, f"GPU_{tag}")
for kind, xl, idx in (("atx-24pin", BOARD.dim("atx24_x"), 1), ("eps-8pin-cpu", BOARD.dim("eps_x"), 1), ("eps-8pin-cpu", BOARD.dim("eps_x") - 30.0, 2)):
    start, out = from_psu(k)
    k += 1
    tx, ty = board_xy(xl, BD - 8.0)
    zb = BOARD_TOP + 40.0
    pts = [start, out, (out[0], out[1], zb), (out[0], cross_y, zb), (tx, cross_y, zb), (tx, ty, zb), (tx, ty, BOARD_TOP)]
    add_cable(f"cable_board_{kind.replace('-', '_')}_{idx}", pts, kind, "H12D_8D_board")


# --- MCIO cables ----------------------------------------------------------------------------------
# Each flat ribbon leaves its host plug upward beside the adapter, runs back over the board beside the adapters and
# comes down behind the board through a slot in the deck (one per adapter, both its ribbons). In the tray under the
# deck it bends flat, runs diagonally to a point in front of its riser, and comes back up through a slot of its own
# in front of the riser-end plug. Above the deck it bends straight into the plug, which enters the riser's
# right-angle socket from the front. Both bends at each slot are arcs at the cable's least bend radius (an
# allowance), so the ribbons stay off the deck under the cards. Segments are modeled flat at their nominal
# orientation; folds at the corners in the tray are not modeled.
def band(p, q, width_dir):
    """Flat ribbon segment from p to q: RIB_W wide along width_dir, RIB_T thick across both, ends padded for corners."""
    a, b = cq.Vector(*p), cq.Vector(*q)
    u = (b - a).normalized()
    v = cq.Vector(*width_dir).normalized()
    w = u.cross(v)
    pad = RIB_T / 2
    length = (b - a).Length + 2 * pad
    origin = a - u * pad - v * (RIB_W / 2) - w * (RIB_T / 2)
    m = cq.Matrix([[u.x, v.x, w.x, origin.x], [u.y, v.y, w.y, origin.y], [u.z, v.z, w.z, origin.z]])
    return cq.Solid.makeBox(length, RIB_W, RIB_T).transformGeometry(m)


def flat(p, q):  # lying in the tray: width horizontal, across the run
    d = cq.Vector(*q) - cq.Vector(*p)
    return band(p, q, (-d.y, d.x, 0.0))


ARC_SEGMENTS = 6  # straight pieces per quarter bend in the model
column_x = sorted({round(x, 2) for hs in riser_holes.values() for x, _ in hs})
# The upper bend at a riser slot rises from vertical to the plug axis; it may start just above the steel's underside
# (inside the slot), never lower, or the ribbon would cross the steel.
assert UPPER_BEND_START_Z >= -T, ("riser-end plug too low for the ribbon's bend above the deck", round(UPPER_BEND_START_Z, 2))
# The lower bends in the tray stay below the steel and above the folds' bottom edge.
assert MCIO_PAN_Z + MCIO_R <= -T, "MCIO tray run too high for its bend into a slot"
assert MCIO_PAN_Z - RIB_T / 2 >= -FOLD_H + deck_openings.PAN_MARGIN, "MCIO tray run below the folds"


def arc(x, cy, cz, a0, a1):
    """Bend in the YZ plane at X = x about (cy, cz), from angle a0 to a1 (radians): the points after the first."""
    return [(x, cy + MCIO_R * math.cos(a0 + (a1 - a0) * k / ARC_SEGMENTS), cz + MCIO_R * math.sin(a0 + (a1 - a0) * k / ARC_SEGMENTS))
            for k in range(1, ARC_SEGMENTS + 1)]


def drop_y(port):
    """Y of a ribbon's vertical drop behind the board: the two ribbons from one adapter drop side by side."""
    return BY + BD + DROP_SETBACK + (port["port"] - 1) * (RIB_T + 1.0)


def riser_slot_y(place):
    """Y of the vertical ribbon in a riser's slot: one bend radius in front of the plug's ribbon exit."""
    return place["riser_mcio_mate"][1] - PLUG_L - MCIO_R


def mcio_route(port, place):
    """Centreline from a host plug's ribbon exit to a riser plug's as (points, segment kinds), and the cable run."""
    mx, my, mz = place["riser_mcio_mate"]
    ex, ey, ez = port["exit"]
    bx = port["plane_x"] + HOST_BAND_OFFSET
    dy = drop_y(port)
    yv = riser_slot_y(place)
    z_run = HOST_RUN_Z + (4.0 if port["port"] == 1 else 0.0)  # the front port's ribbon runs over the rear port's
    pz = MCIO_PAN_Z
    across = (1.0, 0.0, 0.0)
    segs = [((ex, ey, ez), (ex, ey, z_run), (0.0, 1.0, 0.0)),  # up beside the adapter, as it leaves the plug
            ((ex, ey, z_run), (bx, ey, z_run), None),  # fold over to the run (not modeled as a solid)
            ((bx, ey, z_run), (bx, dy, z_run), across),  # back over the board, flat
            ((bx, dy, z_run), (bx, dy, pz + MCIO_R), across)]  # down behind the board, through the drop slot
    pts = [segs[-1][1], *arc(bx, dy + MCIO_R, pz + MCIO_R, math.pi, 1.5 * math.pi)]  # into the tray, heading back
    pts += [(bx, dy + MCIO_R + TRAY_STRAIGHT, pz)]
    diag = [(mx, yv - MCIO_R - TRAY_STRAIGHT, pz), (mx, yv - MCIO_R, pz)]
    pts += diag
    pts += arc(mx, yv - MCIO_R, pz + MCIO_R, -0.5 * math.pi, 0.0)  # up to the riser slot
    pts += [(mx, yv, UPPER_BEND_START_Z)]
    pts += arc(mx, yv + MCIO_R, UPPER_BEND_START_Z, math.pi, 0.5 * math.pi)  # over into the plug
    assert math.dist(pts[-1], (mx, my - PLUG_L, mz)) < 1e-6
    for a, b in zip(pts, pts[1:], strict=False):
        segs.append((a, b, "flat" if a[2] == b[2] == pz and (a[0] != b[0]) else across))
    if dy + MCIO_R + TRAY_STRAIGHT + TRAY_CLEAR > yv - MCIO_R - TRAY_STRAIGHT + 1e-6:
        return None  # the ribbon can't turn in the tray between this drop and this riser slot
    run = sum(math.dist(a, b) for a, b, _ in segs)
    return run + 2 * PLUG_L + CABLE_SLACK, segs


def shortest_cable(run):
    return next((c for c in MCIO_CABLES if c[0].dim("length") >= run), None)


# Ports to risers: every riser reached, as few long cables as possible, then the most spare on the tightest cable.
pair = {(i, n): mcio_route(port, place) for i, port in enumerate(host_ports) for n, place in enumerate(placements)}


def assignment_score(order):
    if any(pair[(i, n)] is None for n, i in enumerate(order)):
        return (len(order) + 1, 0, 0.0)  # a ribbon that can't turn in the tray rules the assignment out
    runs = [pair[(i, n)][0] for n, i in enumerate(order)]
    picks = [shortest_cable(r) for r in runs]
    if None in picks:
        return (sum(c is None for c in picks), 0, 0.0)
    return (0, sum(c is not MCIO_CABLES[0] for c in picks), -min(c[0].dim("length") - r for c, r in zip(picks, runs, strict=True)))


best_order = min(itertools.permutations(range(len(host_ports)), len(placements)), key=assignment_score)
assert all(pair[(i, n)] is not None for n, i in enumerate(best_order)), "no port assignment lets every ribbon turn in the tray"
routes, mcio_paths, mcio_names = [], [], []
for n, (place, i) in enumerate(zip(placements, best_order, strict=True), 1):
    port = host_ports[i]
    run, segs = pair[(i, n - 1)]
    mx, my, mz = place["riser_mcio_mate"]
    pieces = [port["plug"].val()]
    for a, b, kind in segs:
        if kind is None or math.dist(a, b) < 1e-6:
            continue
        pieces.append(flat(a, b) if kind == "flat" else band(a, b, kind))
    pieces.append(box(mx - PLUG_W / 2, my - PLUG_L, mz - PLUG_T / 2, PLUG_W, PLUG_L, PLUG_T).val())
    shape = pieces[0].fuse(*pieces[1:], tol=1e-3).clean()
    chosen, prefix = shortest_cable(run) or MCIO_CABLES[-1]
    name = f"{prefix}{n}"
    add(name, cq.Workplane("XY").add(shape), cq.Color(0.12, 0.12, 0.14))
    mcio_names.append(name)
    cable_targets[name] = {f"host_adapter_slot{port['slot']}_CP0120", f"riser_{n}_CP0231"}
    cable = chosen.dim("length")
    routes.append({"card": place["card"], "riser": n, "host_slot": port["slot"], "host_port": port["port"], "cable": chosen.id,
                   "route_mm": round(run), "cable_mm": cable, "spare_mm": round(cable - run),
                   "basis": "ribbon path between the plug exits (bends at the allowance radius) + both plugs + slack; "
                            "folds at the corners in the tray not counted"})
    pts = [segs[0][0], *[b for _, b, _ in segs]]
    mcio_paths.append({"cable": name, "points": [[round(c, 1) for c in pt] for pt in pts]})

# MCIO slots in the deck: one behind the board per host adapter (both its ribbons) and one in front of each riser
# plug. Each passes a plug fed through it square (the host-end plug up through the drop slot, the riser-end plug up
# through its riser slot) and its ribbons inside the edge trim. Ribbons are flat, so the round-bundle fill rule
# does not apply; the ribbon fit is checked instead.
MCIO_SLOT_TOOL = "two 1/2 in step-drill holes, joined by two straight cuts, filed smooth"
mcio_slots = []
for slot in ADAPTER_SLOTS:
    ports = [p for p in host_ports if p["slot"] == slot]
    ys = [drop_y(p) for p in ports]
    mcio_slots.append((deck_openings.Opening(
        f"MCIO drop slot behind the board (slot {slot} adapter)", "deck", ports[0]["plane_x"] + HOST_BAND_OFFSET,
        (min(ys) + max(ys)) / 2, MCIO_SLOT_LENGTH, MCIO_SLOT_WIDTH, axis="x", plug=(PLUG_W, PLUG_T), tool=MCIO_SLOT_TOOL),
        ys))
for place in placements:
    mcio_slots.append((deck_openings.Opening(
        f"MCIO riser slot {place['riser']} ({place['card']})", "deck", place["riser_mcio_mate"][0], riser_slot_y(place),
        MCIO_SLOT_LENGTH, MCIO_SLOT_WIDTH, axis="x", plug=(PLUG_W, PLUG_T), tool=MCIO_SLOT_TOOL), [riser_slot_y(place)]))
mcio_slot_report = []
for opening, ys in mcio_slots:
    fl, fw = opening.free()
    for y in ys:  # each ribbon's cross-section, at its offset across the slot, inside the free outline
        reach = abs(y - opening.v) + RIB_T / 2
        assert reach <= fw / 2, (opening.name, "ribbon on the edge trim")
        assert RIB_W <= fl - fw + 2 * math.sqrt((fw / 2) ** 2 - reach**2), (opening.name, "ribbon wider than the slot")
    cable_openings.append(opening)
    entry = {"name": opening.name, "ribbons": len(ys)}
    if opening.name.startswith("MCIO riser slot"):
        n = int(opening.name.split()[3])
        if n > 1:  # the riser in front: its PCB may stand over the slot, so the plug goes up before that riser is fitted
            front = placements[n - 2]
            y0, y1 = sorted(riser_xy(0, yy, front["pcb_plane_y_mm"])[1] for yy in (0, RW))
            under = opening.v - opening.width / 2 < y1 and opening.v + opening.width / 2 > y0
            entry["under_riser_in_front"] = under
    mcio_slot_report.append(entry)

# --- Collision checks -----------------------------------------------------------------------------
def overlaps(a, b):
    return all(getattr(a, k + "min") < getattr(b, k + "max") - 1e-6 and getattr(a, k + "max") > getattr(b, k + "min") + 1e-6 for k in "xyz")


def is_cable(name):
    return name.startswith(("cable_", "mcio_cable_"))


# Pairs that touch by design: fasteners in what they fasten.
TOUCH_OK = (("_post_screw_", "_14mm_standoff_"), ("_OBT_9mm_stud_", "_14mm_standoff_"), ("_OBT_PCIe_post_", "_14mm_standoff_"),
            ("riser_M3_screw", "riser_standoff"), ("_6_32_screw_", "_6_32_standoff_"), ("_OBT_9mm_stud_", "_OBT_PCIe_post_"),
            ("PSU_bracket_M4_anchor_", "printed_PSU_bracket"))
names = list(solids)
boxes = {n: solids[n].val().BoundingBox() for n in names}
collision_pairs = 0
for a_i, a in enumerate(names):
    for b in names[a_i + 1 :]:
        if not overlaps(boxes[a], boxes[b]):
            continue
        if is_cable(a) and is_cable(b):
            continue  # leads and ribbons may bundle and touch
        if (a in cable_targets and b in cable_targets[a]) or (b in cable_targets and a in cable_targets[b]):
            continue  # a lead ends in its own connector
        if any((p in a and q in b) or (p in b and q in a) for p, q in TOUCH_OK):
            continue
        collision_pairs += 1
        vol = solids[a].val().intersect(solids[b].val()).Volume()
        assert vol < 0.01, ("collision", a, b, round(vol, 3))

# The cards must clear each other with their air gaps (cooler side to the front), and the crossing strip.
for front, rear in zip(placements, placements[1:], strict=False):
    gap = rear["body_y_mm"][0] - front["body_y_mm"][1]
    need = AIR_GAP_MIN
    assert gap >= need - 0.01, ("air gap", front["card"], rear["card"], gap, need)
first = placements[0]
assert first["body_y_mm"][0] - AIR_GAP_MIN >= front_zone_end - 0.01, ("first card's air gap in the crossing strip", first)
riser_free = min(riser_xy(0, RW, placements[0]["pcb_plane_y_mm"])[1], placements[0]["riser_mcio_mate"][1] - PLUG_L) - (BY + BD)

# --- Deck drill plan, shelf envelope, assembly ----------------------------------------------------
drill = []
for site, (x, y) in standoff_sites.items():
    drill.append({"part": f"H12D standoff {site}, #6-32 from below", "xy_mm": [round(x, 2), round(y, 2)], "diameter_mm": DRILL["#6-32"]})
for (x, y) in psu_anchors:
    drill.append({"part": "PSU bracket M4 anchor", "xy_mm": [round(x, 2), round(y, 2)], "diameter_mm": DRILL["M4"]})
for place in placements:
    for xy in place["post_xy_mm"]:
        drill.append({"part": f"{place['card']} post M3", "xy_mm": xy, "diameter_mm": DRILL["M3"]})
    for x, y in riser_holes[place["riser"]]:
        drill.append({"part": f"riser {place['riser']} standoff, M3 from below (C-Payne 3D model)",
                      "xy_mm": [round(x, 2), round(y, 2)], "diameter_mm": DRILL["M3"]})
for hole in drill:
    x, y = hole["xy_mm"]
    assert HOLE_EDGE_MIN <= x <= W - HOLE_EDGE_MIN and HOLE_EDGE_MIN <= y <= D - HOLE_EDGE_MIN, ("hole too near the deck edge", hole)
for a_i, a in enumerate(drill):  # holes stay apart so the steel between them is not torn out
    for b in drill[a_i + 1 :]:
        web = math.dist(a["xy_mm"], b["xy_mm"]) - (a["diameter_mm"] + b["diameter_mm"]) / 2
        assert web >= 3.0, ("deck holes too close", a["part"], b["part"], round(web, 2))
opening_report = deck_openings.check_openings(
    cable_openings, W, D, T, FOLD_H, holes=[(h["part"], *h["xy_mm"], h["diameter_mm"]) for h in drill], edge_min=HOLE_EDGE_MIN)
deck = box(0, 0, -T, W, D, T)
for hole in drill:
    deck = deck.cut(cq.Workplane("XY").center(*hole["xy_mm"]).circle(hole["diameter_mm"] / 2).extrude(T).translate((0, 0, -T)))
deck = deck.cut(deck_openings.deck_cutter(cable_openings, D, T, FOLD_H))
assert len(deck.solids().vals()) == 1 and deck.val().isValid()
# Leads and MCIO ribbons pass the steel only through the openings, and stay in the tray under it.
for name in [*cables_names(), *mcio_names]:
    vol = solids[name].val().intersect(deck.val()).Volume()
    assert vol < 0.01, ("lead through the steel deck", name, round(vol, 3))
    deck_openings.check_under_deck(name, solids[name].val(), W, D, FOLD_H)

assembly = cq.Assembly(name="gpulab")
assembly.add(deck, name="RSUS1931BK1_drill_plan_deck_gpulab", color=cq.Color(0.5, 0.54, 0.58))
for name, shape in solids.items():
    assert shape.val().isValid(), name
    assembly.add(shape, name=name, color=colors[name])
shelf_report = hammond_shelf.add_to_assembly(assembly, W, D, T, OUT)
assembly.save(str(paths.ASSEMBLY_STEP))

bom = classify_assembly(assembly)
assert not bom["errors"], bom["errors"]

# --- Report ---------------------------------------------------------------------------------------
masses = {pid: (p.dims["mass"].value or 0) * p.quantity for pid, p in spec.load_all().items()
          if "mass" in p.dims and p.data.get("on_shelf", True)}
top = max(s.val().BoundingBox().zmax for s in solids.values())
report = {
    "status": "design; nothing bought or fitted. Host adapter outline, MCIO plug and ribbon sizes, cooler clearance and card post offsets are not measured.",
    "deck_mm": [W, D],
    "board_mount": {"standoffs": f"{BOARD_STANDOFF.id} x 8, straight on the steel deck", "io_edge_y_mm": round(BY, 2),
                    "pcb_bottom_z_mm": BZ, "riser_1_free_to_board_edge_mm": round(riser_free, 2),
                    "standoff_xy_mm": {site: [round(x, 2), round(y, 2)] for site, (x, y) in standoff_sites.items()},
                    "screw_stack": board_stack},
    "riser_mount": {"standoffs": "wurth-970160321 x 4 per riser, straight on the steel deck", "pcb_bottom_z_mm": RISER_Z,
                    "hole_x_mm": column_x, "screw_stack": riser_stack,
                    "orientation": "turned: bracket end to low X, the card's cooler side and the MCIO input toward the front",
                    "hole_basis": "C-Payne's 3D model mcio_x16_bottom_rev3; check one real board against it before drilling"},
    "psu": {"ac_face_y_mm": PSU_Y, "modular_face_y_mm": PSU_FACE_Y, "bracket": "psu_bracket (AIPC), turned 180 degrees",
            "bracket_anchors_xy_mm": [[round(x, 2), round(y, 2)] for x, y in psu_anchors],
            "lie_on": "the same side as AIPC's PSUs, so the two upper rear-face #6-32 holes meet the bracket"},
    "card_spacing": {"rule": "free: every card its thickness plus one common air gap in front of its cooler (at least "
                             "AIR_GAP_MIN); the first card's gap is longer where the MCIO ribbons need it",
                     "deck_depth_available_mm": round(deck_depth_available, 2), "deck_depth_needed_mm": round(depth_needed, 2),
                     "spare_mm": round(depth_spare, 2), "gap_level_mm": round(gap_level, 2),
                     "crossing_strip_y_mm": [round(BY + BD, 2), round(front_zone_end, 2)], "lead_crossing_y_mm": round(cross_y, 2),
                     "rear_body_limit_y_mm": round(rear_body_limit, 2),
                     "lanes": {"shift_mm": LANE_SHIFT, "least_same_lane_spacing_mm": round(LANE_SPACING_MIN, 2),
                               "basis": "a riser's MCIO plug and ribbon bend reach the socket of a riser in the same lane in front "
                                        "of it closer than this; MCIO plug, ribbon and bend radius are allowances"},
                     "post_x_mm": [POST_X, POST_X + LANE_SHIFT]},
    "card_heights": {"riser_pcb_top_z_mm": RISER_TOP, "card_flange_z_mm": round(card_flange_z, 3), "post_seat_z_mm": post_seat_z,
                     "flange_minus_seat_mm": round(card_flange_z - post_seat_z, 3),
                     "cooler_above_riser_mm": COOLER_ABOVE_RISER, "riser_power_header_mm": RISER.dim("power_height"),
                     "basis": "AIPC survey: flange 123.875 mm above an H12D PCB on 6 mm rail + 3/8 in standoffs (the riser PCB on its 16 mm standoffs stands in for it); OBT rod length is an allowance"},
    "cards": [{k: v for k, v in p.items() if k != "pcb_plane_y_mm_exact"} for p in placements],
    "rear_card_free_to_deck_end_mm": round(rear_free, 1), "mcio_routes": routes, "mcio_paths": mcio_paths,
    "max_component_z_mm": round(top, 1),
    "power_cables": cables, "power_cable_basis": "approximate orthogonal routes; connector positions and bundle diameters are allowances; "
    "stock_mm is the PSU's published cable length (8-pin GPU inputs to the first connector of a dual cable, 600 mm)",
    "under_deck": {"leads": [c["cable"] for c in cables if c["kind"] in ("12v-2x6", "pcie-8pin", "riser")],
                   "on_top": [c["cable"] for c in cables if c["kind"] in ("atx-24pin", "eps-8pin-cpu")],
                   "on_top_reason": "the board's 24-pin and EPS leads are short runs from the PSU beside "
                                    "the board; under the deck they would come up in the strip behind the board, where the "
                                    "MCIO ribbons come down through the deck",
                   "pan_z_mm": PAN_Z, "rise_x_mm": RISE_X, "openings": opening_report,
                   "mcio": {"tray_z_mm": MCIO_PAN_Z, "bend_centreline_radius_mm": MCIO_R,
                            "upper_bend_start_z_mm": round(UPPER_BEND_START_Z, 2), "slots": mcio_slot_report,
                            "basis": "plug, ribbon and bend radius are allowances (cpayne-mcio-8i-cable-0p75m); measure one "
                                     "cable before cutting the slots",
                            "assembly": "lay each cable in the tray and feed both plugs up through their slots before "
                                        "fitting the risers; a riser slot under the riser in front is reachable only then"},
                   "edge_protection": "edge trim or grommet in every opening; not chosen (EDGE_TRIM allowance)"},
    "shelf_mass_kg": round(sum(masses.values()), 2), "shelf_rating_kg": SHELF.dim("load_rating"),
    "drill_plan": drill, "collision_pairs_checked": collision_pairs,
    "hammond": {k: shelf_report[k] for k in ("static_boolean_pairs_checked", "continuous_travel_envelope_pairs_checked")},
}
(OUT / "gpulab-fit-report.json").write_text(json.dumps(report, indent=2) + "\n")
print(f"gpulab: {len(placements)} cards, lanes {''.join(str(p['lane']) for p in placements)}, {depth_spare:.1f} mm spare depth, "
      f"top Z {top:.0f} mm, "
      f"{report['shelf_mass_kg']} kg on the shelf, flange-seat {card_flange_z - post_seat_z:+.2f} mm")
# Reach last, after the fit report records every route: a route longer than its cable stops the build.
short = [r for r in routes if r["spare_mm"] < 0]
assert not short, ("MCIO cable too short, even the longest", [(r["card"], r["route_mm"], r["spare_mm"]) for r in short])
