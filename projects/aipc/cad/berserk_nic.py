"""Berserk's ConnectX-4 Lx on the LRFC6911N riser, hung under the deck below Kenshin's side-AIO strip.

Owner, 2026-12-17: the riser and card move under the shelf. On top they put the QSFP DAC and the
SFF-8643 cable across Kenshin's board and the AIO hoses, and the card sat in warm air. Under the deck
the card lies flat (in the deck's plane), so the riser stands on edge: board in a YZ plane, x16 slot
edge down, component face toward +X (Kenshin's side). The owner accepted that it hangs below the
shelf's folds (2026-12-17); it stays above the shelf's own envelope (the rack brackets' bottom), which
shelf_layout asserts. With the card seated the heatsink faces away from the riser board, past the
slot edge (owner, 2026-12-17), so under the deck it faces down, into the air below the shelf.

The printed hanger is one piece under the deck. A flange under the strip between Kenshin's side
radiator and its motherboard mount takes four slotted M4 shelf anchors; the two on the radiator side
reuse the old riser plate's holes (X89, Y511.5 and Y586.5). A wall hangs from the flange's Kenshin
edge and carries the riser on four bosses, one per hole of the owner-measured 35 x 114 mm pattern,
8 mm off the wall so the riser's SATA socket (on the back face, 5 mm deep) clears it. From the
flange's rear end an arm runs under the deck toward Kenshin's side, behind the riser, to a post at the
far end of the card's full-height bracket. The bracket's screw tab lands on the post and one M3
self-tapper through the tab's notch holds it, as in a PC case (owner, 2026-12-17: grip the bracket).
The post locates and retains the card and carries its far end; the DAC plug's push goes into the slot
key and the riser's four screws, which are far stiffer than the arm. The post face stops 3 mm short of
the modeled tab (washers shim it) and its pilot is drilled at assembly through the notch, because the
tab's position rests on CEM estimates (print audit 2026-12-17).

The card goes in from below: raise it with its connector clear of the slot (bracket tab beyond the
post), then push it home toward the riser and screw the tab. Assembly order: screw the riser to the
hanger on the bench (the card would cover the lower screws), bolt the hanger to the deck, plug the
SATA power, seat the card, then plug the SFF-8643 cable and the DAC.

Cables. The SFF-8643 cable and the riser's SATA power lead go up through one feed hole in the deck
beside the Hercules' front corner, to the H12D's front-edge port and the PSU's modular face; the DAC
goes up through a hole behind Kenshin's board, near the right edge, and loops into Kenshin's cage.
Under the deck they run in the tray, above the folds' bottom edge, except the DAC's first bend at the
card, which is part of the hanging assembly.

Hole pitch and SATA depth are owner-measured; the board outline, slot and socket positions are
photo estimates; the bracket-to-slot offset, the bracket tab's screw notch and the QSFP cage
position are PCIe CEM estimates or allowances. Shelf coordinates throughout (X right, Y rear, Z up
from the deck top).
"""

import cadquery as cq
from hwkit import spec

RISER, NIC, DAC, SFF, SHELF = ("linkreal-lrfc6911n", "nvidia-mcx4131a-gcat", "qsfp28-passive-dac",
                               "sff-8643-pcie-cable", "hammond-rsus1931bk1")
PART = "berserk_nic_holder"

d = spec.dim
DECK_T = d(SHELF, "sheet_thickness")
DECK_UNDER = -DECK_T
FOLD_BOTTOM = -d(SHELF, "fold_height")

# The strip on top, between Kenshin's side radiator and its motherboard mount: the hanger's bolt heads
# and washers sit here (owner-measured, 2026-11-19).
RADIATOR_FACE_X = 52.328          # Kenshin GA II radiator inner face (shelf_layout)
OWNER_GAP = 75.0                  # owner: radiator to Kenshin motherboard mount, about 75 mm
KENSHIN_MOUNT_X = RADIATOR_FACE_X + OWNER_GAP

