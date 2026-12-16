"""Build a board in KiCad from a generator's placement and netlist JSON, route it and finish it.

The generic path for boards whose generator places every footprint itself (the GPU power cycler's boards): the
input JSON (written by the build's generator) lists each component with its footprint, position, rotation, side and
the net on each pad, the copper pours, keep-outs, fixed vias and tracks, silkscreen text and the power paths to
check. A build's ``pcb/<board>/make_pcb.py`` calls ``place`` and ``finish`` with its paths and any board-specific
hooks. Runs inside KiCad 10's Python (``pcbnew``).

Routing: Freerouting routes the signal nets only. Before the DSN is written, every pad on a power or pour net loses
its net (the router sees it as an obstacle), each copper pour becomes a no-track keep-out (the router keeps its
tracks out of the power copper) and every inner layer is closed to tracks. The saved board keeps the real nets and
pours; ``finish`` imports the routes into it and fills the pours.
"""

from __future__ import annotations

import json
import math
import os

import pcbnew

from .kicad import Kit, Rules, mm, stackup

LAYER = {"F.Cu": pcbnew.F_Cu, "In1.Cu": pcbnew.In1_Cu, "In2.Cu": pcbnew.In2_Cu, "B.Cu": pcbnew.B_Cu}
SHAPES = {
    "circle": pcbnew.PAD_SHAPE_CIRCLE,
    "rect": pcbnew.PAD_SHAPE_RECT,
    "oval": pcbnew.PAD_SHAPE_OVAL,
    "roundrect": pcbnew.PAD_SHAPE_ROUNDRECT,
}


