"""Cable openings in the Hammond deck and its folded lips, and checks on the cables that use them.

Deck coordinates as in hammond_shelf: X across from the deck's left edge, Y back from its front edge,
Z up from the deck top. The deck is an upside-down tray: the space under it, between the four folds,
is open at the bottom and carries cables. A cable gets into it through a round hole or an obround slot
in the deck, or through a hole or a notch in the front or rear fold.

Openings are cut by hand after the shelf is surveyed: round holes with a step drill or a hole saw,
slots as two end holes joined by straight cuts, notches as a hole near the fold's bottom edge with the
strip below it cut away. Their edges take edge trim or a grommet, which the free size allows for.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import cadquery as cq

EDGE_TRIM = 1.5  # edge trim or grommet wall on each side of an opening (allowance)
FILL_MAX = 0.40  # bundle cross-section over the free area: the 40 % conduit-fill rule for three or more cables
PAN_MARGIN = 2.0  # least gap between a cable and the folds' bottom edge, so nothing hangs below the shelf


@dataclass(frozen=True)
class Opening:
    """A cable opening. ``face`` is "deck", "front_fold" or "rear_fold".

    Deck: centre (u, v) = (X, Y); ``length`` runs along ``axis`` ("x" or "y"), ``width`` across it.
    Fold: centre (u, v) = (X, Z), Z negative (below the deck top); ``length`` along X, ``width`` along Z.
    A round hole has length == width. A fold ``notch`` is open from the hole down to the fold's bottom edge.
    """

    name: str
    face: str
    u: float
    v: float
    length: float
    width: float
    axis: str = "x"
    notch: bool = False
    cables: tuple[float, ...] = field(default=())  # bundle diameters that pass through it
    plug: tuple[float, float] = (0.0, 0.0)  # largest plug face that must be fed through (w, t)
    tool: str = ""
    group: str = ""  # one connector's own cut-out pattern (a D-type hole and its screw holes): its drawing sets the web

    @property
    def is_round(self) -> bool:
        return abs(self.length - self.width) < 1e-9

    def free(self) -> tuple[float, float]:
        """Clear length and width once edge trim is on."""
        return self.length - 2 * EDGE_TRIM, self.width - 2 * EDGE_TRIM

    def free_area(self) -> float:
        fl, fw = self.free()
        return fw * (fl - fw) + math.pi * fw**2 / 4

    def fill(self) -> float:
        return sum(math.pi * d**2 / 4 for d in self.cables) / self.free_area()

    def plug_passes(self) -> bool:
        """The plug face, fed through square to the opening, fits its free outline."""
        w, t = sorted(self.plug, reverse=True)
        fl, fw = self.free()
        if self.notch:
            return t <= fw  # a cable is laid into a notch from below; only the cable must fit
        if self.is_round:
            return math.hypot(w, t) <= fw
        # A slot: the plug's long side along the slot, its corners inside the end radius.
        return t <= fw and w <= fl - fw + 2 * math.sqrt(max(0.0, (fw / 2) ** 2 - (t / 2) ** 2))

    def outline_2d(self) -> tuple[tuple[float, float], tuple[float, float], float]:
        """The opening as a capsule in its face's (u, v) plane: segment end points and radius."""
        half = (self.length - self.width) / 2
        r = self.width / 2
        if self.face != "deck" or self.axis == "x":
            return (self.u - half, self.v), (self.u + half, self.v), r
        return (self.u, self.v - half), (self.u, self.v + half), r

    def cutter(self, depth: float, thickness: float, fold_height: float) -> cq.Workplane:
        """Solid that removes the opening from the deck or fold it is in."""
        if self.face == "deck":
            angle = 0 if self.axis == "x" else 90
            sketch = cq.Workplane("XY").center(self.u, self.v)
            sketch = sketch.circle(self.width / 2) if self.is_round else sketch.slot2D(self.length, self.width, angle)
            return sketch.extrude(thickness + 2).translate((0, 0, -thickness - 1))
        y0 = -1.0 if self.face == "front_fold" else depth - thickness - 1.0
        plane = cq.Workplane("XZ", origin=(0, y0, 0))  # XZ extrudes toward -Y; flip it with a negative distance
        sketch = plane.center(self.u, self.v)
        sketch = sketch.circle(self.width / 2) if self.is_round else sketch.slot2D(self.length, self.width, 0)
        cut = sketch.extrude(-(thickness + 2))
        if self.notch:
            bottom = -fold_height - 1.0
            strip = (
                cq.Workplane("XY")
                .box(self.width, thickness + 2, self.v - bottom, centered=(True, False, False))
                .translate((self.u, y0, bottom))
            )
            cut = cut.union(strip)
        return cut


def deck_cutter(openings, depth, thickness, fold_height):
    cuts = [o.cutter(depth, thickness, fold_height) for o in openings if o.face == "deck"]
    return _union(cuts)


def fold_cuts(openings, depth, thickness, fold_height) -> dict[str, cq.Workplane]:
    """Cutters per fold, for hammond_shelf.envelope_parts(fold_cuts=...)."""
    out = {}
    for face, key in (("front_fold", "front"), ("rear_fold", "rear")):
        cuts = [o.cutter(depth, thickness, fold_height) for o in openings if o.face == face]
        if cuts:
            out[key] = _union(cuts)
    return out


def _union(shapes):
    if not shapes:
        return None
    out = shapes[0]
    for s in shapes[1:]:
        out = out.union(s)
    return out