# --- Riser on edge -----------------------------------------------------------------------------
# Local u along the board from the power/bracket end (rear) toward the SATA end (front), v across it
# from the slot edge (bottom) up to the socket edge. The component face (slot, SFF-8643 plug) faces +X;
# the SATA socket hangs off the back face (-X).
L, W, PCB_T = d(RISER, "pcb_length"), d(RISER, "pcb_width"), d(RISER, "pcb_thickness")
# Component face 3.2 mm past Kenshin's mount line: the SFF-8643 plug on it then clears the heads of
# Kenshin's mount bolts under the deck (shelf_layout checks every NIC solid against them).
RISER_FACE_X = KENSHIN_MOUNT_X + 3.2
RISER_BACK_X = RISER_FACE_X - PCB_T
RISER_TOP_Z = DECK_UNDER - 1.0
RISER_BOTTOM_Z = RISER_TOP_Z - W
# Power end at the rear: the bracket and the QSFP cage face the rear, toward the DAC hole behind Kenshin;
# the SATA and SFF-8643 cables leave toward the front, toward the PSU and the H12D port. Far enough
# forward that the arm behind it stays 2 mm or more in front of Kenshin's left mount bolts (Y612.3).
RISER_REAR_Y = 555.0
RISER_FRONT_Y = RISER_REAR_Y - L


def riser_point(u, v, x=None):
    """Shelf point on the riser's back face (or at ``x``) for board coordinates (u, v)."""
    return (RISER_BACK_X if x is None else x), RISER_REAR_Y - u, RISER_BOTTOM_Z + v


HOLES_UV = [(u, v) for u in (d(RISER, "hole_inset_end"), d(RISER, "hole_inset_end") + d(RISER, "hole_pitch_length"))
            for v in (d(RISER, "hole_inset_slot_edge"), d(RISER, "hole_inset_slot_edge") + d(RISER, "hole_pitch_width"))]
SCREW_HOLES_UV = list(HOLES_UV)   # all four take a screw now

# SATA power socket on the back face at the front (SATA) end, mating along the board from the front.
SATA_U0 = L - d(RISER, "sata_length_along_board")
SATA_V = (d(RISER, "sata_center_from_slot_edge") - d(RISER, "sata_width")/2,
          d(RISER, "sata_center_from_slot_edge") + d(RISER, "sata_width")/2)
SATA_D = d(RISER, "sata_underside_depth")
SATA_CLEARANCE = 3.0              # socket and plug body to the wall
BOSS_L = SATA_D + SATA_CLEARANCE  # riser back face to the wall
BOSS_D, PILOT_D = 8.0, 2.6        # as the old plate: 2.6 mm pilot prints near 2.5 for an M3 self-tapper
BOSS_CONTACT = 0.5                # only the round boss face meets the board; its carriers stop this short

# --- Card, bracket and plugs -------------------------------------------------------------------
CARD_ABOVE_BOARD = 24.0 - 17.125  # same allowance shelf_layout uses for every PCIe card
CARD_PLANE_Z = RISER_BOTTOM_Z + d(RISER, "slot_center_from_edge")
CARD_X0 = RISER_FACE_X + CARD_ABOVE_BOARD
CARD_X1 = CARD_X0 + d(NIC, "card_height")
# Heatsink (primary) side down, away from the riser board (owner, 2026-12-17).
CARD_Z = (CARD_PLANE_Z - d(NIC, "pcb_thickness")/2 - d(NIC, "primary_side_height"),
          CARD_PLANE_Z + d(NIC, "pcb_thickness")/2 + d(NIC, "secondary_side_height"))
# Bracket inner face (the card's end) behind the riser's power end, as on the old plate.
BRACKET_Y = RISER_REAR_Y - d(RISER, "slot_start") + d(NIC, "bracket_to_slot_start")
CARD_Y = (BRACKET_Y - d(NIC, "card_length"), BRACKET_Y)
# Full-height bracket: CEM width, mostly on the component side; 0.86 mm sheet plus its outward bend
# (allowance) behind the card's end; it runs from the riser face to its screw tab.
BRACKET_Z = (CARD_PLANE_Z - 16.0, CARD_PLANE_Z + 2.42)
BRACKET_DEPTH, BRACKET_SHEET = 2.4, 0.86
BRACKET_X1 = RISER_FACE_X + d(NIC, "bracket_height")
# Screw tab: the bracket's top end, bent 90 degrees toward the card (allowance 11 mm); the screw notch
# is on the card's PCB plane (PCIe CEM Fig. 6-5) and, along the tab, an allowance from the bracket.
TAB_LENGTH = 11.0
TAB_SCREW_Y = BRACKET_Y - 6.5
TAB_SCREW_Z = CARD_PLANE_Z
# The bracket's lower tang runs on past the connector's seating plane, toward the riser (allowance).
TANG = 8.0
CAGE_X = CARD_X0 + d(NIC, "qsfp_cage_height")
CAGE_Z = CARD_PLANE_Z - d(NIC, "qsfp_cage_offset_from_pcb")
# The card goes in from below, its connector this far out of the slot, then slides home along -X.
INSERT_TRAVEL = 10.0

