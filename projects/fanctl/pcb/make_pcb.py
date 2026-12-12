"""Build, route and check the fan controller PCB in KiCad from the generator's placement and netlist.

Run through pcb/build.sh, which calls this inside the KiCad Flatpak (it needs KiCad's pcbnew):

  python3 make_pcb.py place    reads ../models/pcb-input.json (written by cad/board.py), places
                               KiCad footprints so every pad lands on its pin's hole, assigns each
                               pad the net of that pin, and writes fanctl.kicad_pcb and build/fanctl.dsn
  (host) freerouting-cli       routes build/fanctl.dsn into build/fanctl.ses
  python3 make_pcb.py finish   imports the routes, pours ground on both layers, checks the power
                               copper and writes pcb-report.json

Board coordinates are the generator's: mm from the front-left corner, X right, Y toward the back.
KiCad's Y points the other way, so pt() flips it.
"""

from __future__ import annotations

import json
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
FANCTL = os.path.dirname(HERE)
with open(os.path.join(FANCTL, "models", "pcb-input.json")) as f:
    SPEC = json.load(f)
PCB = os.path.join(HERE, "fanctl.kicad_pcb")
BUILD = os.path.join(HERE, "build")
DSN, SES = os.path.join(BUILD, "fanctl.dsn"), os.path.join(BUILD, "fanctl.ses")
REPORT = os.path.join(HERE, "pcb-report.json")
FPLIB = os.environ.get("KICAD_FOOTPRINTS", "/app/extensions/Library/Footprints/footprints")

BL, BW = SPEC["board"]["length"], SPEC["board"]["width"]
OX, OY = 50.0, 50.0  # the board's back-left corner on the KiCad sheet

# Design rules, inside the usual 2-layer fab limits (0.127 mm track and gap) with margin.
TRACK, CLEAR, VIA = 0.30, 0.25, (1.0, 0.4)  # vias keep the house 0.3 mm annular ring
# Freerouting necks a signal track down (to 0.15 mm) to squeeze it onto a pin, under the fab's 2 oz minimum. So it
# routes signals with ROUTE_EXTRA more clearance than the house rule, and finish() widens every necked signal
# track back to TRACK: that fits in the extra clearance for any neck of TRACK - 2 x ROUTE_EXTRA or wider. DRC
# checks the result at the house clearance.
ROUTE_EXTRA = 0.1
POWER_TRACK, POWER_CLEAR, POWER_VIA = 2.0, 0.30, (1.2, 0.6)
EDGE_CLEAR = 0.5
OUTLINE_PAD = 0.5  # module outlines drawn this far outside the module
FIT_TOL = 0.1  # a footprint's own lead spacing may differ from the 2.54 mm grid by this much (C1: 5.00 vs 5.08)
SCREW_KEEPOUT = 3.6  # no copper under an M3 pan head and 7 mm washer on either face, and 2 mm off the hole (JLCPCB)
RING_MIN = 0.35  # pad diameter at least the hole plus twice this (docs/pcb.md, IPC-2222 Level A: hole + 0.7)
STITCH_PITCH = 7.62  # ground stitching vias tried on this grid, between the placement holes
REVISION = "v1"
# Assembly spacing (docs/pcb.md, "Layout for soldering and assembly"): courtyard to courtyard, around tall parts,
# and courtyard to the board edge.
ASSEMBLY_GAP, TALL_GAP, TALL_PART, EDGE_PART = 1.0, 2.0, 8.0, 1.0
DRU = os.path.join(HERE, "fanctl.kicad_dru")
# Board minimums the DRC enforces, the house rules in docs/pcb.md (KiCad's defaults are far looser).
MIN_RULES = {"m_TrackMinWidth": 0.25, "m_MinClearance": 0.25, "m_ViasMinAnnularWidth": 0.3, "m_ViasMinSize": 1.0,
             "m_MinThroughDrill": 0.4, "m_HoleToHoleMin": 0.5, "m_HoleClearance": 0.25}
