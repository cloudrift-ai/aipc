"""KiCad board building blocks shared by every build's PCB script.

Runs inside the KiCad 10 Flatpak's Python, which has ``pcbnew`` (KiCad's SWIG API; KiCad 11 removes it, so hold
the Flatpak at 10). A build's ``pcb/make_pcb.py`` puts the repo root on ``sys.path`` and imports this module; it
must not import anything outside the standard library and ``hwkit.pcb``.

Coordinates are the generator's: mm from the board's front-left corner, X right, Y toward the back. KiCad's Y
points the other way, so ``Kit.pt`` flips it. ``Rules`` holds the house rules from docs/pcb.md; a build overrides
fields where its board records an exception.
"""

from __future__ import annotations

import heapq
import json
import math
import os
from dataclasses import dataclass, field

import pcbnew

from . import ipc

mm = pcbnew.FromMM

# Board minimums the DRC enforces: the house rules in docs/pcb.md (KiCad's defaults are far looser).
HOUSE_MIN = {
    "m_TrackMinWidth": 0.25,
    "m_MinClearance": 0.25,
    "m_ViasMinAnnularWidth": 0.3,
    "m_ViasMinSize": 1.0,
    "m_MinThroughDrill": 0.4,
    "m_HoleToHoleMin": 0.5,
    "m_HoleClearance": 0.25,
}
# KiCad 10 leaves these checks off by default; run them, so any hit fails the build like every other warning.
EXTRA_CHECKS = ("footprint_filters_mismatch", "footprint_type_mismatch", "track_not_centered_on_via", "tuning_profile_track_geometries")


@dataclass
class Rules:
    """House rules (docs/pcb.md). Every length in mm."""

    track: float = 0.30
    clear: float = 0.25
    via: tuple[float, float] = (1.0, 0.4)  # diameter, drill: the house 0.3 mm annular ring
    # Freerouting necks a signal track down to squeeze it onto a pin, so signals are routed with route_extra more
    # clearance and widen_necks() restores the width, which fits in the extra clearance. DRC checks the result.
    route_extra: float = 0.1
    power_track: float = 1.75
    power_clear: float = 0.30
    power_via: tuple[float, float] = (1.2, 0.6)
    edge_clear: float = 0.5
    min_rules: dict = field(default_factory=lambda: dict(HOUSE_MIN))
    silk_h: float = 1.0  # silkscreen text 1.0 mm high with 1:6 strokes, lines 0.15 mm, 0.15 mm off pads
    silk_text_w: float = 0.17
    silk_w: float = 0.15
    silk_clear: float = 0.15
    courtyard: float = 0.25  # courtyard margin round a custom footprint's pads and body
    relief_gap: float = 0.5  # the ground pours' thermal-relief gap round a pad, and its spokes' width
    spoke_w: float = 0.6
    ring_min: float = 0.35  # pad diameter at least the hole plus twice this (IPC-2222 Level A: hole + 0.7)
    fit_tol: float = 0.1  # a footprint's own lead spacing may differ from its target by this much
    screw_keepout: float = 3.6  # no copper under an M3 pan head and 7 mm washer, and 2 mm off the hole (JLCPCB)
    # Assembly spacing (docs/pcb.md, "Layout for soldering and assembly").
    assembly_gap: float = 1.0
    tall_gap: float = 2.0
    tall_part: float = 8.0
    edge_part: float = 1.0