# --- Hanger --------------------------------------------------------------------------------------
FLANGE_T, WALL_T = 6.0, 6.0
FLANGE_BOTTOM = DECK_UNDER - FLANGE_T
WALL_FACE_X = RISER_BACK_X - BOSS_L
WALL_BACK_X = WALL_FACE_X - WALL_T
LOWER_HOLE_Z = riser_point(0, d(RISER, "hole_inset_slot_edge"))[2]
EDGE_WALL = 4.0                   # material from a hole edge to a free edge
WALL_BOTTOM = LOWER_HOLE_Z - PILOT_D/2 - EDGE_WALL
FLANGE_X0 = 82.0
HANGER_Y = (RISER_FRONT_Y, 596.0)
SLOT_L, SLOT_W = 10.0, 5.5
# Radiator-side column on the old plate's holes; the second column clear of the wall chamfer.
ANCHORS = ((89.0, 511.5), (89.0, 586.5), (104.0, 430.0), (104.0, 545.0))
CHAMFER = 4.0                     # 45-degree blend between the flange and the wall's back face
# Arm: starts 1 mm behind the riser's rear end (the rear upper bosses run into it, so there is no
# crevice) and runs to the post under the bracket tab.
ARM_Y0 = RISER_REAR_Y + 1.0
# The post's face stops TAB_GAP short of the modeled tab: the riser-face-to-tab distance rests on the
# CEM bracket length, so the gap takes up its error; M3 washers shim what is left (print audit 2026-12-17).
TAB_GAP = 3.0
POST_FACE_X = BRACKET_X1 - BRACKET_SHEET - TAB_GAP
POST_DEPTH = 13.0
POST_X0 = POST_FACE_X - POST_DEPTH
POST_Y = (ARM_Y0, BRACKET_Y - 3.0)       # 3 mm inside the bracket: its place along Y is a CEM and photo estimate
POST_BOTTOM = TAB_SCREW_Z - 12.0         # a pilot drilled within 6 mm of the nominal notch keeps 4 mm below it
TAB_DRILL_DEPTH = 12.0                   # 2.5 mm pilot drilled at assembly through the tab's notch
POST_WEDGE = 8.0                  # 45-degree blend between the arm and the post's -X face
# Behind the riser the wall only joins the arm: it stops above the bracket and its tang.
WALL_REAR_BOTTOM = -30.0
RISER_DRIVER = (3.5, 125.0)       # riser screws: driver shank radius and length along +X (bench assembly)

# --- Cables --------------------------------------------------------------------------------------
FEED_HOLE_D = 1.125 * 25.4        # 1-1/8 in step drill, like the other cable holes
FEED_HOLE_XY = (97.0, 66.0)       # beside the Hercules' front-right corner, in front of the GPU tails
DAC_HOLE_XY = (398.0, 752.0)      # behind Kenshin's board and mount rail, right of the HX1200i
SFF_LANE_X, SATA_LANE_X = 102.0, 92.0
DAC_Z = -20.0                     # the DAC's run in the tray, below the deck's underside hardware
SATA_LEAD_OD = 7.0                # allowance: the Hercules' SATA lead, as a round bundle
SATA_PLUG = (21.0, 6.0)           # allowance: SATA power plug face fed through the feed hole
SATA_PLUG_PROJECTION = d(RISER, "sata_plug_projection")
PSU_SATA_END = (50.0, -8.0, 30.0)  # allowance: a SATA socket on the Hercules' modular face, lead in front of it


def _box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1-x0, y1-y0, z1-z0, centered=False).translate((x0, y0, z0))