# 2 oz outer copper on a 1.6 mm board, written into the board file. KiCad's Gerber job file doesn't carry the copper
# thickness, so the silkscreen title says 2 oz as well, and the order form must ask for it.
STACKUP = """\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.07))
\t\t\t(layer "dielectric 1" (type "core") (thickness 1.44) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.07))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "HAL lead-free")
\t\t\t(dielectric_constraints no)
\t\t)
"""
# Silkscreen house rules (docs/pcb.md): text 1.0 mm high with 1:6 strokes, lines 0.15 mm, 0.15 mm off pads.
SILK_H, SILK_TEXT_W, SILK_W, SILK_CLEAR = 1.0, 0.17, 0.15, 0.15
COURTYARD = 0.25  # courtyard margin round a custom footprint's pads and body
COPPER_T = 70.0  # C: the box's hottest inside air (cad/board.py's heat table, about 56 C) plus the tracks' own rise
COPPER_RHO = 1.72e-8 * (1 + 0.00393 * (COPPER_T - 20.0))  # ohm m
OZ_THICKNESS = 35e-6  # m per oz
TEMP_RISE = 10.0  # C allowed on the power tracks (IPC-2221 external layer)

mm = pcbnew.FromMM


def pt(x: float, y: float) -> pcbnew.VECTOR2I:
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + BW - y))


def back(v: pcbnew.VECTOR2I) -> tuple[float, float]:
    return pcbnew.ToMM(v.x) - OX, BW - (pcbnew.ToMM(v.y) - OY)


def ipc2221_width(amps: float, oz: float) -> float:
    """Minimum external track width (mm) for a current and copper weight, IPC-2221 at TEMP_RISE."""
    area_mil2 = (amps / (0.048 * TEMP_RISE ** 0.44)) ** (1 / 0.725)
    return area_mil2 / (1.378 * oz) * 0.0254


def set_rules(board: pcbnew.BOARD) -> None:
    ds = board.GetDesignSettings()
    ds.m_CopperEdgeClearance = mm(EDGE_CLEAR)
    for name, value in MIN_RULES.items():
        setattr(ds, name, mm(value))
    ds.m_MinSilkTextHeight = mm(SILK_H)
    ds.m_MinSilkTextThickness = mm(0.16)
    ds.m_SilkClearance = mm(SILK_CLEAR)
    ns = ds.m_NetSettings
    default = ns.GetDefaultNetclass()
    default.SetTrackWidth(mm(TRACK))
    default.SetClearance(mm(CLEAR))
    default.SetViaDiameter(mm(VIA[0]))
    default.SetViaDrill(mm(VIA[1]))
    power = pcbnew.NETCLASS("Power")
    power.SetTrackWidth(mm(POWER_TRACK))
    power.SetClearance(mm(POWER_CLEAR))
    power.SetViaDiameter(mm(POWER_VIA[0]))
    power.SetViaDrill(mm(POWER_VIA[1]))
    ns.SetNetclass("Power", power)
    for name in SPEC["power_nets"]:
        ns.SetNetclassPatternAssignment(name, "Power")


def write_rules() -> None:
    """The board's custom DRC rules: the assembly spacing, from each part's height in the generator's input."""
    tall = sorted(c["ref"] for c in SPEC["components"] if c["height"] > TALL_PART)
    cond = " || ".join(f"A.Reference == '{r}' || B.Reference == '{r}'" for r in tall)
    with open(DRU, "w") as f:
        f.write("(version 1)\n")
        f.write("# Generated by make_pcb.py from docs/pcb.md's assembly spacing rules. Don't edit.\n")
        f.write(f'(rule "assembly gap"\n  (constraint courtyard_clearance (min {ASSEMBLY_GAP}mm)))\n')
        if tall:
            f.write(f'(rule "tall part gap: {", ".join(tall)}"\n  (condition "{cond}")\n'
                    f'  (constraint courtyard_clearance (min {TALL_GAP}mm)))\n')


def check_edge(placed) -> None:
    """Every part's courtyard at least EDGE_PART inside the board edge, except edge connectors and module sockets."""
    near = []
    for comp, fp in placed:
        if comp.get("edge_exempt"):
            continue
        boxes = [item.GetBoundingBox() for item in fp.GraphicalItems() if item.GetLayer() == pcbnew.F_CrtYd]
        assert boxes, (comp["ref"], "no courtyard")
        x0 = min(pcbnew.ToMM(b.GetLeft()) for b in boxes) - OX
        x1 = max(pcbnew.ToMM(b.GetRight()) for b in boxes) - OX
        ky0 = min(pcbnew.ToMM(b.GetTop()) for b in boxes) - OY
        ky1 = max(pcbnew.ToMM(b.GetBottom()) for b in boxes) - OY
        margin = min(x0, BL - x1, ky0, BW - ky1)
        if margin < EDGE_PART - 1e-6:
            near.append((comp["ref"], round(margin, 2)))
    assert not near, ("courtyards too near the board edge", near)


