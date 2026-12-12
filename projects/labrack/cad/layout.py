"""Lab rack: the Sysracks SRF 22.6.10 against the garage wall, cooled by outside air.

Run with ``hwkit cad`` (``make cad BUILD=labrack``). Builds the assembly, exports the
library models this build owns, and writes models/labrack-report.json: rack units,
duct and wall-opening positions, the air path around the shelf, the airflow and
heat estimate, the louver and duct velocities and the electrical load.

The cabinet is sealed. Four Orion OA280EC fans sit outside it, in four 12 x 12 in
openings in the garage wall: two intake fans low and two exhaust fans high, each
pair in adjacent stud bays under one room-side hood. Each hood has one 14 in spigot,
and a short straight flex duct joins it to a 14 in collar on the cabinet's rear
door. Air enters the rear of the cabinet low, below the shelf, goes round the shelf
deck through the front, rear and side gaps, rises through the GPU lab node and
leaves through the high collar.

The GPU lab node is not modeled here: it is a keepout box over the shelf deck, sized
from the gpulab build's fit report. Its shelf (the Hammond RSUS1931BK1) is modeled
from the shared hwkit component.

Coordinates (mm): X across the cabinet from its left side seen from the front, Y from
the cabinet's outer front face toward the wall, Z up from the cabinet's underside.
"""

from __future__ import annotations

import itertools
import json
import math
import tomllib

import cadquery as cq

from hwkit import paths, spec
from hwkit.components import hammond_shelf
from hwkit.registry import classify_assembly

OUT = paths.MODELS
OUT.mkdir(parents=True, exist_ok=True)

CAB = spec.get("sysracks-srf-22-6-10")
FAN = spec.get("orion-oa280ec-22-1tb24a")
SHELF = spec.get("hammond-rsus1931bk1")
HOOD = spec.get("labrack-fan-hood")
COLLAR = spec.get("duct-start-collar-14in")
DUCT = spec.get("flex-duct-14in")
MAINS = spec.get("mains-power")

U = 44.45  # EIA-310 rack unit
INCH = 25.4

# --- Owner's layout decisions (not part dimensions) ---------------------------------------------
WALL_OPENING = 12 * INCH  # 12 x 12 in fan openings, one per stud bay
STUD_PITCH = 16 * INCH  # 16 in on-centre framing: the two openings of a pair sit in adjacent bays (assumed)
WALL_THICKNESS = 140.0  # 2x4 stud, sheathing, siding and drywall (assumed; measure the wall)
REAR_GAP = 450.0  # cabinet rear face to the wall's room-side face: hood, duct and collar
DOOR_MARGIN = 20.0  # collar flange to the edge of the rear door's flat steel
DUCT_SLACK_MIN = 50.0  # free flex duct between the two spigot ends, so the cabinet can be pushed into place
FANS_PER_SIDE = 2
LOUVER_FREE_AREA = 0.5  # fraction of a 12 x 12 in louver face that is open (typical stamped louver, allowance)
LOUVER_VELOCITY_MAX = 600.0  # fpm: above this a louver whistles and pulls in rain
DUCT_VELOCITY_MAX = 1200.0  # fpm: quiet residential duct limit (allowance)
DESIGN_TARGET_W = 10000.0  # owner's goal: cool what the two 30 A circuits can feed
CFM_PER_W_C = 1 / 1.76  # sea-level air: W = CFM x dT(C) / 1.76