def holder():
    """The hanger in shelf coordinates (installed). Prints upside down: flange on the bed."""
    y0, y1 = HANGER_Y
    body = _box(FLANGE_X0, WALL_FACE_X, y0, y1, FLANGE_BOTTOM, DECK_UNDER)            # flange
    body = body.union(_box(WALL_BACK_X, WALL_FACE_X, y0, ARM_Y0, WALL_BOTTOM, DECK_UNDER))   # wall beside the riser
    body = body.union(_box(WALL_BACK_X, WALL_FACE_X, ARM_Y0 - .1, y1, WALL_REAR_BOTTOM, DECK_UNDER))  # behind it
    body = body.union(_box(WALL_FACE_X, POST_FACE_X, ARM_Y0, y1, FLANGE_BOTTOM, DECK_UNDER))  # arm
    body = body.union(_box(POST_X0, POST_FACE_X, *POST_Y, POST_BOTTOM, DECK_UNDER))     # post
    # 45-degree blends: flange to wall (behind the wall) and arm to post (on the post's -X side).
    body = body.union(cq.Workplane("XZ").polyline([(WALL_BACK_X - CHAMFER, FLANGE_BOTTOM), (WALL_BACK_X, FLANGE_BOTTOM),
                                                   (WALL_BACK_X, FLANGE_BOTTOM - CHAMFER)]).close()
                      .extrude(-(y1 - y0)).translate((0, y0, 0)))
    body = body.union(cq.Workplane("XZ").polyline([(POST_X0 - POST_WEDGE, FLANGE_BOTTOM), (POST_X0, FLANGE_BOTTOM),
                                                   (POST_X0, FLANGE_BOTTOM - POST_WEDGE)]).close()
                      .extrude(-(POST_Y[1] - POST_Y[0])).translate((0, POST_Y[0], 0)))
    # Riser bosses, from the wall face to the riser's back face. Only their round faces touch the board:
    # the blocks that carry them stop BOSS_CONTACT short of it. The upper pair runs up to the deck (a D
    # shape). The lower pair is carried by a block from its axis up one radius and a 45-degree corbel from
    # the wall above that: printed flange-down, each lower boss is then a dome on solid layers, with no
    # cantilever from the wall (print audit 2026-12-17: a teardrop, then a corbel alone, still left one).
    for u, v in HOLES_UV:
        _, y, z = riser_point(u, v)
        r = BOSS_D/2
        length = RISER_BACK_X - WALL_FACE_X + .1
        x1 = RISER_BACK_X - BOSS_CONTACT
        body = body.union(cq.Workplane("YZ", origin=(WALL_FACE_X - .1, 0, 0)).center(y, z).circle(r).extrude(length))
        if z > (RISER_TOP_Z + RISER_BOTTOM_Z)/2:
            # Runs up to the deck; the rear one runs on into the arm.
            y1 = ARM_Y0 + .1 if ARM_Y0 - (y + r) < 2.0 else y + r
            body = body.union(_box(WALL_FACE_X - .1, x1, y - r, y1, z, DECK_UNDER))
        else:
            reach = x1 - (WALL_FACE_X - .1)
            body = body.union(_box(WALL_FACE_X - .1, x1, y - r, y + r, z, z + r))
            body = body.union(cq.Workplane("XZ").polyline([(WALL_FACE_X - .1, z + r), (x1, z + r),
                                                           (WALL_FACE_X - .1, z + r + reach)]).close()
                              .extrude(-2*r).translate((0, y - r, 0)))
    for u, v in HOLES_UV:
        _, y, z = riser_point(u, v)
        depth = BOSS_L + WALL_T - 1.0
        body = body.cut(cq.Workplane("YZ", origin=(RISER_BACK_X - depth, 0, 0)).center(y, z).circle(PILOT_D/2).extrude(depth + .1))
    for x, y in ANCHORS:
        body = body.cut(cq.Workplane("XY").center(x, y).slot2D(SLOT_L, SLOT_W, 90).extrude(FLANGE_T + 2)
                        .translate((0, 0, FLANGE_BOTTOM - 1)))
    assert body.val().isValid() and len(body.solids().vals()) == 1
    _check(body)
    return body