def save(board: pcbnew.BOARD) -> None:
    """Save the board, then make a missing courtyard a DRC error in its project file (KiCad ignores it by
    default, and the SWIG API doesn't reach rule severities)."""
    tb = board.GetTitleBlock()
    tb.SetTitle("fanctl: 12 V fan controller")
    tb.SetRevision(REVISION)
    pcbnew.SaveBoard(PCB, board)
    with open(PCB) as f:
        text_pcb = f.read()
    if "(stackup" not in text_pcb:
        with open(PCB, "w") as f:
            f.write(text_pcb.replace("\t(setup\n", "\t(setup\n" + STACKUP, 1))
    pro = PCB.replace(".kicad_pcb", ".kicad_pro")
    with open(pro) as f:
        project = json.load(f)
    project["board"]["design_settings"]["rule_severities"]["missing_courtyard"] = "error"
    with open(pro, "w") as f:
        json.dump(project, f, indent=2)
        f.write("\n")


def lib_footprint(libid: str) -> pcbnew.FOOTPRINT:
    """A KiCad library footprint, its silkscreen brought up to the house rules (KiCad draws 0.12 mm lines)."""
    lib, name = libid.split(":")
    fp = pcbnew.FootprintLoad(os.path.join(FPLIB, lib + ".pretty"), name)
    assert fp is not None, ("footprint not found", libid)
    for item in fp.GraphicalItems():
        if item.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and isinstance(item, pcbnew.PCB_SHAPE):
            item.SetWidth(max(item.GetWidth(), mm(SILK_W)))
    for t in [fp.Reference(), *[i for i in fp.GraphicalItems() if isinstance(i, pcbnew.PCB_TEXT)]]:
        if t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            t.SetTextSize(pcbnew.VECTOR2I(mm(max(SILK_H, pcbnew.ToMM(t.GetTextSize().x))), mm(max(SILK_H, pcbnew.ToMM(t.GetTextSize().y)))))
            t.SetTextThickness(max(t.GetTextThickness(), mm(SILK_TEXT_W)))
    return fp


def fit(fp: pcbnew.FOOTPRINT, targets: dict[str, tuple[float, float]]) -> bool:
    """Rotate and move the footprint so each numbered pad sits on its target; False if no rotation fits."""
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(pt(0, 0))
        at = {p.GetNumber(): back(p.GetPosition()) for p in fp.Pads() if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH}
        if set(at) != set(targets):
            return False
        first = sorted(targets)[0]
        dx, dy = targets[first][0] - at[first][0], targets[first][1] - at[first][1]
        if all(abs(at[n][0] + dx - x) < FIT_TOL and abs(at[n][1] + dy - y) < FIT_TOL for n, (x, y) in targets.items()):
            fp.SetPosition(pt(dx, dy))
            return True
    return False


def size_hole(pad: pcbnew.PAD, drill: float, exact: bool = False) -> None:
    """Set a plated pad's hole: at least `drill`, or exactly `drill` where the part's maker gives the hole.
    Then grow the pad, keeping its shape, so its ring is at least RING_MIN all round."""
    d = pcbnew.ToMM(pad.GetDrillSize().x)
    if exact or d < drill:
        d = drill
        pad.SetDrillSize(pcbnew.VECTOR2I(mm(d), mm(d)))
    size = pad.GetSize(pcbnew.F_Cu)
    sx, sy = pcbnew.ToMM(size.x), pcbnew.ToMM(size.y)
    need = d + 2 * RING_MIN
    if min(sx, sy) < need:
        k = need / min(sx, sy)
        pad.SetSize(pcbnew.VECTOR2I(mm(sx * k), mm(sy * k)))


def keepout_circle(board, x: float, y: float, r: float) -> None:
    """No tracks, vias or pour within r of (x, y) on both layers; the polygon is drawn round the circle."""
    keep = pcbnew.ZONE(board)
    keep.SetIsRuleArea(True)
    keep.SetDoNotAllowTracks(True)
    keep.SetDoNotAllowVias(True)
    keep.SetDoNotAllowZoneFills(True)
    keep.SetDoNotAllowPads(False)
    keep.SetDoNotAllowFootprints(False)
    keep.SetLayerSet(pcbnew.LSET.AllCuMask(2))
    poly = keep.Outline()
    poly.NewOutline()
    rc = r / math.cos(math.pi / 24)  # circumscribed: the flats stay at r
    for k in range(24):
        a = 2 * math.pi * k / 24
        poly.Append(pt(x + rc * math.cos(a), y + rc * math.sin(a)))
    board.Add(keep)