# --- Cabinet ----------------------------------------------------------------------------------------
CW, CD, CH = CAB.dim("outer_width"), CAB.dim("outer_depth"), CAB.dim("outer_height")
T = CAB.dim("panel_thickness")
TD = CAB.dim("rear_door_sheet_thickness")
RAIL_Z0 = CAB.dim("rail_bottom_height")
RAIL_H = CAB.dim("rail_height")
RAIL_OPEN = CAB.dim("rail_opening")
RAIL_FLANGE = CAB.dim("rail_flange_width")
RAIL_SHEET = CAB.dim("rail_sheet_thickness")
YF = CAB.dim("front_rail_setback")
POST_DEPTH = next(p for p in CAB.provides if p["type"] == "rack-post-depth")["value"]
U_COUNT = int(CAB.dim("rack_units"))
assert abs(U_COUNT * U - RAIL_H) < 0.5, ("rail height is not the cabinet's rack units", U_COUNT, RAIL_H)
assert POST_DEPTH <= CAB.dim("rail_depth_max"), ("rails set deeper than the cabinet allows", POST_DEPTH)
lo, hi = hammond_shelf.MOUNT_DEPTH_RANGE
assert lo <= POST_DEPTH <= hi, ("rail spacing outside the shelf's range", POST_DEPTH, (lo, hi))


def box(w, d, h, x, y, z):
    return cq.Workplane("XY").box(w, d, h, centered=(False, False, False)).translate((x, y, z))


def y_cylinder(diameter, length, x, y, z):
    """Cylinder along +Y from (x, y, z), its axis through x, z."""
    return cq.Workplane("XZ", origin=(x, y, z)).circle(diameter / 2).extrude(-length)


def y_tube(outer, inner, length, x, y, z):
    return y_cylinder(outer, length, x, y, z).cut(y_cylinder(inner, length, x, y, z))


solids: dict[str, cq.Workplane] = {}
colors: dict[str, cq.Color] = {}
STEEL = cq.Color(0.30, 0.31, 0.34, 0.25)

assert HOOD.dim("fan_hole_diameter") / 2 + FAN.dim("mount_hole_thread") < FAN.dim("mount_hole_circle") / 2, (
    "hood fan hole cuts the M6 holes"
)

solids["cabinet_side_left"] = box(T, CD, CH, 0, 0, 0)
solids["cabinet_side_right"] = box(T, CD, CH, CW - T, 0, 0)
solids["cabinet_roof"] = box(CW - 2 * T, CD, T, T, 0, CH - T)
solids["cabinet_floor"] = box(CW - 2 * T, CD, T, T, 0, 0)
solids["cabinet_front_door"] = box(CW - 2 * T, T, CH - 2 * T, T, 0, T)
for n in ("side_left", "side_right", "roof", "floor", "front_door"):
    colors[f"cabinet_{n}"] = STEEL

# Rails: front and rear pairs of mounting flanges beside the 19 in opening, POST_DEPTH apart.
y_rear_rail = YF + POST_DEPTH + RAIL_SHEET  # the shelf's rear bracket sits on the rear rail's front face
for side, x in (("left", CW / 2 - RAIL_OPEN / 2 - RAIL_FLANGE), ("right", CW / 2 + RAIL_OPEN / 2)):
    for end, y in (("front", YF - RAIL_SHEET), ("rear", y_rear_rail)):
        solids[f"cabinet_rail_{end}_{side}"] = box(RAIL_FLANGE, RAIL_SHEET, RAIL_H, x, y, RAIL_Z0)
        colors[f"cabinet_rail_{end}_{side}"] = cq.Color(0.55, 0.55, 0.58)
inner_rear = CD - TD
assert y_rear_rail + RAIL_SHEET < inner_rear, "rear rails behind the rear door"

# --- Collars on the rear door, wall openings level with them -----------------------------------------
flange = COLLAR.dim("flange_diameter")
z_intake = CAB.dim("rear_door_clear_bottom") + flange / 2 + DOOR_MARGIN
z_exhaust = CAB.dim("rear_door_clear_top") - flange / 2 - DOOR_MARGIN
assert z_exhaust - z_intake >= flange + DOOR_MARGIN, "the two collars overlap on the rear door"
assert flange + 2 * DOOR_MARGIN <= CAB.dim("rear_door_clear_width"), ("collar flange wider than the rear door's flat steel", flange)
x_mid = CW / 2
door = box(CW - 2 * T, TD, CH - 2 * T, T, CD - TD, T)
for z in (z_intake, z_exhaust):
    door = door.cut(y_cylinder(COLLAR.dim("hole_diameter"), TD, x_mid, CD - TD, z))