def _check(body):
    """Fit checks on the hanger's own geometry."""
    y0, y1 = HANGER_Y
    # Flange under the strip only: its bolt heads stay between the radiator face and Kenshin's mount rail.
    for x, y in ANCHORS:
        assert RADIATOR_FACE_X + 1.0 <= x - 6.0 and x + 6.0 <= KENSHIN_MOUNT_X - 1.0, ("OD12 washer in the strip", x)
        assert x - SLOT_W/2 - FLANGE_X0 >= EDGE_WALL - .01 and WALL_BACK_X - CHAMFER - (x + 6.0) >= 0, ("anchor in the flange", x)
        assert y - SLOT_L/2 - y0 >= EDGE_WALL - .01 and y1 - (y + SLOT_L/2) >= EDGE_WALL - .01, ("slot end wall", y)
    for i, (xa, ya) in enumerate(ANCHORS):
        for xb, yb in ANCHORS[i+1:]:
            assert abs(xa - xb) >= 12.0 or abs(ya - yb) >= SLOT_L + 12.0, ("washers overlap", (xa, ya), (xb, yb))
    # Pilots keep 4 mm of plastic to the free edges they run past.
    assert LOWER_HOLE_Z - PILOT_D/2 - WALL_BOTTOM >= EDGE_WALL - .01
    # The tab's pilot is drilled at assembly through its notch: anywhere within 3 mm of the nominal
    # notch along Y, or 6 mm along Z, keeps 4 mm of plastic to the post's edges, and the drill depth fits.
    assert TAB_SCREW_Y - 3.0 - PILOT_D/2 - POST_Y[0] >= EDGE_WALL - .01
    assert TAB_SCREW_Z - 6.0 - PILOT_D/2 - POST_BOTTOM >= EDGE_WALL - .01
    assert TAB_DRILL_DEPTH <= POST_DEPTH - 1.0
    # The tab overlaps the post face over at least 5 mm along Y.
    assert POST_Y[1] - (BRACKET_Y - TAB_LENGTH) >= 5.0
    # The SATA socket and plug clear the wall; the rear-end bosses stay off the socket.
    assert RISER_BACK_X - SATA_D - WALL_FACE_X >= SATA_CLEARANCE - .01
    for u, v in HOLES_UV:
        if u > L/2:
            assert u + BOSS_D/2 <= SATA_U0 - 1.0, "SATA-end boss on the socket"
    # The riser's top edge stays clear of the deck and of the arm behind it.
    assert DECK_UNDER - RISER_TOP_Z >= 1.0 - 1e-9 and ARM_Y0 - RISER_REAR_Y >= 1.0 - 1e-9
    # The post sits beyond the card's far edge even with the card INSERT_TRAVEL out, and inside the bracket.
    assert POST_X0 - (CARD_X1 + INSERT_TRAVEL) >= 5.0, "post to the card's far edge during insertion"
    assert BRACKET_Y - POST_Y[1] >= .5 and POST_Y[1] - POST_Y[0] >= 10.0
    # Nothing of the hanger reaches below the card's bracket, or into the bracket and its tang.
    assert body.val().BoundingBox().zmin >= BRACKET_Z[0] - .01
    assert body.val().intersect(bracket_envelope().val()).Volume() < .01
    # A straight driver reaches each riser screw from the component side before the card goes in.
    for u, v in HOLES_UV:
        _, y, z = riser_point(u, v)
        r, length = RISER_DRIVER
        shank = cq.Workplane("YZ", origin=(RISER_FACE_X + 3.0, 0, 0)).center(y, z).circle(r).extrude(length)
        assert body.val().intersect(shank.val()).Volume() < .01, ("riser screw driver", u, v)


def riser_holes():
    """The riser board's four mounting holes, as cutters through the PCB (along X)."""
    cut = None
    for u, v in HOLES_UV:
        _, y, z = riser_point(u, v)
        c = (cq.Workplane("YZ", origin=(RISER_BACK_X - .2, 0, 0)).center(y, z)
             .circle(d(RISER, "hole_diameter")/2).extrude(PCB_T + .4))
        cut = c if cut is None else cut.union(c)
    return cut


def bracket_envelope():
    """Full-height bracket behind the card's end, and its screw tab bent toward the card. Checked
    against the layout, not exported (the bracket belongs to the card)."""
    sheet = _box(RISER_FACE_X - TANG, BRACKET_X1, BRACKET_Y, BRACKET_Y + BRACKET_DEPTH, *BRACKET_Z)
    tab = _box(BRACKET_X1 - BRACKET_SHEET, BRACKET_X1, BRACKET_Y - TAB_LENGTH, BRACKET_Y + BRACKET_SHEET, *BRACKET_Z)
    return sheet.union(tab)


