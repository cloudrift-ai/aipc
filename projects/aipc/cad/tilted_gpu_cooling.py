"""GPU shroud: a close sleeve round the four MI50s with an integral tilted fan panel. Dimensions in mm.

The shroud stands flush against the rear face of Berserk's printed motherboard holder, which fixes its
place relative to the cards (holder -> PCB edge -> slots). A foam-lined sleeve hugs the top and sides of
the four-card box, a sill behind the PCB edge closes the gap under the cards, and the fan screws into
heat-set inserts in the rear panel. It also holds the cards upright: their brackets and rods are not used.
Fit prototype until the gauge and the first print are dry-fitted.
"""
import math
from functools import lru_cache
import cadquery as cq
import berserk_platform as bp
import atx_shelf_mounts as atx_mount
from hwkit import spec

_GPU = spec.get('amd-instinct-mi50-32gb')
_FAN = spec.get('sanyo-denki-9gv1412p1g001')
_INSERT = spec.get('heat-set-insert-m4x8-1')
FAN_SIZE, FAN_DEPTH, FAN_FLANGE, PITCH = _FAN.dim('size'), _FAN.dim('depth'), _FAN.dim('flange_thickness'), _FAN.dim('hole_pitch')
FAN_HOLE = _FAN.dim('hole_diameter')
OPENING = 138.0                     # San Ace inlet vent: 147 mm diameter within a 138 mm square
INSERT_HOLE, INSERT_D, INSERT_L = _INSERT.dim('hole_diameter'), _INSERT.dim('outer_diameter'), _INSERT.dim('length')

# --- The card box -------------------------------------------------------------------------------
GPU_Z0 = 24.0                       # card body bottom above the deck (the layout places the cards here)
GPU_TOP = GPU_Z0 + _GPU.dim('height')
GPU_END_Y = bp.REAR_Y               # card bodies end at the PCB edge
GPU_X0 = min(bp.GPU_BODY_X.values())
GPU_X1 = max(bp.GPU_BODY_X.values()) + _GPU.dim('thickness')
CX = (GPU_X0 + GPU_X1)/2

# --- Sleeve -------------------------------------------------------------------------------------
WALL = 3.2
FOAM_GAP = 3.0                      # compressed foam tape between the sleeve and the cards, every side
INNER_W = GPU_X1 - GPU_X0 + 2*FOAM_GAP
WIDTH = INNER_W + 2*WALL
X0 = CX - WIDTH/2
ROOF_IN = GPU_TOP + FOAM_GAP        # roof inside face over the cards
ROOF_FRONT_Y = GPU_END_Y - 44.0     # sleeve reach over the cards
ROOF_FLARE_Y = GPU_END_Y - 23.0     # the foam band ends here and the roof starts up to the fan
SIDE_FRONT_Y, SIDE_LOW_Z = GPU_END_Y - 16.0, 20.0  # lower front corner of the side walls
SILL_Y, SILL_TOP, SILL_Z0 = GPU_END_Y + FOAM_GAP, GPU_Z0 + 5.0, 7.0  # over the 6 mm holder, up past the card bottoms

# --- Fan panel ----------------------------------------------------------------------------------
# The fan axis rises ANGLE above horizontal. The fan sits wholly in front of Kenshin's RAM (the layout
# asserts it), so it can hang lower than the RAM tops. Print: fan face down, every face within 45
# degrees of the fan axis.
ANGLE = 20.0
FACE_Y, FACE_Z = 370.0, 116.0       # fan face centre
PANEL_T = 4.0
PANEL = 10.0                        # local t of the fan face; the panel datum (t=0) is inside the chamber
# Panel edges along the panel from the fan centre: the top keeps the sloping roof's inside off the fan
# opening (asserted), the bottom shortens the rear foot.
PANEL_TOP, PANEL_BOTTOM = 78.0, -94.0
FAN_SCREW_L, FAN_WASHER_T = 12.0, 1.0  # M4x12 + OD9x1 washer: 7 mm into the 8.1 mm insert
BOSS_D, BOSS_H = INSERT_HOLE + 2*4.0, INSERT_L + 1.0  # 4 mm of wall round the insert hole, 1 mm of melt room
assert PANEL_T <= BOSS_H <= PANEL, (PANEL_T, BOSS_H)

