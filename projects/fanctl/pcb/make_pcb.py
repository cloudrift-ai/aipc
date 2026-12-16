"""Build, route and check the fan controller PCB in KiCad from the generator's placement and netlist.

Run through `hwkit pcb` (pcb/build.sh), which calls this inside the KiCad Flatpak (it needs KiCad's pcbnew):

  python3 make_pcb.py place    reads ../models/pcb-input.json (written by cad/board.py), places
                               KiCad footprints so every pad lands on its pin's hole, assigns each
                               pad the net of that pin, and writes fanctl.kicad_pcb and build/fanctl.dsn
  (host) freerouting-cli       routes build/fanctl.dsn into build/fanctl.ses
  python3 make_pcb.py finish   imports the routes, pours ground on both layers, checks the power
                               copper and writes pcb-report.json

Board coordinates are the generator's: mm from the front-left corner, X right, Y toward the back.
KiCad's Y points the other way, so pt() flips it. The building blocks shared with the other builds' boards (rules,
footprints, keep-outs, pours, router aids) are in hwkit/pcb/kicad.py.
"""

from __future__ import annotations

import json
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
FANCTL = os.path.dirname(HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(FANCTL)))  # the repo root, for the shared hwkit.pcb helpers
from hwkit.pcb import ipc  # noqa: E402
from hwkit.pcb.kicad import Kit, Rules, mm, seg_dist, stackup  # noqa: E402

with open(os.path.join(FANCTL, "models", "pcb-input.json")) as f:
    SPEC = json.load(f)
PCB = os.path.join(HERE, "fanctl.kicad_pcb")
BUILD = os.path.join(HERE, "build")
DSN, SES = os.path.join(BUILD, "fanctl.dsn"), os.path.join(BUILD, "fanctl.ses")
REPORT = os.path.join(HERE, "pcb-report.json")
FPLIB = os.environ.get("KICAD_FOOTPRINTS", "/app/extensions/Library/Footprints/footprints")

BL, BW = SPEC["board"]["length"], SPEC["board"]["width"]
# The house rules (docs/pcb.md) are hwkit.pcb.kicad.Rules' defaults: 0.3 mm signal tracks, 0.25 mm gaps, 1.0 mm vias
# with a 0.4 mm drill (0.3 mm ring), a 1.75 mm power class with 0.3 mm clearance, 0.5 mm copper to the edge, and
# footprints may sit 0.1 mm off the 2.54 mm grid (C1: 5.00 vs 5.08).
RULES = Rules()
KIT = Kit(BL, BW, RULES)
pt, back = KIT.pt, KIT.back
TRACK, CLEAR, VIA, ROUTE_EXTRA = RULES.track, RULES.clear, RULES.via, RULES.route_extra
POWER_TRACK, POWER_CLEAR, POWER_VIA = RULES.power_track, RULES.power_clear, RULES.power_via
EDGE_CLEAR, SCREW_KEEPOUT, RELIEF_GAP = RULES.edge_clear, RULES.screw_keepout, RULES.relief_gap
FIT_TOL = RULES.fit_tol
OUTLINE_PAD = 0.5  # module outlines drawn this far outside the module
STITCH_PITCH = 7.62  # ground stitching vias tried on this grid, between the placement holes
REVISION = "v1"
DRU = os.path.join(HERE, "fanctl.kicad_dru")
COPPER_T = 70.0  # C: the box's hottest inside air (cad/board.py's heat table, about 56 C) plus the tracks' own rise
TEMP_RISE = 10.0  # C allowed on the power tracks
CLASSES = {"Power": (POWER_TRACK, POWER_CLEAR, POWER_VIA, SPEC["power_nets"])}
text, line, rect = KIT.text, KIT.line, KIT.rect


def set_rules(board: pcbnew.BOARD) -> None:
    KIT.set_rules(board, CLASSES)