solids["cabinet_rear_door"] = door
colors["cabinet_rear_door"] = STEEL

spigot_d = COLLAR.dim("spigot_diameter")
sheet = COLLAR.dim("sheet_thickness")
for side, z in (("intake", z_intake), ("exhaust", z_exhaust)):
    ring = y_tube(flange, spigot_d, sheet, x_mid, CD, z)
    spigot = y_tube(spigot_d, spigot_d - 2 * sheet, COLLAR.dim("spigot_length"), x_mid, CD, z)
    solids[f"collar_{side}"] = ring.union(spigot)
    colors[f"collar_{side}"] = cq.Color(0.75, 0.76, 0.78)

# --- Garage wall, fans and hoods -----------------------------------------------------------------------
y_wall = CD + REAR_GAP  # room-side face of the wall
opening_x = [x_mid - STUD_PITCH / 2, x_mid + STUD_PITCH / 2]
assert STUD_PITCH - WALL_OPENING >= 1.5 * INCH, "openings leave no stud between them"
fan_w, fan_h, fan_d = FAN.dim("width"), FAN.dim("height"), FAN.dim("depth")
assert fan_w <= WALL_OPENING and fan_h <= WALL_OPENING, ("fan larger than the wall opening", fan_w, WALL_OPENING)
assert fan_d <= WALL_THICKNESS, ("fan deeper than the wall", fan_d, WALL_THICKNESS)
# The mounting circle lies inside the opening, so the fan bolts to the hood's back plate, not the framing,
# and the plate's fan hole must leave steel or plywood round the M6 holes.
assert FAN.dim("mount_hole_circle") / 2 < WALL_OPENING / 2, "mounting circle outside the opening"

wall_x0, wall_x1 = opening_x[0] - WALL_OPENING, opening_x[1] + WALL_OPENING
wall_z1 = z_exhaust + WALL_OPENING
wall = box(wall_x1 - wall_x0, WALL_THICKNESS, wall_z1, wall_x0, y_wall, 0)

plate = HOOD.dim("plate_thickness")
margin = HOOD.dim("margin")
hood_depth = HOOD.dim("depth")
hood_w = STUD_PITCH + WALL_OPENING + 2 * margin
hood_h = WALL_OPENING + 2 * margin
assert hood_h >= spigot_d + 2 * plate, ("hood face too short for the 14 in spigot", hood_h)
hood_front = y_wall - hood_depth
for side, z in (("intake", z_intake), ("exhaust", z_exhaust)):
    for n, x in enumerate(opening_x, start=1):
        wall = wall.cut(box(WALL_OPENING, WALL_THICKNESS, WALL_OPENING, x - WALL_OPENING / 2, y_wall, z - WALL_OPENING / 2))
        solids[f"orion_{side}_{n}"] = box(fan_w, fan_d, fan_h, x - fan_w / 2, y_wall, z - fan_h / 2)
        colors[f"orion_{side}_{n}"] = cq.Color(0.35, 0.55, 0.85) if side == "intake" else cq.Color(0.85, 0.45, 0.25)
    outer = box(hood_w, hood_depth, hood_h, x_mid - hood_w / 2, hood_front, z - hood_h / 2)
    inner = box(
        hood_w - 2 * plate,
        hood_depth - 2 * plate,
        hood_h - 2 * plate,
        x_mid - hood_w / 2 + plate,
        hood_front + plate,
        z - hood_h / 2 + plate,
    )
    hood = outer.cut(inner)
    for x in opening_x:
        hood = hood.cut(y_cylinder(HOOD.dim("fan_hole_diameter"), plate, x, y_wall - plate, z))
    hood = hood.cut(y_cylinder(spigot_d - 2 * sheet, plate, x_mid, hood_front, z))
    hood = hood.union(y_tube(spigot_d, spigot_d - 2 * sheet, HOOD.dim("spigot_length"), x_mid, hood_front - HOOD.dim("spigot_length"), z))
    solids[f"hood_{side}"] = hood
    colors[f"hood_{side}"] = cq.Color(0.62, 0.52, 0.38)