def stackup(oz_outer: float, layers: int = 2, oz_inner: float | None = None, thickness: float = 1.6, finish: str = "HAL lead-free") -> str:
    """The board's stackup as a KiCad (stackup ...) block: copper weights, FR4 core and prepregs."""
    oz_inner = oz_outer if oz_inner is None else oz_inner
    cu_out = round(ipc.OZ_M * oz_outer * 1000, 3)
    cu_in = round(ipc.OZ_M * oz_inner * 1000, 3)
    mask = 0.01
    lines = [
        "\t\t(stackup\n",
        '\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))\n',
        f'\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness {mask}))\n',
    ]
    if layers == 2:
        core = round(thickness - 2 * cu_out - 2 * mask, 3)
        lines += [
            f'\t\t\t(layer "F.Cu" (type "copper") (thickness {cu_out}))\n',
            f'\t\t\t(layer "dielectric 1" (type "core") (thickness {core}) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))\n',
            f'\t\t\t(layer "B.Cu" (type "copper") (thickness {cu_out}))\n',
        ]
    else:
        assert layers == 4, layers
        prepreg = 0.2
        core = round(thickness - 2 * cu_out - 2 * cu_in - 2 * prepreg - 2 * mask, 3)
        lines += [
            f'\t\t\t(layer "F.Cu" (type "copper") (thickness {cu_out}))\n',
            f'\t\t\t(layer "dielectric 1" (type "prepreg") (thickness {prepreg}) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))\n',
            f'\t\t\t(layer "In1.Cu" (type "copper") (thickness {cu_in}))\n',
            f'\t\t\t(layer "dielectric 2" (type "core") (thickness {core}) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))\n',
            f'\t\t\t(layer "In2.Cu" (type "copper") (thickness {cu_in}))\n',
            f'\t\t\t(layer "dielectric 3" (type "prepreg") (thickness {prepreg}) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))\n',
            f'\t\t\t(layer "B.Cu" (type "copper") (thickness {cu_out}))\n',
        ]
    lines += [
        f'\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness {mask}))\n',
        '\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))\n',
        f'\t\t\t(copper_finish "{finish}")\n',
        "\t\t\t(dielectric_constraints no)\n",
        "\t\t)\n",
    ]
    return "".join(lines)


def seg_dist(px, py, ax, ay, bx, by) -> float:
    """Distance from point p to the segment ab."""
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