# --- Base and shelf bolts -----------------------------------------------------------------------
HOLDER_REAR_Y = bp.REAR_Y + 16.5    # rear face of Berserk's motherboard holder (asserted in the layout)
BASE_Y, BASE_T = HOLDER_REAR_Y, 6.0
RAMP_ANGLE = 22.0                   # chamber floor falls rearward from the sill; 20 + 22 = 42 degrees in print
# The slots reach the earlier hood's planned holes (Y375 outer, Y380.5 centre) and those of a hood that
# was bolted down against the holder (4.8 mm further forward), so holes already in the deck can be reused.
SLOT_TRAVEL, SLOT_WIDTH = 4.0, 5.5
SLOT_LENGTH = 2*SLOT_TRAVEL + 4.5
ANCHORS = ((CX-55.0, 372.5), (CX+55.0, 372.5), (CX, 376.5))
WASHER_D = 12.0
WELL_W, WELL_L = WASHER_D + 2.5, WASHER_D + 2*SLOT_TRAVEL + 1.0

# --- Relief for Berserk's mini-jack plugs -------------------------------------------------------
# The plugs run rearward from the board's I/O beside the fourth card. The owner cut the first print for
# them and the second fitted with its wall behind a 60-degree line (2026-12-04). The relief keeps all of
# that line's free space; the wall steps in behind the card instead, so the chamber stays closed. It is
# open at the bottom, so the shroud can be lowered over plugs already in the board, and reaches above the
# rear I/O aperture (ATX: about Z57.5), where the side wall starts again.
IO_X0 = atx_mount.io_keepout('Berserk')['x_range_mm'][0]
RELIEF_Z = (0.0, 60.0)
PLUG_Z0 = 8.0                       # lowest plug body in the fitted space
CORNER = 3.0                        # 45-degree stiffening chamfer where the side walls meet the fan panel
FITTED_LINE = lambda z: 367.0 - z/math.tan(math.radians(60.0))  # the second hood's mouth edge
CHEEK_Y0 = SILL_Y

SA, CA = math.sin(math.radians(ANGLE)), math.cos(math.radians(ANGLE))
# Fan axis A=(0,CA,SA); the panel's up direction is U=(0,-SA,CA). Panel datum centre (t=0):
CY, CZ = FACE_Y - PANEL*CA, FACE_Z - PANEL*SA


def place(shape):
    # Local XY is the fan face, Z is airflow. Local +Y points down the panel, so v in point() is -Y here.
    return shape.rotate((0,0,0),(1,0,0),ANGLE-90).translate((CX,CY,CZ))


def point(x,v,t=0):
    # v along U (panel up), t along A (fan axis).
    return [CX+x,CY-SA*v+CA*t,CZ+CA*v+SA*t]


def yz(v,t):
    return tuple(point(0,v,t)[1:])


def normalize(shape):
    b=shape.val().BoundingBox();return shape.translate((-b.xmin,-b.ymin,-b.zmin))


def face_down(shape):
    # Fan-facing surface down, turned 90deg on the bed.
    s=shape.translate((-CX,-CY,-CZ)).rotate((0,0,0),(1,0,0),90-ANGLE)
    return normalize(s.rotate((0,0,0),(1,0,0),180).rotate((0,0,0),(0,0,1),90))


def fan_envelope():
    return place(cq.Workplane('XY').rect(FAN_SIZE,FAN_SIZE).extrude(FAN_DEPTH).translate((0,0,PANEL)))


def opening_2d(depth):
    return cq.Workplane('XY').rect(OPENING,OPENING).extrude(depth).intersect(cq.Workplane('XY').circle(73.5).extrude(depth))