solids["garage_wall"] = wall
colors["garage_wall"] = cq.Color(0.85, 0.83, 0.78, 0.35)

# Ducts: over both spigots, flange to hood face.
duct_y0 = CD + sheet
duct_y1 = hood_front
spigot_gap = (hood_front - HOOD.dim("spigot_length")) - (CD + COLLAR.dim("spigot_length"))
assert spigot_gap >= DUCT_SLACK_MIN, ("spigots too close to fit the duct", round(spigot_gap, 1))
assert abs(DUCT.dim("inner_diameter") - spigot_d) < 1e-6, "duct and spigot sizes differ"
for side, z in (("intake", z_intake), ("exhaust", z_exhaust)):
    d_in = DUCT.dim("inner_diameter")
    solids[f"duct_{side}"] = y_tube(d_in + 2 * DUCT.dim("wall_allowance"), d_in, duct_y1 - duct_y0, x_mid, duct_y0, z)
    colors[f"duct_{side}"] = cq.Color(0.80, 0.80, 0.82, 0.6)

# --- Shelf and the GPU lab node ---------------------------------------------------------------------
fit = json.loads((paths.PROJECTS / "gpulab" / "models" / "gpulab-fit-report.json").read_text())
deck_w, deck_d = SHELF.dim("deck_width"), SHELF.dim("deck_depth")
assert [round(v, 3) for v in fit["deck_mm"]] == [round(deck_w, 3), round(deck_d, 3)], "gpulab deck differs from the shelf spec"
node_h = fit["max_component_z_mm"]
deck_t = SHELF.dim("sheet_thickness")
shelf_local = {"Hammond_deck": box(deck_w, deck_d, deck_t, 0, 0, -deck_t)}
shelf_local.update(hammond_shelf.envelope_parts(deck_w, deck_d, deck_t))
shelf_bottom = min(s.val().BoundingBox().zmin for s in shelf_local.values())  # below the deck top
shelf_top = max(s.val().BoundingBox().zmax for s in shelf_local.values())

# Lowest rack unit whose bottom clears the top of the intake collar, so the intake air
# spreads under the deck instead of hitting its rear fold.
intake_top = z_intake + spigot_d / 2
shelf_u = math.ceil((intake_top - RAIL_Z0) / U) + 1
z_deck = RAIL_Z0 + (shelf_u - 1) * U - shelf_bottom
x_deck = CW / 2 - deck_w / 2
for name, s in shelf_local.items():
    solids[name] = s.translate((x_deck, YF, z_deck))
    colors[name] = cq.Color(0.24, 0.27, 0.30)
solids["gpulab_node_envelope"] = box(deck_w, deck_d, node_h, x_deck, YF, z_deck)
colors["gpulab_node_envelope"] = cq.Color(0.20, 0.65, 0.35, 0.35)
node_top = z_deck + node_h
top_u = math.ceil((node_top - RAIL_Z0) / U)
assert top_u <= U_COUNT, ("GPU lab node above the top rack unit", top_u)
assert node_top < CH - T, "GPU lab node above the roof"
deck_rear = YF + deck_d
assert deck_rear < inner_rear, ("shelf deck hits the rear door", deck_rear, inner_rear)
assert YF + hammond_shelf.MOUNT_DEPTH_RANGE[1] <= y_rear_rail, "shelf's rear bracket behind the rear rail"

# --- Checks ---------------------------------------------------------------------------------------
for name, shape in solids.items():
    assert shape.val().isValid(), name
pairs = 0
for (a, sa), (b, sb) in itertools.combinations(solids.items(), 2):
    common = sa.intersect(sb)
    vol = sum(s.Volume() for s in common.solids().vals())
    assert vol < 1e-3, ("collision", a, b, round(vol, 3))
    pairs += 1