def load_spec(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def rules_from(spec: dict) -> Rules:
    r = Rules()
    for k, v in spec.get("rules", {}).items():
        if k == "min_rules":
            r.min_rules.update(v)
        else:
            setattr(r, k, tuple(v) if isinstance(v, list) else v)
    return r


def kit_from(spec: dict) -> Kit:
    b = spec["board"]
    return Kit(b["length"], b["width"], rules_from(spec), layers=b["layers"])


def _custom(kit: Kit, board, comp: dict) -> pcbnew.FOOTPRINT:
    """A footprint from the generator's pad list (positions relative to the footprint origin, Y up)."""
    c = comp["custom"]
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID(c.get("lib", "gpucycler"), c["name"]))
    fp.SetValue(comp.get("value") or c["name"])
    ref = fp.Reference()
    ref.SetTextSize(pcbnew.VECTOR2I(mm(kit.rules.silk_h), mm(kit.rules.silk_h)))
    ref.SetTextThickness(mm(kit.rules.silk_text_w))
    ref.SetLayer(pcbnew.F_SilkS)
    ref.SetVisible(False)  # custom footprints: the generator labels them in "silk"
    for p in c["pads"]:
        pad = pcbnew.PAD(fp)
        kind = p.get("type", "thru_hole")
        if kind == "smd":
            pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            pad.SetLayerSet(pad.SMDMask())
        elif kind == "np_thru_hole":
            pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
            pad.SetLayerSet(pad.UnplatedHoleMask())
        else:
            pad.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            pad.SetLayerSet(pcbnew.PAD.PTHMask())
        w, h = p["size"]
        if p.get("shape") == "custom":
            # One pad of any outline: a rectangular anchor ("size") plus rectangles ("extra", relative to the pad,
            # Y up) merged into it, so an L-shaped lead is one pin to the router, not two overlapping pads.
            pad.SetShape(pcbnew.PAD_SHAPE_CUSTOM)
            pad.SetAnchorPadShape(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.PAD_SHAPE_RECT)
            pad.SetSize(pcbnew.VECTOR2I(mm(w), mm(h)))
            for x0, y0, x1, y1 in p["extra"]:
                pts = pcbnew.VECTOR_VECTOR2I()
                for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                    pts.append(pcbnew.VECTOR2I(mm(x), mm(-y)))
                pad.AddPrimitivePoly(pcbnew.PADSTACK.ALL_LAYERS, pts, 0, True)
        else:
            pad.SetShape(SHAPES[p.get("shape", "circle")])
            if p.get("shape") == "roundrect":
                pad.SetRoundRectRadiusRatio(p.get("rratio", 0.25))
            pad.SetSize(pcbnew.VECTOR2I(mm(w), mm(h)))
        if "drill" in p:
            d = p["drill"]
            if isinstance(d, list):
                pad.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_OBLONG)
                pad.SetDrillSize(pcbnew.VECTOR2I(mm(d[0]), mm(d[1])))
            else:
                pad.SetDrillSize(pcbnew.VECTOR2I(mm(d), mm(d)))
        pad.SetNumber(p.get("num", ""))
        if p.get("zone_connect") == "full":
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        if p.get("paste") is False:
            ls = pad.GetLayerSet()
            ls.RemoveLayer(pcbnew.F_Paste)
            pad.SetLayerSet(ls)
        fp.Add(pad)
        pad.SetFPRelativePosition(pcbnew.VECTOR2I(mm(p["at"][0]), mm(-p["at"][1])))
        if p.get("rot"):
            pad.SetFPRelativeOrientation(pcbnew.EDA_ANGLE(p["rot"], pcbnew.DEGREES_T))
    x0, y0, x1, y1 = c["courtyard"]
    for layer, box, width in (
        (pcbnew.F_CrtYd, (x0, y0, x1, y1), 0.05),
        *[(pcbnew.F_SilkS, b, kit.rules.silk_w) for b in c.get("silk_boxes", [])],
        *[(pcbnew.F_Fab, b, 0.1) for b in c.get("fab_boxes", [])],
    ):
        s = pcbnew.PCB_SHAPE(fp)
        s.SetShape(pcbnew.SHAPE_T_RECT)
        s.SetStart(pcbnew.VECTOR2I(mm(box[0]), mm(-box[3])))
        s.SetEnd(pcbnew.VECTOR2I(mm(box[2]), mm(-box[1])))
        s.SetLayer(layer)
        s.SetWidth(mm(width))
        fp.Add(s)
    for seg in c.get("silk_lines", []):
        s = pcbnew.PCB_SHAPE(fp)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pcbnew.VECTOR2I(mm(seg[0]), mm(-seg[1])))
        s.SetEnd(pcbnew.VECTOR2I(mm(seg[2]), mm(-seg[3])))
        s.SetLayer(pcbnew.F_SilkS)
        s.SetWidth(mm(kit.rules.silk_w))
        fp.Add(s)
    return fp


def _set_dnp(fp: pcbnew.FOOTPRINT) -> None:
    if hasattr(fp, "SetDNP"):
        fp.SetDNP(True)
    attrs = fp.GetAttributes()
    for flag in ("FP_EXCLUDE_FROM_POS_FILES", "FP_EXCLUDE_FROM_BOM", "FP_DNP"):
        if hasattr(pcbnew, flag):
            attrs |= getattr(pcbnew, flag)
    fp.SetAttributes(attrs)