def fan():
    f=cq.Workplane('XY').rect(FAN_SIZE,FAN_SIZE).extrude(FAN_FLANGE).cut(opening_2d(FAN_FLANGE))
    for x in (-PITCH/2,PITCH/2):
        for y in (-PITCH/2,PITCH/2):f=f.cut(cq.Workplane('XY').center(x,y).circle(FAN_HOLE/2).extrude(FAN_FLANGE))
    barrel=cq.Workplane('XY').circle(70).circle(67).extrude(FAN_DEPTH)
    return place(f.union(f.translate((0,0,FAN_DEPTH-FAN_FLANGE))).union(barrel).translate((0,0,PANEL)))


def prism(points,x,width):
    return cq.Workplane('YZ',origin=(x,0,0)).polyline(points).close().extrude(width)


def meet(p,q,r,s):
    """Intersection of the lines p-q and r-s."""
    (x1,y1),(x2,y2),(x3,y3),(x4,y4)=p,q,r,s
    d=(x1-x2)*(y3-y4)-(y1-y2)*(x3-x4);a=x1*y2-y1*x2;b=x3*y4-y3*x4
    return ((a*(x3-x4)-(x1-x2)*b)/d,(a*(y3-y4)-(y1-y2)*b)/d)


def inward(p,q,d):
    """Line p-q moved d to its right (into the outline, which runs clockwise seen with Y right, Z up)."""
    L=math.dist(p,q);n=((q[1]-p[1])/L*d,-(q[0]-p[0])/L*d)
    return (p[0]+n[0],p[1]+n[1]),(q[0]+n[0],q[1]+n[1])


def profiles():
    """Outer and inner side profiles (Y, Z)."""
    top,bottom=yz(PANEL_TOP,PANEL),yz(PANEL_BOTTOM,PANEL)
    # The rear foot leans rearward going up, 45 degrees from the fan axis, so it prints without support.
    base_end=(bottom[0]-bottom[1]*math.tan(math.radians(45.0-ANGLE)),0.0)
    flare=(ROOF_FLARE_Y,ROOF_IN+WALL)
    outer=[(ROOF_FRONT_Y,ROOF_IN+WALL),flare,top,bottom,base_end,
           (BASE_Y,0),(BASE_Y,SILL_Z0),(SILL_Y,SILL_Z0),(SIDE_FRONT_Y,SIDE_LOW_Z)]
    assert math.degrees(math.atan2(top[1]-flare[1],top[0]-flare[0]))-ANGLE<=45.0,'roof flare overhangs in print'
    assert ANGLE+RAMP_ANGLE<=45.0,'chamber floor overhangs in print'
    roof,back=inward(flare,top,WALL),inward(bottom,base_end,WALL)
    inside=(yz(1,PANEL-PANEL_T),yz(0,PANEL-PANEL_T))
    ramp0=(SILL_Y+2.0,SILL_TOP)
    ramp=(ramp0,(ramp0[0]+100,ramp0[1]-100*math.tan(math.radians(RAMP_ANGLE))))
    corner=meet(*roof,*inside)
    assert (corner[1]-CZ)*CA-(corner[0]-CY)*SA>=OPENING/2,'roof covers the fan opening at the panel'
    inner=[(ROOF_FRONT_Y-20,ROOF_IN),meet((0,ROOF_IN),(1,ROOF_IN),*roof),corner,
           meet(*inside,*back),meet(*back,*ramp),ramp0,(SILL_Y,SILL_TOP),(SILL_Y,-20),(ROOF_FRONT_Y-20,-20)]
    assert inner[4][1]>=BASE_T,('chamber floor cuts the base plate',inner[4])
    return outer,inner