class Kit:
    """One board: its frame (size and sheet origin), rules and the helpers that place things on it."""

    def __init__(
        self, length: float, width: float, rules: Rules | None = None, origin: tuple[float, float] = (50.0, 50.0), layers: int = 2
    ):
        self.BL, self.BW = length, width
        self.OX, self.OY = origin  # the board's back-left corner on the KiCad sheet
        self.rules = rules or Rules()
        self.layers = layers

    # --- Coordinates ------------------------------------------------------------------------------
    def pt(self, x: float, y: float) -> pcbnew.VECTOR2I:
        return pcbnew.VECTOR2I(mm(self.OX + x), mm(self.OY + self.BW - y))

    def back(self, v: pcbnew.VECTOR2I) -> tuple[float, float]:
        return pcbnew.ToMM(v.x) - self.OX, self.BW - (pcbnew.ToMM(v.y) - self.OY)

    def copper_mask(self) -> pcbnew.LSET:
        return pcbnew.LSET.AllCuMask(self.layers)

    # --- Rules, project and saving -----------------------------------------------------------------
    def set_rules(self, board: pcbnew.BOARD, classes: dict[str, tuple[float, float, tuple[float, float], list[str]]]) -> None:
        """Board minimums, silkscreen rules and net classes: {name: (track, clearance, (via, drill), net names)}."""
        r = self.rules
        ds = board.GetDesignSettings()
        ds.m_CopperEdgeClearance = mm(r.edge_clear)
        for name, value in r.min_rules.items():
            setattr(ds, name, mm(value))
        ds.m_MinSilkTextHeight = mm(r.silk_h)
        ds.m_MinSilkTextThickness = mm(0.16)
        ds.m_SilkClearance = mm(r.silk_clear)
        ns = ds.m_NetSettings
        default = ns.GetDefaultNetclass()
        default.SetTrackWidth(mm(r.track))
        default.SetClearance(mm(r.clear))
        default.SetViaDiameter(mm(r.via[0]))
        default.SetViaDrill(mm(r.via[1]))
        for cname, (track, clear, via, nets) in classes.items():
            nc = pcbnew.NETCLASS(cname)
            nc.SetTrackWidth(mm(track))
            nc.SetClearance(mm(clear))
            nc.SetViaDiameter(mm(via[0]))
            nc.SetViaDrill(mm(via[1]))
            ns.SetNetclass(cname, nc)
            for n in nets:
                ns.SetNetclassPatternAssignment(n, cname)

    def write_rules(self, path: str, components: list[dict], extra: str = "") -> None:
        """The board's custom DRC rules: the assembly spacing, from each part's height in the generator's input."""
        r = self.rules
        tall = sorted(c["ref"] for c in components if c["height"] > r.tall_part)
        cond = " || ".join(f"A.Reference == '{t}' || B.Reference == '{t}'" for t in tall)
        with open(path, "w") as f:
            f.write("(version 1)\n")
            f.write("# Generated from docs/pcb.md's assembly spacing rules by the board's PCB script. Don't edit.\n")
            f.write(f'(rule "assembly gap"\n  (constraint courtyard_clearance (min {r.assembly_gap}mm)))\n')
            if tall:
                f.write(
                    f'(rule "tall part gap: {", ".join(tall)}"\n  (condition "{cond}")\n'
                    f"  (constraint courtyard_clearance (min {r.tall_gap}mm)))\n"
                )
            f.write(extra)

    def check_edge(self, placed) -> None:
        """Every part's courtyard at least rules.edge_part inside the board edge, except edge connectors and sockets."""
        near = []
        for comp, fp in placed:
            if comp.get("edge_exempt"):
                continue
            boxes = [item.GetBoundingBox() for item in fp.GraphicalItems() if item.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd)]
            assert boxes, (comp["ref"], "no courtyard")
            x0 = min(pcbnew.ToMM(b.GetLeft()) for b in boxes) - self.OX
            x1 = max(pcbnew.ToMM(b.GetRight()) for b in boxes) - self.OX
            ky0 = min(pcbnew.ToMM(b.GetTop()) for b in boxes) - self.OY
            ky1 = max(pcbnew.ToMM(b.GetBottom()) for b in boxes) - self.OY
            margin = min(x0, self.BL - x1, ky0, self.BW - ky1)
            if margin < self.rules.edge_part - 1e-6:
                near.append((comp["ref"], round(margin, 2)))
        assert not near, ("courtyards too near the board edge", near)

    def save(
        self, board: pcbnew.BOARD, path: str, title: str, revision: str, stackup_text: str, netclass_patterns: dict[str, list[str]]
    ) -> None:
        """Save the board with its stackup, then make a missing courtyard a DRC error in its project file (KiCad ignores
        it by default, and the SWIG API doesn't reach rule severities) and turn on the checks KiCad leaves off."""
        tb = board.GetTitleBlock()
        tb.SetTitle(title)
        tb.SetRevision(revision)
        pcbnew.SaveBoard(path, board)
        with open(path) as f:
            text_pcb = f.read()
        if "(stackup" not in text_pcb:
            with open(path, "w") as f:
                f.write(text_pcb.replace("\t(setup\n", "\t(setup\n" + stackup_text, 1))
        pro = path.replace(".kicad_pcb", ".kicad_pro")
        if not os.path.exists(pro):  # a new board: KiCad fills in every other setting with its defaults
            with open(pro, "w") as f:
                json.dump(
                    {
                        "board": {"design_settings": {"rule_severities": {}}},
                        "meta": {"filename": os.path.basename(pro), "version": 1},
                        "net_settings": {"classes": [], "netclass_patterns": []},
                    },
                    f,
                )
        with open(pro) as f:
            project = json.load(f)
        project.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rule_severities", {})
        project.setdefault("net_settings", {})
        sev = project["board"]["design_settings"]["rule_severities"]
        sev["missing_courtyard"] = "error"
        for check in EXTRA_CHECKS:
            sev[check] = "warning"
        # KiCad keeps old pattern assignments in the project file; leave exactly this board's.
        project["net_settings"]["netclass_patterns"] = [
            {"netclass": c, "pattern": n} for c, nets in netclass_patterns.items() for n in sorted(nets)
        ]
        with open(pro, "w") as f:
            json.dump(project, f, indent=2)
            f.write("\n")

    # --- Footprints ---------------------------------------------------------------------------------
    def lib_footprint(self, fplib: str, libid: str) -> pcbnew.FOOTPRINT:
        """A KiCad library footprint, its silkscreen brought up to the house rules (KiCad draws 0.12 mm lines)."""
        r = self.rules
        lib, name = libid.split(":")
        fp = pcbnew.FootprintLoad(os.path.join(fplib, lib + ".pretty"), name)
        assert fp is not None, ("footprint not found", libid)
        for item in fp.GraphicalItems():
            if item.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and isinstance(item, pcbnew.PCB_SHAPE):
                item.SetWidth(max(item.GetWidth(), mm(r.silk_w)))
        for t in [fp.Reference(), *[i for i in fp.GraphicalItems() if isinstance(i, pcbnew.PCB_TEXT)]]:
            if t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                t.SetTextSize(
                    pcbnew.VECTOR2I(mm(max(r.silk_h, pcbnew.ToMM(t.GetTextSize().x))), mm(max(r.silk_h, pcbnew.ToMM(t.GetTextSize().y))))
                )
                t.SetTextThickness(max(t.GetTextThickness(), mm(r.silk_text_w)))
        return fp

    def fit(self, fp: pcbnew.FOOTPRINT, targets: dict[str, tuple[float, float]], rotations=(0, 90, 180, 270)) -> bool:
        """Rotate and move the footprint so each numbered pad sits on its target; False if no rotation fits."""
        for rot in rotations:
            fp.SetOrientationDegrees(rot)
            fp.SetPosition(self.pt(0, 0))
            at = {p.GetNumber(): self.back(p.GetPosition()) for p in fp.Pads() if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH}
            if set(at) != set(targets):
                return False
            first = sorted(targets)[0]
            dx, dy = targets[first][0] - at[first][0], targets[first][1] - at[first][1]
            tol = self.rules.fit_tol
            if all(abs(at[n][0] + dx - x) < tol and abs(at[n][1] + dy - y) < tol for n, (x, y) in targets.items()):
                fp.SetPosition(self.pt(dx, dy))
                return True
        return False

    def size_hole(self, pad: pcbnew.PAD, drill: float, exact: bool = False) -> None:
        """Set a plated pad's hole: at least `drill`, or exactly `drill` where the part's maker gives the hole.
        Then grow the pad, keeping its shape, so its ring is at least rules.ring_min all round."""
        d = pcbnew.ToMM(pad.GetDrillSize().x)
        if exact or d < drill:
            d = drill
            pad.SetDrillSize(pcbnew.VECTOR2I(mm(d), mm(d)))
        size = pad.GetSize(pcbnew.F_Cu)
        sx, sy = pcbnew.ToMM(size.x), pcbnew.ToMM(size.y)
        need = d + 2 * self.rules.ring_min
        if min(sx, sy) < need:
            k = need / min(sx, sy)
            pad.SetSize(pcbnew.VECTOR2I(mm(sx * k), mm(sy * k)))

    def cover_pads_with_courtyard(self, fp: pcbnew.FOOTPRINT) -> None:
        """Replace a footprint's front courtyard with one rectangle round its old courtyard and every pad, plus the
        courtyard margin round the pads."""
        c = self.rules.courtyard
        court = [i for i in fp.GraphicalItems() if i.GetLayer() == pcbnew.F_CrtYd]
        xs, ys = [], []
        for item in court:
            bb = item.GetBoundingBox()
            xs += [bb.GetLeft(), bb.GetRight()]
            ys += [bb.GetTop(), bb.GetBottom()]
            fp.Remove(item)
        for pad in fp.Pads():
            bb = pad.GetBoundingBox()
            xs += [bb.GetLeft() - mm(c), bb.GetRight() + mm(c)]
            ys += [bb.GetTop() - mm(c), bb.GetBottom() + mm(c)]
        rect_shape = pcbnew.PCB_SHAPE(fp)
        rect_shape.SetShape(pcbnew.SHAPE_T_RECT)
        rect_shape.SetStart(pcbnew.VECTOR2I(min(xs), min(ys)))
        rect_shape.SetEnd(pcbnew.VECTOR2I(max(xs), max(ys)))
        rect_shape.SetLayer(pcbnew.F_CrtYd)
        rect_shape.SetWidth(mm(0.05))
        fp.Add(rect_shape)

    def clip_silk(self, fp: pcbnew.FOOTPRINT, x_max: float) -> None:
        """Cut a footprint's silkscreen at x_max: a line crossing it is shortened, anything wholly past it removed."""
        for item in list(fp.GraphicalItems()):
            if item.GetLayer() != pcbnew.F_SilkS or not isinstance(item, pcbnew.PCB_SHAPE):
                continue
            if pcbnew.ToMM(item.GetBoundingBox().GetRight()) <= x_max:
                continue
            if item.GetShape() != pcbnew.SHAPE_T_SEGMENT:
                fp.Remove(item)
                continue
            (ax, ay), (bx, by) = self.back(item.GetStart()), self.back(item.GetEnd())
            lim = x_max - pcbnew.ToMM(item.GetWidth()) / 2  # the line's centre, so its edge stops at x_max
            if max(ax, bx) <= lim:  # only its bounding box (which KiCad pads) reaches past x_max
                continue
            if min(ax, bx) >= lim:
                fp.Remove(item)
                continue
            if ax > bx:
                (ax, ay), (bx, by) = (bx, by), (ax, ay)
            y_cut = ay + (by - ay) * (lim - ax) / (bx - ax)  # bx > lim > ax here, so the line isn't vertical
            item.SetStart(self.pt(ax, ay))
            item.SetEnd(self.pt(lim, y_cut))

    def custom_footprint(
        self,
        board,
        lib: str,
        name: str,
        ref: str,
        pads: dict,
        drill: float,
        size: float,
        square: str | None,
        body: tuple[float, float, float, float] | None = None,
    ) -> pcbnew.FOOTPRINT:
        """Plated round pads at their holes, with a courtyard round the pads and the part's body (x0, y0, x1, y1)."""
        c = self.rules.courtyard
        fp = pcbnew.FOOTPRINT(board)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        xs = [p["xy"][0] for p in pads.values()]
        ys = [p["xy"][1] for p in pads.values()]
        fp.SetPosition(self.pt(sum(xs) / len(xs), sum(ys) / len(ys)))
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
            pad.SetPosition(self.pt(*p["xy"]))
        xs0, xs1 = min(xs) - size / 2, max(xs) + size / 2
        ys0, ys1 = min(ys) - size / 2, max(ys) + size / 2
        if body:
            xs0, ys0, xs1, ys1 = min(xs0, body[0]), min(ys0, body[1]), max(xs1, body[2]), max(ys1, body[3])
        court = pcbnew.PCB_SHAPE(fp)
        court.SetShape(pcbnew.SHAPE_T_RECT)
        court.SetStart(self.pt(xs0 - c, ys1 + c))
        court.SetEnd(self.pt(xs1 + c, ys0 - c))
        court.SetLayer(pcbnew.F_CrtYd)
        court.SetWidth(mm(0.05))
        fp.Add(court)
        return fp

    # --- Keep-outs and drawings -------------------------------------------------------------------------
    def _rule_area(self, board, name: str | None, pts, *, tracks=True, vias=True, fills=True, layers=None) -> pcbnew.ZONE:
        keep = pcbnew.ZONE(board)
        keep.SetIsRuleArea(True)
        if name:
            keep.SetZoneName(name)
        keep.SetDoNotAllowTracks(tracks)
        keep.SetDoNotAllowVias(vias)
        keep.SetDoNotAllowZoneFills(fills)
        keep.SetDoNotAllowPads(False)
        keep.SetDoNotAllowFootprints(False)
        keep.SetLayerSet(layers if layers is not None else self.copper_mask())
        poly = keep.Outline()
        poly.NewOutline()
        for x, y in pts:
            poly.Append(self.pt(x, y))
        board.Add(keep)
        return keep

    def keepout_circle(self, board, x: float, y: float, r: float) -> None:
        """No tracks, vias or pour within r of (x, y) on every copper layer; the polygon is drawn round the circle."""
        rc = r / math.cos(math.pi / 24)  # circumscribed: the flats stay at r
        self._rule_area(
            board, None, [(x + rc * math.cos(2 * math.pi * k / 24), y + rc * math.sin(2 * math.pi * k / 24)) for k in range(24)]
        )

    def keepout_rect(self, board, x0: float, y0: float, x1: float, y1: float, name: str, layers=None) -> None:
        """No tracks, vias or pour inside the rectangle (every copper layer unless given)."""
        self._rule_area(board, name, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), layers=layers)

    def text(self, board, s: str, x: float, y: float, layer=pcbnew.F_SilkS, h: float | None = None, angle: float = 0.0):
        h = self.rules.silk_h if h is None else h
        assert h >= self.rules.silk_h, ("silkscreen text under the house minimum", s, h)
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s)
        t.SetPosition(self.pt(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h)))
        t.SetTextThickness(mm(self.rules.silk_text_w))
        t.SetTextAngleDegrees(angle)
        if layer == pcbnew.B_SilkS:
            t.SetMirrored(True)
        board.Add(t)

    def line(self, board, x0, y0, x1, y1, layer=pcbnew.F_SilkS, width: float | None = None):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(self.pt(x0, y0))
        s.SetEnd(self.pt(x1, y1))
        s.SetLayer(layer)
        s.SetWidth(mm(self.rules.silk_w if width is None else width))
        board.Add(s)

    def rect(self, board, x0, y0, x1, y1, layer=pcbnew.F_SilkS, width: float | None = None):
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            self.line(board, *a, *b, layer=layer, width=width)

    def silk_text_boxes(self, board) -> list:
        """Each silkscreen text's box in board mm (x0, y0, x1, y1), footprint labels included."""
        texts = [d for d in board.GetDrawings() if isinstance(d, pcbnew.PCB_TEXT)]
        for fp in board.GetFootprints():
            texts += [t for t in (fp.Reference(), fp.Value()) if t.IsVisible()]
            texts += [i for i in fp.GraphicalItems() if isinstance(i, pcbnew.PCB_TEXT)]
        boxes = []
        for t in texts:
            if t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                bb = t.GetBoundingBox()
                (ax, ay), (bx, by) = self.back(bb.GetOrigin()), self.back(bb.GetEnd())
                boxes.append((min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)))
        return boxes

    # --- Routing aids --------------------------------------------------------------------------------
    def spoke_corridors(self, board, pour_net: str, strict: bool = True) -> int:
        """For the router only: two short no-track lanes off each pour-net through-hole pad, in directions clear of
        other pads, so the pours can reach it with two thermal spokes on each layer. Remove them before the fill."""
        r_ = self.rules
        pads = [
            (self.back(p.GetPosition()), max(pcbnew.ToMM(p.GetSize(pcbnew.F_Cu).x), pcbnew.ToMM(p.GetSize(pcbnew.F_Cu).y)) / 2, p)
            for p in board.GetPads()
        ]
        length, half = r_.relief_gap + r_.spoke_w + r_.power_clear, r_.spoke_w / 2 + r_.power_clear
        added = 0
        for (x, y), r, pad in pads:
            if pad.GetNetname() != pour_net or pad.GetAttribute() != pcbnew.PAD_ATTRIB_PTH:
                continue
            lanes = []
            for ang in (90, 270, 0, 180):
                dx, dy = round(math.cos(math.radians(ang))), round(math.sin(math.radians(ang)))
                a, b = (x + dx * r, y + dy * r), (x + dx * (r + length), y + dy * (r + length))
                if not (0.5 < b[0] < self.BL - 0.5 and 0.5 < b[1] < self.BW - 0.5):
                    continue
                if any(q is not pad and seg_dist(qx, qy, *a, *b) < qr + half + 0.05 for (qx, qy), qr, q in pads):
                    continue
                lanes.append((a, b, dx, dy))
            if strict:
                assert len(lanes) >= 2, (pad.GetParentFootprint().GetReference(), pad.GetNumber(), "no room for two thermal spokes")
            for a, b, dx, dy in lanes[:2]:
                px, py = -dy * half, dx * half
                self._rule_area(
                    board,
                    "spoke lane",
                    ((a[0] + px, a[1] + py), (b[0] + px, b[1] + py), (b[0] - px, b[1] - py), (a[0] - px, a[1] - py)),
                    fills=False,
                )
                added += 1
        return added

    def widen_necks(self, board, power_nets) -> int:
        """Widen every track the router necked back to its class's width: signals to rules.track (see route_extra),
        power tracks to rules.power_track. DRC then checks every widened track's clearance."""
        r = self.rules
        n = 0
        for t in board.GetTracks():
            if t.GetClass() != "PCB_TRACK":
                continue
            power = t.GetNetname() in power_nets
            width = r.power_track if power else r.track
            if t.GetWidth() < mm(width) - 1:
                if not power:
                    assert pcbnew.ToMM(t.GetWidth()) >= r.track - 2 * r.route_extra - 1e-6, (t.GetNetname(), "necked too far to widen")
                t.SetWidth(mm(width))
                n += 1
        return n

    def drop_dangling_vias(self, board, keep_nets=("GND",)) -> int:
        """Remove router vias that join copper on one layer only (Freerouting can leave one at a track's end)."""
        ends = {}
        for t in board.GetTracks():
            if t.GetClass() == "PCB_TRACK":
                for v in (t.GetStart(), t.GetEnd()):
                    ends.setdefault((v.x, v.y), set()).add(t.GetLayer())
        pads = {(p.GetPosition().x, p.GetPosition().y) for p in board.GetPads()}
        dead = [
            t
            for t in board.GetTracks()
            if t.GetClass() == "PCB_VIA"
            and t.GetNetname() not in keep_nets
            and len(ends.get((t.GetPosition().x, t.GetPosition().y), set())) < 2
            and (t.GetPosition().x, t.GetPosition().y) not in pads
        ]
        for t in dead:
            board.Remove(t)
        return len(dead)

    def worst_path_ohm(self, board, oz: float, temp_c: float, net: str, start_xy, goal_xys) -> float:
        """Resistance of one net's tracks from a start pad to the farthest of its goal pads."""
        rho = ipc.rho(temp_c)
        tol = self.rules.fit_tol

        def key(v):
            x, y = self.back(v)
            return round(x, 2), round(y, 2)

        graph: dict = {}
        for t in board.GetTracks():
            if t.GetNetname() != net or t.GetClass() != "PCB_TRACK":
                continue
            a, b = key(t.GetStart()), key(t.GetEnd())
            r = rho * (pcbnew.ToMM(t.GetLength()) / 1000) / ((pcbnew.ToMM(t.GetWidth()) / 1000) * ipc.OZ_M * oz)
            graph.setdefault(a, []).append((b, r))
            graph.setdefault(b, []).append((a, r))

        def snap(xy):  # a pad's point to the track end on it (a footprint may sit up to fit_tol off its target)
            near = min(graph, key=lambda n: math.hypot(n[0] - xy[0], n[1] - xy[1]), default=None)
            return near if near and math.hypot(near[0] - xy[0], near[1] - xy[1]) <= tol + 0.01 else tuple(round(v, 2) for v in xy)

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

    # --- Pours ------------------------------------------------------------------------------------------
    def pour(
        self,
        board,
        net: str,
        layer: int,
        outline,
        *,
        clearance: float,
        priority: int = 0,
        solid: bool | str = False,
        min_thickness: float = 0.3,
        name: str | None = None,
        islands: bool = True,
    ) -> pcbnew.ZONE:
        """A copper zone on one layer: thermal spokes per the rules, solid pad connections for power pours (True), or
        solid to surface-mount pads and spokes to through-hole pads ("smd", for fab-soldered power pours)."""
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(board.FindNet(net))
        z.SetLocalClearance(mm(clearance))
        z.SetMinThickness(mm(min_thickness))
        z.SetAssignedPriority(priority)
        if name:
            z.SetZoneName(name)
        if solid is True:
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        else:
            if solid == "smd":
                z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
            z.SetThermalReliefGap(mm(self.rules.relief_gap))
            z.SetThermalReliefSpokeWidth(mm(self.rules.spoke_w))
        if islands:  # no floating copper: a piece touching no pad or via of its net goes
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        poly = z.Outline()
        poly.NewOutline()
        for x, y in outline:
            poly.Append(self.pt(x, y))
        board.Add(z)
        return z

    def add_via(self, board, x: float, y: float, net: str, via: tuple[float, float]) -> pcbnew.PCB_VIA:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(self.pt(x, y))
        v.SetWidth(mm(via[0]))
        v.SetDrill(mm(via[1]))
        v.SetNet(board.FindNet(net))
        board.Add(v)
        return v

    def pour_pieces(self, board, pour_net: str) -> list:
        """Each filled piece of the pour net's zones, with the pour-net vias and plated pads inside its outline: the
        ties that join it to the other layers."""
        r_ = self.rules
        ties = [(self.back(t.GetPosition()), 0.0) for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == pour_net]
        ties += [
            (
                self.back(p.GetPosition()),
                max(pcbnew.ToMM(p.GetSize(pcbnew.F_Cu).x), pcbnew.ToMM(p.GetSize(pcbnew.F_Cu).y)) / 2 + r_.relief_gap + 0.05,
            )
            for p in board.GetPads()
            if p.GetNetname() == pour_net and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
        ]
        pieces = []
        for z in board.Zones():
            if z.GetIsRuleArea() or z.GetNetname() != pour_net:
                continue
            polys = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(z.GetLayer()))
            polys.Unfracture()  # the fill is stored with cuts from each hole to the edge; take the plain outer outline
            for i in range(polys.OutlineCount()):
                outline = polys.Outline(i)
                pts = [self.back(outline.CPoint(k)) for k in range(outline.PointCount())]
                edges = list(zip(pts, pts[1:] + pts[:1], strict=True))

                def touches(xy, reach, outline=outline, edges=edges):
                    if outline.PointInside(self.pt(*xy)):
                        return True
                    return reach > 0 and min(seg_dist(*xy, *a, *b) for a, b in edges) <= reach

                inside = [xy for xy, reach in ties if touches(xy, reach)]
                pieces.append(
                    {
                        "layer": z.GetLayerName(),
                        "layer_id": z.GetLayer(),
                        "outline": outline,
                        "owner": polys,
                        "ties": len(inside),
                        "area_mm2": abs(outline.Area()) / 1e12,
                        "at": self.back(outline.CPoint(0)),
                    }
                )
        return pieces

    def mask_scraps(self, board, scraps) -> None:
        """Keep the fill out of each given pour piece on its own layer (a scrap held by a single pad's spokes)."""
        for piece in scraps:
            keep = pcbnew.ZONE(board)
            keep.SetIsRuleArea(True)
            keep.SetDoNotAllowZoneFills(True)
            for allow in (keep.SetDoNotAllowTracks, keep.SetDoNotAllowVias, keep.SetDoNotAllowPads, keep.SetDoNotAllowFootprints):
                allow(False)
            layers = pcbnew.LSET()
            layers.AddLayer(piece["layer_id"])
            keep.SetLayerSet(layers)
            poly = keep.Outline()
            poly.NewOutline()
            for k in range(piece["outline"].PointCount()):
                poly.Append(piece["outline"].CPoint(k))
            board.Add(keep)

    def drop_unreached(self, board, vias, layers) -> list:
        """Remove the given vias where a fill on any of `layers` doesn't reach them; returns the removed ones."""
        pours = [z for z in board.Zones() if not z.GetIsRuleArea()]
        dead = [
            t
            for t in vias
            if not all(any(z.GetLayer() == layer and z.HitTestFilledArea(layer, t.GetPosition()) for z in pours) for layer in layers)
        ]
        for t in dead:
            board.Remove(t)
        return dead

    # --- Zone export for the copper checks -------------------------------------------------------------------
    def export_copper(self, board, nets, path: str) -> None:
        """Write the filled copper of the given nets (per layer polygons with holes), their vias and their pads to
        JSON for hwkit.pcb.copper, which checks resistance, current density and via current on the host."""
        out = {"layers": {}, "vias": [], "pads": []}
        for z in board.Zones():
            if z.GetIsRuleArea() or z.GetNetname() not in nets:
                continue
            for layer in z.GetLayerSet().Seq():
                polys = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(layer))
                polys.Unfracture()
                for i in range(polys.OutlineCount()):
                    ring = [self.back(polys.Outline(i).CPoint(k)) for k in range(polys.Outline(i).PointCount())]
                    holes = [
                        [self.back(polys.Hole(i, h).CPoint(k)) for k in range(polys.Hole(i, h).PointCount())]
                        for h in range(polys.HoleCount(i))
                    ]
                    out["layers"].setdefault(board.GetLayerName(layer), []).append({"net": z.GetNetname(), "outline": ring, "holes": holes})
        for t in board.GetTracks():
            if t.GetNetname() not in nets:
                continue
            if t.GetClass() == "PCB_VIA":
                out["vias"].append(
                    {
                        "net": t.GetNetname(),
                        "xy": self.back(t.GetPosition()),
                        "drill": pcbnew.ToMM(t.GetDrillValue()),
                        "diameter": pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)),
                    }
                )
            elif t.GetClass() == "PCB_TRACK":
                out["layers"].setdefault(t.GetLayerName(), []).append(
                    {"net": t.GetNetname(), "track": [self.back(t.GetStart()), self.back(t.GetEnd())], "width": pcbnew.ToMM(t.GetWidth())}
                )
        for fp in board.GetFootprints():
            for p in fp.Pads():
                if p.GetNetname() not in nets:
                    continue
                bb = p.GetBoundingBox()
                (ax, ay), (bx, by) = self.back(bb.GetOrigin()), self.back(bb.GetEnd())
                out["pads"].append(
                    {
                        "ref": fp.GetReference(),
                        "pad": p.GetNumber(),
                        "net": p.GetNetname(),
                        "box": [min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)],
                        "layers": [board.GetLayerName(lyr) for lyr in p.GetLayerSet().CuStack()],
                        "pth": p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH,
                        "drill": pcbnew.ToMM(p.GetDrillSize().x) if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH else 0.0,
                    }
                )
        with open(path, "w") as f:
            json.dump(out, f)