def boxes():
    """(list, name, x, y, z, w, d, h, note); list is 'parts' or 'connectors'."""
    slot_v = d(RISER, "slot_center_from_edge")
    _, sy1, sz = riser_point(d(RISER, "slot_start"), slot_v - d(RISER, "slot_width")/2)
    plug_w, plug_h, plug_l = d(DAC, "plug_width"), d(DAC, "plug_height"), d(DAC, "plug_length_outside")
    sata_y1 = RISER_REAR_Y - SATA_U0
    sff_w, sff_h, sff_l = d(SFF, "plug_width"), d(SFF, "plug_height"), d(SFF, "plug_length")
    sff_y1 = RISER_REAR_Y - d(RISER, "sff_end")
    return [
        ("parts", "Berserk LRFC6911N riser board", RISER_BACK_X, RISER_FRONT_Y, RISER_BOTTOM_Z, PCB_T, L, W,
         "on edge under the deck, slot edge down, on the printed hanger; board width, holes, slot and socket positions are photo estimates"),
        ("parts", "Berserk LRFC6911N riser x16 slot", RISER_FACE_X, sy1 - d(RISER, "slot_length"), sz,
         d(RISER, "slot_height"), d(RISER, "slot_length"), d(RISER, "slot_width"),
         "x16 connector (x4 electrical) on the riser's component face; photo-estimated position, assumed height"),
        ("parts", "Berserk ConnectX-4 Lx card", CARD_X0, CARD_Y[0], CARD_Z[0], CARD_X1 - CARD_X0, CARD_Y[1] - CARD_Y[0], CARD_Z[1] - CARD_Z[0],
         "MCX4131A-GCAT low-profile card lying flat under the deck in the riser slot, bracket at the rear; heatsink side down (owner, 2026-12-17; CEM component limits)"),
        ("connectors", "QSFP28 DAC Berserk plug", CAGE_X - plug_w/2, BRACKET_Y, CAGE_Z - plug_h/2, plug_w, plug_l, plug_h,
         "DAC plug in the card's cage, mating toward the front from behind the bracket; cage position on the card assumed"),
        ("connectors", "Berserk riser SATA power plug", RISER_BACK_X - SATA_D, sata_y1 - SATA_PLUG_PROJECTION - (L - SATA_U0),
         RISER_BOTTOM_Z + SATA_V[0], SATA_D, L - SATA_U0 + SATA_PLUG_PROJECTION, SATA_V[1] - SATA_V[0],
         "SATA power socket on the riser's back face at the front end (owner: about 5 mm deep) and the Hercules plug mating from the front; span is a photo estimate, projection an allowance"),
        ("connectors", "Berserk SFF-8643 riser plug", RISER_FACE_X, sff_y1 - sff_l, RISER_TOP_Z - sff_w, sff_h, sff_l, sff_w,
         "SFF-8643 plug lying along the riser's component face at its socket edge (top), cable leaving toward the SATA end (owner, 2026-11-27); socket position is a photo estimate"),
    ]


def h12d_sff_plug(port_x, board_front_y, board_top_z):
    """Straight plug in the H12D front-edge port, mating toward the rack front."""
    w, h, length = d(SFF, "plug_width"), d(SFF, "plug_height"), d(SFF, "plug_length")
    return ("connectors", "Berserk SFF-8643 H12D plug", port_x-w/2, board_front_y-length, board_top_z+.1, w, length, h,
            "H12D-8D SFF-8643 port photo-estimated from the manual layout figure (middle of three, front edge, mating toward the front); under the GPU tails")


def kenshin_qsfp_plug(card):
    """Plug in Kenshin's card cage at the right shelf edge, mating toward -X."""
    plug_w, plug_h, length = d(DAC, "plug_width"), d(DAC, "plug_height"), d(DAC, "plug_length_outside")
    cy, cz = card.y + card.d/2, card.z + d(NIC, "qsfp_cage_height")
    return ("outboard", "QSFP28 DAC Kenshin plug", card.x1, cy-plug_h/2, cz-plug_w/2, length, plug_h, plug_w,
            "DAC plug in Kenshin's cage on the right edge; projects past the deck edge and the rack opening")


DAC_HANG_POINTS = 2   # the DAC's first two points are its bend at the hanging card, below the folds


def dac_route(berserk_plug, kenshin_plug):
    """Berserk plug end (behind the hanging card) -> bend up into the tray -> under the deck to the hole
    behind Kenshin's board -> up beside the right edge -> out past the deck edge and back into Kenshin's
    cage. Corners stand for bends of at least the allowance radius; the loop is outside the rack opening."""
    bx, by, bz = berserk_plug.x + berserk_plug.w/2, berserk_plug.y1, berserk_plug.z + berserk_plug.h/2
    kx, ky, kz = kenshin_plug.x1, kenshin_plug.y + kenshin_plug.d/2, kenshin_plug.z + kenshin_plug.h/2
    r = d(DAC, "bend_radius")
    hx, hy = DAC_HOLE_XY
    return [(bx, by, bz), (bx, by + r, bz), (bx, by + r, DAC_Z), (hx, hy, DAC_Z), (hx, hy, kz),
            (kx + r, hy, kz), (kx + r, ky, kz), (kx, ky, kz)]