def check_openings(openings, width, depth, thickness, fold_height, holes=(), edge_min=6.0, web_min=3.0):
    """Every opening sits in sound steel and passes its cables and plug.

    ``holes`` are the build's other deck holes as (name, x, y, diameter). Deck openings stay ``edge_min``
    from the deck edges and ``web_min`` of steel from each other and from every hole; fold openings stay
    inside the fold's flat, clear of the bend at the top. Each opening's bundles fill at most FILL_MAX of
    its free area, and its plug fits through. Returns a report entry per opening.
    """
    report = []
    capsules = [(o.face, o.name, o.group, *o.outline_2d()) for o in openings]
    capsules += [("deck", n, "", (x, y), (x, y), d / 2) for n, x, y, d in holes]
    for o in openings:
        assert o.free()[1] > 0, (o.name, "edge trim fills the opening")
        if o.face == "deck":
            (ax, ay), (bx, by), r = o.outline_2d()
            for x, y in ((ax, ay), (bx, by)):
                assert edge_min + r <= x <= width - edge_min - r and edge_min + r <= y <= depth - edge_min - r, (
                    o.name,
                    "opening too near the deck edge",
                )
        else:
            half_l = o.length / 2
            assert thickness + edge_min <= o.u - half_l and o.u + half_l <= width - thickness - edge_min, (
                o.name,
                "fold opening too near the fold's ends",
            )
            top = o.v + o.width / 2
            assert top <= -(thickness + 2.0), (o.name, "fold opening runs into the bend under the deck")
            if not o.notch:
                assert o.v - o.width / 2 >= -fold_height + edge_min, (o.name, "fold hole too near the bottom edge; make it a notch")
        assert o.fill() <= FILL_MAX + 1e-9, (o.name, "cables overfill the opening", round(o.fill(), 3))
        if any(o.plug):
            assert o.plug_passes(), (o.name, "plug does not pass", o.plug, o.free())
        report.append(
            {
                "name": o.name,
                "face": o.face,
                "centre_mm": [round(o.u, 2), round(o.v, 2)],
                "size_mm": [round(o.length, 2), round(o.width, 2)],
                "slot_axis": o.axis if not o.is_round else None,
                "notch_to_bottom_edge": o.notch,
                "cables": len(o.cables),
                "fill": round(o.fill(), 3),
                "plug_fed_through_mm": list(o.plug) if any(o.plug) else None,
                "tool": o.tool,
                "verified": False,
            }
        )
    pattern_webs = {}
    for i, (fa, na, ga, a0, a1, ra) in enumerate(capsules):
        for fb, nb, gb, b0, b1, rb in capsules[i + 1 :]:
            if na == nb or fa != fb:
                continue
            web = _segment_distance(a0, a1, b0, b1) - ra - rb
            if ga and ga == gb:  # inside one connector's pattern: report it, the part's drawing sets it
                pattern_webs[ga] = min(pattern_webs.get(ga, web), web)
                continue
            assert web >= web_min, ("too little steel between openings", fa, na, nb, round(web, 2))
    for entry in report:
        group = next(o.group for o in openings if o.name == entry["name"])
        if group:
            entry["pattern"] = group
            entry["pattern_least_web_mm"] = round(pattern_webs.get(group, float("nan")), 2)
    return report


def _segment_distance(p0, p1, q0, q1):
    def point_seg(p, a, b):
        ax, ay = a
        bx, by = b
        dx, dy = bx - ax, by - ay
        n = dx * dx + dy * dy
        t = 0.0 if n == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / n))
        return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)

    if _segments_cross(p0, p1, q0, q1):
        return 0.0
    return min(point_seg(p0, q0, q1), point_seg(p1, q0, q1), point_seg(q0, p0, p1), point_seg(q1, p0, p1))


def _segments_cross(a, b, c, d):
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    return o1 * o2 < 0 and o3 * o4 < 0


def check_under_deck(name, shape, width, depth, fold_height):
    """A cable below the deck stays between the folds and above their bottom edge."""
    bb = shape.BoundingBox() if hasattr(shape, "BoundingBox") else shape.val().BoundingBox()
    if bb.zmin >= 0:
        return
    assert bb.zmin >= -fold_height + PAN_MARGIN, (name, "cable hangs below the folds", round(bb.zmin, 2))


def tube(points, d):
    """Round bundle along a polyline: cylinders between points, spheres at the joints, fused in one solid."""
    pieces = []
    for a, b in zip(points, points[1:], strict=False):
        va, vb = cq.Vector(*a), cq.Vector(*b)
        length = (vb - va).Length
        if length < 1e-6:
            continue
        pieces.append(cq.Solid.makeCylinder(d / 2, length, va, (vb - va).normalized()))
    for pt in points[1:-1]:
        pieces.append(cq.Solid.makeSphere(d / 2, cq.Vector(*pt), angleDegrees1=-90, angleDegrees2=90))
    shape = (pieces[0].fuse(*pieces[1:], tol=1e-4) if len(pieces) > 1 else pieces[0]).clean()
    assert shape.isValid() and len(shape.Solids()) == 1, ("cable bundle is not one valid solid", points[0])
    return cq.Workplane("XY").add(shape)


def path_length(points):
    return sum((cq.Vector(*b) - cq.Vector(*a)).Length for a, b in zip(points, points[1:], strict=False))
