"""Resistance, current density and via current of a board's poured power copper (runs on the host, needs numpy).

A board's PCB script exports the filled copper of its power nets (``hwkit.pcb.kicad.Kit.export_copper``): per-layer
polygons with holes, tracks, vias and pads. ``path`` rasterizes one net's copper on every layer onto a square grid,
joins the layers through the vias and plated pads that sit in it, holds the source pads at 1 V and the sink pads at
0 V and solves Laplace's equation for the potential (Jacobi-preconditioned conjugate gradient). From that:

- the path's resistance, so its drop and loss at a current;
- the highest current density on each layer, as the "narrowest section": the width of a uniform conductor of that
  layer's copper carrying the whole current at that density;
- the IPC-2152 temperature rise of that narrowest section at the current (hwkit.pcb.ipc);
- the current in each via and plated pad barrel, against what one barrel carries at the allowed rise.

The grid resolves features down to about twice its pitch; narrow necks below that read as somewhat wider than they
are, so keep the pitch at a third of the narrowest feature that matters.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from matplotlib.path import Path as MplPath

from . import ipc


def _raster_polys(polys, xs, ys) -> np.ndarray:
    """Cells (centres xs, ys) inside any polygon (outline minus holes)."""
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    pts = np.column_stack([gx.ravel(), gy.ravel()])
    inside = np.zeros(len(pts), dtype=bool)
    for poly in polys:
        hit = MplPath(poly["outline"]).contains_points(pts)
        for hole in poly.get("holes", []):
            hit &= ~MplPath(hole).contains_points(pts)
        inside |= hit
    return inside.reshape(gx.shape)


def _raster_tracks(tracks, xs, ys) -> np.ndarray:
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    out = np.zeros(gx.shape, dtype=bool)
    for t in tracks:
        (ax, ay), (bx, by) = t["track"]
        dx, dy = bx - ax, by - ay
        ll = dx * dx + dy * dy
        tt = np.zeros_like(gx) if ll == 0 else np.clip(((gx - ax) * dx + (gy - ay) * dy) / ll, 0, 1)
        out |= np.hypot(gx - ax - tt * dx, gy - ay - tt * dy) <= t["width"] / 2
    return out


def _cells_in_box(box, xs, ys):
    x0, y0, x1, y1 = box
    ix = np.nonzero((xs >= x0) & (xs <= x1))[0]
    iy = np.nonzero((ys >= y0) & (ys <= y1))[0]
    if len(ix) == 0:  # a box narrower than the grid: its nearest cell
        ix = np.array([int(np.argmin(abs(xs - (x0 + x1) / 2)))])
    if len(iy) == 0:
        iy = np.array([int(np.argmin(abs(ys - (y0 + y1) / 2)))])
    return ix, iy


def _cg(matvec, b, diag, tol=1e-9, maxiter=20000):
    x = np.zeros_like(b)
    r = b - matvec(x)
    z = r / diag
    p = z.copy()
    rz = r @ z
    bn = np.linalg.norm(b) or 1.0
    for _ in range(maxiter):
        ap = matvec(p)
        alpha = rz / (p @ ap)
        x += alpha * p
        r -= alpha * ap
        if np.linalg.norm(r) / bn < tol:
            return x
        z = r / diag
        rz_new = r @ z
        p = z + (rz_new / rz) * p
        rz = rz_new
    raise RuntimeError("copper solve did not converge")


def path(
    copper: dict,
    net: str,
    source: list[tuple[str, str]],
    sink: list[tuple[str, str]],
    amps: float,
    *,
    oz: dict[str, float],
    temp_c: float,
    plating_mm: float,
    board_mm: float = 1.6,
    pitch: float = 0.25,
    rise_c: float = 10.0,
    relief_mm: float = 1.0,
    terminal_mm: float = 5.0,
) -> dict:
    """Solve one net's copper between the source pads and the sink pads ((ref, pad) pairs) at `amps`.

    oz maps each copper layer name (F.Cu, In1.Cu, ...) to its copper weight; layers spread evenly through board_mm.
    """
    rho = ipc.rho(temp_c)
    layers = [name for name in ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu") if name in oz]
    dz = board_mm / max(len(layers) - 1, 1) * 1e-3  # m between adjacent copper layers
    pads = [p for p in copper["pads"] if p["net"] == net]
    shapes = {lay: [s for s in copper["layers"].get(lay, []) if s["net"] == net] for lay in layers}
    allx = [v[0] for lay in layers for s in shapes[lay] if "outline" in s for v in s["outline"]]
    ally = [v[1] for lay in layers for s in shapes[lay] if "outline" in s for v in s["outline"]]
    allx += [v for p in pads for v in (p["box"][0], p["box"][2])]
    ally += [v for p in pads for v in (p["box"][1], p["box"][3])]
    allx += [v for lay in layers for s in shapes[lay] if "track" in s for v in (s["track"][0][0], s["track"][1][0])]
    ally += [v for lay in layers for s in shapes[lay] if "track" in s for v in (s["track"][0][1], s["track"][1][1])]
    xs = np.arange(min(allx) - pitch, max(allx) + pitch, pitch) + pitch / 2
    ys = np.arange(min(ally) - pitch, max(ally) + pitch, pitch) + pitch / 2
    nx, ny = len(xs), len(ys)
    cu = {}
    for lay in layers:
        grid = _raster_polys([s for s in shapes[lay] if "outline" in s], xs, ys)
        grid |= _raster_tracks([s for s in shapes[lay] if "track" in s], xs, ys)
        for p in pads:
            if lay in p["layers"]:
                ix, iy = _cells_in_box(p["box"], xs, ys)
                grid[np.ix_(ix, iy)] = True
        cu[lay] = grid
    # Node numbering over the copper cells of every layer.
    index = {}
    count = 0
    for lay in layers:
        idx = -np.ones((nx, ny), dtype=np.int64)
        cells = np.nonzero(cu[lay])
        idx[cells] = np.arange(count, count + len(cells[0]))
        count += len(cells[0])
        index[lay] = idx
    ei, ej, eg, etype, eid = [], [], [], [], []  # edges: node, node, conductance, kind (0 layer, 1 barrel), layer or barrel
    for lay in layers:
        g = ipc.OZ_M * oz[lay] / rho  # square cells: sheet conductance
        idx = index[lay]
        for a, b in ((idx[:-1, :], idx[1:, :]), (idx[:, :-1], idx[:, 1:])):
            m = (a >= 0) & (b >= 0)
            ei.append(a[m])
            ej.append(b[m])
            eg.append(np.full(int(m.sum()), g))
            etype.append(np.zeros(int(m.sum()), dtype=np.int64))
            eid.append(np.full(int(m.sum()), layers.index(lay)))
    barrels = [("via", v["xy"], v["drill"], v["diameter"]) for v in copper["vias"] if v["net"] == net]
    barrels += [
        (
            f"pad {p['ref']}-{p['pad']}",
            ((p["box"][0] + p["box"][2]) / 2, (p["box"][1] + p["box"][3]) / 2),
            p["drill"],
            min(p["box"][2] - p["box"][0], p["box"][3] - p["box"][1]),
        )
        for p in pads
        if p["pth"] and p["drill"] > 0
    ]
    # Pads and via lands are solid copper that the grid would otherwise feed through one cell: short every cell in
    # each pad box and each via land to its centre, and leave those cells out of the current-density readings.
    land = {lay: np.zeros((nx, ny), dtype=bool) for lay in layers}
    big = 1.0  # placeholder conductance: these edges are contracted before the solve
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    for _, (x, y), _, dia in barrels:
        disk = np.hypot(gx - x, gy - y) <= max(dia / 2, pitch * 0.75)
        for lay in layers:
            land[lay] |= disk & cu[lay]
    for p in pads:
        x0, y0, x1, y1 = p["box"]
        g = relief_mm
        ix, iy = _cells_in_box((x0 - g, y0 - g, x1 + g, y1 + g), xs, ys)
        for lay in p["layers"]:
            if lay in land:
                land[lay][np.ix_(ix, iy)] |= cu[lay][np.ix_(ix, iy)]
    for lay in layers:
        idx = index[lay]
        lm = land[lay]
        for a, b, ma, mb in ((idx[:-1, :], idx[1:, :], lm[:-1, :], lm[1:, :]), (idx[:, :-1], idx[:, 1:], lm[:, :-1], lm[:, 1:])):
            m = (a >= 0) & (b >= 0) & ma & mb
            ei.append(a[m])
            ej.append(b[m])
            eg.append(np.full(int(m.sum()), big))
            etype.append(np.full(int(m.sum()), 2, dtype=np.int64))
            eid.append(np.full(int(m.sum()), layers.index(lay)))
    for k, (_, (x, y), drill, _) in enumerate(barrels):
        i, j = int(np.argmin(abs(xs - x))), int(np.argmin(abs(ys - y)))
        nodes = [index[lay][i, j] for lay in layers]
        g = (ipc.via_area_mm2(drill, plating_mm) * 1e-6) / (rho * dz)
        for la in range(len(layers) - 1):
            # A barrel joins every layer it passes; one with no copper on a middle layer still conducts through it.
            for lb in range(la + 1, len(layers)):
                if nodes[la] >= 0 and nodes[lb] >= 0 and all(nodes[m] < 0 for m in range(la + 1, lb)):
                    ei.append(np.array([nodes[la]]))
                    ej.append(np.array([nodes[lb]]))
                    eg.append(np.array([g / (lb - la)]))
                    etype.append(np.array([1]))
                    eid.append(np.array([k]))
                    break
    ei, ej, eg = np.concatenate(ei), np.concatenate(ej), np.concatenate(eg)
    etype, eid = np.concatenate(etype), np.concatenate(eid)

    def node_set(pairs):
        out = set()
        for ref, pad in pairs:
            hits = [p for p in pads if p["ref"] == ref and p["pad"] == pad]
            assert hits, ("no pad", ref, pad, "on", net)
            for p in hits:
                ix, iy = _cells_in_box(p["box"], xs, ys)
                for lay in p["layers"]:
                    if lay in index:
                        sel = index[lay][np.ix_(ix, iy)]
                        out |= set(int(v) for v in sel[sel >= 0].ravel())
        return out

    # Contract every land (the short edges) into one node: huge conductances would make the system ill-conditioned.
    rep = np.arange(count)
    short = etype == 2
    si, sj = ei[short], ej[short]
    while True:
        lo = np.minimum(rep[si], rep[sj])
        before = rep.copy()
        np.minimum.at(rep, si, lo)
        np.minimum.at(rep, sj, lo)
        rep = rep[rep]
        if np.array_equal(rep, before):
            break
    keep = ~short & (rep[ei] != rep[ej])
    ci, cj, cg = rep[ei[keep]], rep[ej[keep]], eg[keep]
    src, snk = node_set(source), node_set(sink)
    src_r, snk_r = {int(rep[n]) for n in src}, {int(rep[n]) for n in snk}
    assert not src_r & snk_r, ("source and sink pads are joined by one land", net)
    used = np.unique(np.concatenate([ci, cj, np.array(sorted(src_r | snk_r), dtype=np.int64)]))
    cmap = -np.ones(count, dtype=np.int64)
    cmap[used] = np.arange(len(used))
    nc = len(used)
    ci, cj = cmap[ci], cmap[cj]
    fixed = np.full(nc, np.nan)
    fixed[[cmap[n] for n in src_r]] = 1.0
    fixed[[cmap[n] for n in snk_r]] = 0.0
    free = np.isnan(fixed)
    fmap = -np.ones(nc, dtype=np.int64)
    fmap[free] = np.arange(int(free.sum()))
    nf = int(free.sum())
    vfix = np.nan_to_num(fixed)
    deg = np.bincount(ci, weights=cg, minlength=nc) + np.bincount(cj, weights=cg, minlength=nc)
    diag = deg[free]
    assert (diag > 0).all(), "isolated copper cells"
    b = np.zeros(nf)
    fi, fj = free[ci], free[cj]
    m = fi & ~fj
    b += np.bincount(fmap[ci[m]], weights=cg[m] * vfix[cj[m]], minlength=nf)
    m = fj & ~fi
    b += np.bincount(fmap[cj[m]], weights=cg[m] * vfix[ci[m]], minlength=nf)
    both = fi & fj
    bi, bj, bg = fmap[ci[both]], fmap[cj[both]], cg[both]

    def matvec(x):  # bincount is the fast scatter-add
        return diag * x - np.bincount(bi, weights=bg * x[bj], minlength=nf) - np.bincount(bj, weights=bg * x[bi], minlength=nf)

    vc = vfix.copy()
    vc[free] = _cg(matvec, b, diag, tol=1e-7)
    v = np.zeros(count)
    v[used] = vc
    v = v[rep]  # every cell takes its land's potential
    i_edge = eg * (v[ei] - v[ej])  # A at 1 V
    i_edge[short] = 0.0
    srcm = np.isin(rep, list(src_r))
    total = float(i_edge[srcm[ei] & ~srcm[ej]].sum() - i_edge[srcm[ej] & ~srcm[ei]].sum())
    assert total > 0, ("no current path", net)
    ohm = 1.0 / total
    scale = amps / total  # each edge's current at `amps`
    report = {"net": net, "amps": amps, "ohm": ohm, "drop_v": amps * ohm, "loss_w": amps * amps * ohm, "layers": {}}
    # Every iso-potential contour between the source and the sink is a cross-section all the current passes through: its
    # length (grid edges it cuts, times the pitch, per layer) is that section's width. The shortest one is the narrowest.
    ref_oz = max(oz.values())
    narrow = None
    # Contours that lie wholly within terminal_mm of a source or sink pad are the current converging radially into one
    # pin (its joint and spokes are sized separately), not a section of the pour: they are left out.
    node_xy = np.zeros((count, 2))
    for lay in layers:
        ii, jj = np.nonzero(index[lay] >= 0)
        node_xy[index[lay][ii, jj]] = np.column_stack([xs[ii], ys[jj]])
    term = [p for p in pads if (p["ref"], p["pad"]) in set(source) | set(sink)]
    near = np.full(count, np.inf)
    for p in term:
        x0, y0, x1, y1 = p["box"]
        dx = np.maximum(np.maximum(x0 - node_xy[:, 0], 0), node_xy[:, 0] - x1)
        dy = np.maximum(np.maximum(y0 - node_xy[:, 1], 0), node_xy[:, 1] - y1)
        near = np.minimum(near, np.hypot(dx, dy))
    for phi in np.linspace(0.02, 0.98, 49):
        crossing = (etype == 0) & (((v[ei] < phi) & (v[ej] >= phi)) | ((v[ej] < phi) & (v[ei] >= phi)))
        if not crossing.any() or np.max(np.minimum(near[ei[crossing]], near[ej[crossing]])) < terminal_mm:
            continue
        widths = {lay: float(np.count_nonzero(crossing & (eid == layers.index(lay)))) * pitch for lay in layers}
        eq = sum(w * oz[lay] / ref_oz for lay, w in widths.items())
        if eq > 0 and (narrow is None or eq < narrow[0]):
            narrow = (eq, widths)
    if narrow:
        area_mm2 = narrow[0] * ipc.OZ_M * ref_oz * 1e3
        report["narrowest_section"] = {
            "width_mm_at_oz": round(narrow[0], 2),
            "oz": ref_oz,
            "per_layer_mm": {k: round(w, 2) for k, w in narrow[1].items()},
            "rise_c": round(rise_for(amps, narrow[0], ref_oz), 1),
            "ipc2152_width_mm": round(ipc.ipc2152_width(amps, ref_oz, rise_c), 2),
            "area_mm2": round(area_mm2, 3),
        }
    for lay in layers:
        lm = land[lay].ravel()
        node_land = np.zeros(count, dtype=bool)
        node_land[index[lay].ravel()[index[lay].ravel() >= 0]] = lm[index[lay].ravel() >= 0]
        m = (etype == 0) & (eid == layers.index(lay)) & ~node_land[ei] & ~node_land[ej]
        if not m.any():
            continue
        j_max = float(np.max(abs(i_edge[m]))) * scale / (pitch * 1e-3 * ipc.OZ_M * oz[lay])  # A/m^2
        width = amps / (j_max * ipc.OZ_M * oz[lay]) * 1e3 if j_max > 0 else math.inf  # mm
        rise = rise_for(amps, width, oz[lay])
        report["layers"][lay] = {"narrowest_mm": round(width, 2), "rise_c": round(rise, 1)}
    via_i = {}
    for k in np.nonzero(etype == 1)[0]:
        via_i[int(eid[k])] = max(via_i.get(int(eid[k]), 0.0), abs(float(i_edge[k])) * scale)
    worst = max(via_i.items(), key=lambda kv: kv[1], default=(None, 0.0))
    report["barrels"] = len(barrels)
    report["max_barrel_amps"] = round(worst[1], 2)
    if worst[0] is not None:
        kind, xy, _, _ = barrels[worst[0]]
        report["max_barrel"] = f"{kind} at {tuple(round(c, 2) for c in xy)}"
    report["barrel_limit_amps"] = round(min((ipc.via_amps(d, plating_mm, rise_c) for _, _, d, _ in barrels), default=0.0), 2)
    report["ohm"] = round(ohm, 6)
    report["drop_v"] = round(report["drop_v"], 4)
    report["loss_w"] = round(report["loss_w"], 3)
    return report


def rise_for(amps: float, width_mm: float, oz: float) -> float:
    """IPC-2152 rise (C) of a conductor width_mm wide in copper of weight oz carrying amps (bisection on the fit)."""
    if not math.isfinite(width_mm):
        return 0.0
    area = width_mm * ipc.OZ_M * oz * 1e3  # mm^2
    lo, hi = 0.01, 500.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if ipc.ipc2152_amps(area, mid) < amps:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def load(path_: Path) -> dict:
    return json.loads(Path(path_).read_text())