def sff_route(riser_plug, h12d_plug):
    """Riser plug end (toward the front) -> forward under the deck, past the SATA plug -> left to the feed
    lane -> forward under the GPUs to the feed hole -> up -> along the gap in front of the H12D plug -> plug."""
    rx, ry, rz = riser_plug.x + riser_plug.w/2, riser_plug.y, riser_plug.z + riser_plug.h/2
    hx, hy, hz = h12d_plug.x + h12d_plug.w/2, h12d_plug.y, h12d_plug.z + h12d_plug.h/2
    cross_y = RISER_FRONT_Y - SATA_PLUG_PROJECTION - 12.0
    front_y = hy - 6.0
    return [(rx, ry, rz), (rx, cross_y, rz), (SFF_LANE_X, cross_y, rz), (SFF_LANE_X, FEED_HOLE_XY[1], rz),
            (SFF_LANE_X, FEED_HOLE_XY[1], hz), (SFF_LANE_X, front_y, hz), (hx, front_y, hz), (hx, hy, hz)]


def sata_route(sata_plug):
    """Riser SATA plug end (front) -> forward under the SFF-8643 cable -> left to its lane -> forward to the
    feed hole -> up -> forward past the deck front -> along the Hercules' modular face to a SATA socket."""
    sx, sy, sz = sata_plug.x + sata_plug.w/2, sata_plug.y, sata_plug.z + sata_plug.h/2
    cross_y = RISER_FRONT_Y - SATA_PLUG_PROJECTION - 32.0
    top_z = 10.0
    return [(sx, sy, sz), (sx, cross_y, sz), (SATA_LANE_X, cross_y, sz),
            (SATA_LANE_X, FEED_HOLE_XY[1], sz), (SATA_LANE_X, FEED_HOLE_XY[1], top_z),
            (SATA_LANE_X, PSU_SATA_END[1], top_z), PSU_SATA_END]


def installation_sweep():
    """Card and bracket raised from below the shelf with the connector INSERT_TRAVEL out of the slot,
    then pushed home along -X: the space they pass through (checked against the hanger and the deck's
    underside hardware)."""
    t = INSERT_TRAVEL
    below = BRACKET_Z[0] - 150.0
    # Each piece rises from well below the shelf to its raised height, its connector t out of the slot.
    lift = (_box(CARD_X0 + t, CARD_X1 + t, *CARD_Y, below, CARD_Z[1])
            .union(_box(RISER_FACE_X - TANG + t, BRACKET_X1 + t, BRACKET_Y, BRACKET_Y + BRACKET_DEPTH, below, BRACKET_Z[1]))
            .union(_box(BRACKET_X1 - BRACKET_SHEET + t, BRACKET_X1 + t, BRACKET_Y - TAB_LENGTH, BRACKET_Y + BRACKET_SHEET,
                        below, BRACKET_Z[1])))
    # Then it slides home along -X.
    slide = (_box(CARD_X0, CARD_X1 + t, *CARD_Y, *CARD_Z)
             .union(_box(RISER_FACE_X - TANG, BRACKET_X1 + t, BRACKET_Y, BRACKET_Y + BRACKET_DEPTH, *BRACKET_Z))
             .union(_box(BRACKET_X1 - BRACKET_SHEET, BRACKET_X1 + t, BRACKET_Y - TAB_LENGTH, BRACKET_Y + BRACKET_SHEET, *BRACKET_Z)))
    return lift, slide


def tab_driver():
    """Straight driver path to the bracket tab's screw, from beyond the tab along -X (head allowance 3 mm)."""
    x0 = BRACKET_X1 + 3.0
    return (cq.Workplane("YZ", origin=(x0, 0, 0)).center(TAB_SCREW_Y, TAB_SCREW_Z).circle(3.0).extrude(100.0))