def text(board, s: str, x: float, y: float, layer=pcbnew.F_SilkS, h: float = SILK_H, angle: float = 0.0):
    assert h >= SILK_H, ("silkscreen text under the house minimum", s, h)
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(pt(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h)))
    t.SetTextThickness(mm(SILK_TEXT_W))
    t.SetTextAngleDegrees(angle)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    board.Add(t)


def line(board, x0, y0, x1, y1, layer=pcbnew.F_SilkS, width: float = SILK_W):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pt(x0, y0))
    s.SetEnd(pt(x1, y1))
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    board.Add(s)


def rect(board, x0, y0, x1, y1, layer=pcbnew.F_SilkS, width: float = SILK_W):
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        line(board, *a, *b, layer=layer, width=width)


def custom_footprint(board, name: str, ref: str, pads: dict, drill: float, size: float, square: str | None,
                     body: tuple[float, float, float, float] | None = None) -> pcbnew.FOOTPRINT:
    """Plated pads at their holes, with a courtyard round the pads and the part's body (x0, y0, x1, y1)."""
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID("fanctl", name))
    xs = [p["xy"][0] for p in pads.values()]
    ys = [p["xy"][1] for p in pads.values()]
    fp.SetPosition(pt(sum(xs) / len(xs), sum(ys) / len(ys)))
    fp.SetReference(ref)
    fp.Reference().SetVisible(False)
    fp.SetValue(name)
    fp.Value().SetVisible(False)
    board.Add(fp)
    for num, p in pads.items():
        pad = pcbnew.PAD(fp)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        pad.SetShape(pcbnew.PAD_SHAPE_RECT if num == square else pcbnew.PAD_SHAPE_CIRCLE)
        pad.SetSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        pad.SetDrillSize(pcbnew.VECTOR2I(mm(drill), mm(drill)))
        pad.SetLayerSet(pcbnew.PAD.PTHMask())
        pad.SetNumber(num)
        fp.Add(pad)
        pad.SetPosition(pt(*p["xy"]))
    xs0, xs1 = min(xs) - size / 2, max(xs) + size / 2
    ys0, ys1 = min(ys) - size / 2, max(ys) + size / 2
    if body:
        xs0, ys0, xs1, ys1 = min(xs0, body[0]), min(ys0, body[1]), max(xs1, body[2]), max(ys1, body[3])
    court = pcbnew.PCB_SHAPE(fp)
    court.SetShape(pcbnew.SHAPE_T_RECT)
    court.SetStart(pt(xs0 - COURTYARD, ys1 + COURTYARD))
    court.SetEnd(pt(xs1 + COURTYARD, ys0 - COURTYARD))
    court.SetLayer(pcbnew.F_CrtYd)
    court.SetWidth(mm(0.05))
    fp.Add(court)
    return fp