def relief(grow=0.0):
    """Plug relief beside the fourth card: free of plastic (grow=0), or grown by the wall that closes it."""
    far=X0+WIDTH+20
    # 45-degree plan jog behind the plugs, clear of the fitted line at the relief's floor.
    y0=FITTED_LINE(RELIEF_Z[0])-(X0+WIDTH-WALL-IO_X0)+grow*math.sqrt(2)-grow
    x0=IO_X0-grow
    front=CHEEK_Y0 if grow else ROOF_FRONT_Y-20
    pts=[(x0,front),(far,front),(far,y0+far-x0),(x0,y0)]
    z0,z1=RELIEF_Z[0]-grow,RELIEF_Z[1]+grow
    return cq.Workplane('XY',origin=(0,0,z0)).polyline(pts).close().extrude(z1-z0)


@lru_cache(None)
def shroud():
    outer,inner=profiles()
    chamber=prism(inner,X0+WALL,INNER_W).cut(relief(WALL))
    # Insert bosses stand on the panel inside the chamber. The upper two are webbed into the roof so no
    # thin crevice is left; the lower two are well clear of the foot.
    bosses=None
    for x in (-PITCH/2,PITCH/2):
        for v in (-PITCH/2,PITCH/2):
            boss=cq.Workplane('XY').center(x,v).circle(BOSS_D/2).extrude(BOSS_H)
            if v<0:boss=boss.union(cq.Workplane('XY').center(x,v-20).rect(BOSS_D,40).extrude(BOSS_H))
            bosses=boss if bosses is None else bosses.union(boss)
    envelope=prism(outer,X0,WIDTH)
    corners=None
    for side in (-1,1):
        edge,root=side*INNER_W/2,PANEL-PANEL_T
        wedge=(cq.Workplane('XZ',origin=(0,200,0)).polyline([(edge,root),(edge-side*CORNER,root),(edge,root-CORNER)])
               .close().extrude(400))
        corners=wedge if corners is None else corners.union(wedge)
    shell=envelope.cut(chamber).union(place(bosses.translate((0,0,PANEL-BOSS_H))).intersect(envelope)).union(place(corners).intersect(chamber))
    shell=shell.cut(relief())
    shell=shell.cut(place(opening_2d(PANEL_T).translate((0,0,PANEL-PANEL_T))))
    for x in (-PITCH/2,PITCH/2):
        for v in (-PITCH/2,PITCH/2):
            # Straight through: the insert is pressed in flush from the fan face (bed face in print).
            shell=shell.cut(place(cq.Workplane('XY').center(x,v).circle(INSERT_HOLE/2).extrude(PANEL)))
    for x,y in ANCHORS:
        shell=shell.cut(cq.Workplane('XY').center(x,y).slot2D(SLOT_LENGTH,SLOT_WIDTH,90).extrude(BASE_T))
        # Washer well through the sill's ramp, open upward.
        shell=shell.cut(cq.Workplane('XY',origin=(0,0,BASE_T)).center(x,y).slot2D(WELL_L,WELL_W,90).extrude(SILL_TOP))
    shell=shell.clean()
    assert shell.val().isValid() and len(shell.solids().vals())==1,len(shell.solids().vals())
    r=atx_mount.io_keepout('Kenshin');(a0,a1),(b0,b1),(c0,c1)=r['x_range_mm'],r['y_range_mm'],r['z_range_mm']
    hit=shell.intersect(cq.Workplane('XY').box(a1-a0,b1-b0,c1-c0,centered=False).translate((a0,b0,c0)))
    assert not hit.solids().vals() or hit.val().Volume()<1e-3,'shroud enters Kenshin rear I/O reserve'
    # Nothing may sit where the second hood left room for the plugs, nor below it: the shroud comes down
    # over plugs that are already in.
    line=[(ROOF_FRONT_Y-20,0),(FITTED_LINE(PLUG_Z0),0),(FITTED_LINE(PLUG_Z0),PLUG_Z0),(FITTED_LINE(RELIEF_Z[1]),RELIEF_Z[1]),(ROOF_FRONT_Y-20,RELIEF_Z[1])]
    plugs=prism(line,X0+WIDTH-WALL,WALL+10)
    hit=shell.intersect(plugs)
    assert not hit.solids().vals() or hit.val().Volume()<1e-3,'shroud enters the fitted mini-jack space'
    return shell