def report():
    y0, y1 = HANGER_Y
    return {
        "part": PART, "quantity": 1,
        "placement": "under the deck, below the strip between Kenshin's side radiator (inner face X52.3) and its motherboard mount (owner-measured about 75 mm); the riser stands on edge and the card lies flat toward Kenshin's side (owner, 2026-12-17)",
        "hanger_x_range_mm": [FLANGE_X0, round(POST_FACE_X, 2)], "hanger_y_range_mm": [y0, y1],
        "flange_and_arm_z_mm": [round(FLANGE_BOTTOM, 2), round(DECK_UNDER, 2)],
        "wall_x_mm": [round(WALL_BACK_X, 2), round(WALL_FACE_X, 2)], "wall_bottom_z_mm": round(WALL_BOTTOM, 2),
        "riser_face_x_mm": round(RISER_FACE_X, 2), "riser_y_range_mm": [RISER_FRONT_Y, RISER_REAR_Y],
        "riser_z_range_mm": [round(RISER_BOTTOM_Z, 2), round(RISER_TOP_Z, 2)],
        "riser_orientation": "on edge, slot edge down, component face toward Kenshin (+X), power/bracket end at the rear, SATA end at the front; the SATA socket hangs off the back face toward the wall",
        "riser_back_face_to_wall_mm": BOSS_L, "sata_socket_clearance_mm": SATA_CLEARANCE,
        "riser_fasteners": "four M3 x 12 self-tapping screws (not longer: the pilots are 13 mm deep) into 2.6 mm pilots in 8 mm bosses, one per hole of the owner-measured 35 x 114 mm pattern; drive them on the bench, before the card goes in, with a long thin driver (shank 7 mm or less, 125 mm or longer: the arm and post sit beside the two rear screws' axes)",
        "boss_exception": "8 mm bosses leave 2.7 mm around the 2.6 mm pilots, under the 4 mm rule: the SATA-end pair clears the socket by only 1.3 mm, and the contact stays inside the board's mounting-hole keepout; the SATA-end lower boss may touch the end of the x16 slot's solder tails (photo-estimated slot end at u114): check on the board",
        "card_plane_z_mm": round(CARD_PLANE_Z, 2), "card_x_range_mm": [round(CARD_X0, 2), round(CARD_X1, 2)],
        "card_z_range_mm": [round(CARD_Z[0], 2), round(CARD_Z[1], 2)], "bracket_inner_face_y_mm": round(BRACKET_Y, 2),
        "bracket_z_range_mm": [round(BRACKET_Z[0], 2), round(BRACKET_Z[1], 2)],
        "heatsink": "faces down, into the air below the shelf (owner, 2026-12-17)",
        "bracket_support": f"the full-height bracket's screw tab lands on a post at the arm's far end: the post face stops {TAB_GAP:g} mm short of the modeled tab and M3 washers shim the gap; a 2.5 mm pilot is drilled {TAB_DRILL_DEPTH:g} mm deep at assembly through the tab's notch, so its position follows the real bracket, and one M3 self-tapper (about 10 mm) holds the tab",
        "bracket_support_role": "the post locates and retains the card and carries its far end; the push of the DAC plug goes into the slot key and the riser's four screws, which are far stiffer than the arm (print audit 2026-12-17: about 9 N/mm at the post, the arm twisting under a push 38.7 mm below it)",
        "card_installation": f"from below the shelf: raise the card with its connector {INSERT_TRAVEL:g} mm out of the slot and its tab beyond the post, push it home along -X, then screw the tab",
        "shelf_anchor_xy_mm": [[x, y] for x, y in ANCHORS],
        "shelf_fastener": "4 x M4 x 16 from the top: head and OD12 washer on the deck, OD12 washer and nut under the flange; the two radiator-side anchors reuse the old riser plate's holes (X89, Y511.5 and Y586.5)",
        "print": "PETG, flange and arm on the bed (installed upside down); wall and post rise from them; upper riser bosses run to the bed, lower ones sit on 45-degree corbels from the wall; no supports",
        "assembly_order": "screw the riser to the hanger on the bench, bolt the hanger under the deck, plug the SATA lead, seat the card from below and screw its tab, then plug the SFF-8643 cable and the DAC",
        "airflow": "the card hangs below the folds with its heatsink down, in the air below the shelf; the 300 LFM the card needs is not verified",
        "to_measure_before_printing": [
            "on the card: the riser's board face to the underside of the bracket's screw tab with the card seated (CAD: bracket height 120.02 mm from the riser face, post 1 mm short)",
            "on the card: the bracket's inner face to the x16 slot's key end on the riser, along the slot (CAD: bracket_to_slot_start 45 mm less slot_start 24 mm)",
            "on the riser: the hole insets from the board edges (photo-scaled) and the SATA-end hole to the SATA socket",
            "the QSFP cage's position on the card (sets the DAC plug's height)",
            "the riser's hole pitch across the board (owner: about 35 mm; the upper holes take screws for the first time)",
            "how far the bracket's lower tang runs past the connector toward the riser (allowance 8 mm)"],
        "physical_fit_verified": False,
    }