assembly = cq.Assembly(name="labrack")
for name, shape in solids.items():
    assembly.add(shape, name=name, color=colors[name])
assembly.save(str(paths.ASSEMBLY_STEP))
bom = classify_assembly(assembly)
assert not bom["errors"], bom["errors"]

# --- System load checks against the equipment specs ----------------------------------------------
gpulab_psu = spec.load_library()["corsair-ws3000"]
psu_w = next(r["load"] for r in gpulab_psu.requires if r["type"] == "ac-power")
system = spec.system_spec()
for typ in ("ac-power", "cabinet-heat-removal"):
    declared = next(r["load"] for r in system["requires"] if r["type"] == typ)
    assert declared == psu_w, f"system.toml {typ} load {declared} != gpulab WS3000 {psu_w}; update system.toml"
gpulab_psu_use = tomllib.loads((paths.PROJECTS / "gpulab" / "parts" / "corsair-ws3000.toml").read_text())
assert gpulab_psu_use["part"] == "purchased/corsair-ws3000", "gpulab changed its PSU; update system.toml"

# --- Report ---------------------------------------------------------------------------------------
heat = next(p for p in FAN.provides if p["type"] == "cabinet-heat-removal")
derate = heat["derate"]
free_air_side = FANS_PER_SIDE * FAN.dim("airflow")  # intake and exhaust pairs in series: one side's worth
est_cfm = free_air_side * derate
load_w = psu_w
duct_area_ft2 = math.pi / 4 * (spigot_d / INCH / 12) ** 2
louver_free_ft2 = FANS_PER_SIDE * (WALL_OPENING / INCH / 12) ** 2 * LOUVER_FREE_AREA


def cfm_for(watts, rise):
    return watts / rise / CFM_PER_W_C


inner_w = CW - 2 * T
shelf_overall_w = hammond_shelf.OVERALL_WIDTH
path_mm2 = {
    "front_gap": inner_w * (YF - RAIL_SHEET - T),
    "rear_gap": inner_w * (inner_rear - deck_rear),
    "side_gaps": (inner_w - shelf_overall_w) * deck_d,
}
path_ft2 = sum(path_mm2.values()) / (INCH * 12) ** 2
assert path_ft2 >= duct_area_ft2, ("air path round the shelf smaller than the duct", round(path_ft2, 3), round(duct_area_ft2, 3))