@lru_cache(None)
def fit_gauge():
    """Flat U with the sleeve's inside width, to try on the four cards before the long print.

    Its width lies along the bed axis that the shroud's width uses. The boss on its back is a copy of the
    fan panel's insert boss, to try one heat-set insert, pressed in from the bed face.
    """
    leg,depth=45.0,8.0
    boss=(WIDTH/2,leg+WALL+BOSS_D/2-1.0)
    gauge=(cq.Workplane('XY').rect(WIDTH,leg+WALL,centered=False).extrude(depth)
           .cut(cq.Workplane('XY').center(WALL,-1).rect(INNER_W,leg+1,centered=False).extrude(depth))
           .union(cq.Workplane('XY').center(*boss).circle(BOSS_D/2).extrude(BOSS_H))
           .cut(cq.Workplane('XY').center(*boss).circle(INSERT_HOLE/2).extrude(BOSS_H)))
    assert len(gauge.solids().vals())==1
    return normalize(gauge.rotate((0,0,0),(0,0,1),90))


def panel_clearance():
    """Gap from the card box's top rear edge to the panel's inside face, along the fan axis."""
    return PANEL-PANEL_T-(CA*(GPU_END_Y-CY)+SA*(GPU_TOP-CZ))


def hardware():
    out={};records=[]
    for x in (-PITCH/2,PITCH/2):
        for v in (-PITCH/2,PITCH/2):
            # M4x12 from the open fan corner into a heat-set insert flush with the fan face.
            seat=PANEL+FAN_FLANGE+FAN_WASHER_T
            shaft=cq.Workplane('XY',origin=(x,v,seat-FAN_SCREW_L)).circle(2).extrude(FAN_SCREW_L)
            head=cq.Workplane('XY',origin=(x,v,seat)).circle(4).extrude(4)
            washer=cq.Workplane('XY',origin=(x,v,seat-FAN_WASHER_T)).circle(4.5).circle(2.25).extrude(FAN_WASHER_T)
            insert=(cq.Workplane('XY',origin=(x,v,PANEL-INSERT_L)).circle(INSERT_D/2).extrude(INSERT_L)
                    .cut(cq.Workplane('XY',origin=(x,v,PANEL-INSERT_L)).circle(2).extrude(INSERT_L)))
            engagement=PANEL-(seat-FAN_SCREW_L)
            assert 0<engagement<=INSERT_L,(engagement,INSERT_L)
            out[f'inlet_M4_{x}_{v}']=place(shaft.union(head).union(washer).union(insert))
            # A long 3 mm hex bit passes through the corresponding outlet hole.
            out[f'inlet_driver_{x}_{v}']=place(cq.Workplane('XY',origin=(x,v,seat+4)).circle(1.5).extrude(40))
            records.append({'center_mm':point(x,v,PANEL),'axis':[0,CA,SA], 'fastener':'M4x12 socket-cap screw, OD9x1 washer, M4x8.1 heat-set insert','insert_hole_mm':INSERT_HOLE,'insert_length_mm':INSERT_L,'thread_engagement_mm':round(engagement,2),'insert_dimensions_evidence':'listing'})
    return out,records


def print_parts():
    return {'v100_gpu_shroud':face_down(shroud()),'gpu_shroud_fit_gauge':fit_gauge()}