def place(
    spec_path: str, pcb_path: str, dsn_path: str, dru_path: str, fplib: str, *, title: str, revision: str, silkscreen=None
) -> pcbnew.BOARD:
    """Build the board from the spec, save it with its rules, and export the routing DSN."""
    spec = load_spec(spec_path)
    kit = kit_from(spec)
    r = kit.rules
    b = spec["board"]
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(b["layers"])
    classes = {name: (c["track"], c["clearance"], tuple(c["via"]), c["nets"]) for name, c in spec.get("netclasses", {}).items()}
    kit.set_rules(board, classes)
    nets = {}
    for name in spec["nets"]:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        nets[name] = ni
    outline = b.get("outline") or [(0, 0), (b["length"], 0), (b["length"], b["width"]), (0, b["width"])]
    for a, c in zip(outline, outline[1:] + outline[:1], strict=True):
        kit.line(board, *a, *c, layer=pcbnew.Edge_Cuts, width=0.1)
    for i, (x, y) in enumerate(b["mount_holes"], start=1):
        fp = kit.lib_footprint(fplib, b.get("mount_footprint", "MountingHole:MountingHole_3.2mm_M3"))
        fp.SetPosition(kit.pt(x, y))
        fp.SetReference(f"H{i}")
        fp.Reference().SetVisible(False)
        board.Add(fp)
        kit.keepout_circle(board, x, y, b.get("mount_keepout", r.screw_keepout))
    placed = []
    for comp in spec["components"]:
        fp = _custom(kit, board, comp) if comp["footprint"].startswith("custom:") else kit.lib_footprint(fplib, comp["footprint"])
        fp.SetReference(comp["ref"])
        fp.Value().SetVisible(False)
        board.Add(fp)
        fp.SetPosition(kit.pt(*comp["xy"]))
        fp.SetOrientationDegrees(comp.get("rot", 0.0))
        if comp.get("side") == "bottom":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM if hasattr(pcbnew, "FLIP_DIRECTION_TOP_BOTTOM") else False)
        if comp.get("ref_at"):
            fp.Reference().SetPosition(kit.pt(*comp["ref_at"]))
            fp.Reference().SetTextAngleDegrees(comp.get("ref_rot", 0.0))
        if comp.get("ref_hidden"):
            fp.Reference().SetVisible(False)
        if comp.get("dnp"):
            _set_dnp(fp)
        if comp.get("min_drill") or comp.get("hole"):  # holes from the lead size, or the maker's recommendation exactly
            for pad in fp.Pads():
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and pad.GetDrillShape() == pcbnew.PAD_DRILL_SHAPE_CIRCLE:
                    kit.size_hole(pad, comp.get("hole") or comp["min_drill"], exact=bool(comp.get("hole")))
        pads = comp["pads"]
        seen = set()
        for pad in fp.Pads():
            num = pad.GetNumber()
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH or num == "":
                continue
            assert num in pads, (comp["ref"], comp["footprint"], "pad", num, "has no entry in the generator's pad map")
            net = pads[num]["net"]
            if net:
                pad.SetNet(nets[net])
            if comp.get("solid_pads") and num in comp["solid_pads"]:  # a high-current lead: no thermal relief
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
            if comp.get("spoke_width"):  # a signal part on a power pour: spokes sized for its pad, not the pour's
                pad.SetLocalThermalSpokeWidthOverride(mm(comp["spoke_width"]))
            seen.add(num)
        missing = set(pads) - seen
        assert not missing, (comp["ref"], "pads in the generator's map but not on the footprint", sorted(missing))
        for num, (ex, ey) in comp.get("expect_pads", {}).items():  # where the generator's copper expects each pad
            hits = [kit.back(p.GetPosition()) for p in fp.Pads() if p.GetNumber() == num]
            assert any(math.hypot(x - ex, y - ey) < 0.05 for x, y in hits), (
                comp["ref"],
                num,
                "pad not where the generator put it",
                hits,
                (ex, ey),
            )
        placed.append((comp, fp))
    for zi, z in enumerate(spec["zones"]):
        for layer in z["layers"]:
            zone = kit.pour(
                board,
                z["net"],
                LAYER[layer],
                z["outline"],
                clearance=z["clearance"],
                priority=z["priority"] * 1000 + zi,  # unique: same-net rectangles must not count as intersecting zones
                solid=z["solid"],
                name=z.get("name") or None,
                min_thickness=z.get("min_thickness", 0.3),
            )
            if z["solid"] is not True:
                zone.SetThermalReliefSpokeWidth(mm(z.get("spoke", r.spoke_w)))
                zone.SetThermalReliefGap(mm(z.get("relief_gap", r.relief_gap)))
    for k in spec["keepouts"]:
        layers = pcbnew.LSET()
        for name in k["layers"]:
            layers.AddLayer(LAYER[name])
        kit._rule_area(
            board,
            k.get("name"),
            k["outline"],
            tracks=k.get("tracks", True),
            vias=k.get("vias", True),
            fills=k.get("fills", True),
            layers=layers,
        )
    clash = []
    for v in spec["vias"]:
        vx, vy = v["xy"]
        for p in board.GetPads():
            if p.GetNetname() == v["net"] or not p.IsOnCopperLayer():  # paste-only apertures carry no copper
                continue
            px, py = kit.back(p.GetPosition())
            sz = p.GetSize(pcbnew.F_Cu)
            if math.hypot(vx - px, vy - py) < v["via"][0] / 2 + math.hypot(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y)) / 2 + r.clear:
                clash.append((v["net"], v["xy"], p.GetParentFootprint().GetReference(), p.GetNumber()))
        kit.add_via(board, *v["xy"], v["net"], tuple(v["via"]))
    assert not clash, ("fixed vias on another net's pad", clash[:10])
    for t in spec["tracks"]:
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(kit.pt(*t["from"]))
        tr.SetEnd(kit.pt(*t["to"]))
        tr.SetWidth(mm(t["width"]))
        tr.SetLayer(LAYER[t["layer"]])
        tr.SetNet(nets[t["net"]])
        board.Add(tr)
    fanned = fanout(kit, board, spec, nets) if spec.get("fanout") else 0
    for t in spec.get("silk", []):
        kit.text(
            board,
            t["text"],
            *t["xy"],
            layer=pcbnew.B_SilkS if t.get("side") == "bottom" else pcbnew.F_SilkS,
            h=t.get("h"),
            angle=t.get("rot", 0.0),
        )
    for ln in spec.get("silk_lines", []):
        kit.line(board, *ln)
    if silkscreen:
        silkscreen(kit, board, placed, spec)
    kit.write_rules(dru_path, spec["components"], spec.get("dru_extra", ""))
    oz = b["copper_oz"]
    kit.save(
        board,
        pcb_path,
        title,
        revision,
        stackup(oz["F.Cu"], b["layers"], oz.get("In1.Cu"), b.get("thickness", 1.6)),
        {name: c["nets"] for name, c in spec.get("netclasses", {}).items()},
    )
    _export_dsn(kit, board, spec, dsn_path)
    kit.check_edge(placed)  # after saving, so a failing board can still be looked at
    print(
        f"place: {len(placed)} footprints, {len(spec['nets'])} nets, {len(spec['zones'])} pours"
        + (f", {fanned} fan-out vias" if fanned else "")
        + f" -> {os.path.basename(dsn_path)}"
    )
    return board