def place() -> None:
    os.makedirs(BUILD, exist_ok=True)
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    set_rules(board)
    nets = {}
    for name in SPEC["nets"]:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        nets[name] = ni

    # Outline, mounting holes and copper keepouts under the screw heads.
    rect(board, 0, 0, BL, BW, layer=pcbnew.Edge_Cuts, width=0.1)
    for i, (x, y) in enumerate(SPEC["board"]["mount_holes"], start=1):
        fp = lib_footprint("MountingHole:MountingHole_3.2mm_M3")
        fp.SetPosition(pt(x, y))
        fp.SetReference(f"H{i}")
        fp.Reference().SetVisible(False)
        board.Add(fp)
        keepout_circle(board, x, y, SCREW_KEEPOUT)

    placed = []
    for comp in SPEC["components"]:
        pads = comp["pads"]
        if comp["footprint"].startswith("custom:"):
            # The header's body: the pitch times its pins long, from just behind its tails out to the lock wall's tip.
            xs = [p["xy"][0] for p in pads.values()]
            y_t = next(iter(pads.values()))["xy"][1]
            s = -1 if comp["facing"] == "front" else 1
            body = (min(xs) - 1.27, min(y_t - s * 1.0, comp["tip_y"]), max(xs) + 1.27, max(y_t - s * 1.0, comp["tip_y"]))
            name = f"KK254_RightAngle_1x{len(pads):02d}_Molex_{comp['part'].removeprefix('molex-')}"
            drill = comp.get("hole", max(comp["min_drill"], 1.2))
            fp = custom_footprint(board, name, comp["ref"], pads, drill, drill + 2 * RING_MIN, square="1", body=body)
        else:
            fp = lib_footprint(comp["footprint"])
            fp.SetReference(comp["ref"])
            fp.Value().SetVisible(False)
            board.Add(fp)
            targets = {n: tuple(p["xy"]) for n, p in pads.items()}
            if not fit(fp, targets) and comp["symmetric"]:
                order = sorted(targets, key=int)
                targets = dict(zip(order, [targets[n] for n in reversed(order)]))
                assert fit(fp, targets), (comp["ref"], "no rotation fits")
            elif not fit(fp, targets):
                raise AssertionError((comp["ref"], comp["footprint"], "no rotation puts the pads on their holes"))
        if "ref_at" in comp:  # where the generator wants the reference, clear of a neighbour's outline
            fp.Reference().SetPosition(pt(*comp["ref_at"]))
        if "body_shift" in comp:  # move the drawn body, its courtyard and its tab hole, not the pads
            dx, dy = comp["body_shift"]
            shift = pcbnew.VECTOR2I(mm(dx), mm(-dy))
            for item in fp.GraphicalItems():
                item.Move(shift)
            for pad in fp.Pads():
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    pad.Move(shift)
        # Each pad takes the net of the pin at its hole.
        for pad in list(fp.Pads()):
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:  # a mounting hole, such as the TO-220 tab's
                if comp.get("no_mount_hole"):
                    fp.Remove(pad)
                else:
                    keepout_circle(board, *back(pad.GetPosition()), SCREW_KEEPOUT)  # room for an M3 nut and washer
                continue
            x, y = back(pad.GetPosition())
            near = [p for p in pads.values() if math.hypot(p["xy"][0] - x, p["xy"][1] - y) < FIT_TOL]
            assert len(near) == 1, (comp["ref"], pad.GetNumber(), "pad off its hole", (round(x, 2), round(y, 2)))
            size_hole(pad, comp.get("hole", comp["min_drill"]), exact="hole" in comp)
            if "pad_size" in comp:  # the generator sets these pads' size itself (narrow for the mask web)
                w, h = comp["pad_size"]
                rot = round(fp.GetOrientationDegrees()) % 180
                pad.SetSize(pcbnew.VECTOR2I(mm(w), mm(h)) if rot == 0 else pcbnew.VECTOR2I(mm(h), mm(w)))
            if near[0]["net"]:
                pad.SetNet(nets[near[0]["net"]])
        placed.append((comp, fp))

    # Leads from outside the board: the jack's two wires.
    for owner, lp in SPEC["lead_pads"].items():
        pads = {str(i): {"xy": p["xy"]} for i, p in enumerate(lp["pads"].values(), start=1)}
        fp = custom_footprint(board, f"leads_{owner}", owner.upper(), pads, lp["drill"], lp["pad"], square="1")
        for pad, (name, p) in zip(sorted(fp.Pads(), key=lambda q: int(q.GetNumber())), lp["pads"].items()):
            pad.SetNet(nets[p["net"]])
            x, y = p["xy"]
            dx, dy = lp.get("label_at", {}).get(name, (-5.4, 0.0))  # by default left of the pad, inside the board edge
            text(board, lp["labels"][name], x + dx, y + dy)

    silkscreen(board, placed)
    check_edge(placed)
    write_rules()
    save(board)
    board.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetClearance(mm(CLEAR + ROUTE_EXTRA))  # routing only
    assert pcbnew.ExportSpecctraDSN(board, DSN), "Specctra export failed"
    print("place:", len(placed), "footprints,", len(SPEC["nets"]), "nets ->", os.path.relpath(DSN, FANCTL))