def report():
    b=fan_envelope().val().BoundingBox()
    outer,inner=profiles()
    return {'status':'close sleeve round the four MI50s with an integral fan panel; fit prototype',
      'fan_selected':_FAN.name,'fan_body_mm':[FAN_SIZE,FAN_SIZE,FAN_DEPTH],
      'fan_hole_pitch_mm':PITCH,'fan_hole_diameter_mm':FAN_HOLE,
      'angle_up_from_horizontal_deg':ANGLE,'fan_face_center_xyz_mm':[CX,FACE_Y,FACE_Z],
      'fan_y_range_mm':[round(b.ymin,2),round(b.ymax,2)],'fan_z_range_mm':[round(b.zmin,2),round(b.zmax,2)],
      'exhaust':'free air behind the fan (owner, 2026-12-15); no duct',
      'card_box_mm':{'x':[GPU_X0,GPU_X1],'rear_y':GPU_END_Y,'z':[GPU_Z0,GPU_TOP],'basis':'MI50 spec (AMD length, CEM height, 40 mm thickness allowance) at the ATX slot positions; not measured'},
      'foam_gap_mm':FOAM_GAP,'sleeve_inside_width_mm':INNER_W,'outer_width_mm':WIDTH,
      'sleeve_overlap_on_cards_mm':{'roof':GPU_END_Y-ROOF_FRONT_Y,'sides_at_card_bottom':GPU_END_Y-SIDE_FRONT_Y},
      'card_top_corner_to_panel_mm':round(panel_clearance(),2),
      'holder_datum':'base front face flush with the rear face of Berserk motherboard holder','base_y_range_mm':[BASE_Y,round(outer[4][0],2)],
      'sill_mm':{'front_y':SILL_Y,'z':[SILL_Z0,SILL_TOP],'role':'foam on its front face closes the gap under the cards'},
      'outer_profile_yz_mm':[[round(c,2) for c in p] for p in outer],'inner_profile_yz_mm':[[round(c,2) for c in p] for p in inner],
      'mini_jack_relief_mm':{'x_from':IO_X0,'z':list(RELIEF_Z),'basis':'second hood fitted with its wall behind this space (owner, 2026-12-04); plugs not measured'},
      'shelf_slot_size_mm':[SLOT_LENGTH,SLOT_WIDTH],'shelf_slot_checked_travel_mm':[-SLOT_TRAVEL,SLOT_TRAVEL],
      'shelf_anchors_xy_mm':ANCHORS,'shelf_hardware':'3 M4x16 bolts,3 nuts,6 OD12x1 steel washers; verify actual stack',
      'fan_panel_mm':PANEL_T,'fan_insert_boss_mm':{'diameter':BOSS_D,'depth_from_fan_face':BOSS_H},'wall_mm':WALL,
      'material':'Polymaker HT-PLA-GF; 0.4mm hardened steel nozzle;230C nozzle/50C bed',
      'fan_insert':f'M4 x {INSERT_L:g} heat-set insert in a {INSERT_HOLE:g} mm through hole, pressed in flush from the fan face; not annealed',
      'fan_screw':f'M4x{FAN_SCREW_L:g} socket-cap, {FAN_SCREW_L-FAN_WASHER_T-FAN_FLANGE:g} mm into the insert',
      'card_support':'the sleeve holds the cards upright through the foam; their brackets are removed and no rods are fitted (owner, 2026-12-15)',
      'assembly_order':'try the fit gauge on the cards; press in the four fan inserts; foam the sleeve and sill; seat the cards without brackets; lower the shroud over them and push it flush against the holder; tighten the three shelf bolts through the bare fan opening; fit the fan',
      'print_orientation':'fan face down, rotated 90deg in XY; no supports (plate 12)',
      'airflow':'four MI50 heatsinks to one chamber and pull fan; pressure, flow and temperatures require load testing',
      'fan_rated_current_A':_FAN.dim('current'),'fan_rated_power_W':_FAN.dim('power'),'fan_free_air_CFM':_FAN.dim('airflow'),'fan_shutoff_pressure_Pa':_FAN.dim('static_pressure'),'fan_full_speed_noise_dBA':_FAN.dim('noise'),
      'thermal_verified':False,'physical_fit_verified':False,
      'anneal':'not annealed (owner, 2026-12-02): HDT 59.7C as printed; 50C on the shroud is the inspection trigger'}