def _snapshot(t) -> tuple:
    """A track or via as plain values (internal units), to put back after the session import replaces the tracks."""
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition()
        return ("via", t.GetNetname(), p.x, p.y, t.GetWidth(pcbnew.F_Cu), t.GetDrill())
    a, b = t.GetStart(), t.GetEnd()
    return ("track", t.GetNetname(), a.x, a.y, b.x, b.y, t.GetWidth(), t.GetLayer())


def _restore(board, item: tuple) -> None:
    net = board.FindNet(item[1])
    if item[0] == "via":
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(item[2], item[3]))
        v.SetWidth(item[4])
        v.SetDrill(item[5])
        v.SetNet(net)
        board.Add(v)
    else:
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pcbnew.VECTOR2I(item[2], item[3]))
        t.SetEnd(pcbnew.VECTOR2I(item[4], item[5]))
        t.SetWidth(item[6])
        t.SetLayer(item[7])
        t.SetNet(net)
        board.Add(t)


def fanout(kit: Kit, board, spec: dict, nets: dict) -> int:
    """A via beside every surface-mount pad of the fan-out nets (on a multilayer board, the pour net and any net
    poured on an inner layer), on either outer layer, with a short track to it, so the pad reaches its plane: the
    router never routes those nets. Each via goes on the first free spot round its pad, nearest first: clear of every
    other pad and via by the clearance, of the board edge, of every no-via area and, if it can, of the power pours on
    the pad's own layer."""
    f = spec["fanout"]
    r = kit.rules
    via = tuple(f.get("via", r.via))
    vr = via[0] / 2
    clear = f.get("clearance", r.clear)
    no_via = [z.Outline() for z in board.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
    blocked_on = {
        lay: [z.Outline() for z in board.Zones() if not z.GetIsRuleArea() and z.GetLayer() == lay and z.GetNetname() in spec["power_nets"]]
        + no_via
        for lay in (pcbnew.F_Cu, pcbnew.B_Cu)
    }
    pads = []
    for p in board.GetPads():
        sz = p.GetSize(pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu)
        x, y = kit.back(p.GetPosition())
        pads.append((p, x, y, pcbnew.ToMM(sz.x) / 2, pcbnew.ToMM(sz.y) / 2, p.GetOrientation().AsRadians()))
    vias: list[tuple[float, float]] = []

    def pad_gap(px, py, pad) -> float:  # distance from a point to a pad's rectangle (its corners square)
        _, cx, cy, hw, hh, a = pad
        dx, dy = px - cx, py - cy
        u, v = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
        return math.hypot(max(abs(u) - hw, 0.0), max(abs(v) - hh, 0.0))

    def free(x, y, own, through_power, blocked) -> bool:
        if not (vr + r.edge_clear <= x <= kit.BL - vr - r.edge_clear and vr + r.edge_clear <= y <= kit.BW - vr - r.edge_clear):
            return False
        if any(o.Contains(kit.pt(x, y)) or o.Collide(kit.pt(x, y), mm(vr + clear)) for o in (no_via if through_power else blocked)):
            return False
        if any(pad_gap(x, y, q) < vr + clear for q in pads if q[0] is not own):
            return False
        return all(math.hypot(x - vx, y - vy) >= 2 * vr + clear for vx, vy in vias)

    def spot_for(q, through_power, blocked):
        p, cx, cy, hw, hh, a = q
        fx, fy = kit.back(p.GetParentFootprint().GetPosition())
        ox, oy = cx - fx, cy - fy
        n = math.hypot(ox, oy)
        # Away from the part first (so the via leaves room for the part's other pads' tracks), then along the pad's
        # long axis, across it, and diagonally.
        dirs = [(ox / n, oy / n, max(hw, hh))] if n > 0.05 else []
        axes = [(1, 0), (-1, 0), (0, 1), (0, -1)] if hw >= hh else [(0, 1), (0, -1), (1, 0), (-1, 0)]
        axes += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
        for du, dv in axes:
            u, v = du * math.cos(a) - dv * math.sin(a), du * math.sin(a) + dv * math.cos(a)
            m = math.hypot(u, v)
            dirs.append((u / m, v / m, hw if dv == 0 else hh if du == 0 else math.hypot(hw, hh)))
        for extra in (0.0, 0.3, 0.7, 1.2, 1.8):
            for ux, uy, half in dirs:
                d = half + vr + clear + extra
                x, y = cx + ux * d, cy + uy * d
                if free(x, y, p, through_power, blocked):
                    return x, y
        return None

    fan_nets = set(f.get("nets") or [f["net"]])
    count = 0
    missing = []
    # A pad joined to another of its footprint's pads by fixed copper (the generator's ``no_fanout``), or a second
    # rectangle of a pad already fanned out, gets no via of its own.
    done = {(c["ref"], str(n)) for c in spec["components"] for n in c.get("no_fanout", [])}
    for q in pads:
        p, cx, cy, hw, hh, a = q
        if p.GetNetname() not in fan_nets or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        layer = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        net = p.GetNetname()
        key = (p.GetParentFootprint().GetReference(), p.GetNumber())
        if key in done:
            continue
        done.add(key)
        # A via clear of the power pours first; failing that, one through a pour (its fill clears round the via).
        spot = spot_for(q, False, blocked_on[layer]) or spot_for(q, True, blocked_on[layer])
        if not spot:
            missing.append((p.GetParentFootprint().GetReference(), p.GetNumber(), round(cx, 2), round(cy, 2)))
            continue
        kit.add_via(board, *spot, net, via)
        vias.append(spot)
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(kit.pt(cx, cy))
        t.SetEnd(kit.pt(*spot))
        t.SetWidth(mm(min(f.get("track", 0.3), 2 * min(hw, hh))))
        t.SetLayer(layer)
        t.SetNet(nets[net])
        board.Add(t)
        count += 1
    assert not missing, ("no room for a fan-out via", missing)
    return count


def _export_dsn(kit: Kit, board, spec: dict, dsn_path: str) -> None:
    """The routing view of the board: signal nets only, pours as keep-outs, inner layers as planes."""
    r = kit.rules
    unrouted = set(spec["power_nets"]) | {spec["pour_net"]}
    # Lanes off each pour-net pad keep tracks out of where its spokes go; best effort here, since the DRC checks the
    # spokes the fill makes (a pour layer kept free of tracks gives every pad its spokes anyway).
    lanes = kit.spoke_corridors(board, spec["pour_net"], strict=False) if spec.get("spoke_lanes", False) else 0
    for pad in board.GetPads():
        if pad.GetNetname() in unrouted:
            pad.SetNetCode(0)
    for z in list(board.Zones()):
        if z.GetIsRuleArea():
            continue
        if z.GetNetname() in spec["power_nets"]:  # power copper: the router keeps out; the pour net fills round the tracks later
            outline = z.Outline()
            pts = [kit.back(outline.CVertex(i)) for i in range(outline.TotalVertices())]
            layers = pcbnew.LSET()
            layers.AddLayer(z.GetLayer())
            # An inner power pour takes signal vias (its fill clears round them); an outer one keeps them out too.
            inner = z.GetLayer() not in (pcbnew.F_Cu, pcbnew.B_Cu)
            kit._rule_area(board, "pour keep-out", pts, tracks=True, vias=not inner, fills=False, layers=layers)
        board.Remove(z)
    # Fixed copper on the unrouted nets (power vias, the pour net's fan-outs) leaves the router's view, so keep its
    # tracks off where that copper is.
    gap = r.clear + r.route_extra
    for v in [t for t in board.GetTracks() if t.GetNetname() in unrouted]:
        if v.GetClass() == "PCB_VIA":
            x, y = kit.back(v.GetPosition())
            rc = (pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)) / 2 + gap) / math.cos(math.pi / 12)
            kit._rule_area(
                board,
                "fixed via",
                [(x + rc * math.cos(math.pi * k / 6), y + rc * math.sin(math.pi * k / 6)) for k in range(12)],
                tracks=True,
                vias=True,
                fills=False,
            )
        else:
            (x0, y0), (x1, y1) = kit.back(v.GetStart()), kit.back(v.GetEnd())
            h = pcbnew.ToMM(v.GetWidth()) / 2 + gap
            dx, dy = x1 - x0, y1 - y0
            n = math.hypot(dx, dy) or 1.0
            ux, uy = dx / n * h, dy / n * h
            pts = [(x0 - ux - uy, y0 - uy + ux), (x1 + ux - uy, y1 + uy + ux), (x1 + ux + uy, y1 + uy - ux), (x0 - ux + uy, y0 - uy - ux)]
            layers = pcbnew.LSET()
            layers.AddLayer(v.GetLayer())
            kit._rule_area(board, "fixed track", pts, tracks=True, vias=True, fills=False, layers=layers)
        board.Remove(v)
    if kit.layers > 2:
        # Signals on the outer layers only: the inner layers go to the router as power planes, which it never routes
        # but lets vias through. (A keep-out over a whole inner layer also stops every via: Freerouting reads a
        # wire keep-out on a layer as closing it to vias.)
        for name in ("In1.Cu", "In2.Cu")[: kit.layers - 2]:
            board.SetLayerType(LAYER[name], pcbnew.LT_POWER)
    board.GetDesignSettings().m_NetSettings.GetDefaultNetclass().SetClearance(mm(r.clear + r.route_extra))  # routing only
    assert pcbnew.ExportSpecctraDSN(board, dsn_path), "Specctra export failed"
    del lanes