def save(board: pcbnew.BOARD) -> None:
    # KiCad's Gerber job file doesn't carry the copper weight, so the silkscreen title says it as well, and the order
    # form must match.
    KIT.save(board, PCB, "fanctl: 12 V fan controller", REVISION, stackup(SPEC["board"]["copper_oz"]),
             {"Power": SPEC["power_nets"]})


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
        fp = KIT.lib_footprint(FPLIB, "MountingHole:MountingHole_3.2mm_M3")
        fp.SetPosition(pt(x, y))
        fp.SetReference(f"H{i}")
        fp.Reference().SetVisible(False)
        board.Add(fp)
        KIT.keepout_circle(board, x, y, SCREW_KEEPOUT)
    # No copper under the DevKit's antenna, which points into the board (cad/board.py, ANTENNA_KEEPOUT).
    KIT.keepout_rect(board, *SPEC["devkit"]["antenna_keepout"], "antenna")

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
            fp = KIT.custom_footprint(board, "fanctl", name, comp["ref"], pads, drill, drill + 2 * RULES.ring_min, square="1", body=body)
        else:
            fp = KIT.lib_footprint(FPLIB, comp["footprint"])
            fp.SetReference(comp["ref"])
            fp.Value().SetVisible(False)
            board.Add(fp)
            targets = {n: tuple(p["xy"]) for n, p in pads.items()}
            if not KIT.fit(fp, targets) and comp["symmetric"]:
                order = sorted(targets, key=int)
                targets = dict(zip(order, [targets[n] for n in reversed(order)]))
                assert KIT.fit(fp, targets), (comp["ref"], "no rotation fits")
            elif not KIT.fit(fp, targets):
                raise AssertionError((comp["ref"], comp["footprint"], "no rotation puts the pads on their holes"))
        if "silk_max_x" in comp:  # a part hanging past the board's right edge: clip its silkscreen at the edge
            KIT.clip_silk(fp, comp["silk_max_x"])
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
                    KIT.keepout_circle(board, *back(pad.GetPosition()), SCREW_KEEPOUT)  # room for an M3 nut and washer
                continue
            x, y = back(pad.GetPosition())
            near = [p for p in pads.values() if math.hypot(p["xy"][0] - x, p["xy"][1] - y) < FIT_TOL]
            assert len(near) == 1, (comp["ref"], pad.GetNumber(), "pad off its hole", (round(x, 2), round(y, 2)))
            KIT.size_hole(pad, comp.get("hole", comp["min_drill"]), exact="hole" in comp)
            if "pad_size" in comp:  # the generator sets these pads' size itself (narrow for the mask web)
                w, h = comp["pad_size"]
                rot = round(fp.GetOrientationDegrees()) % 180
                pad.SetSize(pcbnew.VECTOR2I(mm(w), mm(h)) if rot == 0 else pcbnew.VECTOR2I(mm(h), mm(w)))
            if near[0]["net"]:
                pad.SetNet(nets[near[0]["net"]])
        if "pad_size" in comp:  # pads enlarged past KiCad's courtyard: grow the courtyard over them
            KIT.cover_pads_with_courtyard(fp)
        placed.append((comp, fp))

    # Leads from outside the board, if any (none since the jack moved onto the board).
    for owner, lp in SPEC["lead_pads"].items():
        pads = {str(i): {"xy": p["xy"]} for i, p in enumerate(lp["pads"].values(), start=1)}
        fp = KIT.custom_footprint(board, "fanctl", f"leads_{owner}", owner.upper(), pads, lp["drill"], lp["pad"], square="1")
        for pad, (name, p) in zip(sorted(fp.Pads(), key=lambda q: int(q.GetNumber())), lp["pads"].items()):
            pad.SetNet(nets[p["net"]])
            x, y = p["xy"]
            dx, dy = lp.get("label_at", {}).get(name, (-5.4, 0.0))  # by default left of the pad, inside the board edge
            text(board, lp["labels"][name], x + dx, y + dy)

    silkscreen(board, placed)
    KIT.check_edge(placed)
    KIT.write_rules(DRU, SPEC["components"])
    save(board)
    # Ground is the two pours, joined to every ground pad by thermal spokes (docs/pcb.md, Thermal relief), not
    # routed: a wide ground track into a pad would bridge its relief. The router sees the ground pads as obstacles
    # with no net; the saved board keeps their net, and finish() restores it after the import.
    lanes = KIT.spoke_corridors(board, SPEC["pour_net"])
    for pad in board.GetPads():
        if pad.GetNetname() == SPEC["pour_net"]:
            pad.SetNetCode(0)
    board.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetClearance(mm(CLEAR + ROUTE_EXTRA))  # routing only
    assert pcbnew.ExportSpecctraDSN(board, DSN), "Specctra export failed"
    print("place:", len(placed), "footprints,", len(SPEC["nets"]), "nets,", lanes, "spoke lanes ->", os.path.relpath(DSN, FANCTL))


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
        if comp["part"].startswith("sullins-pptc"):  # the DevKit sockets: their library reference falls off the board's left edge
            fp.Reference().SetVisible(False)
            xs = [p["xy"][0] for p in comp["pads"].values()]
            text(board, comp["ref"], max(xs) + 3.2, next(iter(comp["pads"].values()))["xy"][1])
    # The DevKit: its two long edges and the antenna end, OUTLINE_PAD outside it so they clear the sockets'
    # outlines. Its USB end overhangs the board's left edge, so that side stays open. J1 is the back row.
    x0, y0, x1, y1 = SPEC["devkit"]["outline"]
    y0, x1, y1 = y0 - OUTLINE_PAD, x1 + OUTLINE_PAD, y1 + OUTLINE_PAD
    for a, b in (((0.6, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (0.6, y1))):
        line(board, *a, *b)
    assert SPEC["devkit"]["usb_end"] == "left" and SPEC["devkit"]["j1_side"] == "back", "DevKit legend drawn for another orientation"
    text(board, f"{SPEC['devkit']['label']}  J1 this side, USB <-", (0.6 + x1) / 2, y1 - 6.5)
    text(board, "R1-R4 1k  R5-R8 10k  R9-R11 4k7", (0.6 + x1) / 2, y1 - 9.5)
    text(board, f"fanctl {REVISION}  {SPEC['board']['copper_oz']:g} oz Cu  12V fan controller  2026-12", (0.6 + x1) / 2, y1 - 12.5)
    ax0, ay0, ax1, ay1 = SPEC["devkit"]["antenna_keepout"]
    text(board, "ANTENNA", (ax0 + ax1) / 2, (ay0 + ay1) / 2 + 1.5)
    text(board, "NO COPPER", (ax0 + ax1) / 2, (ay0 + ay1) / 2 - 1.5)
    # Pinout legends, clear of the right-angle headers' bodies that sit over the board's edge rows.
    # The fan legend in two lines at the front-left corner, beside FAN1, clear of the transistors' labels.
    fan1 = min((c for c in SPEC["components"] if c.get("facing") == "front"), key=lambda c: min(p["xy"][0] for p in c["pads"].values()))
    x_left = min(p["xy"][0] for p in fan1["pads"].values()) - 1.27
    y_tail = next(iter(fan1["pads"].values()))["xy"][1]
    text(board, "G=GND +=12V", x_left / 2, y_tail + 6.6)
    text(board, "T=TACH P=PWM", x_left / 2, y_tail + 5.0)
    text(board, "PROBE: G=GND D=DQ V=3V3", 40.0, BW - 7.5)


def stitch_ground(board, pitch: float = STITCH_PITCH, inside=None) -> list:
    """Ground vias on a grid of the given pitch, midway between placement holes, wherever one clears every pad,
    track, hole keep-out and edge (and lies where `inside` says, if given). They tie the two pours together; any
    that lands outside a pour is removed after the fill."""
    gnd, via_r = board.FindNet("GND"), VIA[0] / 2
    pads = [(back(p.GetPosition()), math.hypot(pcbnew.ToMM(p.GetSize(pcbnew.F_Cu).x), pcbnew.ToMM(p.GetSize(pcbnew.F_Cu).y)) / 2)
            for p in board.GetPads()]  # each pad as the circle round its corners
    holes = [tuple(h) for h in SPEC["board"]["mount_holes"]] + \
        [back(p.GetPosition()) for p in board.GetPads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH]
    tracks = [(back(t.GetStart()), back(t.GetEnd()), pcbnew.ToMM(t.GetWidth()), t.GetNetname())
              for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vias = [back(t.GetPosition()) for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    silk = KIT.silk_text_boxes(board)  # a via in a label breaks it up
    x0 = SPEC["components"][0]["pads"]["1"]["xy"][0] % 2.54 + 1.27
    y0 = SPEC["components"][0]["pads"]["1"]["xy"][1] % 2.54 + 1.27
    added, placed = [], []
    for i in range(int(BL / pitch) + 1):
        for j in range(int(BW / pitch) + 1):
            x, y = x0 + i * pitch, y0 + j * pitch
            if inside is not None and not inside(x, y):
                continue
            if not (EDGE_CLEAR + via_r + 0.5 <= x <= BL - EDGE_CLEAR - via_r - 0.5
                    and EDGE_CLEAR + via_r + 0.5 <= y <= BW - EDGE_CLEAR - via_r - 0.5):
                continue
            if any(math.hypot(x - hx, y - hy) < SCREW_KEEPOUT + via_r + 0.2 for hx, hy in holes):
                continue
            ax0, ay0, ax1, ay1 = SPEC["devkit"]["antenna_keepout"]
            if ax0 - via_r - 0.2 < x < ax1 + via_r + 0.2 and ay0 - via_r - 0.2 < y < ay1 + via_r + 0.2:
                continue
            m = via_r + 0.1
            if any(sx0 - m < x < sx1 + m and sy0 - m < y < sy1 + m for sx0, sy0, sx1, sy1 in silk):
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
    # The ground pads went to the router with no net: give them theirs back, from the generator's input.
    pour_net = board.FindNet(SPEC["pour_net"])
    gnd_pads = {(c["ref"], num) for c in SPEC["components"] for num, p in c["pads"].items() if p["net"] == SPEC["pour_net"]}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if (fp.GetReference(), pad.GetNumber()) in gnd_pads:
                pad.SetNet(pour_net)
    assert not [t for t in board.GetTracks() if t.GetNetname() == SPEC["pour_net"] and t.GetClass() == "PCB_TRACK"], \
        "the router routed ground"
    for z in [z for z in board.Zones() if z.GetIsRuleArea() and z.GetZoneName() == "spoke lane"]:
        board.Remove(z)  # the router's lanes; the pours' spokes now use them
    dangling = KIT.drop_dangling_vias(board)
    necks = KIT.widen_necks(board, SPEC["power_nets"])
    edge = ((EDGE_CLEAR, EDGE_CLEAR), (BL - EDGE_CLEAR, EDGE_CLEAR), (BL - EDGE_CLEAR, BW - EDGE_CLEAR), (EDGE_CLEAR, BW - EDGE_CLEAR))
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):  # thermal spokes on every pad; a piece touching no ground goes
        KIT.pour(board, "GND", layer, edge, clearance=POWER_CLEAR)
    stitches = stitch_ground(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # Keep only the stitching vias that both pours reach; refill without the rest.
    if KIT.drop_unreached(board, stitches, (pcbnew.F_Cu, pcbnew.B_Cu)):
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # No piece of pour may hang on a single tie (docs/pcb.md, Ground): stitch a weak piece more finely, and drop
    # what still has only one tie by letting the filler remove it as an island.
    for _ in range(2):
        weak = [p for p in KIT.pour_pieces(board, SPEC["pour_net"]) if p["ties"] < 2]
        if not weak:
            break
        extra = stitch_ground(board, STITCH_PITCH / 3, inside=lambda x, y: any(p["outline"].PointInside(pt(x, y)) for p in weak))
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        if KIT.drop_unreached(board, extra, (pcbnew.F_Cu, pcbnew.B_Cu)):
            pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # A piece that still hangs on one pad's spokes carries nothing but that pad's joint: mask it out of the fill.
    scraps = [p for p in KIT.pour_pieces(board, SPEC["pour_net"]) if p["ties"] < 2]
    KIT.mask_scraps(board, scraps)
    if scraps:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pieces = KIT.pour_pieces(board, SPEC["pour_net"])
    weak = [(p["layer"], [round(v, 1) for v in p["at"]], round(p["area_mm2"], 1), p["ties"]) for p in pieces if p["ties"] < 2]
    assert not weak, ("ground pour pieces held by fewer than two ties", weak)

    # Power copper: wide enough for the current, and low enough in resistance for the heat budget.
    oz = SPEC["board"]["copper_oz"]
    need = ipc.ipc2152_width(SPEC["power_current_a"], oz, TEMP_RISE)  # IPC-2152 sizes the copper; IPC-2221 is the cross-check
    need_2221 = ipc.ipc2221_width(SPEC["power_current_a"], oz, TEMP_RISE)
    assert POWER_TRACK >= max(need, need_2221), ("power tracks too narrow for the current", POWER_TRACK, round(need, 2), round(need_2221, 2))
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
            r12 += ipc.rho(COPPER_T) * (length / 1000) / ((w / 1000) * ipc.OZ_M * oz)
    for net in SPEC["power_nets"]:  # the router may neck a track down at a pad, never below what the current needs
        assert min(widths.get(net, [POWER_TRACK])) >= need, (net, "power track narrower than IPC-2221 needs", min(widths[net]), round(need, 2))
    # The supply's path in order: jack to D2, D2 to the farthest fan header.
    segments = {seg["net"]: KIT.worst_path_ohm(board, oz, COPPER_T, seg["net"], seg["from"], seg["to"]) for seg in SPEC["power_chain"]}
    worst = sum(segments.values())
    loop = 2 * worst  # ground returns through the two pours, taken as no better than the +12 V path
    assert loop <= SPEC["pcb_loop_ohm_max"], ("power copper resistance over the heat budget's allowance", round(loop, 4))
    save(board)
    vias = sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA")
    report = {
        "board_mm": [BL, BW], "layers": 2, "copper_oz": oz,
        "rules": {"track": TRACK, "clearance": CLEAR, "via": VIA, "power_track": POWER_TRACK, "power_clearance": POWER_CLEAR,
                  "edge_clearance": EDGE_CLEAR, "screw_keepout_radius": SCREW_KEEPOUT},
        "power": {"current_a": SPEC["power_current_a"], "ipc2152_min_width_mm": round(need, 2), "ipc2221_min_width_mm": round(need_2221, 2),
                  "narrowest_mm": {net: round(min(widths.get(net, [0])), 2) for net in SPEC["power_nets"]},
                  "plus12v_all_tracks_ohm": round(r12, 4), "plus12v_worst_path_ohm": round(worst, 4),
                  "plus12v_path_by_net_ohm": {k: round(v, 4) for k, v in segments.items()},
                  "loop_ohm_estimate": round(loop, 4), "loop_ohm_allowed": SPEC["pcb_loop_ohm_max"]},
        "tracks_mm": {k: round(v, 1) for k, v in sorted(lengths.items())},
        "vias": vias,
        "ground_stitching_vias": sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == SPEC["pour_net"]),
        "ground": "pours on both layers only, thermal spokes on every ground pad",
        "ground_pour_pieces": len(pieces), "ground_pour_min_ties": min(p["ties"] for p in pieces),
        "ground_scraps_masked": [[p["layer"], [round(v, 1) for v in p["at"]], round(p["area_mm2"], 1)] for p in scraps],
        "dangling_router_vias_removed": dangling,
        "necked_tracks_widened": necks,
    }
    with open(REPORT, "w") as f:
        json.dump(report, f, indent=1)
        f.write("\n")
    print("finish: routed,", vias, "vias, +12 V loop", round(loop * 1000, 1), "mOhm")


if __name__ == "__main__":
    {"place": place, "finish": finish}[sys.argv[1]]()