def silkscreen(board, placed) -> None:
    """Labels a builder needs: fan, probe and regulator pinouts, the DevKit's outline and orientation, title."""
    letters = {"GND": "G", "12V": "+", "TACH": "T", "PWM": "P", "DQ": "D", "3V3": "V"}
    for comp, fp in placed:
        if "facing" in comp:  # right-angle header: pin letters on the board side, its body reaching the edge
            s = -1 if comp["facing"] == "front" else 1
            ys = [p["xy"][1] for p in comp["pads"].values()]
            xs = sorted(p["xy"][0] for p in comp["pads"].values())
            for num, p in comp["pads"].items():
                text(board, letters[comp["pin_labels"][num]], p["xy"][0], ys[0] - s * 2.1)
            if s < 0:
                text(board, comp["ref"], (xs[0] + xs[-1]) / 2, ys[0] + 3.8, h=1.1)
            else:  # the pull-up sits in front of a probe header, so its name goes beside it
                text(board, comp["ref"], xs[0] - 5.2, ys[0], h=1.1)
            edge = 0.4 if s < 0 else BW - 0.4
            line(board, xs[0] - 1.27, edge, xs[-1] + 1.27, edge)
        if "pin_text" in comp:  # pin names beside a part whose body hides its pads
            for name, (x, y) in comp["pin_text"].items():
                text(board, name, x, y)
        if "silk_letters" in comp:  # pin names and "TAB UP" inside the body outline, read before it's fitted
            xs = {p["pin"]: p["xy"][0] for p in comp["pads"].values()}
            y_pin = next(iter(comp["pads"].values()))["xy"][1]
            y_body = y_pin + comp["body_shift"][1] - 3.7  # the plastic's near edge, toward the front
            for pin_name, letter in comp["silk_letters"].items():
                text(board, letter, xs[pin_name], y_body - 1.6)
            text(board, "TAB UP", sum(xs.values()) / 3, y_body - 4.6)
        if comp["part"] == "sullins-pptc221lfbn-rc":  # its library reference falls off the board's left edge
            fp.Reference().SetVisible(False)
            xs = [p["xy"][0] for p in comp["pads"].values()]
            text(board, comp["ref"], max(xs) + 3.2, next(iter(comp["pads"].values()))["xy"][1])
    # The DevKit: its two long edges and the USB end, OUTLINE_PAD outside it so they clear the sockets'
    # outlines. Its other end overhangs the board's left edge, so that side stays open.
    x0, y0, x1, y1 = SPEC["devkit"]["outline"]
    y0, x1, y1 = y0 - OUTLINE_PAD, x1 + OUTLINE_PAD, y1 + OUTLINE_PAD
    for a, b in (((0.6, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (0.6, y1))):
        line(board, *a, *b)
    text(board, "ESP32-S3-DevKitC-1  J1 this side, USB ->", (0.6 + x1) / 2, y0 + 6.5)
    text(board, "R1-R4 1k  R5-R8 R12 10k  R9-R11 4k7", (0.6 + x1) / 2, y0 + 9.5)
    text(board, f"fanctl {REVISION}  2 oz Cu  12V fan controller  2026-12", (0.6 + x1) / 2, y0 + 12.5)
    # Pinout legends, clear of the right-angle headers' bodies that sit over the board's edge rows.
    # The fan legend in two lines at the front-left corner, beside FAN1, clear of the transistors' labels.
    fan1 = min((c for c in SPEC["components"] if c.get("facing") == "front"), key=lambda c: min(p["xy"][0] for p in c["pads"].values()))
    x_left = min(p["xy"][0] for p in fan1["pads"].values()) - 1.27
    y_tail = next(iter(fan1["pads"].values()))["xy"][1]
    text(board, "G=GND +=12V", x_left / 2, y_tail + 6.6)
    text(board, "T=TACH P=PWM", x_left / 2, y_tail + 5.0)
    text(board, "PROBE: G=GND D=DQ V=3V3", 40.0, BW - 7.5)


def worst_path_ohm(board, oz: float, net: str, start_xy, goal_xys) -> float:
    """Resistance of one net's copper from a start pad to the farthest of its goal pads, along the tracks."""
    import heapq

    def key(v):
        x, y = back(v)
        return round(x, 2), round(y, 2)

    graph: dict = {}
    for t in board.GetTracks():
        if t.GetNetname() != net or t.GetClass() != "PCB_TRACK":
            continue
        a, b = key(t.GetStart()), key(t.GetEnd())
        r = COPPER_RHO * (pcbnew.ToMM(t.GetLength()) / 1000) / ((pcbnew.ToMM(t.GetWidth()) / 1000) * OZ_THICKNESS * oz)
        graph.setdefault(a, []).append((b, r))
        graph.setdefault(b, []).append((a, r))
    def snap(xy):  # a pad's grid point to the track end on it (a footprint may sit up to FIT_TOL off the grid)
        near = min(graph, key=lambda n: math.hypot(n[0] - xy[0], n[1] - xy[1]), default=None)
        return near if near and math.hypot(near[0] - xy[0], near[1] - xy[1]) <= FIT_TOL + 0.01 else tuple(round(v, 2) for v in xy)

    start = snap(start_xy)
    goals = [snap(g) for g in goal_xys]
    dist, heap = {start: 0.0}, [(0.0, start)]
    while heap:
        d, n = heapq.heappop(heap)
        if d > dist.get(n, 1e9):
            continue
        for m, r in graph.get(n, []):
            if d + r < dist.get(m, 1e9):
                dist[m] = d + r
                heapq.heappush(heap, (d + r, m))
    missing = [g for g in goals if g not in dist]
    assert not missing, ("no track path on", net, "from", start, "to", missing)
    return max(dist[g] for g in goals)


def seg_dist(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def widen_necks(board) -> int:
    """Widen every signal track the router necked below TRACK back to TRACK (see ROUTE_EXTRA)."""
    n = 0
    for t in board.GetTracks():
        if t.GetClass() == "PCB_TRACK" and t.GetNetname() not in SPEC["power_nets"] and t.GetWidth() < mm(TRACK) - 1:
            assert pcbnew.ToMM(t.GetWidth()) >= TRACK - 2 * ROUTE_EXTRA - 1e-6, (t.GetNetname(), "necked too far to widen")
            t.SetWidth(mm(TRACK))
            n += 1
    return n


def drop_dangling_vias(board) -> int:
    """Remove router vias that join copper on one layer only (Freerouting can leave one at a track's end)."""
    ends = {}
    for t in board.GetTracks():
        if t.GetClass() == "PCB_TRACK":
            for v in (t.GetStart(), t.GetEnd()):
                ends.setdefault((v.x, v.y), set()).add(t.GetLayer())
    pads = {(p.GetPosition().x, p.GetPosition().y) for p in board.GetPads()}
    dead = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() != "GND"
            and len(ends.get((t.GetPosition().x, t.GetPosition().y), set())) < 2
            and (t.GetPosition().x, t.GetPosition().y) not in pads]
    for t in dead:
        board.Remove(t)
    return len(dead)


def stitch_ground(board) -> list:
    """Ground vias on a STITCH_PITCH grid, midway between placement holes, wherever one clears every pad, track,
    hole keep-out and edge. They tie the two pours together; any that lands outside a pour is removed after the fill."""
    gnd, via_r = board.FindNet("GND"), VIA[0] / 2
    pads = [(back(p.GetPosition()), math.hypot(pcbnew.ToMM(p.GetSize(pcbnew.F_Cu).x), pcbnew.ToMM(p.GetSize(pcbnew.F_Cu).y)) / 2)
            for p in board.GetPads()]  # each pad as the circle round its corners
    holes = [tuple(h) for h in SPEC["board"]["mount_holes"]] + \
        [back(p.GetPosition()) for p in board.GetPads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH]
    tracks = [(back(t.GetStart()), back(t.GetEnd()), pcbnew.ToMM(t.GetWidth()), t.GetNetname())
              for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vias = [back(t.GetPosition()) for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    x0 = SPEC["components"][0]["pads"]["1"]["xy"][0] % 2.54 + 1.27
    y0 = SPEC["components"][0]["pads"]["1"]["xy"][1] % 2.54 + 1.27
    added, placed = [], []
    for i in range(int(BL / STITCH_PITCH) + 1):
        for j in range(int(BW / STITCH_PITCH) + 1):
            x, y = x0 + i * STITCH_PITCH, y0 + j * STITCH_PITCH
            if not (EDGE_CLEAR + via_r + 0.5 <= x <= BL - EDGE_CLEAR - via_r - 0.5
                    and EDGE_CLEAR + via_r + 0.5 <= y <= BW - EDGE_CLEAR - via_r - 0.5):
                continue
            if any(math.hypot(x - hx, y - hy) < SCREW_KEEPOUT + via_r + 0.2 for hx, hy in holes):
                continue
            if any(math.hypot(x - px, y - py) < r + via_r + POWER_CLEAR for (px, py), r in pads):
                continue
            if any(seg_dist(x, y, *a, *b) < w / 2 + via_r + (0 if net == "GND" else POWER_CLEAR) for a, b, w, net in tracks):
                continue
            if any(math.hypot(x - vx, y - vy) < VIA[0] + CLEAR for vx, vy in vias + added):
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pt(x, y))
            v.SetWidth(mm(VIA[0]))
            v.SetDrill(mm(VIA[1]))
            v.SetNet(gnd)
            board.Add(v)
            added.append((x, y))
            placed.append(v)
    return placed


def finish() -> None:
    board = pcbnew.LoadBoard(PCB)
    set_rules(board)
    assert pcbnew.ImportSpecctraSES(board, SES), "Specctra session import failed"
    dangling = drop_dangling_vias(board)
    necks = widen_necks(board)
    gnd = board.FindNet("GND")
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetLocalClearance(mm(POWER_CLEAR))
        z.SetMinThickness(mm(0.3))
        z.SetThermalReliefGap(mm(0.5))
        z.SetThermalReliefSpokeWidth(mm(0.6))
        poly = z.Outline()
        poly.NewOutline()
        for x, y in ((EDGE_CLEAR, EDGE_CLEAR), (BL - EDGE_CLEAR, EDGE_CLEAR), (BL - EDGE_CLEAR, BW - EDGE_CLEAR), (EDGE_CLEAR, BW - EDGE_CLEAR)):
            poly.Append(pt(x, y))
        board.Add(z)
    stitches = stitch_ground(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # Keep only the stitching vias that both pours reach; refill without the rest.
    pours = [z for z in board.Zones() if not z.GetIsRuleArea()]
    dead = []
    for t in stitches:
        if not all(any(z.GetLayer() == layer and z.HitTestFilledArea(layer, t.GetPosition()) for z in pours)
                   for layer in (pcbnew.F_Cu, pcbnew.B_Cu)):
            dead.append(t)
    for t in dead:
        board.Remove(t)
    if dead:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())

    # Power copper: wide enough for the current, and low enough in resistance for the heat budget.
    oz = SPEC["board"]["copper_oz"]
    need = ipc2221_width(SPEC["power_current_a"], oz)
    assert POWER_TRACK >= need, ("power tracks too narrow for the current", POWER_TRACK, round(need, 2))
    widths, r12, lengths = {}, 0.0, {}
    for t in board.GetTracks():
        if t.GetClass() != "PCB_TRACK":
            continue
        net = t.GetNetname()
        w = pcbnew.ToMM(t.GetWidth())
        widths.setdefault(net, []).append(w)
        length = pcbnew.ToMM(t.GetLength())
        lengths[net] = lengths.get(net, 0.0) + length
        if net.startswith("+12V"):
            r12 += COPPER_RHO * (length / 1000) / ((w / 1000) * OZ_THICKNESS * oz)
    for net in SPEC["power_nets"]:  # the router may neck a track down at a pad, never below what the current needs
        assert min(widths.get(net, [POWER_TRACK])) >= need, (net, "power track narrower than IPC-2221 needs", min(widths[net]), round(need, 2))
    # The supply's path in order: jack to fuse, fuse to MOSFET, MOSFET to the farthest fan header.
    segments = {seg["net"]: worst_path_ohm(board, oz, seg["net"], seg["from"], seg["to"]) for seg in SPEC["power_chain"]}
    worst = sum(segments.values())
    loop = 2 * worst  # ground returns through its tracks and two pours, taken as no better than the +12 V path
    assert loop <= SPEC["pcb_loop_ohm_max"], ("power copper resistance over the heat budget's allowance", round(loop, 4))
    save(board)
    vias = sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA")
    report = {
        "board_mm": [BL, BW], "layers": 2, "copper_oz": oz,
        "rules": {"track": TRACK, "clearance": CLEAR, "via": VIA, "power_track": POWER_TRACK, "power_clearance": POWER_CLEAR,
                  "edge_clearance": EDGE_CLEAR, "screw_keepout_radius": SCREW_KEEPOUT},
        "power": {"current_a": SPEC["power_current_a"], "ipc2221_min_width_mm": round(need, 2),
                  "narrowest_mm": {net: round(min(widths.get(net, [0])), 2) for net in SPEC["power_nets"]},
                  "plus12v_all_tracks_ohm": round(r12, 4), "plus12v_worst_path_ohm": round(worst, 4),
                  "plus12v_path_by_net_ohm": {k: round(v, 4) for k, v in segments.items()},
                  "loop_ohm_estimate": round(loop, 4), "loop_ohm_allowed": SPEC["pcb_loop_ohm_max"]},
        "tracks_mm": {k: round(v, 1) for k, v in sorted(lengths.items())},
        "vias": vias,
        "ground_stitching_vias": len(stitches) - len(dead),
        "dangling_router_vias_removed": dangling,
        "necked_signal_tracks_widened": necks,
    }
    with open(REPORT, "w") as f:
        json.dump(report, f, indent=1)
        f.write("\n")
    print("finish: routed,", vias, "vias, +12 V loop", round(loop * 1000, 1), "mOhm")


if __name__ == "__main__":
    {"place": place, "finish": finish}[sys.argv[1]]()