def stitch(
    kit: Kit,
    board,
    net: str,
    pitch: float,
    via: tuple[float, float],
    avoid_r: list[tuple[float, float, float]],
    inside=None,
    margin: float = 0.3,
) -> list:
    """Vias of `net` on a grid wherever one clears every pad, track, via, hole keep-out and the edge."""
    r = kit.rules
    vr = via[0] / 2
    pads = [
        (kit.back(p.GetPosition()), math.hypot(pcbnew.ToMM(p.GetSize(pcbnew.F_Cu).x), pcbnew.ToMM(p.GetSize(pcbnew.F_Cu).y)) / 2)
        for p in board.GetPads()
    ]
    tracks = [
        (kit.back(t.GetStart()), kit.back(t.GetEnd()), pcbnew.ToMM(t.GetWidth())) for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"
    ]
    vias = [kit.back(t.GetPosition()) for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    silk = kit.silk_text_boxes(board)
    from .kicad import seg_dist

    out = []
    y = pitch / 2
    while y < kit.BW:
        x = pitch / 2
        while x < kit.BL:
            ok = (
                r.edge_clear + vr + 0.5 <= x <= kit.BL - r.edge_clear - vr - 0.5
                and r.edge_clear + vr + 0.5 <= y <= kit.BW - r.edge_clear - vr - 0.5
            )
            ok = ok and (inside is None or inside(x, y))
            ok = ok and all(math.hypot(x - ax, y - ay) >= ar + vr for ax, ay, ar in avoid_r)
            ok = ok and all(
                not (sx0 - vr - 0.1 < x < sx1 + vr + 0.1 and sy0 - vr - 0.1 < y < sy1 + vr + 0.1) for sx0, sy0, sx1, sy1 in silk
            )
            ok = ok and all(math.hypot(x - px, y - py) >= pr + vr + margin for (px, py), pr in pads)
            ok = ok and all(seg_dist(x, y, *a, *bb) >= w / 2 + vr + margin for a, bb, w in tracks)
            ok = ok and all(math.hypot(x - vx, y - vy) >= via[0] + r.clear for vx, vy in vias)
            if ok:
                out.append(kit.add_via(board, x, y, net, via))
                vias.append((x, y))
            x += pitch
        y += pitch
    return out


def finish(
    spec_path: str,
    pcb_path: str,
    ses_path: str,
    report_path: str,
    copper_path: str,
    *,
    title: str,
    revision: str,
    stitch_pitch: float = 5.0,
    hook=None,
) -> dict:
    """Import the routes, fill the pours, stitch the pour net and write the report and the copper export."""
    spec = load_spec(spec_path)
    kit = kit_from(spec)
    r = kit.rules
    b = spec["board"]
    board = pcbnew.LoadBoard(pcb_path)
    classes = {name: (c["track"], c["clearance"], tuple(c["via"]), c["nets"]) for name, c in spec.get("netclasses", {}).items()}
    kit.set_rules(board, classes)
    unrouted = set(spec["power_nets"]) | {spec["pour_net"]}
    fixed = [_snapshot(t) for t in board.GetTracks() if t.GetNetname() in unrouted]
    assert pcbnew.ImportSpecctraSES(board, ses_path), "Specctra session import failed"
    routed = [
        t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() in set(spec["power_nets"]) | {spec["pour_net"]}
    ]
    assert not [t for t in routed if t.GetNetname() == spec["pour_net"]], "the router routed the pour net"
    have = {_snapshot(t) for t in board.GetTracks() if t.GetNetname() in unrouted}
    for item in fixed:
        if item not in have:
            _restore(board, item)
    dangling = kit.drop_dangling_vias(board, keep_nets=tuple(set(spec["power_nets"]) | {spec["pour_net"]}))
    necks = kit.widen_necks(board, set())
    holes = [(x, y, b.get("mount_keepout", r.screw_keepout)) for x, y in b["mount_holes"]]
    holes += [(*kit.back(p.GetPosition()), 2.5) for p in board.GetPads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH]
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    power_outlines = [(z.Outline(), z.GetLayer()) for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() in spec["power_nets"]]
    no_vias = [z.Outline() for z in board.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]

    def clear_of_power(x, y):  # no pour-net via through the power copper on any layer, nor in a no-via area
        p = kit.pt(x, y)
        return not any(o.Contains(p) for o, _ in power_outlines) and not any(o.Contains(p) for o in no_vias)

    stitches = stitch(kit, board, spec["pour_net"], stitch_pitch, tuple(spec.get("stitch_via", r.via)), holes, inside=clear_of_power)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    gnd_layers = [LAYER[name] for name in spec.get("pour_layers", ["F.Cu", "B.Cu"])]
    if kit.drop_unreached(board, stitches, gnd_layers):
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pieces = kit.pour_pieces(board, spec["pour_net"])
    # A piece held by fewer than two ties (docs/pcb.md, Ground): stitch it on a finer grid first, then mask what is left.
    for _ in range(2):
        weak = [p for p in pieces if p["ties"] < 2]
        if not weak:
            break
        extra = stitch(
            kit,
            board,
            spec["pour_net"],
            stitch_pitch / 3,
            tuple(spec.get("stitch_via", r.via)),
            holes,
            inside=lambda x, y, weak=weak: clear_of_power(x, y) and any(p["outline"].PointInside(kit.pt(x, y)) for p in weak),
        )
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        if kit.drop_unreached(board, extra, gnd_layers):
            pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pieces = kit.pour_pieces(board, spec["pour_net"])
    scraps = []
    for _ in range(3):  # masking one scrap can leave a smaller one where it was
        new = [p for p in pieces if p["ties"] < 2]
        if not new:
            break
        kit.mask_scraps(board, new)
        scraps += new
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pieces = kit.pour_pieces(board, spec["pour_net"])
    weak = [(p["layer"], [round(v, 1) for v in p["at"]], round(p["area_mm2"], 1), p["ties"]) for p in pieces if p["ties"] < 2]
    assert not weak, ("pour pieces held by fewer than two ties", weak)
    # The fills moved after the scraps were masked: drop any stitch that no longer reaches every pour layer.
    left = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == spec["pour_net"]]
    if kit.drop_unreached(board, left, gnd_layers):
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    extra = hook(kit, board, spec) if hook else {}
    oz = b["copper_oz"]
    kit.save(
        board,
        pcb_path,
        title,
        revision,
        stackup(oz["F.Cu"], b["layers"], oz.get("In1.Cu"), b.get("thickness", 1.6)),
        {name: c["nets"] for name, c in spec.get("netclasses", {}).items()},
    )
    kit.export_copper(board, set(spec["power_nets"]) | {spec["pour_net"]}, copper_path)
    lengths = {}
    for t in board.GetTracks():
        if t.GetClass() == "PCB_TRACK":
            lengths[t.GetNetname()] = lengths.get(t.GetNetname(), 0.0) + pcbnew.ToMM(t.GetLength())
    report = {
        "board_mm": [b["length"], b["width"]],
        "layers": b["layers"],
        "copper_oz": oz,
        "rules": {"track": r.track, "clearance": r.clear, "via": list(r.via), "edge_clearance": r.edge_clear, "min": r.min_rules},
        "vias": sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA"),
        "pour_net_stitching_vias": len([t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == spec["pour_net"]]),
        "pour_pieces": len(pieces),
        "pour_min_ties": min(p["ties"] for p in pieces) if pieces else 0,
        "pour_scraps_masked": [[p["layer"], [round(v, 1) for v in p["at"]], round(p["area_mm2"], 1)] for p in scraps],
        "dangling_router_vias_removed": dangling,
        "necked_tracks_widened": necks,
        "signal_tracks_mm": {k: round(v, 1) for k, v in sorted(lengths.items())},
        **extra,
    }
    with open(report_path, "w") as f:
        json.dump(report, f, indent=1)
        f.write("\n")
    print("finish:", report["vias"], "vias,", len(pieces), "pour pieces")
    return report