mass = {
    "cabinet": CAB.dim("mass"),
    "gpulab_shelf_and_node": fit["shelf_mass_kg"],
}
report = {
    "status": "preliminary design; nothing bought, cut or measured. Door, rail and wall positions are allowances",
    "cabinet": {
        "model": CAB.name,
        "outer_mm": [CW, CD, CH],
        "rail_spacing_mm": POST_DEPTH,
        "front_rail_from_front_mm": YF,
        "rail_bottom_mm": RAIL_Z0,
    },
    "rack_units": {
        "intake_zone": f"U1-U{shelf_u - 1}: keep empty; the intake air spreads under the shelf",
        "gpulab_shelf": f"U{shelf_u}-U{top_u} (shelf brackets U{shelf_u}-U{shelf_u + 1}, node to {node_h} mm above the deck)",
        "free": f"U{top_u + 1}-U{U_COUNT}" if top_u < U_COUNT else "none",
        "deck_top_mm": round(z_deck, 1),
        "node_top_mm": round(node_top, 1),
    },
    "rear_door_collars": {
        "hole_diameter_mm": COLLAR.dim("hole_diameter"),
        "centre_from_left_mm": round(x_mid, 1),
        "intake_centre_height_mm": round(z_intake, 1),
        "exhaust_centre_height_mm": round(z_exhaust, 1),
        "basis": "heights above the cabinet's underside, from the rear door's flat-steel allowances; measure the door first",
    },
    "wall": {
        "opening_mm": WALL_OPENING,
        "opening_centres_from_cabinet_centre_mm": [round(x - x_mid, 1) for x in opening_x],
        "intake_centre_height_mm": round(z_intake, 1),
        "exhaust_centre_height_mm": round(z_exhaust, 1),
        "cabinet_rear_to_wall_mm": REAR_GAP,
        "hood_mm": [round(hood_w, 1), hood_depth, round(hood_h, 1)],
        "free_duct_between_spigots_mm": round(spigot_gap, 1),
        "basis": (
            "openings in adjacent stud bays at 16 in centres, level with the collars; "
            "heights above the cabinet's underside (casters on the floor)"
        ),
    },
    "air_path_round_shelf": {
        "front_gap_ft2": round(path_mm2["front_gap"] / (INCH * 12) ** 2, 3),
        "rear_gap_ft2": round(path_mm2["rear_gap"] / (INCH * 12) ** 2, 3),
        "side_gaps_ft2": round(path_mm2["side_gaps"] / (INCH * 12) ** 2, 3),
        "total_ft2": round(path_ft2, 3),
        "duct_ft2": round(duct_area_ft2, 3),
        "basis": "gross gaps; rails, cables and the shelf slides block part of them",
    },
    "airflow": {
        "fans_per_side": FANS_PER_SIDE,
        "free_air_per_side_cfm": free_air_side,
        "derate": derate,
        "estimated_cfm": est_cfm,
        "evidence": (
            "allowance: free-air rating, intake and exhaust pairs in series count once, derated for louvers, filter, ducts and the shelf"
        ),
        "heat_removal_w": {f"{dt}C_rise": round(est_cfm * dt * CFM_PER_W_C) for dt in (10, 15, 20)},
        "current_load_w": load_w,
        "cfm_needed_current_load": {f"{dt}C_rise": round(cfm_for(load_w, dt)) for dt in (10, 15, 20)},
        "cfm_needed_design_target": {f"{dt}C_rise": round(cfm_for(DESIGN_TARGET_W, dt)) for dt in (10, 15, 20)},
        "design_target_w": DESIGN_TARGET_W,
    },
    "velocities_fpm": {
        "duct_at_estimated_cfm": round(est_cfm / duct_area_ft2),
        "duct_limit": DUCT_VELOCITY_MAX,
        "louver_free_area_ft2_per_side": round(louver_free_ft2, 2),
        "louver_at_estimated_cfm": round(est_cfm / louver_free_ft2),
        "louver_at_current_load_15C": round(cfm_for(load_w, 15) / louver_free_ft2),
        "louver_limit": LOUVER_VELOCITY_MAX,
        "basis": f"12 x 12 in louver faces with {LOUVER_FREE_AREA:.0%} free area (allowance)",
    },
    "electrical": {
        "fans_w": FAN.quantity * FAN.dim("power"),
        "fans_a_at_240v": round(FAN.quantity * FAN.dim("power") / 240, 2),
        "gpulab_w": psu_w,
        "circuit_capacity_w": next(p["capacity"] for p in MAINS.provides if p["type"] == "ac-power"),
        "circuit_continuous_w": next(p["capacity"] * p["derate"] for p in MAINS.provides if p["type"] == "ac-power"),
        "circuit_a_w": psu_w + FAN.quantity * FAN.dim("power"),
    },
    "mass_kg": {**mass, "total": round(sum(mass.values()), 1), "cabinet_rating": CAB.dim("load_rating")},
    "collision_pairs_checked": pairs,
}
assert report["electrical"]["circuit_a_w"] <= report["electrical"]["circuit_continuous_w"], "circuit A over its continuous rating"
(OUT / "labrack-report.json").write_text(json.dumps(report, indent=2) + "\n")
print(
    "cad: lab rack,",
    len(solids),
    "instances,",
    pairs,
    "pairs checked; shelf at U",
    shelf_u,
    "; est.",
    round(est_cfm),
    "CFM,",
    report["airflow"]["heat_removal_w"],
    "| louver",
    report["velocities_fpm"]["louver_at_estimated_cfm"],
    "fpm",
)
